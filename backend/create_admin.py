
from getpass import getpass

from app.database import SessionLocal
from app.models import User
from app.core.security import hash_password


db = SessionLocal()

try:
    print("\n--- Nexcart Admin Account Setup ---")

    full_name = input("Enter admin full name: ").strip()
    email = input("Enter admin email: ").strip().lower()
    password = getpass("Enter admin password: ")

    if not full_name or not email or len(password) < 8:
        raise ValueError(
            "Name, email and a password of at least 8 characters are required"
        )

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        print("\nAn account with this email already exists.")

    else:
        admin = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
            vendor_status=None
        )

        db.add(admin)
        db.commit()

        print("\nAdmin account created successfully!")

except Exception:
    db.rollback()
    raise

finally:
    db.close()