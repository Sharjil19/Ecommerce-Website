
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import VendorProfile
from app.schemas import (
    VendorProfileCreate,
    VendorProfileUpdate,
    VendorProfileResponse
)
from app.core.dependencies import get_current_vendor


router = APIRouter(
    prefix="/vendors",
    tags=["Vendors"]
)


# Create vendor profile
@router.post(
    "/profile",
    response_model=VendorProfileResponse,
    status_code=status.HTTP_201_CREATED
)
def create_vendor_profile(
    profile_data: VendorProfileCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_vendor)
):
    existing_profile = db.query(VendorProfile).filter(
        VendorProfile.user_id == current_user.id
    ).first()

    if existing_profile:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor profile already exists"
        )

    new_profile = VendorProfile(
        user_id=current_user.id,
        **profile_data.model_dump()
    )

    db.add(new_profile)
    db.commit()
    db.refresh(new_profile)

    return new_profile


# Get logged-in vendor's profile
@router.get(
    "/profile/me",
    response_model=VendorProfileResponse
)
def get_my_vendor_profile(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_vendor)
):
    profile = db.query(VendorProfile).filter(
        VendorProfile.user_id == current_user.id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found"
        )

    return profile


# Update logged-in vendor's profile
@router.put(
    "/profile/me",
    response_model=VendorProfileResponse
)
def update_vendor_profile(
    profile_data: VendorProfileUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_vendor)
):
    profile = db.query(VendorProfile).filter(
        VendorProfile.user_id == current_user.id
    ).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found"
        )

    update_data = profile_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)

    return profile
