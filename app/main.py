from fastapi import FastAPI, Depends, HTTPException, Header, BackgroundTasks, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import os
from dotenv import load_dotenv
import io
from datetime import datetime
from typing import Optional

from app.database import get_db, engine
from app.models import Base
from app.schemas import (
    GiftRequest, GiftVerification, GiftResponse, GiftStatusResponse,
    BulkGiftRequest, BulkGiftResponse, ExcelUploadResponse, GiftStatusUpdate
)
from app.services.gift_service import GiftService
from app.services.verification_service import VerificationService
from app.services.fulfillment_service import FulfillmentService
from app.services.excel_service import ExcelService
from app.auth import get_current_user, get_optional_user, create_user, User

# Load environment variables
load_dotenv()

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="GiftLib API",
    description="Backend module for processing gift requests with recipient verification and bulk upload support",
    version="1.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
gift_service = GiftService()
verification_service = VerificationService()
fulfillment_service = FulfillmentService()
excel_service = ExcelService()


@app.get("/")
async def root():
    """Root endpoint with API information"""
    # Get email configuration status
    email_config = verification_service.get_configuration_status()
    
    return {
        "message": "GiftLib API",
        "version": "2.0.0",
        "status": "healthy",
        "features": [
            "Gift initiation with email verification",
            "Bulk gift processing",
            "Excel file upload support",
            "Campaign management",
            "Real-time status tracking",
            "Fulfillment integration"
        ],
        "email_configuration": email_config,
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "openapi": "/openapi.json",
            "email_config": "/api/email-config"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring and load balancers."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.1.0",
        "database": "connected"
    }


# User Management Endpoints
@app.post("/api/users", response_model=dict)
async def create_user_endpoint(
    email: str = Form(...),
    full_name: str = Form(...),
    company_name: str = Form(None),
    db: Session = Depends(get_db)
):
    """
    Create a new user and return their API key.
    """
    try:
        user = create_user(db, email, full_name, company_name)
        return {
            "success": True,
            "user_id": user.id,
            "email": user.email,
            "api_key": user.api_key,
            "message": "User created successfully"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create user: {str(e)}")


@app.get("/api/user/profile")
async def get_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get current user's profile information.
    """
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "company_name": current_user.company_name,
        "created_at": current_user.created_at
    }


@app.post("/api/initiate-gift", response_model=GiftResponse)
async def initiate_gift(
    gift_request: GiftRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Initiates a new gift request and triggers recipient verification.
    """
    try:
        # Create gift record with user association
        gift = gift_service.create_gift(db, gift_request, user_id=current_user.id)
        
        # Extract essential data from gift dictionary
        gift_id = gift["gift_id"]
        gift_status = gift["status"]
        
        # Trigger verification in background
        base_url = os.getenv("BASE_URL", "http://localhost:8000")
        background_tasks.add_task(
            verification_service.send_verification,
            gift_id,
            gift_request.recipient.email,
            gift_request.recipient.fullName,
            base_url,
            current_user.id  # Pass user_id for user-specific email configuration
        )
        
        return GiftResponse(
            giftId=gift_id,
            status=gift_status,
            message="Gift request initiated. Verification sent to recipient.",
            recipient=gift_request.recipient,
            gift=gift_request.gift
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/bulk-initiate-gifts", response_model=BulkGiftResponse)
async def bulk_initiate_gifts(
    bulk_request: BulkGiftRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Initiates multiple gift requests in bulk and triggers recipient verification for each.
    """
    try:
        # Create all gifts in bulk with user association
        created_gifts, creation_errors = gift_service.create_bulk_gifts(db, bulk_request.gifts, user_id=current_user.id)
        
        # Extract essential data from gift dictionaries
        gift_data = [(gift["gift_id"], gift["recipient_email"], gift["recipient_name"]) for gift in created_gifts]
        
        # Trigger verification for successfully created gifts
        base_url = os.getenv("BASE_URL", "http://localhost:8000")
        for gift_id, recipient_email, recipient_name in gift_data:
            background_tasks.add_task(
                verification_service.send_verification,
                gift_id,
                recipient_email,
                recipient_name,
                base_url,
                current_user.id  # Pass user_id for user-specific email configuration
            )
        
        return BulkGiftResponse(
            totalGifts=len(bulk_request.gifts),
            successfulGifts=len(created_gifts),
            failedGifts=len(creation_errors),
            giftIds=[gift_id for gift_id, _, _ in gift_data],
            errors=creation_errors,
            message=f"Processed {len(bulk_request.gifts)} gifts. {len(created_gifts)} successful, {len(creation_errors)} failed."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/upload-excel", response_model=ExcelUploadResponse)
async def upload_excel_gifts(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    campaign_id: str = Form(None),
    order_source: str = Form("Excel Upload"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Upload an Excel file containing multiple gift requests for bulk processing.
    """
    try:
        # Validate file type
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="File must be an Excel file (.xlsx or .xls)")
        
        # Read file content
        file_content = await file.read()
        
        # Process Excel file
        gift_requests, processing_errors = excel_service.process_excel_file(
            file_content, campaign_id, order_source
        )
        
        if not gift_requests and processing_errors:
            return ExcelUploadResponse(
                totalRows=0,
                validRows=0,
                invalidRows=len(processing_errors),
                processedGifts=0,
                giftIds=[],
                errors=processing_errors,
                message="Failed to process Excel file. Please check the format and data."
            )
        
        # Create gifts in bulk with user association
        created_gifts, creation_errors = gift_service.create_bulk_gifts(db, gift_requests, user_id=current_user.id)
        
        # Extract essential data from gift dictionaries
        gift_data = [(gift["gift_id"], gift["recipient_email"], gift["recipient_name"]) for gift in created_gifts]
        
        # Trigger verification for successfully created gifts
        base_url = os.getenv("BASE_URL", "http://localhost:8000")
        for gift_id, recipient_email, recipient_name in gift_data:
            background_tasks.add_task(
                verification_service.send_verification,
                gift_id,
                recipient_email,
                recipient_name,
                base_url
            )
        
        all_errors = processing_errors + creation_errors
        
        return ExcelUploadResponse(
            totalRows=len(gift_requests) + len(processing_errors),
            validRows=len(gift_requests),
            invalidRows=len(processing_errors),
            processedGifts=len(created_gifts),
            giftIds=[gift_id for gift_id, _, _ in gift_data],
            errors=all_errors,
            message=f"Processed {len(gift_requests)} valid rows from Excel. {len(created_gifts)} gifts created successfully."
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/download-excel-template")
async def download_excel_template(current_user: User = Depends(get_current_user)):
    """
    Download a sample Excel template for bulk gift uploads.
    """
    try:
        # Generate sample Excel file
        excel_content = excel_service.create_sample_excel()
        
        # Create response
        return StreamingResponse(
            io.BytesIO(excel_content),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=gift_upload_template.xlsx"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/verify-gift")
async def verify_gift_get(
    gift_id: str,
    verified: bool,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Processes recipient verification response via GET request (from email links).
    """
    try:
        # Update gift status based on verification
        gift = gift_service.update_gift_verification(db, gift_id, verified, user_id=None)
        
        if not gift:
            return {"error": "Gift not found", "status": 404}
        
        # Extract essential data from gift dictionary
        gift_id_captured = gift["gift_id"]
        gift_status = gift["status"]
        
        # Gift data is already available in the dictionary
        gift_data = {
            "recipient_name": gift["recipient_name"],
            "recipient_address": gift["recipient_address"],
            "recipient_email": gift["recipient_email"],
            "recipient_phone": gift["recipient_phone"],
            "gift_type": gift["gift_type"],
            "gift_description": gift["gift_description"],
            "campaign_id": gift["campaign_id"],
            "order_source": gift["order_source"]
        }
        
        # If verified, trigger fulfillment in background
        if verified and gift_status == "verified":
            background_tasks.add_task(
                fulfillment_service.dispatch_gift,
                gift_id_captured,
                gift_data
            )
        
        # Return a user-friendly HTML response
        status_message = "verified and will be dispatched soon" if verified else "cancelled"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Gift Verification</title>
            <style>
                body {{ font-family: Arial, sans-serif; text-align: center; padding: 50px; }}
                .success {{ color: #28a745; }}
                .cancelled {{ color: #dc3545; }}
                .container {{ max-width: 600px; margin: 0 auto; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🎁 Gift Verification</h1>
                <p class="{'success' if verified else 'cancelled'}">
                    Your gift has been <strong>{status_message}</strong>.
                </p>
                <p>Gift ID: {gift_id_captured}</p>
                {'<p>Thank you! Your gift will be processed and shipped soon.</p>' if verified else '<p>Your gift request has been cancelled as requested.</p>'}
            </div>
        </body>
        </html>
        """
        
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=html_content)
        
    except Exception as e:
        error_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Gift Verification Error</title>
            <style>
                body {{ font-family: Arial, sans-serif; text-align: center; padding: 50px; }}
                .error {{ color: #dc3545; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🎁 Gift Verification</h1>
                <p class="error">An error occurred while processing your verification.</p>
                <p>Please contact support if this issue persists.</p>
            </div>
        </body>
        </html>
        """
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=error_html, status_code=500)


@app.post("/api/verify-gift", response_model=GiftStatusResponse)
async def verify_gift_post(
    verification: GiftVerification,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Processes recipient verification response via POST request (for API usage).
    """
    try:
        # Update gift status based on verification
        gift = gift_service.update_gift_verification(db, verification.giftId, verification.verified, user_id=current_user.id)
        
        if not gift:
            raise HTTPException(status_code=404, detail="Gift not found")
        
        # Extract essential data from gift dictionary
        gift_id_captured = gift["gift_id"]
        gift_status = gift["status"]
        
        # Gift data is already available in the dictionary
        gift_data = {
            "recipient_name": gift["recipient_name"],
            "recipient_address": gift["recipient_address"],
            "recipient_email": gift["recipient_email"],
            "recipient_phone": gift["recipient_phone"],
            "gift_type": gift["gift_type"],
            "gift_description": gift["gift_description"],
            "campaign_id": gift["campaign_id"],
            "order_source": gift["order_source"]
        }
        
        # If verified, trigger fulfillment in background
        if verification.verified and gift_status == "verified":
            background_tasks.add_task(
                fulfillment_service.dispatch_gift,
                gift_id_captured,
                gift_data
            )
        
        return GiftStatusResponse(
            giftId=gift_id_captured,
            status=gift_status,
            message=f"Gift {'verified and dispatched' if verification.verified else 'cancelled'}"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/gift-status/{gift_id}", response_model=GiftStatusResponse)
async def get_gift_status(
    gift_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns the current status of a gift request.
    """
    try:
        gift = gift_service.get_gift_by_id(db, gift_id, user_id=current_user.id)
        
        if not gift:
            raise HTTPException(status_code=404, detail="Gift not found")
        
        return GiftStatusResponse(
            giftId=gift["gift_id"],
            status=gift["status"],
            message=f"Gift is currently {gift['status']}",
            createdAt=gift["created_at"],
            updatedAt=gift["updated_at"]
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/gift-status", response_model=GiftStatusResponse)
async def update_gift_status(
    status_update: GiftStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Updates the fulfillment status of a gift. This endpoint allows developers
    to update gift status with tracking information for fulfillment management.
    """
    try:
        gift = gift_service.update_gift_status(
            db=db,
            gift_id=status_update.giftId,
            status=status_update.status,
            user_id=current_user.id,
            notes=status_update.notes
        )
        
        if not gift:
            raise HTTPException(status_code=404, detail="Gift not found")
        
        return GiftStatusResponse(
            giftId=gift["gift_id"],
            status=gift["status"],
            message=f"Gift status updated to {gift['status']}",
            createdAt=gift["created_at"],
            updatedAt=gift["updated_at"]
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/campaign-gifts/{campaign_id}")
async def get_campaign_gifts(campaign_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """
    Returns all gifts for a specific campaign filtered by user.
    """
    try:
        gifts = gift_service.get_gifts_by_campaign(db, campaign_id, user_id=current_user.id)
        
        return {
            "campaignId": campaign_id,
            "totalGifts": len(gifts),
            "gifts": [
                {
                    "giftId": gift["gift_id"],
                    "recipientName": gift["recipient_name"],
                    "status": gift["status"],
                    "createdAt": gift["created_at"],
                    "updatedAt": gift["updated_at"]
                }
                for gift in gifts
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/email-config")
async def get_email_configuration(
    current_user: User = Depends(get_current_user)
):
    """
    Get email configuration status for the current user.
    """
    try:
        config_status = verification_service.get_configuration_status(user_id=current_user.id)
        return config_status
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve email configuration: {str(e)}")


@app.post("/api/email-config")
async def save_email_configuration(
    resend_api_key: str = Form(...),
    from_email: str = Form(...),
    sending_domain: str = Form(None),
    current_user: User = Depends(get_current_user)
):
    """
    Save email configuration settings for the current user.
    """
    try:
        # Update user-specific configuration
        updated_config = verification_service.update_configuration(
            resend_api_key=resend_api_key,
            from_email=from_email,
            sending_domain=sending_domain,
            user_id=current_user.id
        )
        
        return {
            "success": True,
            "message": "Email configuration saved successfully",
            "configuration": updated_config
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save email configuration: {str(e)}")


@app.post("/api/email-config/test")
async def test_email_configuration(
    test_email: str = Form(...),
    resend_api_key: str = Form(None),
    from_email: str = Form(None),
    sending_domain: str = Form(None),
    use_saved_config: bool = Form(False),
    current_user: User = Depends(get_current_user)
):
    """
    Test email configuration by sending a test email.
    
    If use_saved_config is True, the user's saved configuration will be used.
    Otherwise, the provided configuration will be used.
    """
    try:
        # Test the email configuration
        if use_saved_config:
            # Use the user's saved configuration
            result = verification_service.test_email_configuration(
                test_email=test_email,
                user_id=current_user.id
            )
        else:
            # Use the provided configuration
            result = verification_service.test_email_configuration(
                resend_api_key=resend_api_key,
                from_email=from_email,
                test_email=test_email,
                sending_domain=sending_domain
            )
        
        if result["success"]:
            return result
        else:
            raise HTTPException(status_code=400, detail=result["message"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to test email configuration: {str(e)}")


@app.get("/api/gifts")
async def get_all_gifts(
    limit: Optional[int] = Query(100, description="Maximum number of gifts to return"),
    offset: Optional[int] = Query(0, description="Number of gifts to skip"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all gifts for the current user with optional pagination
    """
    try:
        gifts = gift_service.get_all_gifts(db, user_id=current_user.id, limit=limit, offset=offset)
        
        gifts_data = []
        for gift in gifts:
            gifts_data.append({
                "gift_id": gift["gift_id"],
                "recipient_name": gift["recipient_name"],
                "recipient_email": gift["recipient_email"],
                "gift_type": gift["gift_type"],
                "status": gift["status"],
                "campaign_id": gift["campaign_id"],
                "created_at": gift["created_at"].isoformat() if gift["created_at"] else None,
                "verified": gift.get("verified", False)
            })
        
        return {
            "success": True,
            "gifts": gifts_data,
            "total_count": len(gifts_data)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve gifts: {str(e)}")




if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
