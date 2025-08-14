from sqlalchemy import create_engine, Column, String, DateTime, Text, Boolean, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

# Database configuration - Supabase PostgreSQL only
DATABASE_URL = os.getenv("DATABASE_URL")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is required. Please configure your Supabase PostgreSQL connection.")

if "postgresql" not in DATABASE_URL:
    raise ValueError("Only PostgreSQL databases are supported. Please use a Supabase PostgreSQL connection string.")

# PostgreSQL configuration with Supabase
engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    pool_recycle=300,
    echo=ENVIRONMENT == "development"
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_database_url():
    """Get the database URL for external use (migrations, etc.)"""
    return DATABASE_URL


def set_rls_context(db, user_id):
    """Set the RLS context for the current session"""
    if user_id:
        try:
            db.execute(text("SET app.current_user_id = :user_id"), {"user_id": str(user_id)})
        except Exception as e:
            print(f"⚠️ Warning: Failed to set RLS context for user {user_id}: {str(e)}")
            # Continue without RLS context - this is not critical for basic functionality


def get_db():
    """Database dependency for FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()