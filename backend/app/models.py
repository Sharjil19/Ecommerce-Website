
from sqlalchemy import (
    Boolean,
    DateTime,
    func,
    Column,
    Integer,
    String,
    Text,
    Numeric,
    ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import relationship

from app.database import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(150), nullable=False)

    description = Column(Text, nullable=True)

    price = Column(Numeric(10, 2), nullable=False)

    stock = Column(Integer, default=0, nullable=False)

    category = Column(String(100), nullable=False)

    # Link product to its vendor
    vendor_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    # Relationship with User model
    vendor = relationship(
        "User",
        back_populates="products"
    )

    # Relationship with CartItem
    cart_items = relationship(
    "CartItem",
    back_populates="product"
    )


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    full_name = Column(String(150), nullable=False)

    email = Column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )

    hashed_password = Column(String(255), nullable=False)

    role = Column(String(20), default="customer", nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)

    vendor_status = Column(String(20), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # One user can have multiple products
    products = relationship(
        "Product",
        back_populates="vendor"
    )

    # One user can have one vendor profile
    vendor_profile = relationship(
        "VendorProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )

    # One user can have one shopping cart
    cart = relationship(
    "Cart",
    back_populates="user",
    uselist=False,
    cascade="all, delete-orphan"
    )


class VendorProfile(Base):
    __tablename__ = "vendor_profiles"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
        index=True
    )

    business_name = Column(String(150), nullable=False)

    business_description = Column(Text, nullable=True)

    contact_phone = Column(String(20), nullable=False)

    business_address = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Link this profile back to its user
    user = relationship(
        "User",
        back_populates="vendor_profile"
    )


# -----------------------------
# Shopping Cart Model
# -----------------------------

class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
        index=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Link cart to its customer
    user = relationship(
        "User",
        back_populates="cart"
    )

    # One cart can contain multiple items
    items = relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan"
    )


# -----------------------------
# Shopping Cart Item Model
# -----------------------------

class CartItem(Base):
    __tablename__ = "cart_items"

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "product_id",
            name="uq_cart_product"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    cart_id = Column(
        Integer,
        ForeignKey("carts.id"),
        nullable=False,
        index=True
    )

    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False,
        index=True
    )

    quantity = Column(
        Integer,
        nullable=False,
        default=1
    )

    # Link item to its cart
    cart = relationship(
        "Cart",
        back_populates="items"
    )

    # Link item to its product
    product = relationship(
        "Product",
        back_populates="cart_items"
    )


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    shipping_address = Column(Text, nullable=False)

    total_amount = Column(Numeric(10, 2), nullable=False)

    status = Column(
        String(30),
        default="pending",
        nullable=False
    )

    payment_status = Column(
        String(30),
        default="pending",
        nullable=False
    )


    razorpay_order_id = Column(
        String(100),
        nullable=True,
        unique=True
    )

    razorpay_payment_id = Column(
        String(100),
        nullable=True,
        unique=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    items = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan"
    )

    @property
    def customer_can_cancel(self) -> bool:
        return (
            self.status == "pending"
            and self.payment_status == "pending"
            and self.razorpay_order_id is None
        )


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)

    order_id = Column(
        Integer,
        ForeignKey("orders.id"),
        nullable=False,
        index=True
    )

    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False,
        index=True
    )

    product_name = Column(String(150), nullable=False)

    quantity = Column(Integer, nullable=False)

    unit_price = Column(Numeric(10, 2), nullable=False)

    line_total = Column(Numeric(10, 2), nullable=False)

    order = relationship(
        "Order",
        back_populates="items"
    )
