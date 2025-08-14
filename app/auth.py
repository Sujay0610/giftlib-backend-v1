from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.requests import Request
from sqlalchemy.orm import Session
from datetime import datetime
import uuid
from typing import Optional

from app.database import get_db
from app.models import User




class APIKeyHeader(HTTPBearer):
    async def __call__(self, request: Request) -> Optional[HTTPAuthorizationCredentials]:
        # Check for X-API-Key header first
        if "X-API-Key" in request.headers:
            api_key = request.headers["X-API-Key"]
            return HTTPAuthorizationCredentials(scheme="X-API-Key", credentials=api_key)
        # Fallback to Authorization: Bearer if X-API-Key is not present
        return await super().__call__(request)

security = APIKeyHeader()


def generate_api_key() -> str:
    """Generate a unique API key for a user."""
    return f"giftlib_{uuid.uuid4().hex}"


def get_user_by_api_key(db: Session, api_key: str) -> Optional[User]:
    """Retrieve user by API key."""
    return db.query(User).filter(User.api_key == api_key, User.is_active == True).first()


def create_user(db: Session, email: str, full_name: Optional[str] = None, company_name: Optional[str] = None) -> User:
    """Create a new user with generated API key."""
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise ValueError(f"User with email {email} already exists")
    
    user = User(
        email=email,
        full_name=full_name,
        company_name=company_name,
        api_key=generate_api_key()
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> User:
    """Get current authenticated user from API key."""
    api_key = credentials.credentials
    
    user = get_user_by_api_key(db, api_key)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key. Please create a user account first.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user


def get_optional_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security), db: Session = Depends(get_db)) -> Optional[User]:
    """Get current user if authenticated, otherwise return None."""
    if not credentials:
        return None
    
    try:
        return get_current_user(credentials, db)
    except HTTPException:
        return None