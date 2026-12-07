from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
from typing import Literal

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.product_image_cleanup import (
    MAX_CLEANUP_ATTEMPTS,
    enqueue_product_image_cleanup,
    process_pending_product_image_cleanups,
    retry_delay_seconds,
)
from app.core.product_image_storage import (
    CloudinaryConfigurationError,
    ProductImageStorageError,
    StoredProductImage,
    delete_product_image,
)
from app.models import Product, ProductImageCleanup


logger = logging.getLogger(__name__)


@dataclass
class ProductImageOperationResult:
    product: Product
    cleanup_warning: str | None = None


class ProductImagePersistenceError(RuntimeError):
    def __init__(
        self,
        cleanup_state: Literal[
            "deleted",
            "referenced",
            "queued",
            "untracked",
            "uncertain",
        ],
        *,
        operation: Literal["replacement", "removal"] = "replacement",
    ):
        self.cleanup_state = cleanup_state
        if operation == "removal":
            message = (
                "The image removal could not be confirmed. Reload the product "
                "before retrying; any queued cleanup remains durable."
            )
        elif cleanup_state == "deleted":
            message = (
                "The image update could not be saved. The newly uploaded "
                "image was removed."
            )
        elif cleanup_state == "referenced":
            message = (
                "The image update could not be confirmed, but the new image "
                "is still referenced. Reload the product before retrying."
            )
        elif cleanup_state == "queued":
            message = (
                "The image update could not be saved. Cleanup of the newly "
                "uploaded image is queued for retry."
            )
        else:
            message = (
                "The image update could not be saved, and cleanup could not "
                "be recorded. Contact support for manual cleanup."
            )
        super().__init__(message)


def _record_cleanup_failure(
    db: Session,
    public_id: str,
    error_code: str,
    *,
    attempt_count: int,
) -> bool:
    db.rollback()
    try:
        job = enqueue_product_image_cleanup(db, public_id)
        if job.status == "completed":
            db.rollback()
            return True
        if job.status != "processing":
            job.attempt_count = max(job.attempt_count, attempt_count)
            job.status = (
                "failed"
                if job.attempt_count >= MAX_CLEANUP_ATTEMPTS
                else "pending"
            )
            job.last_error = error_code
            job.next_attempt_at = datetime.now(timezone.utc) + timedelta(
                seconds=retry_delay_seconds(max(1, job.attempt_count))
            )
            job.lease_token = None
            job.lease_expires_at = None
            job.updated_at = datetime.now(timezone.utc)
        db.commit()
        return True
    except SQLAlchemyError:
        db.rollback()
        logger.error(
            "Could not persist a product image cleanup record for public ID %s.",
            public_id,
        )
        return False


def cleanup_uploaded_image_or_enqueue(
    db: Session,
    public_id: str,
) -> Literal["deleted", "referenced", "queued", "untracked"]:
    db.rollback()
    try:
        is_referenced = (
            db.query(Product.id)
            .filter(Product.image_public_id == public_id)
            .first()
            is not None
        )
    except SQLAlchemyError:
        db.rollback()
        recorded = _record_cleanup_failure(
            db,
            public_id,
            "reference_check_failed",
            attempt_count=0,
        )
        return "queued" if recorded else "untracked"
    db.rollback()

    if is_referenced:
        return "referenced"

    try:
        delete_product_image(public_id)
    except (CloudinaryConfigurationError, ProductImageStorageError) as error:
        recorded = _record_cleanup_failure(
            db,
            public_id,
            type(error).__name__,
            attempt_count=1,
        )
        return "queued" if recorded else "untracked"

    return "deleted"


def record_orphaned_upload(
    db: Session,
    public_id: str,
    error: ProductImageStorageError,
) -> bool:
    return _record_cleanup_failure(
        db,
        public_id,
        type(error).__name__,
        attempt_count=1,
    )


def process_product_image_cleanup_job(
    db: Session,
    cleanup_job_id: int,
) -> str | None:
    try:
        result = process_pending_product_image_cleanups(
            db,
            batch_size=1,
            cleanup_job_ids=[cleanup_job_id],
        )
    except SQLAlchemyError:
        db.rollback()
        logger.error(
            "A committed product image cleanup job could not be processed."
        )
        return (
            "The change was committed, but old-image cleanup remains queued "
            "for retry."
        )

    if result.claimed == 0:
        job = db.get(ProductImageCleanup, cleanup_job_id)
        db.rollback()
        if job is not None and job.status == "completed":
            return None
        if job is not None and job.status == "failed":
            return "Old-image cleanup requires admin review."

    if result.deleted:
        return None
    if result.deferred_referenced:
        return (
            "Cleanup was deferred because the image is still referenced by a "
            "product."
        )
    return "Old-image cleanup is queued for retry."


def persist_product_image_replacement(
    db: Session,
    product: Product,
    new_image: StoredProductImage,
) -> ProductImageOperationResult:
    previous_public_id = product.image_public_id
    product.image_url = new_image.url
    product.image_public_id = new_image.public_id

    cleanup_job = None
    try:
        if previous_public_id and previous_public_id != new_image.public_id:
            cleanup_job = enqueue_product_image_cleanup(db, previous_public_id)
        db.commit()
    except (SQLAlchemyError, ValueError) as error:
        db.rollback()
        cleanup_state = cleanup_uploaded_image_or_enqueue(
            db,
            new_image.public_id,
        )
        raise ProductImagePersistenceError(cleanup_state) from error

    cleanup_warning = (
        process_product_image_cleanup_job(db, cleanup_job.id)
        if cleanup_job is not None
        else None
    )
    return ProductImageOperationResult(product, cleanup_warning)


def persist_product_image_removal(
    db: Session,
    product: Product,
) -> ProductImageOperationResult:
    previous_public_id = product.image_public_id
    had_image_url = bool(product.image_url)
    product.image_url = None
    product.image_public_id = None

    try:
        cleanup_job = (
            enqueue_product_image_cleanup(db, previous_public_id)
            if previous_public_id
            else None
        )
        db.commit()
    except (SQLAlchemyError, ValueError) as error:
        db.rollback()
        raise ProductImagePersistenceError(
            "uncertain",
            operation="removal",
        ) from error

    if cleanup_job is not None:
        cleanup_warning = process_product_image_cleanup_job(
            db,
            cleanup_job.id,
        )
    elif had_image_url:
        cleanup_warning = (
            "The image URL was removed, but no storage ID was available for "
            "Cloudinary cleanup."
        )
    else:
        cleanup_warning = None

    return ProductImageOperationResult(product, cleanup_warning)
