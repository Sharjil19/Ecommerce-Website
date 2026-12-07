from io import BytesIO
import unittest
from unittest.mock import patch

from cloudinary.exceptions import Error as CloudinaryError
from PIL import Image
from requests import Response
from requests.exceptions import HTTPError

from app.core.product_image_storage import (
    ALLOWED_IMAGE_FORMATS,
    MAX_PRODUCT_IMAGE_BYTES,
    CloudinaryConfigurationError,
    InvalidProductImageError,
    ProductImageStorageError,
    delete_product_image,
    upload_product_image,
    validate_product_image,
)


def image_bytes(image_format: str) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (2, 2), color=(20, 120, 60)).save(
        buffer,
        format=image_format,
    )
    return buffer.getvalue()


class ProductImageValidationTests(unittest.TestCase):
    def test_accepts_supported_image_content(self):
        for image_format in ALLOWED_IMAGE_FORMATS:
            with self.subTest(image_format=image_format):
                validate_product_image(image_bytes(image_format))

    def test_rejects_non_image_content(self):
        with self.assertRaises(InvalidProductImageError):
            validate_product_image(b"not an image")

    def test_rejects_images_over_the_size_limit(self):
        with self.assertRaises(InvalidProductImageError):
            validate_product_image(b"x" * (MAX_PRODUCT_IMAGE_BYTES + 1))


class ProductImageStorageTests(unittest.TestCase):
    @patch("app.core.product_image_storage._configure_cloudinary")
    @patch("app.core.product_image_storage.cloudinary.uploader.upload")
    def test_upload_uses_a_unique_safe_id(self, upload_mock, _configure_mock):
        upload_mock.return_value = {
            "secure_url": (
                "https://res.cloudinary.com/example/image/upload/"
                "nexcart/products/unique-image"
            ),
            "public_id": "nexcart/products/unique-image",
        }

        stored_image = upload_product_image(b"validated image bytes")

        self.assertEqual(stored_image.public_id, "nexcart/products/unique-image")
        self.assertTrue(stored_image.url.startswith("https://"))
        upload_mock.assert_called_once()
        self.assertTrue(
            upload_mock.call_args.kwargs["public_id"].startswith(
                "nexcart/products/"
            )
        )
        self.assertFalse(upload_mock.call_args.kwargs["overwrite"])

    @patch("app.core.product_image_storage._configure_cloudinary")
    @patch("app.core.product_image_storage.delete_product_image")
    @patch(
        "app.core.product_image_storage.cloudinary.uploader.upload",
        side_effect=CloudinaryError("simulated failure"),
    )
    def test_failed_upload_attempts_generated_id_cleanup(
        self,
        upload_mock,
        delete_mock,
        _configure_mock,
    ):
        with self.assertRaises(ProductImageStorageError):
            upload_product_image(b"validated image bytes")

        generated_id = upload_mock.call_args.kwargs["public_id"]
        delete_mock.assert_called_once_with(generated_id)

    def test_upload_failure_logs_only_safe_cloudinary_metadata(self):
        error = CloudinaryError("synthetic-secret-error-message")
        error.http_code = 429

        with (
            patch("app.core.product_image_storage._configure_cloudinary"),
            patch(
                "app.core.product_image_storage.cloudinary.uploader.upload",
                side_effect=error,
            ),
            patch("app.core.product_image_storage.delete_product_image"),
            self.assertLogs(
                "app.core.product_image_storage",
                level="WARNING",
            ) as captured,
        ):
            with self.assertRaises(ProductImageStorageError):
                upload_product_image(b"validated image bytes")

        log_output = "\n".join(captured.output)
        self.assertIn("cloudinary_upload_failed", log_output)
        self.assertIn("exception_type=Error", log_output)
        self.assertIn("http_status=429", log_output)
        self.assertNotIn("synthetic-secret-error-message", log_output)

    def test_upload_failure_logs_response_http_status(self):
        response = Response()
        response.status_code = 503
        error = HTTPError("synthetic-response-error-message", response=response)

        with (
            patch("app.core.product_image_storage._configure_cloudinary"),
            patch(
                "app.core.product_image_storage.cloudinary.uploader.upload",
                side_effect=error,
            ),
            patch("app.core.product_image_storage.delete_product_image"),
            self.assertLogs(
                "app.core.product_image_storage",
                level="WARNING",
            ) as captured,
        ):
            with self.assertRaises(ProductImageStorageError):
                upload_product_image(b"validated image bytes")

        log_output = "\n".join(captured.output)
        self.assertIn("exception_type=HTTPError", log_output)
        self.assertIn("http_status=503", log_output)
        self.assertNotIn("synthetic-response-error-message", log_output)

    def test_invalid_upload_response_logs_no_response_values(self):
        response_marker = "synthetic-private-response-value"
        with (
            patch("app.core.product_image_storage._configure_cloudinary"),
            patch(
                "app.core.product_image_storage.cloudinary.uploader.upload",
                return_value={
                    "secure_url": f"https://invalid.example/{response_marker}",
                    "public_id": f"nexcart/products/{response_marker}",
                },
            ),
            patch("app.core.product_image_storage.delete_product_image"),
            self.assertLogs(
                "app.core.product_image_storage",
                level="WARNING",
            ) as captured,
        ):
            with self.assertRaises(ProductImageStorageError):
                upload_product_image(b"validated image bytes")

        log_output = "\n".join(captured.output)
        self.assertIn("cloudinary_upload_invalid_response", log_output)
        self.assertIn("secure_url_valid=False", log_output)
        self.assertIn("public_id_valid=True", log_output)
        self.assertNotIn(response_marker, log_output)

    @patch("app.core.product_image_storage._configure_cloudinary")
    @patch("app.core.product_image_storage.cloudinary.uploader.destroy")
    def test_delete_uses_only_product_image_ids(
        self,
        destroy_mock,
        _configure_mock,
    ):
        destroy_mock.return_value = {"result": "ok"}

        delete_product_image("nexcart/products/unique-image")

        destroy_mock.assert_called_once_with(
            "nexcart/products/unique-image",
            resource_type="image",
            invalidate=True,
        )

    def test_cloudinary_configuration_reports_names_only(self):
        with patch(
            "app.core.product_image_storage.os.getenv",
            return_value="",
        ):
            with self.assertRaises(CloudinaryConfigurationError) as context:
                upload_product_image(b"validated image bytes")

        self.assertEqual(
            context.exception.missing_variables,
            [
                "CLOUDINARY_CLOUD_NAME",
                "CLOUDINARY_API_KEY",
                "CLOUDINARY_API_SECRET",
            ],
        )


if __name__ == "__main__":
    unittest.main()
