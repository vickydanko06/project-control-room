"""
Project Control Room - Bootstrap Admin

Creation of initial Admin for Project Control Room
"""
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from backend.database import SessionLocal, init_db
from backend.models import User, UserRole
from backend.schemas import UserCreate
from backend.security import hash_password

def bootstrap_admin() -> None:
    """Creation of the initial admin account for Project Control Room"""
    init_db()
    db = SessionLocal()

    try:
        existing_admin = db.query(User).filter(User.role == UserRole.ADMIN).first()
        if existing_admin:
            print (f"An administrator already exists.")
            return
        first_name = input("First Name: ")
        last_name = input("Last Name: ")
        email = input("Email: ")
        password = getpass("Password: ")
        confirm_password = getpass("Confirm Password: ")
        if password != confirm_password:
            print(f"Passwords do not match")
            return
        admin_data = UserCreate(
            first_name = first_name,
            last_name = last_name,
            email = email,
            password = password
        )
        admin = User(
            first_name=admin_data.first_name,
            last_name=admin_data.last_name,
            email=admin_data.email,
            password_hash=hash_password(admin_data.password),
            role=UserRole.ADMIN,
            is_active=True
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        print(f"Administrator Account Created")
    except ValidationError:
        print(f"Invalid account information. Please try again")
    except IntegrityError:
        db.rollback()
        print(f"Admin account can not be created due to a database constraint violation")
    finally:
        db.close()


if __name__ == "__main__":
    bootstrap_admin()

