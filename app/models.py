from sqlalchemy import Column, String, DateTime, Text, Boolean, ForeignKey, Integer, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.database import Base


class User(Base):
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    company_name = Column(String(255), nullable=True)
    api_key = Column(String(255), unique=True, nullable=False)
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    gifts = relationship("Gift", back_populates="user")
    email_config = relationship("UserEmailConfig", back_populates="user", uselist=False)


class Gift(Base):
    __tablename__ = "gifts"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    gift_id = Column(UUID(as_uuid=True), unique=True, nullable=False, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)  # Required FK to users table
    
    # Recipient information
    recipient_name = Column(String(255), nullable=False)
    recipient_email = Column(String(255), nullable=False)
    recipient_phone = Column(String(50), nullable=True)  # Added to match Supabase schema
    recipient_address = Column(Text, nullable=True)
    
    # Gift information
    gift_type = Column(String(100), nullable=False)  # Changed length to match Supabase
    gift_value = Column(Numeric(10, 2), nullable=True)  # Match Supabase DECIMAL(10, 2)
    gift_description = Column(Text, nullable=True)
    
    # Meta information
    campaign_id = Column(String(255), nullable=True)
    order_source = Column(String(100), nullable=True, default='API')  # Added default and changed length
    
    # Status and verification
    status = Column(String(50), default="pending")
    verified = Column(Boolean, default=False)
    verification_token = Column(UUID(as_uuid=True), nullable=True, default=uuid.uuid4)
    
    # Fulfillment information (added to match Supabase schema)
    fulfillment_provider = Column(String(100), nullable=True)
    fulfillment_tracking_id = Column(String(255), nullable=True)
    fulfillment_status = Column(String(50), nullable=True)
    fulfillment_notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    verified_at = Column(DateTime, nullable=True)  # Added to match Supabase schema
    dispatched_at = Column(DateTime, nullable=True)  # Added to match Supabase schema
    delivered_at = Column(DateTime, nullable=True)  # Added to match Supabase schema
    
    # Relationships
    user = relationship("User", back_populates="gifts")
    verification_logs = relationship("VerificationLog", back_populates="gift")


class VerificationLog(Base):
    __tablename__ = "verification_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    gift_id = Column(UUID(as_uuid=True), ForeignKey("gifts.gift_id"), nullable=False)
    action = Column(String(50), nullable=False)  # Changed from verification_type to match Supabase
    details = Column(Text, nullable=True)  # Added to match Supabase schema
    ip_address = Column(String(45), nullable=True)  # Added to match Supabase schema (INET type)
    user_agent = Column(Text, nullable=True)  # Added to match Supabase schema
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)  # Changed from timestamp to match Supabase
    
    # Relationships
    gift = relationship("Gift", back_populates="verification_logs")


class UserEmailConfig(Base):
    __tablename__ = "user_email_configs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    resend_api_key = Column(Text, nullable=False)
    from_email = Column(String(255), nullable=False)
    sending_domain = Column(String(255), nullable=True)
    email_enabled = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="email_config")