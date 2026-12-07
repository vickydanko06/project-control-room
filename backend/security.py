"""
Project Control Room - Security

Application Security Python File
"""
import os

from pwdlib import PasswordHash
from datetime import datetime, timedelta, timezone
from jose import jwt,JWTError
from typing import Optional

SECRET_KEY= os.environ.get("SECRET_KEY")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable is required.")

password_hasher = PasswordHash.recommended()

def hash_password(password: str) -> str:
    """Generate a secure hash from a plaintext password."""
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its stored hash."""
    return password_hasher.verify(password, hashed_password)

def create_access_token(user_id:int) -> str:
    """Creating a JWT Token for a user"""
    expire = datetime.now(timezone.utc)+timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "exp": expire
    }

    return jwt.encode(payload,SECRET_KEY, algorithm= ALGORITHM)

def decode_access_token(token:str) -> Optional[int]:
    """Verifying a JWT signature and expiration and will retrieve the autheticated employee's ID"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require_exp": True, "require_sub": True})
        user_id = payload.get("sub")
        return int(user_id)
    except (JWTError, ValueError, TypeError):
        return None
