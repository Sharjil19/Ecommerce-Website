from dataclasses import dataclass
from io import BytesIO
import logging
import os
import uuid
import warnings

import cloudinary
import cloudinary.uploader
from cloudinary.exceptions import Error as CloudinaryError
from PIL import Image, UnidentifiedImageError
from requests.exceptions import RequestException


MAX_PRODUCT_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
PRODUCT_IMAGE_FOLDER = "nexcart/products"
logger = logging.getLogger(__name__)
_CLOUDINARY_ENV_VARS = (
    "CLOUDINARY_CLOUD_NAME",
    "CLOUDINARY_API_KEY",
    "CLOUDINARY_API_SECRET",
)


class InvalidProductImageError(ValueError):
    pass


class CloudinaryConfigurationError(RuntimeError):
    def __init__(self, missing_variables: list[str]):
        self.missing_variables = missing_variables
        super().__init__(
            "Cloudinary configuration is missing: "
            + ", ".join(missing_variables)
        )


class ProductImageStorageError(RuntimeError):
    def __init__(
        self,
        message: str,
        orphaned_public_id: str | None = None,
    ):
        self.orphaned_public_id = orphaned_public_id
        super().__init__(message)


@dataclass(frozen=True)
class StoredProductImage:
    url: str
    public_id: str


def _upload_error_http_status(error: Exception) -> int | None:
    candidates = (
        getattr(error, "http_code", None),
        getattr(getattr(error, "response", None), "status_code", None),
    )
    for candidate in candidates:
        if (
            isinstance(candidate, int)
            and not isinstance(candidate, bool)
            and 100 <= candidate <= 599
        ):
            return candidate
    return None


def validate_product_image(image_data: bytes) -> None:
    if not image_data:
        raise InvalidProductImageError("Choose a non-empty image file.")

    if len(image_data) > MAX_PRODUCT_IMAGE_BYTES:
        raise InvalidProductImageError("Image files must be 5 MB or smaller.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(image_data))
            if image.format not in ALLOWED_IMAGE_FORMATS:
                raise InvalidProductImageError(
                    "Only JPEG, PNG, and WebP images are supported."
                )
            image.verify()
    except InvalidProductImageError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
    ) as error:
        raise InvalidProductImageError(
            "The uploaded file is not a valid JPEG, PNG, or WebP image."
        ) from error


def _configure_cloudinary() -> None:
    values = {name: os.getenv(name, "").strip() for name in _CLOUDINARY_ENV_VARS}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise CloudinaryConfigurationError(missing)

    cloudinary.config(
        cloud_name=values["CLOUDINARY_CLOUD_NAME"],
        api_key=values["CLOUDINARY_API_KEY"],
        api_secret=values["CLOUDINARY_API_SECRET"],
        secure=True,
    )


def upload_product_image(image_data: bytes) -> StoredProductImage:
    _configure_cloudinary()
    public_id = f"{PRODUCT_IMAGE_FOLDER}/{uuid.uuid4().hex}"

    try:
        result = cloudinary.uploader.upload(
            BytesIO(image_data),
            public_id=public_id,
            resource_type="image",
            overwrite=False,
            unique_filename=False,
            use_filename=False,
        )
    except (CloudinaryError, RequestException) as error:
        logger.warning(
            "cloudinary_upload_failed exception_type=%s http_status=%s",
            type(error).__name__,
            _upload_error_http_status(error) or "unavailable",
        )
        try:
            delete_product_image(public_id)
        except (CloudinaryConfigurationError, ProductImageStorageError):
            raise ProductImageStorageError(
                "Cloudinary upload failed and cleanup of the generated image "
                "ID could not be confirmed.",
                orphaned_public_id=public_id,
            ) from error
        raise ProductImageStorageError(
            "Cloudinary could not store the product image."
        ) from error

    secure_url = result.get("secure_url") if isinstance(result, dict) else None
    stored_public_id = result.get("public_id") if isinstance(result, dict) else None
    valid_url = (
        isinstance(secure_url, str)
        and secure_url.startswith("https://res.cloudinary.com/")
    )
    valid_public_id = (
        isinstance(stored_public_id, str)
        and stored_public_id.startswith(f"{PRODUCT_IMAGE_FOLDER}/")
    )
    if not valid_url or not valid_public_id:
        logger.warning(
            "cloudinary_upload_invalid_response "
            "secure_url_valid=%s public_id_valid=%s",
            valid_url,
            valid_public_id,
        )
        cleanup_public_id = (
            stored_public_id
            if isinstance(stored_public_id, str)
            and stored_public_id.startswith(f"{PRODUCT_IMAGE_FOLDER}/")
            else public_id
        )
        try:
            delete_product_image(cleanup_public_id)
        except (CloudinaryConfigurationError, ProductImageStorageError):
            raise ProductImageStorageError(
                "Cloudinary stored an image but returned invalid image "
                "metadata, and cleanup could not be confirmed.",
                orphaned_public_id=cleanup_public_id,
            )
        raise ProductImageStorageError(
            "Cloudinary returned invalid product image metadata."
        )

    return StoredProductImage(url=secure_url, public_id=stored_public_id)


def delete_product_image(public_id: str) -> None:
    if not public_id.startswith(f"{PRODUCT_IMAGE_FOLDER}/"):
        raise ProductImageStorageError("The stored product image ID is invalid.")

    _configure_cloudinary()
    try:
        result = cloudinary.uploader.destroy(
            public_id,
            resource_type="image",
            invalidate=True,
        )
    except (CloudinaryError, RequestException) as error:
        raise ProductImageStorageError(
            "Cloudinary could not remove the product image."
        ) from error

    if not isinstance(result, dict) or result.get("result") not in {
        "ok",
        "not found",
    }:
        raise ProductImageStorageError(
            "Cloudinary did not confirm product image removal."
        )
