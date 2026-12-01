
from sqlalchemy import (
    Boolean,
    DateTime,
    func,
    Column,
    Integer,
    String,
    Text,
    Numeric,
    ForeignKey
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
