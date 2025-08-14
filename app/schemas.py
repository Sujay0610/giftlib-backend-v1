from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


class Address(BaseModel):
    line1: str
    city: str
    state: str
    zip: str
    country: str


class Recipient(BaseModel):
    fullName: str
    email: EmailStr
    phone: str
    address: Address


class Gift(BaseModel):
    type: str
    templateId: str
    message: str
    deliveryDate: str


class Meta(BaseModel):
    campaignId: Optional[str] = None
    orderSource: Optional[str] = None


class GiftRequest(BaseModel):
    recipient: Recipient
    gift: Gift
    meta: Meta


class BulkGiftRequest(BaseModel):
    gifts: List[GiftRequest]
    meta: Meta


class GiftVerification(BaseModel):
    giftId: str
    verified: bool


class GiftStatusUpdate(BaseModel):
    giftId: str
    status: str  # pending_verification, verified, cancelled, dispatched, delivered, failed
    notes: Optional[str] = None


class GiftResponse(BaseModel):
    giftId: str
    status: str
    message: str
    recipient: Recipient
    gift: Gift


class BulkGiftResponse(BaseModel):
    totalGifts: int
    successfulGifts: int
    failedGifts: int
    giftIds: List[str]
    errors: List[str]
    message: str


class GiftStatusResponse(BaseModel):
    giftId: str
    status: str
    message: str
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None


class ExcelUploadResponse(BaseModel):
    totalRows: int
    validRows: int
    invalidRows: int
    processedGifts: int
    giftIds: List[str]
    errors: List[str]
    message: str