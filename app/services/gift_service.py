from sqlalchemy.orm import Session
from app.models import Gift
from app.schemas import GiftRequest
from app.database import set_rls_context
from typing import Optional, List, Tuple


class GiftService:
    def create_gift(self, db: Session, gift_request: GiftRequest, user_id: Optional[str] = None) -> dict:
        """
        Create a new gift record in the database.
        Returns a dictionary with gift data instead of SQLAlchemy object to avoid session issues.
        """
        # RLS context temporarily disabled to fix refresh issue
        # set_rls_context(db, user_id)
        
        # Combine address fields into a single string
        address_parts = [
            gift_request.recipient.address.line1,
            gift_request.recipient.address.city,
            gift_request.recipient.address.state,
            gift_request.recipient.address.zip,
            gift_request.recipient.address.country
        ]
        recipient_address = ", ".join(filter(None, address_parts))
        
        gift = Gift(
            recipient_name=gift_request.recipient.fullName,
            recipient_email=gift_request.recipient.email,
            recipient_phone=getattr(gift_request.recipient, 'phone', None),
            recipient_address=recipient_address,
            gift_type=gift_request.gift.type,
            gift_description=gift_request.gift.message,
            gift_value=getattr(gift_request.gift, 'value', None),
            campaign_id=gift_request.meta.campaignId,
            order_source=gift_request.meta.orderSource or 'API',
            user_id=user_id,
            status="pending"
        )
        
        db.add(gift)
        db.commit()
        
        # Return a dictionary with all essential data to avoid session issues
        return {
            "gift_id": str(gift.gift_id),
            "status": gift.status,
            "recipient_name": gift.recipient_name,
            "recipient_email": gift.recipient_email,
            "recipient_phone": gift.recipient_phone,
            "recipient_address": gift.recipient_address,
            "gift_type": gift.gift_type,
            "gift_description": gift.gift_description,
            "campaign_id": gift.campaign_id,
            "order_source": gift.order_source,
            "created_at": gift.created_at,
            "updated_at": gift.updated_at
        }
    
    def create_bulk_gifts(self, db: Session, gift_requests: List[GiftRequest], user_id: Optional[str] = None) -> Tuple[List[dict], List[str]]:
        """
        Create multiple gift records in the database with transaction safety.
        Returns a tuple of (created_gift_dicts, error_messages)
        """
        # RLS context temporarily disabled to fix refresh issue
        # set_rls_context(db, user_id)
        
        created_gifts = []
        created_gift_dicts = []
        errors = []
        
        for i, gift_request in enumerate(gift_requests):
            try:
                # Combine address fields into a single string
                address_parts = [
                    gift_request.recipient.address.line1,
                    gift_request.recipient.address.city,
                    gift_request.recipient.address.state,
                    gift_request.recipient.address.zip,
                    gift_request.recipient.address.country
                ]
                recipient_address = ", ".join(filter(None, address_parts))
                
                gift = Gift(
                    recipient_name=gift_request.recipient.fullName,
                    recipient_email=gift_request.recipient.email,
                    recipient_phone=getattr(gift_request.recipient, 'phone', None),
                    recipient_address=recipient_address,
                    gift_type=gift_request.gift.type,
                    gift_description=gift_request.gift.message,
                    gift_value=getattr(gift_request.gift, 'value', None),  # Add gift_value field
                    campaign_id=gift_request.meta.campaignId,
                    order_source=gift_request.meta.orderSource or 'API',  # Ensure default value
                    user_id=user_id,  # Use the authenticated user's ID
                    status="pending"
                )
                
                db.add(gift)
                created_gifts.append(gift)
                
            except Exception as e:
                errors.append(f"Gift {i+1}: Failed to create - {str(e)}")
        
        try:
            db.commit()
            
            # Convert to dictionaries to avoid session issues
            for gift in created_gifts:
                gift_dict = {
                    "gift_id": str(gift.gift_id),
                    "status": gift.status,
                    "recipient_name": gift.recipient_name,
                    "recipient_email": gift.recipient_email,
                    "recipient_phone": gift.recipient_phone,
                    "recipient_address": gift.recipient_address,
                    "gift_type": gift.gift_type,
                    "gift_description": gift.gift_description,
                    "campaign_id": gift.campaign_id,
                    "order_source": gift.order_source,
                    "created_at": gift.created_at,
                    "updated_at": gift.updated_at
                }
                created_gift_dicts.append(gift_dict)
                
        except Exception as e:
            db.rollback()
            errors.append(f"Database commit failed: {str(e)}")
            return [], errors
        
        return created_gift_dicts, errors
    
    def get_gift_by_id(self, db: Session, gift_id: str, user_id: Optional[str] = None) -> Optional[dict]:
        """
        Retrieve a gift by its ID.
        Returns a dictionary with gift data instead of SQLAlchemy object to avoid session issues.
        """
        # RLS context temporarily disabled to fix refresh issue
        # set_rls_context(db, user_id)
        
        gift = db.query(Gift).filter(Gift.gift_id == gift_id).first()
        if not gift:
            return None
            
        return {
            "gift_id": str(gift.gift_id),
            "status": gift.status,
            "recipient_name": gift.recipient_name,
            "recipient_email": gift.recipient_email,
            "recipient_phone": gift.recipient_phone,
            "recipient_address": gift.recipient_address,
            "gift_type": gift.gift_type,
            "gift_description": gift.gift_description,
            "campaign_id": gift.campaign_id,
            "order_source": gift.order_source,
            "created_at": gift.created_at,
            "updated_at": gift.updated_at,
            "verified": getattr(gift, 'verified', False)
        }
    
    def get_gifts_by_campaign(self, db: Session, campaign_id: str, user_id: Optional[str] = None) -> List[dict]:
        """
        Retrieve all gifts for a specific campaign.
        Returns a list of dictionaries with gift data instead of SQLAlchemy objects to avoid session issues.
        """
        # RLS context temporarily disabled to fix refresh issue
        # set_rls_context(db, user_id)
        
        gifts = db.query(Gift).filter(Gift.campaign_id == campaign_id).all()
        
        return [{
            "gift_id": str(gift.gift_id),
            "status": gift.status,
            "recipient_name": gift.recipient_name,
            "recipient_email": gift.recipient_email,
            "recipient_phone": gift.recipient_phone,
            "recipient_address": gift.recipient_address,
            "gift_type": gift.gift_type,
            "gift_description": gift.gift_description,
            "campaign_id": gift.campaign_id,
            "order_source": gift.order_source,
            "created_at": gift.created_at,
            "updated_at": gift.updated_at,
            "verified": getattr(gift, 'verified', False)
        } for gift in gifts]
    
    def get_all_gifts(self, db: Session, user_id: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> List[dict]:
        """
        Retrieve all gifts from the database with optional user filtering and pagination.
        Returns a list of dictionaries with gift data instead of SQLAlchemy objects to avoid session issues.
        """
        # RLS context temporarily disabled to fix refresh issue
        # set_rls_context(db, user_id)
        query = db.query(Gift).order_by(Gift.created_at.desc())
        if user_id:
            query = query.filter(Gift.user_id == user_id)
        if offset:
            query = query.offset(offset)
        if limit:
            query = query.limit(limit)
        
        gifts = query.all()
        
        return [{
            "gift_id": str(gift.gift_id),
            "status": gift.status,
            "recipient_name": gift.recipient_name,
            "recipient_email": gift.recipient_email,
            "recipient_phone": gift.recipient_phone,
            "recipient_address": gift.recipient_address,
            "gift_type": gift.gift_type,
            "gift_description": gift.gift_description,
            "campaign_id": gift.campaign_id,
            "order_source": gift.order_source,
            "created_at": gift.created_at,
            "updated_at": gift.updated_at,
            "verified": getattr(gift, 'verified', False)
        } for gift in gifts]
    
    def update_gift_verification(self, db: Session, gift_id: str, verified: bool, user_id: Optional[str] = None) -> Optional[dict]:
        """
        Update the verification status of a gift.
        Returns a dictionary with gift data instead of SQLAlchemy object to avoid session issues.
        """
        # RLS context temporarily disabled to fix refresh issue
        # set_rls_context(db, user_id)
        
        gift = db.query(Gift).filter(Gift.gift_id == gift_id).first()
        if not gift:
            return None
        
        if verified:
            gift.status = "verified"
            gift.verified = True
        else:
            gift.status = "cancelled"
            gift.verified = False
        
        db.commit()
        
        # Return a dictionary with all essential data to avoid session issues
        return {
            "gift_id": str(gift.gift_id),
            "status": gift.status,
            "recipient_name": gift.recipient_name,
            "recipient_email": gift.recipient_email,
            "recipient_phone": gift.recipient_phone,
            "recipient_address": gift.recipient_address,
            "gift_type": gift.gift_type,
            "gift_description": gift.gift_description,
            "campaign_id": gift.campaign_id,
            "order_source": gift.order_source,
            "created_at": gift.created_at,
            "updated_at": gift.updated_at,
            "verified": gift.verified
        }
    
    def update_gift_status(self, db: Session, gift_id: str, status: str, user_id: Optional[str] = None, notes: Optional[str] = None, tracking_number: Optional[str] = None, fulfillment_partner_id: Optional[str] = None) -> Optional[dict]:
        """
        Update gift status with comprehensive tracking information.
        Returns a dictionary with gift data instead of SQLAlchemy object to avoid session issues.
        """
        # RLS context temporarily disabled to fix refresh issue
        # set_rls_context(db, user_id)
        
        # Validate status
        valid_statuses = ["pending", "verified", "cancelled", "dispatched", "delivered", "failed"]
        if status not in valid_statuses:
            raise ValueError(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")
        
        gift = db.query(Gift).filter(Gift.gift_id == gift_id).first()
        if not gift:
            return None
        
        # Validate status transitions
        current_status = gift.status
        valid_transitions = {
            "pending": ["verified", "cancelled"],
            "verified": ["dispatched", "cancelled", "failed"],
            "dispatched": ["delivered", "failed"],
            "cancelled": [],  # Terminal state
            "delivered": [],  # Terminal state
            "failed": ["dispatched"]  # Allow retry
        }
        
        if status != current_status and status not in valid_transitions.get(current_status, []):
            raise ValueError(f"Invalid status transition from '{current_status}' to '{status}'")
        
        # Update gift fields
        gift.status = status
        if notes:
            gift.notes = notes
        if tracking_number:
            gift.tracking_number = tracking_number
        if fulfillment_partner_id:
            gift.fulfillment_partner_id = fulfillment_partner_id
        
        db.commit()
        
        # Return a dictionary with all essential data to avoid session issues
        return {
            "gift_id": str(gift.gift_id),
            "status": gift.status,
            "recipient_name": gift.recipient_name,
            "recipient_email": gift.recipient_email,
            "recipient_phone": gift.recipient_phone,
            "recipient_address": gift.recipient_address,
            "gift_type": gift.gift_type,
            "gift_description": gift.gift_description,
            "campaign_id": gift.campaign_id,
            "order_source": gift.order_source,
            "created_at": gift.created_at,
            "updated_at": gift.updated_at,
            "verified": getattr(gift, 'verified', False),
            "notes": getattr(gift, 'notes', None),
            "tracking_number": getattr(gift, 'tracking_number', None),
            "fulfillment_partner_id": getattr(gift, 'fulfillment_partner_id', None)
        }