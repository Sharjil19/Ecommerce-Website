
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_customer
from app.database import get_db
from app.models import Cart, CartItem, Product, User
from app.schemas import (
    CartItemAdd,
    CartItemUpdate,
    CartResponse
)


router = APIRouter(
    prefix="/cart",
    tags=["Shopping Cart"]
)


# -----------------------------
# Helper: Get or Create Cart
# -----------------------------

def get_or_create_cart(
    db: Session,
    current_user: User
):
    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id
    ).first()

    if cart is None:
        cart = Cart(user_id=current_user.id)

        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


# -----------------------------
# Helper: Format Cart Response
# -----------------------------

def format_cart_response(cart: Cart):

    items = []
    total_amount = Decimal("0.00")

    for item in cart.items:

        unit_price = Decimal(str(item.product.price))

        line_total = unit_price * item.quantity

        total_amount += line_total

        items.append({
            "id": item.id,
            "product_id": item.product_id,
            "product_name": item.product.name,
            "quantity": item.quantity,
            "unit_price": unit_price,
            "line_total": line_total
        })

    return {
        "id": cart.id,
        "user_id": cart.user_id,
        "items": items,
        "total_amount": total_amount
    }


# -----------------------------
# 1. Get Customer Cart
# -----------------------------

@router.get(
    "/",
    response_model=CartResponse
)
def get_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):

    cart = get_or_create_cart(db, current_user)

    return format_cart_response(cart)


# -----------------------------
# 2. Add Product to Cart
# -----------------------------

@router.post(
    "/items",
    response_model=CartResponse
)
def add_to_cart(
    item_data: CartItemAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):

    product = db.query(Product).filter(
        Product.id == item_data.product_id
    ).first()

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    if product.stock <= 0:
        raise HTTPException(
            status_code=400,
            detail="Product is out of stock"
        )

    if item_data.quantity > product.stock:
        raise HTTPException(
            status_code=400,
            detail="Requested quantity exceeds available stock"
        )

    cart = get_or_create_cart(db, current_user)

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.product_id == product.id
    ).first()

    if cart_item:

        new_quantity = cart_item.quantity + item_data.quantity

        if new_quantity > product.stock:
            raise HTTPException(
                status_code=400,
                detail="Requested quantity exceeds available stock"
            )

        cart_item.quantity = new_quantity

    else:

        cart_item = CartItem(
            cart_id=cart.id,
            product_id=product.id,
            quantity=item_data.quantity
        )

        db.add(cart_item)

    db.commit()
    db.refresh(cart)

    return format_cart_response(cart)


# -----------------------------
# 3. Update Cart Item Quantity
# -----------------------------

@router.put(
    "/items/{item_id}",
    response_model=CartResponse
)
def update_cart_item(
    item_id: int,
    item_data: CartItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):

    cart = get_or_create_cart(db, current_user)

    cart_item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    if item_data.quantity > cart_item.product.stock:
        raise HTTPException(
            status_code=400,
            detail="Requested quantity exceeds available stock"
        )

    cart_item.quantity = item_data.quantity

    db.commit()
    db.refresh(cart)

    return format_cart_response(cart)


# -----------------------------
# 4. Remove Product from Cart
# -----------------------------

@router.delete(
    "/items/{item_id}",
    response_model=CartResponse
)
def remove_cart_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):

    cart = get_or_create_cart(db, current_user)

    cart_item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    db.delete(cart_item)

    db.commit()
    db.refresh(cart)

    return format_cart_response(cart)


# -----------------------------
# 5. Clear Complete Cart
# -----------------------------

@router.delete(
    "/",
    response_model=CartResponse
)
def clear_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_customer)
):

    cart = get_or_create_cart(db, current_user)

    cart.items.clear()

    db.commit()
    db.refresh(cart)

    return format_cart_response(cart)
