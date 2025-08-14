from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine
from app.database import DATABASE_URL
from typing import Optional, Dict, Any
import os
from dotenv import load_dotenv

load_dotenv()

class DatabaseService:
    """
    Centralized database service that manages its own sessions.
    This eliminates session sharing issues between request handlers and background tasks.
    """
    
    def __init__(self):
        # Create a separate engine for background tasks
        self.engine = create_engine(
            DATABASE_URL,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
            pool_recycle=300,
            echo=os.getenv("ENVIRONMENT", "development") == "development"
        )
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
    
    def get_session(self) -> Session:
        """Get a new database session for background tasks."""
        return self.SessionLocal()
    
    def execute_with_session(self, operation, *args, **kwargs):
        """
        Execute a database operation with its own session.
        This ensures complete isolation from request sessions.
        """
        session = self.get_session()
        try:
            result = operation(session, *args, **kwargs)
            session.commit()
            return result
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def update_gift_status_isolated(self, gift_id: str, status: str, notes: Optional[str] = None) -> bool:
        """
        Update gift status using an isolated session.
        Returns True if successful, False if gift not found.
        """
        def _update_operation(session: Session, gift_id: str, status: str, notes: Optional[str] = None):
            from app.models import Gift
            
            gift = session.query(Gift).filter(Gift.gift_id == gift_id).first()
            if not gift:
                return False
            
            # Validate status transitions
            valid_statuses = ["pending", "verified", "cancelled", "dispatched", "delivered", "failed", "fulfillment_failed"]
            if status not in valid_statuses:
                raise ValueError(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")
            
            gift.status = status
            if notes:
                gift.fulfillment_notes = notes
            
            return True
        
        return self.execute_with_session(_update_operation, gift_id, status, notes)
    
    def get_gift_data_isolated(self, gift_id: str) -> Optional[Dict[str, Any]]:
        """
        Get gift data using an isolated session.
        Returns a dictionary with all gift data or None if not found.
        """
        def _get_operation(session: Session, gift_id: str):
            from app.models import Gift
            
            gift = session.query(Gift).filter(Gift.gift_id == gift_id).first()
            if not gift:
                return None
            
            return {
                "gift_id": str(gift.gift_id),
                "recipient_name": gift.recipient_name,
                "recipient_email": gift.recipient_email,
                "recipient_phone": gift.recipient_phone,
                "recipient_address": gift.recipient_address,
                "gift_type": gift.gift_type,
                "gift_description": gift.gift_description,
                "campaign_id": gift.campaign_id,
                "order_source": gift.order_source,
                "status": gift.status,
                "verified": gift.verified,
                "created_at": gift.created_at,
                "updated_at": gift.updated_at
            }
        
        return self.execute_with_session(_get_operation, gift_id)

# Global instance for background tasks
database_service = DatabaseService()