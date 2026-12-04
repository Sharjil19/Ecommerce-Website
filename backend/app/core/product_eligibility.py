from sqlalchemy.orm import Session

from app.models import Product, User


def public_products_query(db: Session):
    return (
        db.query(Product)
        .join(User, Product.vendor_id == User.id)
        .filter(
            User.role == "vendor",
            User.is_active.is_(True),
            User.vendor_status == "approved"
        )
    )


def is_approved_vendor(vendor: User | None) -> bool:
    return (
        vendor is not None
        and vendor.role == "vendor"
        and vendor.is_active
        and vendor.vendor_status == "approved"
    )


def lock_product_vendors(db: Session, products: list[Product]):
    vendor_ids = sorted({
        product.vendor_id
        for product in products
        if product.vendor_id is not None
    })
    vendors = {}

    for vendor_id in vendor_ids:
        vendor = (
            db.query(User)
            .filter(User.id == vendor_id)
            .with_for_update()
            .populate_existing()
            .first()
        )

        if vendor is not None:
            vendors[vendor_id] = vendor

    return vendors
