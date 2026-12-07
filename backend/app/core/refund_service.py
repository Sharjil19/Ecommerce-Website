import json
import secrets
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import Order, PaymentRefund, PaymentRefundAudit
from app.core.payment_gateway import get_razorpay_client


def record_refund_audit(
    db: Session,
    refund: PaymentRefund,
    event_type: str,
    previous_status: str | None = None,
    new_status: str | None = None,
    error_code: str | None = None,
    admin_user_id: int | None = None,
):
    """Append one refund audit event to the database."""

    audit = PaymentRefundAudit(
        refund_id=refund.id,
        event_type=event_type,
        previous_status=previous_status,
        new_status=new_status,
        admin_user_id=admin_user_id,
        error_code=error_code,
    )

    db.add(audit)
    return audit



def validate_refund_eligibility(
    order: Order,
    payment: dict,
) -> int:
    """Validate a full refund against the captured Razorpay payment."""

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    if order.payment_status != "paid":
        raise HTTPException(
            status_code=409,
            detail="Only paid orders can be refunded",
        )

    if not order.razorpay_payment_id:
        raise HTTPException(
            status_code=409,
            detail="Razorpay payment ID is missing",
        )

    if payment.get("id") != order.razorpay_payment_id:
        raise HTTPException(
            status_code=409,
            detail="Payment ID does not match the order",
        )

    if payment.get("status") != "captured":
        raise HTTPException(
            status_code=409,
            detail="Razorpay payment is not captured",
        )

    if payment.get("currency") != "INR":
        raise HTTPException(
            status_code=409,
            detail="Only INR payments are supported",
        )

    captured_amount = payment.get("amount")

    if (
        not isinstance(captured_amount, int)
        or isinstance(captured_amount, bool)
        or captured_amount <= 0
    ):
        raise HTTPException(
            status_code=409,
            detail="Invalid captured payment amount",
        )

    expected_amount = int(Decimal(str(order.total_amount)) * 100)

    if captured_amount != expected_amount:
        raise HTTPException(
            status_code=409,
            detail="Captured payment amount does not match the order total",
        )

    return captured_amount

def create_refund_operation(
    db: Session,
    order_id: int,
    admin_user_id: int,
) -> PaymentRefund:
    """
    Create and commit one full-refund operation.

    The Razorpay payment lookup happens before acquiring the
    database row lock. The refund record and audit event are
    committed before the refund API is called.
    """

    initial_order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .first()
    )

    if initial_order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    if not initial_order.razorpay_payment_id:
        raise HTTPException(
            status_code=409,
            detail="Razorpay payment ID is missing",
        )

    # Verify the actual payment with Razorpay.
    try:
        client = get_razorpay_client()
        payment = client.payment.fetch(
            initial_order.razorpay_payment_id
        )
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Unable to verify payment with Razorpay",
        )

    captured_amount = validate_refund_eligibility(
        initial_order,
        payment,
    )

    # Lock the order before checking for an existing refund.
    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .populate_existing()
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    # Revalidate local order state after obtaining the lock.
    if order.razorpay_payment_id != payment.get("id"):
        raise HTTPException(
            status_code=409,
            detail="Order payment information changed",
        )

    validate_refund_eligibility(order, payment)

    existing_refund = (
        db.query(PaymentRefund)
        .filter(PaymentRefund.order_id == order.id)
        .first()
    )

    if existing_refund is not None:
        raise HTTPException(
            status_code=409,
            detail="A refund operation already exists for this order",
        )

    idempotency_key = secrets.token_urlsafe(32)

    receipt = (
        f"nexcart-refund-{order.id}-{secrets.token_hex(4)}"
    )

    request_body = {
        "amount": captured_amount,
        "receipt": receipt,
    }

    refund = PaymentRefund(
        order_id=order.id,
        payment_id=order.razorpay_payment_id,
        amount=captured_amount,
        captured_amount=captured_amount,
        currency="INR",
        status="pending",
        idempotency_key=idempotency_key,
        receipt=receipt,
        request_body=json.dumps(
            request_body,
            sort_keys=True,
            separators=(",", ":"),
        ),
        initiated_by_admin_id=admin_user_id,
    )

    try:
        db.add(refund)
        db.flush()

        record_refund_audit(
            db=db,
            refund=refund,
            event_type="refund_initiated",
            previous_status=None,
            new_status="pending",
            admin_user_id=admin_user_id,
        )

        db.commit()
        db.refresh(refund)

        return refund

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A refund operation already exists",
        )

    except Exception:
        db.rollback()
        raise


def _apply_provider_refund_response(
    db: Session,
    refund: PaymentRefund,
    provider_response: dict,
) -> PaymentRefund:
    """Apply a Razorpay refund response to the local record."""

    previous_status = refund.status

    provider_status = provider_response.get("status")

    status_mapping = {
        "created": "pending",
        "pending": "pending",
        "processed": "processed",
        "failed": "failed",
    }

    new_status = status_mapping.get(
        provider_status,
        "unknown",
    )

    refund_id = provider_response.get("id")

    if refund_id:
        refund.razorpay_refund_id = refund_id

    if new_status == "unknown":
        refund.last_error_code = "UNKNOWN_PROVIDER_STATUS"

    else:
        refund.last_error_code = None

    created_at = provider_response.get("created_at")

    if isinstance(created_at, (int, float)):
        refund.provider_created_at = datetime.fromtimestamp(
            created_at,
            tz=timezone.utc,
        )

    refund.last_checked_at = datetime.now(timezone.utc)
    refund.status = new_status

    if new_status == "processed":
        refund.processed_at = datetime.now(timezone.utc)

        order = (
            db.query(Order)
            .filter(Order.id == refund.order_id)
            .with_for_update()
            .first()
        )

        if order and order.payment_status == "paid":
            order.payment_status = "refunded"

    record_refund_audit(
        db=db,
        refund=refund,
        event_type="provider_status_updated",
        previous_status=previous_status,
        new_status=new_status,
        error_code=refund.last_error_code,
        admin_user_id=refund.initiated_by_admin_id,
    )

    db.commit()
    db.refresh(refund)

    return refund


def initiate_razorpay_refund(
    db: Session,
    refund_id: int,
) -> PaymentRefund:
    """Submit an existing refund operation to Razorpay."""

    refund = (
        db.query(PaymentRefund)
        .filter(PaymentRefund.id == refund_id)
        .with_for_update()
        .first()
    )

    if refund is None:
        raise HTTPException(
            status_code=404,
            detail="Refund operation not found",
        )

    if refund.status in ("processed", "failed"):
        return refund

    if refund.razorpay_refund_id:
        return reconcile_refund_status(
            db,
            refund.id,
        )

    # Read the exact original request body.
    request_body = json.loads(refund.request_body)

    # The database transaction must be closed before the
    # external Razorpay API request.
    db.commit()

    try:
        client = get_razorpay_client()

        response = client.payment.refund(
            refund.payment_id,
            request_body,
            headers={
                "X-Refund-Idempotency": refund.idempotency_key,
            },
        )

    except Exception:
        current_refund = (
            db.query(PaymentRefund)
            .filter(PaymentRefund.id == refund_id)
            .with_for_update()
            .first()
        )

        if current_refund:
            previous_status = current_refund.status

            current_refund.status = "unknown"
            current_refund.last_error_code = (
                "PROVIDER_REQUEST_AMBIGUOUS"
            )
            current_refund.last_checked_at = (
                datetime.now(timezone.utc)
            )

            record_refund_audit(
                db=db,
                refund=current_refund,
                event_type="provider_request_ambiguous",
                previous_status=previous_status,
                new_status="unknown",
                error_code="PROVIDER_REQUEST_AMBIGUOUS",
                admin_user_id=current_refund.initiated_by_admin_id,
            )

            db.commit()
            db.refresh(current_refund)

            return current_refund

        raise HTTPException(
            status_code=404,
            detail="Refund operation not found",
        )

    current_refund = (
        db.query(PaymentRefund)
        .filter(PaymentRefund.id == refund_id)
        .first()
    )

    if current_refund is None:
        raise HTTPException(
            status_code=404,
            detail="Refund operation not found",
        )

    return _apply_provider_refund_response(
        db,
        current_refund,
        response,
    )


def reconcile_refund_status(
    db: Session,
    refund_id: int,
) -> PaymentRefund:
    """Fetch the latest refund status from Razorpay."""

    refund = (
        db.query(PaymentRefund)
        .filter(PaymentRefund.id == refund_id)
        .first()
    )

    if refund is None:
        raise HTTPException(
            status_code=404,
            detail="Refund operation not found",
        )

    if not refund.razorpay_refund_id:
        if refund.status == "unknown":
            # Re-submit only the same stored request using
            # the same persisted idempotency key.
            return initiate_razorpay_refund(
                db,
                refund.id,
            )

        return refund

    try:
        client = get_razorpay_client()

        response = client.payment.fetch_refund_id(
            refund.payment_id,
            refund.razorpay_refund_id,
        )

    except Exception:
        refund.last_checked_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(refund)
        return refund

    return _apply_provider_refund_response(
        db,
        refund,
        response,
    )


def get_refund_details(
    db: Session,
    refund_id: int,
    customer_id: int | None = None,
) -> PaymentRefund:
    """Get refund details, optionally restricted to its customer."""

    query = (
        db.query(PaymentRefund)
        .filter(PaymentRefund.id == refund_id)
    )

    if customer_id is not None:
        query = query.join(
            Order,
            PaymentRefund.order_id == Order.id,
        ).filter(
            Order.user_id == customer_id
        )

    refund = query.first()

    if refund is None:
        raise HTTPException(
            status_code=404,
            detail="Refund not found",
        )

    return refund