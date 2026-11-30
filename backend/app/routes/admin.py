
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, VendorProfile
from app.schemas import AdminVendorResponse
from app.core.dependencies import get_current_admin


router = APIRouter(
    prefix="/admin",
    tags=["Admin"]
)


# Get all vendor accounts
@router.get(
    "/vendors",
    response_model=list[AdminVendorResponse]
)
def get_all_vendors(
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    vendors = db.query(User).filter(
        User.role == "vendor"
    ).order_by(User.created_at.desc()).all()

    return vendors


# Get specific vendor details
@router.get(
    "/vendors/{vendor_id}",
    response_model=AdminVendorResponse
)
def get_vendor_details(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    vendor = db.query(User).filter(
        User.id == vendor_id,
        User.role == "vendor"
    ).first()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found"
        )

    return vendor


# Approve vendor
@router.patch(
    "/vendors/{vendor_id}/approve",
    response_model=AdminVendorResponse
)
def approve_vendor(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    vendor = db.query(User).filter(
        User.id == vendor_id,
        User.role == "vendor"
    ).first()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found"
        )

    profile = db.query(VendorProfile).filter(
        VendorProfile.user_id == vendor.id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vendor must submit a profile before approval"
        )

    if vendor.vendor_status == "approved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor is already approved"
        )

    vendor.vendor_status = "approved"

    db.commit()
    db.refresh(vendor)

    return vendor


# Reject vendor
@router.patch(
    "/vendors/{vendor_id}/reject",
    response_model=AdminVendorResponse
)
def reject_vendor(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin)
):
    vendor = db.query(User).filter(
        User.id == vendor_id,
        User.role == "vendor"
    ).first()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found"
        )

    profile = db.query(VendorProfile).filter(
        VendorProfile.user_id == vendor.id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vendor must submit a profile before rejection"
        )

    if vendor.vendor_status == "rejected":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor is already rejected"
        )

    vendor.vendor_status = "rejected"

    db.commit()
    db.refresh(vendor)

    return vendor
