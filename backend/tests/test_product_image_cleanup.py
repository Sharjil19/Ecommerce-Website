from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
import tempfile
import unittest
from unittest.mock import Mock, patch

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fastapi import HTTPException

from app.core.product_image_cleanup import (
    MAX_CLEANUP_ATTEMPTS,
    enqueue_product_image_cleanup,
    process_pending_product_image_cleanups,
)
from app.core.product_image_operations import (
    ProductImagePersistenceError,
    persist_product_image_removal,
    persist_product_image_replacement,
)
from app.core.product_image_storage import (
    ProductImageStorageError,
    StoredProductImage,
)
from app.database import Base
from app.models import Product, ProductImageCleanup
from app.routes.products import delete_product


class ProductImageCleanupTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.session = sessionmaker(bind=self.engine)()

    def tearDown(self):
        self.session.close()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def make_product(self, public_id: str | None = None) -> Product:
        product = Product(
            name="Test listing",
            price=10,
            stock=1,
            category="Test",
            image_url=(
                "https://res.cloudinary.com/test/image.webp"
                if public_id
                else None
            ),
            image_public_id=public_id,
        )
        self.session.add(product)
        self.session.commit()
        return product

    def test_successful_cleanup_is_recorded_as_completed(self):
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/old-image",
        )
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image"
        ) as delete_mock:
            result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job.id)
        self.assertEqual(result.deleted, 1)
        self.assertEqual(stored_job.status, "completed")
        self.assertEqual(stored_job.attempt_count, 1)
        delete_mock.assert_called_once_with("nexcart/products/old-image")

    def test_failed_cleanup_is_retained_with_retry_metadata(self):
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/retry-image",
        )
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=ProductImageStorageError("simulated"),
        ):
            result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job.id)
        self.assertEqual(result.retrying, 1)
        self.assertEqual(stored_job.status, "pending")
        self.assertEqual(stored_job.attempt_count, 1)
        self.assertEqual(stored_job.last_error, "ProductImageStorageError")
        self.assertGreater(
            stored_job.next_attempt_at.replace(tzinfo=timezone.utc),
            datetime.now(timezone.utc),
        )

    def test_one_cleanup_failure_does_not_stop_the_rest_of_the_batch(self):
        first = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/batch-failure",
        )
        second = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/batch-success",
        )
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=[
                ProductImageStorageError("simulated failure"),
                None,
            ],
        ):
            result = process_pending_product_image_cleanups(self.session)

        self.assertEqual(result.retrying, 1)
        self.assertEqual(result.deleted, 1)
        self.assertEqual(
            self.session.get(ProductImageCleanup, first.id).status,
            "pending",
        )
        self.assertEqual(
            self.session.get(ProductImageCleanup, second.id).status,
            "completed",
        )

    def test_pending_cleanup_can_be_retried_successfully(self):
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/retry-now",
        )
        job.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=[
                ProductImageStorageError("simulated"),
                None,
            ],
        ) as delete_mock:
            first_result = process_pending_product_image_cleanups(self.session)
            job = self.session.get(ProductImageCleanup, job.id)
            job.next_attempt_at = datetime.now(timezone.utc) - timedelta(
                seconds=1
            )
            self.session.commit()
            second_result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job.id)
        self.assertEqual(first_result.retrying, 1)
        self.assertEqual(second_result.deleted, 1)
        self.assertEqual(stored_job.status, "completed")
        self.assertEqual(stored_job.attempt_count, 2)
        self.assertEqual(delete_mock.call_count, 2)

    def test_attempts_are_bounded_and_exhausted_jobs_are_retained(self):
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/exhausted",
        )
        job.attempt_count = MAX_CLEANUP_ATTEMPTS - 1
        job.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=ProductImageStorageError("simulated"),
        ):
            result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job.id)
        self.assertEqual(result.failed, 1)
        self.assertEqual(stored_job.status, "failed")
        self.assertEqual(stored_job.attempt_count, MAX_CLEANUP_ATTEMPTS)

    def test_referenced_image_is_never_sent_to_cloudinary(self):
        product = self.make_product("nexcart/products/still-in-use")
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/still-in-use",
        )
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image"
        ) as delete_mock:
            result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job.id)
        self.assertIsNotNone(self.session.get(Product, product.id))
        self.assertEqual(result.deferred_referenced, 1)
        self.assertEqual(stored_job.status, "pending")
        self.assertEqual(stored_job.last_error, "referenced_by_product")
        delete_mock.assert_not_called()

    def test_expired_processing_lease_is_reclaimed(self):
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/expired-lease",
        )
        job.status = "processing"
        job.attempt_count = 2
        job.lease_token = "abandoned-lease"
        job.lease_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image"
        ) as delete_mock:
            result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job.id)
        self.assertEqual(result.deleted, 1)
        self.assertEqual(stored_job.status, "completed")
        self.assertEqual(stored_job.attempt_count, 3)
        delete_mock.assert_called_once_with("nexcart/products/expired-lease")

    def test_expired_lease_at_attempt_limit_becomes_failed(self):
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/exhausted-lease",
        )
        job.status = "processing"
        job.attempt_count = MAX_CLEANUP_ATTEMPTS
        job.lease_token = "abandoned-lease"
        job.lease_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image"
        ) as delete_mock:
            result = process_pending_product_image_cleanups(self.session)

        stored_job = self.session.get(ProductImageCleanup, job.id)
        self.assertEqual(result.failed, 1)
        self.assertEqual(stored_job.status, "failed")
        self.assertEqual(
            stored_job.last_error,
            "attempts_exhausted_after_lease",
        )
        delete_mock.assert_not_called()

    def test_concurrent_worker_does_not_claim_an_active_lease(self):
        job = enqueue_product_image_cleanup(
            self.session,
            "nexcart/products/concurrent-claim",
        )
        self.session.commit()
        second_session = sessionmaker(bind=self.engine)()
        cloudinary_started = Event()
        release_cloudinary = Event()

        def wait_for_cloudinary(_public_id: str) -> None:
            cloudinary_started.set()
            if not release_cloudinary.wait(timeout=5):
                raise TimeoutError("Test did not release cleanup worker.")

        try:
            with patch(
                "app.core.product_image_cleanup.delete_product_image",
                side_effect=wait_for_cloudinary,
            ) as delete_mock:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    first = executor.submit(
                        process_pending_product_image_cleanups,
                        self.session,
                    )
                    self.assertTrue(cloudinary_started.wait(timeout=5))
                    second_result = process_pending_product_image_cleanups(
                        second_session
                    )
                    release_cloudinary.set()
                    first_result = first.result(timeout=5)

            self.assertEqual(first_result.deleted, 1)
            self.assertEqual(second_result.claimed, 0)
            self.assertEqual(delete_mock.call_count, 1)
            self.assertEqual(
                self.session.get(ProductImageCleanup, job.id).status,
                "completed",
            )
        finally:
            release_cloudinary.set()
            second_session.close()

    def test_concurrent_duplicate_enqueue_returns_one_job(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            engine = create_engine(
                URL.create(
                    "sqlite+pysqlite",
                    database=str(Path(temp_dir) / "cleanup-race.sqlite"),
                ),
                connect_args={"check_same_thread": False, "timeout": 10},
            )
            Base.metadata.create_all(bind=engine)
            sessions = sessionmaker(bind=engine)
            start_together = Barrier(2)

            def enqueue_after_start() -> int:
                session = sessions()
                try:
                    start_together.wait(timeout=5)
                    job = enqueue_product_image_cleanup(
                        session,
                        "nexcart/products/race-id",
                    )
                    session.commit()
                    return job.id
                finally:
                    session.close()

            try:
                with ThreadPoolExecutor(max_workers=2) as executor:
                    first = executor.submit(enqueue_after_start)
                    second = executor.submit(enqueue_after_start)
                    self.assertEqual(
                        first.result(timeout=10),
                        second.result(timeout=10),
                    )

                with sessions() as session:
                    self.assertEqual(
                        session.query(ProductImageCleanup)
                        .filter_by(public_id="nexcart/products/race-id")
                        .count(),
                        1,
                    )
            finally:
                engine.dispose()

    def test_replacement_commits_new_image_and_outbox_before_cleanup(self):
        product = self.make_product("nexcart/products/old")
        new_image = StoredProductImage(
            url="https://res.cloudinary.com/test/new.webp",
            public_id="nexcart/products/new",
        )

        def verify_committed_replacement(public_id: str):
            self.assertFalse(self.session.in_transaction())
            stored_product = self.session.get(Product, product.id)
            self.assertEqual(
                stored_product.image_public_id,
                "nexcart/products/new",
            )
            self.assertEqual(public_id, "nexcart/products/old")

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=verify_committed_replacement,
        ):
            result = persist_product_image_replacement(
                self.session,
                product,
                new_image,
            )

        cleanup_job = (
            self.session.query(ProductImageCleanup)
            .filter(ProductImageCleanup.public_id == "nexcart/products/old")
            .one()
        )
        self.assertEqual(result.product.image_public_id, "nexcart/products/new")
        self.assertEqual(cleanup_job.status, "completed")

    def test_successful_removal_completes_cleanup_without_deleting_product(self):
        product = self.make_product("nexcart/products/remove-success")

        def verify_committed_removal(public_id: str):
            self.assertFalse(self.session.in_transaction())
            stored_product = self.session.get(Product, product.id)
            self.assertIsNone(stored_product.image_public_id)
            self.assertEqual(public_id, "nexcart/products/remove-success")

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=verify_committed_removal,
        ):
            result = persist_product_image_removal(self.session, product)

        stored_product = self.session.get(Product, product.id)
        cleanup_job = (
            self.session.query(ProductImageCleanup)
            .filter(
                ProductImageCleanup.public_id
                == "nexcart/products/remove-success"
            )
            .one()
        )
        self.assertIsNotNone(stored_product)
        self.assertEqual(cleanup_job.status, "completed")
        self.assertIsNone(result.cleanup_warning)

    def test_failed_replacement_cleanup_remains_queued(self):
        product = self.make_product("nexcart/products/old")

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=ProductImageStorageError("simulated"),
        ):
            result = persist_product_image_replacement(
                self.session,
                product,
                StoredProductImage(
                    url="https://res.cloudinary.com/test/new.webp",
                    public_id="nexcart/products/new",
                ),
            )

        cleanup_job = (
            self.session.query(ProductImageCleanup)
            .filter(ProductImageCleanup.public_id == "nexcart/products/old")
            .one()
        )
        self.assertEqual(result.product.image_public_id, "nexcart/products/new")
        self.assertIsNotNone(result.cleanup_warning)
        self.assertEqual(cleanup_job.status, "pending")

    def test_removal_keeps_product_and_queues_failed_cleanup(self):
        product = self.make_product("nexcart/products/remove-me")

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=ProductImageStorageError("simulated"),
        ):
            result = persist_product_image_removal(self.session, product)

        stored_product = self.session.get(Product, product.id)
        cleanup_job = (
            self.session.query(ProductImageCleanup)
            .filter(
                ProductImageCleanup.public_id == "nexcart/products/remove-me"
            )
            .one()
        )
        self.assertIsNotNone(stored_product)
        self.assertIsNone(stored_product.image_url)
        self.assertIsNone(stored_product.image_public_id)
        self.assertEqual(cleanup_job.status, "pending")
        self.assertIsNotNone(result.cleanup_warning)

    def test_database_failure_compensates_and_records_failed_cleanup(self):
        product = self.make_product("nexcart/products/old")
        original_commit = self.session.commit
        self.session.commit = Mock(
            side_effect=[
                SQLAlchemyError("simulated database failure"),
                original_commit,
            ]
        )

        with patch(
            "app.core.product_image_operations.delete_product_image",
            side_effect=ProductImageStorageError("simulated cleanup failure"),
        ):
            with self.assertRaises(ProductImagePersistenceError) as context:
                persist_product_image_replacement(
                    self.session,
                    product,
                    StoredProductImage(
                        url="https://res.cloudinary.com/test/new.webp",
                        public_id="nexcart/products/new",
                    ),
                )

        self.assertEqual(context.exception.cleanup_state, "queued")
        stored_product = self.session.get(Product, product.id)
        cleanup_job = (
            self.session.query(ProductImageCleanup)
            .filter(ProductImageCleanup.public_id == "nexcart/products/new")
            .one()
        )
        self.assertEqual(stored_product.image_public_id, "nexcart/products/old")
        self.assertEqual(cleanup_job.status, "pending")
        self.assertEqual(cleanup_job.attempt_count, 1)

    def test_product_deletion_with_image_queues_then_deletes_asset(self):
        product = self.make_product("nexcart/products/delete-image")

        with patch(
            "app.core.product_image_cleanup.delete_product_image"
        ) as delete_mock:
            result = delete_product(
                product.id,
                self.session,
                type("Admin", (), {"role": "admin"})(),
            )

        stored_job = (
            self.session.query(ProductImageCleanup)
            .filter_by(public_id="nexcart/products/delete-image")
            .one()
        )
        self.assertIsNone(self.session.get(Product, product.id))
        self.assertEqual(stored_job.status, "completed")
        self.assertIsNone(result["cleanup_warning"])
        delete_mock.assert_called_once_with("nexcart/products/delete-image")

    def test_product_deletion_without_image_does_not_create_cleanup_job(self):
        product = self.make_product()

        result = delete_product(
            product.id,
            self.session,
            type("Admin", (), {"role": "admin"})(),
        )

        self.assertIsNone(self.session.get(Product, product.id))
        self.assertEqual(result["message"], "Product deleted successfully")
        self.assertEqual(
            self.session.query(ProductImageCleanup).count(),
            0,
        )

    def test_product_deletion_does_not_remove_an_image_still_referenced(self):
        product = self.make_product("nexcart/products/shared-image")
        other_product = Product(
            name="Other listing",
            price=12,
            stock=1,
            category="Test",
            image_url="https://res.cloudinary.com/test/shared.webp",
            image_public_id="nexcart/products/shared-image",
        )
        self.session.add(other_product)
        self.session.commit()

        with patch(
            "app.core.product_image_cleanup.delete_product_image"
        ) as delete_mock:
            result = delete_product(
                product.id,
                self.session,
                type("Admin", (), {"role": "admin"})(),
            )

        self.assertIsNone(self.session.get(Product, product.id))
        self.assertIsNotNone(self.session.get(Product, other_product.id))
        self.assertIn("still referenced", result["cleanup_warning"])
        delete_mock.assert_not_called()

    def test_vendor_cannot_delete_another_vendors_product(self):
        product = self.make_product()
        product.vendor_id = 88
        self.session.commit()

        with self.assertRaises(HTTPException) as context:
            delete_product(
                product.id,
                self.session,
                type("Vendor", (), {"id": 99, "role": "vendor"})(),
            )

        self.assertEqual(context.exception.status_code, 403)
        self.assertIsNotNone(self.session.get(Product, product.id))
        self.assertEqual(self.session.query(ProductImageCleanup).count(), 0)

    def test_cloudinary_failure_does_not_undo_product_deletion(self):
        product = self.make_product("nexcart/products/delete-failure")

        with patch(
            "app.core.product_image_cleanup.delete_product_image",
            side_effect=ProductImageStorageError("simulated failure"),
        ):
            result = delete_product(
                product.id,
                self.session,
                type("Admin", (), {"role": "admin"})(),
            )

        stored_job = (
            self.session.query(ProductImageCleanup)
            .filter_by(public_id="nexcart/products/delete-failure")
            .one()
        )
        self.assertIsNone(self.session.get(Product, product.id))
        self.assertEqual(stored_job.status, "pending")
        self.assertEqual(stored_job.attempt_count, 1)
        self.assertIn("queued", result["cleanup_warning"])

    def test_product_delete_database_failure_rolls_back_outbox_and_delete(self):
        product = self.make_product("nexcart/products/delete-db-failure")
        original_commit = self.session.commit
        self.session.commit = Mock(
            side_effect=SQLAlchemyError("simulated database failure")
        )

        with self.assertRaises(SQLAlchemyError):
            delete_product(
                product.id,
                self.session,
                type("Admin", (), {"role": "admin"})(),
            )

        self.session.commit = original_commit
        self.assertIsNotNone(self.session.get(Product, product.id))
        self.assertEqual(
            self.session.query(ProductImageCleanup)
            .filter_by(public_id="nexcart/products/delete-db-failure")
            .count(),
            0,
        )

    def test_product_delete_enqueue_failure_preserves_product(self):
        product = self.make_product("nexcart/products/delete-enqueue-failure")

        with patch(
            "app.routes.products.enqueue_product_image_cleanup",
            side_effect=SQLAlchemyError("simulated enqueue failure"),
        ):
            with self.assertRaises(SQLAlchemyError):
                delete_product(
                    product.id,
                    self.session,
                    type("Admin", (), {"role": "admin"})(),
                )

        self.session.rollback()
        self.assertIsNotNone(self.session.get(Product, product.id))
        self.assertEqual(
            self.session.query(ProductImageCleanup)
            .filter_by(public_id="nexcart/products/delete-enqueue-failure")
            .count(),
            0,
        )


if __name__ == "__main__":
    unittest.main()
