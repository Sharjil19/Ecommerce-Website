
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import HTTPException

from app.core.refund_service import (
    record_refund_audit,
    validate_refund_eligibility,
    _apply_provider_refund_response,
)
from app.models import PaymentRefundAudit


def make_order(
    payment_status="paid",
    payment_id="pay_test_123",
    total_amount=Decimal("4495.00"),
):
    return SimpleNamespace(
        id=1,
        payment_status=payment_status,
        razorpay_payment_id=payment_id,
        total_amount=total_amount,
    )


def make_payment(
    payment_id="pay_test_123",
    payment_status="captured",
    currency="INR",
    amount=449500,
):
    return {
        "id": payment_id,
        "status": payment_status,
        "currency": currency,
        "amount": amount,
    }


class RefundEligibilityTests(unittest.TestCase):

    def test_accepts_valid_captured_payment(self):
        order = make_order()
        payment = make_payment()

        result = validate_refund_eligibility(order, payment)

        self.assertEqual(result, 449500)

    def test_rejects_missing_order(self):
        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(None, make_payment())

        self.assertEqual(context.exception.status_code, 404)

    def test_rejects_unpaid_order(self):
        order = make_order(payment_status="pending")

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, make_payment())

        self.assertEqual(context.exception.status_code, 409)

    def test_rejects_missing_payment_id(self):
        order = make_order(payment_id=None)

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, make_payment())

        self.assertEqual(context.exception.status_code, 409)

    def test_rejects_payment_id_mismatch(self):
        order = make_order()
        payment = make_payment(payment_id="pay_wrong")

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, payment)

        self.assertEqual(context.exception.status_code, 409)

    def test_rejects_payment_that_is_not_captured(self):
        order = make_order()
        payment = make_payment(payment_status="authorized")

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, payment)

        self.assertEqual(context.exception.status_code, 409)

    def test_rejects_non_inr_currency(self):
        order = make_order()
        payment = make_payment(currency="USD")

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, payment)

        self.assertEqual(context.exception.status_code, 409)

    def test_rejects_amount_mismatch(self):
        order = make_order()
        payment = make_payment(amount=100000)

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, payment)

        self.assertEqual(context.exception.status_code, 409)

    def test_rejects_zero_amount(self):
        order = make_order()
        payment = make_payment(amount=0)

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, payment)

        self.assertEqual(context.exception.status_code, 409)

    def test_rejects_boolean_amount(self):
        order = make_order()
        payment = make_payment(amount=True)

        with self.assertRaises(HTTPException) as context:
            validate_refund_eligibility(order, payment)

        self.assertEqual(context.exception.status_code, 409)


class RefundAuditTests(unittest.TestCase):

    def test_records_refund_audit_event(self):
        db = Mock()

        refund = SimpleNamespace(id=25)

        audit = record_refund_audit(
            db=db,
            refund=refund,
            event_type="refund_created",
            previous_status=None,
            new_status="pending",
            error_code=None,
            admin_user_id=7,
        )

        self.assertIsInstance(audit, PaymentRefundAudit)
        self.assertEqual(audit.refund_id, 25)
        self.assertEqual(audit.event_type, "refund_created")
        self.assertIsNone(audit.previous_status)
        self.assertEqual(audit.new_status, "pending")
        self.assertEqual(audit.admin_user_id, 7)
        self.assertIsNone(audit.error_code)

        db.add.assert_called_once_with(audit)

class RefundProviderResponseTests(unittest.TestCase):

    def make_refund(self, status="pending"):
        return SimpleNamespace(
            id=25,
            order_id=1,
            payment_id="pay_test_123",
            razorpay_refund_id=None,
            amount=449500,
            captured_amount=449500,
            currency="INR",
            status=status,
            last_error_code=None,
            last_checked_at=None,
            provider_created_at=None,
            processed_at=None,
            initiated_by_admin_id=7,
        )

    def make_db(self):
        db = Mock()
        return db

    def test_created_provider_status_maps_to_pending(self):
        db = self.make_db()
        refund = self.make_refund()

        response = {
            "id": "rfnd_test_123",
            "status": "created",
            "created_at": 1790000000,
        }

        result = _apply_provider_refund_response(
            db,
            refund,
            response,
        )

        self.assertEqual(result.status, "pending")
        self.assertEqual(
            result.razorpay_refund_id,
            "rfnd_test_123",
        )
        self.assertIsNone(result.last_error_code)
        db.commit.assert_called_once()
        db.refresh.assert_called_once_with(refund)

    def test_pending_provider_status_maps_to_pending(self):
        db = self.make_db()
        refund = self.make_refund()

        response = {
            "id": "rfnd_test_123",
            "status": "pending",
        }

        result = _apply_provider_refund_response(
            db,
            refund,
            response,
        )

        self.assertEqual(result.status, "pending")
        self.assertEqual(
            result.razorpay_refund_id,
            "rfnd_test_123",
        )

    def test_processed_provider_status_updates_order(self):
        db = self.make_db()
        refund = self.make_refund()

        order = SimpleNamespace(
            id=1,
            payment_status="paid",
        )

        (
            db.query.return_value
            .filter.return_value
            .with_for_update.return_value
            .first.return_value
        ) = order

        response = {
            "id": "rfnd_test_123",
            "status": "processed",
        }

        result = _apply_provider_refund_response(
            db,
            refund,
            response,
        )

        self.assertEqual(result.status, "processed")
        self.assertEqual(order.payment_status, "refunded")
        self.assertIsNotNone(result.processed_at)
        db.commit.assert_called_once()

    def test_failed_provider_status_maps_to_failed(self):
        db = self.make_db()
        refund = self.make_refund()

        response = {
            "id": "rfnd_test_123",
            "status": "failed",
        }

        result = _apply_provider_refund_response(
            db,
            refund,
            response,
        )

        self.assertEqual(result.status, "failed")
        self.assertIsNone(result.last_error_code)

    def test_unknown_provider_status_maps_to_unknown(self):
        db = self.make_db()
        refund = self.make_refund()

        response = {
            "id": "rfnd_test_123",
            "status": "unexpected_status",
        }

        result = _apply_provider_refund_response(
            db,
            refund,
            response,
        )

        self.assertEqual(result.status, "unknown")
        self.assertEqual(
            result.last_error_code,
            "UNKNOWN_PROVIDER_STATUS",
        )

if __name__ == "__main__":
    unittest.main()
