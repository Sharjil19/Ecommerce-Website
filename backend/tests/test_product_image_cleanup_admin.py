from inspect import signature
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_admin, require_roles
from app.core.product_image_cleanup import MAX_CLEANUP_ATTEMPTS
from app.database import Base
from app.models import (
    Product,
    ProductImageCleanup,
    ProductImageCleanupRequeueAudit,
)
from app.core.product_image_cleanup import process_pending_product_image_cleanups
from app.routes.products import (
    get_product_image_cleanup_job,
    list_product_image_cleanup_jobs,
    requeue_failed_product_image_cleanup,
    retry_product_image_cleanups,
)


class ProductImageCleanupAdminRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.sessions = sessionmaker(bind=self.engine)
        self.session = self.sessions()
        self.admin = SimpleNamespace(id=42, role="admin")

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def add_job(self, public_id: str, status: str, attempt_count: int = 0):
        job = ProductImageCleanup(
            public_id=public_id,
            status=status,
            attempt_count=attempt_count,
        )
        self.session.add(job)
        self.session.commit()
        self.session.refresh(job)
        return job.id

    def test_admin_can_inspect_all_job_statuses_and_non_admin_is_denied(self):
        ids = {
            status: self.add_job(
                f"nexcart/products/inspect-{status}",
                status,
                MAX_CLEANUP_ATTEMPTS
                if status == "failed"
                else 0,
            )
            for status in ("pending", "processing", "completed", "failed")
        }

        jobs = list_product_image_cleanup_jobs(
            status_filter=None,
            limit=50,
            offset=0,
            db=self.session,
            current_admin=self.admin,
        )
        admin_guard = require_roles("admin")

        with self.assertRaises(HTTPException) as context:
            admin_guard(SimpleNamespace(role="vendor"))

        self.assertEqual(context.exception.status_code, 403)
        for endpoint in (
            list_product_image_cleanup_jobs,
            get_product_image_cleanup_job,
            requeue_failed_product_image_cleanup,
            retry_product_image_cleanups,
        ):
            dependency = signature(endpoint).parameters["current_admin"].default
            self.assertIs(dependency.dependency, get_current_admin)
        self.assertEqual(
            {job["status"] for job in jobs},
            {"pending", "processing", "completed", "failed"},
        )
        failed = next(job for job in jobs if job["id"] == ids["failed"])
        self.assertEqual(failed["last_error_code"], None)
        self.assertNotIn("last_error", failed)

    def test_admin_can_inspect_job_requeue_audit_detail(self):
        job_id = self.add_job(
            "nexcart/products/admin-detail",
            "failed",
            MAX_CLEANUP_ATTEMPTS,
        )
        self.session.add(
            ProductImageCleanupRequeueAudit(
                cleanup_job_id=job_id,
                admin_user_id=42,
                previous_attempt_count=MAX_CLEANUP_ATTEMPTS,
            )
        )
        self.session.commit()

        result = get_product_image_cleanup_job(
            job_id,
            db=self.session,
            current_admin=self.admin,
        )

        self.assertEqual(result["id"], job_id)
        self.assertEqual(len(result["requeue_history"]), 1)
        self.assertEqual(
            result["requeue_history"][0]["admin_user_id"],
            42,
        )

    def test_admin_requeues_exhausted_job_with_audit_history(self):
        job_id = self.add_job(
            "nexcart/products/admin-requeue",
            "failed",
            MAX_CLEANUP_ATTEMPTS,
        )
        self.session.get(ProductImageCleanup, job_id).last_error = (
            "ProductImageStorageError"
        )
        self.session.commit()

        response = requeue_failed_product_image_cleanup(
            job_id,
            db=self.session,
            current_admin=self.admin,
        )

        self.assertEqual(response["status"], "pending")
        self.assertEqual(response["attempt_count"], 0)
        self.assertEqual(response["manual_requeue_count"], 1)
        self.assertEqual(len(response["requeue_history"]), 1)
        self.assertEqual(
            response["requeue_history"][0]["admin_user_id"],
            42,
        )
        self.assertEqual(
            response["requeue_history"][0]["previous_error_code"],
            "ProductImageStorageError",
        )
        audit = (
            self.session.query(ProductImageCleanupRequeueAudit)
            .filter_by(cleanup_job_id=job_id)
            .one()
        )
        self.assertEqual(audit.previous_attempt_count, MAX_CLEANUP_ATTEMPTS)
        self.assertEqual(audit.admin_user_id, 42)

    def test_invalid_transition_and_manual_requeue_limit_are_rejected(self):
        pending_job_id = self.add_job(
            "nexcart/products/requeue-pending",
            "pending",
        )
        with self.assertRaises(HTTPException) as transition_error:
            requeue_failed_product_image_cleanup(
                pending_job_id,
                db=self.session,
                current_admin=self.admin,
            )

        failed_job_id = self.add_job(
            "nexcart/products/requeue-limit",
            "failed",
            MAX_CLEANUP_ATTEMPTS,
        )
        failed_job = self.session.get(ProductImageCleanup, failed_job_id)
        failed_job.manual_requeue_count = 3
        self.session.commit()
        with self.assertRaises(HTTPException) as limit_error:
            requeue_failed_product_image_cleanup(
                failed_job_id,
                db=self.session,
                current_admin=self.admin,
            )

        self.assertEqual(transition_error.exception.status_code, 409)
        self.assertEqual(limit_error.exception.status_code, 409)

    def test_requeued_job_still_cannot_delete_a_referenced_image(self):
        public_id = "nexcart/products/referenced-after-requeue"
        job_id = self.add_job(
            public_id,
            "failed",
            MAX_CLEANUP_ATTEMPTS,
        )
        self.session.add(
            Product(
                name="Referenced product",
                price=10,
                stock=1,
                category="Test",
                image_public_id=public_id,
            )
        )
        self.session.commit()

        requeue_failed_product_image_cleanup(
            job_id,
            db=self.session,
            current_admin=self.admin,
        )
        with patch(
            "app.core.product_image_cleanup.delete_product_image"
        ) as delete_mock:
            result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job_id)
        self.assertEqual(result.deferred_referenced, 1)
        self.assertEqual(stored_job.status, "pending")
        delete_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
