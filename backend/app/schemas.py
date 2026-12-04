from datetime import datetime
from pydantic import EmailStr
from typing import Literal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from decimal import Decimal

class ProductCreate(BaseModel):
    name: str
    description: Optional[str] = None
    price: float = Field(gt=0)
    stock: int = Field(default=0, ge=0)
    category: str


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = Field(default=None, gt=0)
    stock: Optional[int] = Field(default=None, ge=0)
    category: Optional[str] = None

    
class ProductResponse(ProductCreate):
    id: int
    vendor_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class UserRegister(BaseModel):
    full_name: str
    email: EmailStr
    password: str = Field(min_length=8)
    role: Literal["customer", "vendor"] = "customer"


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    vendor_status: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  

# -----------------------------
# Vendor Profile Schemas
# -----------------------------

class VendorProfileCreate(BaseModel):
    business_name: str = Field(min_length=2, max_length=150)
    business_description: Optional[str] = None
    contact_phone: str = Field(min_length=7, max_length=20)
    business_address: str = Field(min_length=5)


class VendorProfileUpdate(BaseModel):
    business_name: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=150
    )
    business_description: Optional[str] = None
    contact_phone: Optional[str] = Field(
        default=None,
        min_length=7,
        max_length=20
    )
    business_address: Optional[str] = Field(
        default=None,
        min_length=5
    )


class VendorProfileResponse(BaseModel):
    id: int
    user_id: int
    business_name: str
    business_description: Optional[str] = None
    contact_phone: str
    business_address: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# -----------------------------
# Admin Vendor Schemas
# -----------------------------

class AdminVendorResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    is_active: bool
    vendor_status: Optional[str] = None
    created_at: datetime
    vendor_profile: Optional[VendorProfileResponse] = None

    model_config = ConfigDict(from_attributes=True)


# -----------------------------
# Shopping Cart Schemas
# -----------------------------

class CartItemAdd(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, gt=0)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0)


class CartItemResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class CartResponse(BaseModel):
    id: int
    user_id: int
    items: list[CartItemResponse]
    total_amount: Decimal


# -----------------------------
# Order Schemas
# -----------------------------

class OrderCreate(BaseModel):
    shipping_address: str = Field(min_length=10, max_length=1000)


class OrderItemResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal

    model_config = ConfigDict(from_attributes=True)


class OrderResponse(BaseModel):
    id: int
    user_id: int
    shipping_address: str
    total_amount: Decimal
    status: str
    payment_status: str
    customer_can_cancel: bool
    created_at: datetime
    items: list[OrderItemResponse]

    model_config = ConfigDict(from_attributes=True)


class OrderStatusUpdate(BaseModel):
    status: Literal[
        "processing",
        "shipped",
        "delivered",
        "cancelled"
    ]


class VendorOrderItemResponse(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class VendorOrderResponse(BaseModel):
    order_id: int
    created_at: datetime
    status: str
    items: list[VendorOrderItemResponse]

class PaymentOrderResponse(BaseModel):
    order_id: int
    razorpay_order_id: str
    razorpay_key_id: str
    amount: int
    currency: str


class PaymentVerificationRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class PaymentVerificationResponse(BaseModel):
    order_id: int
    payment_status: str
    razorpay_payment_id: str
    message: str