from app.services.database_service import database_service
import httpx
import os
from dotenv import load_dotenv
from typing import Dict, Any

load_dotenv()


class FulfillmentService:
    def __init__(self):
        self.fulfillment_url = os.getenv("FULFILLMENT_API_URL", "https://api.fulfillmentpartner.com/send")
        self.fulfillment_api_key = os.getenv("FULFILLMENT_API_KEY", "your-fulfillment-api-key")
    
    async def dispatch_gift(self, gift_id: str, gift_data: Dict[str, Any]):
        """
        Dispatch gift to fulfillment partner using provided gift data.
        Uses isolated database sessions to prevent ROLLBACK issues.
        """
        # Prepare fulfillment payload using provided data
        payload = {
            "fullName": gift_data.get("recipient_name"),
            "address": gift_data.get("recipient_address"),
            "email": gift_data.get("recipient_email"),
            "phone": gift_data.get("recipient_phone"),
            "message": gift_data.get("message"),
            "templateId": gift_data.get("template_id"),
            "deliveryDate": gift_data.get("delivery_date"),
            "giftType": gift_data.get("gift_type"),
            "giftDescription": gift_data.get("gift_description"),
            "campaignId": gift_data.get("campaign_id"),
            "orderSource": gift_data.get("order_source")
        }
        
        headers = {
            "Authorization": f"Bearer {self.fulfillment_api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            # Mock fulfillment call (replace with real HTTP call for production)
            print(f"🚀 MOCK FULFILLMENT CALL to {self.fulfillment_url}")
            print(f"Headers: {headers}")
            print(f"Payload: {payload}")
            
            # Uncomment for real fulfillment call:
            # async with httpx.AsyncClient() as client:
            #     response = await client.post(
            #         self.fulfillment_url,
            #         json=payload,
            #         headers=headers,
            #         timeout=30.0
            #     )
            #     response.raise_for_status()
            #     print(f"✅ Fulfillment successful: {response.json()}")
            
            # Update gift status to dispatched using isolated session
            success = database_service.update_gift_status_isolated(gift_id, "dispatched")
            if success:
                print(f"✅ Gift {gift_id} marked as dispatched")
            else:
                print(f"⚠️ Gift {gift_id} not found for status update")
            
        except Exception as e:
            print(f"❌ Fulfillment failed for gift {gift_id}: {e}")
            # Update gift status to failed using isolated session
            database_service.update_gift_status_isolated(gift_id, "fulfillment_failed", str(e))