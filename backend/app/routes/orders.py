
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Cart, Order, OrderItem, Product, User
from app.core.dependencies import (
    get_current_customer,
    get_approved_vendor,
    get_current_admin
)
from app.schemas import (
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
    VendorOrderResponse
)


router = APIRouter(
    prefix="/orders",
    tags=["Orders"]
)


# --------------------------------
# Customer: Create Order / Checkout
# --------------------------------

@router.post(
    "/",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED
)
def create_order(
    order_data: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):
    cart = (
        db.query(Cart)
        .filter(Cart.user_id == current_user.id)
        .first()
    )

    if cart is None or not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    try:
        total_amount = Decimal("0.00")
        order_items_data = []

        # Validate stock and calculate order total
        for cart_item in cart.items:
            product = (
                db.query(Product)
                .filter(Product.id == cart_item.product_id)
                .with_for_update()
                .first()
            )

            if product is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {cart_item.product_id} not found"
                )

            if cart_item.quantity > product.stock:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {product.name}"
                )

            unit_price = Decimal(str(product.price))
            line_total = unit_price * cart_item.quantity

            total_amount += line_total

            order_items_data.append({
                "product": product,
                "product_name": product.name,
                "product_id": product.id,
                "quantity": cart_item.quantity,
                "unit_price": unit_price,
                "line_total": line_total
            })

        # Create order
        new_order = Order(
            user_id=current_user.id,
            shipping_address=order_data.shipping_address,
            total_amount=total_amount,
            status="pending",
            payment_status="pending"
        )

        db.add(new_order)
        db.flush()

        # Create order items and reduce stock
        for item_data in order_items_data:
            product = item_data["product"]

            order_item = OrderItem(
                order_id=new_order.id,
                product_id=item_data["product_id"],
                product_name=item_data["product_name"],
                quantity=item_data["quantity"],
                unit_price=item_data["unit_price"],
                line_total=item_data["line_total"]
            )

            db.add(order_item)

            product.stock -= item_data["quantity"]

        # Empty the customer's cart
        for cart_item in list(cart.items):
            db.delete(cart_item)

        db.commit()
        db.refresh(new_order)

        return new_order

    except Exception:
        db.rollback()
        raise


# --------------------------------
# Customer: View Own Orders
# --------------------------------

@router.get(
    "/my",
    response_model=list[OrderResponse]
)
def get_my_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):
    return (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )


# --------------------------------
# Customer: View Own Order Details
# --------------------------------

@router.get(
    "/{order_id}",
    response_model=OrderResponse
)
def get_order_details(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id
        )
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return order


# --------------------------------
# Vendor: View Own Product Orders
# --------------------------------

@router.get(
    "/vendor/my",
    response_model=list[VendorOrderResponse]
)
def get_vendor_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_approved_vendor)
):
    orders = (
        db.query(Order)
        .join(OrderItem, OrderItem.order_id == Order.id)
        .join(Product, Product.id == OrderItem.product_id)
        .filter(Product.vendor_id == current_user.id)
        .distinct()
        .order_by(Order.created_at.desc())
        .all()
    )

    results = []

    for order in orders:
        vendor_items = []

        for item in order.items:
            product = (
                db.query(Product)
                .filter(Product.id == item.product_id)
                .first()
            )

            if product and product.vendor_id == current_user.id:
                vendor_items.append({
                    "product_id": item.product_id,
                    "product_name": item.product_name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "line_total": item.line_total
                })

        results.append({
            "order_id": order.id,
            "created_at": order.created_at,
            "status": order.status,
            "items": vendor_items
        })

    return results


# --------------------------------
# Admin: View All Orders
# --------------------------------

@router.get(
    "/admin/all",
    response_model=list[OrderResponse]
)
def get_all_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    return (
        db.query(Order)
        .order_by(Order.created_at.desc())
        .all()
    )


# --------------------------------
# Admin: Update Order Status
# --------------------------------


@router.patch(
    "/admin/{order_id}/status",
    response_model=OrderResponse
)
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.status in ["delivered", "cancelled"]:
        raise HTTPException(
            status_code=400,
            detail="This order can no longer be updated"
        )

    try:
        # Restore stock if the order is cancelled
        if status_data.status == "cancelled":
            for item in order.items:
                product = (
                    db.query(Product)
                    .filter(Product.id == item.product_id)
                    .first()
                )

                if product is not None:
                    product.stock += item.quantity

        order.status = status_data.status

        db.commit()
        db.refresh(order)

        return order

    except Exception:
        db.rollback()
        raise

