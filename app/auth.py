"""Password hashing and login (HTTP Basic authentication)."""
import hashlib
import hmac
import os

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import select

from app.database import Session, User

security = HTTPBasic()


def hash_password(password, salt=None):
    salt = salt or os.urandom(16)  # random value, so equal passwords look different
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password, stored):
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


def current_user(login: HTTPBasicCredentials = Depends(security)):
    """Runs before a protected endpoint and returns the logged-in user."""
    with Session() as db:
        user = db.scalar(select(User).where(User.email == login.username.lower()))
    if user is None or not verify_password(login.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return user
