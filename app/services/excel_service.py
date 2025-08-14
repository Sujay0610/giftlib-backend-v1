import pandas as pd
from typing import List, Dict, Tuple
from pydantic import ValidationError
from app.schemas import GiftRequest, Recipient, Gift, Meta, Address
import io


class ExcelService:
    def __init__(self):
        self.required_columns = [
            'fullName', 'email', 'phone', 'address_line1', 'address_city',
            'address_state', 'address_zip', 'address_country', 'gift_type',
            'templateId', 'message', 'deliveryDate'
        ]
        self.optional_columns = ['campaignId', 'orderSource']
    
    def validate_excel_structure(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        Validate that the Excel file has all required columns.
        """
        errors = []
        missing_columns = [col for col in self.required_columns if col not in df.columns]
        
        if missing_columns:
            errors.append(f"Missing required columns: {', '.join(missing_columns)}")
        
        if df.empty:
            errors.append("Excel file is empty")
        
        return len(errors) == 0, errors
    
    def process_excel_file(self, file_content: bytes, campaign_id: str = None, order_source: str = "Excel Upload") -> Tuple[List[GiftRequest], List[str]]:
        """
        Process Excel file and convert to GiftRequest objects.
        """
        try:
            # Read Excel file
            df = pd.read_excel(io.BytesIO(file_content))
            
            # Validate structure
            is_valid, structure_errors = self.validate_excel_structure(df)
            if not is_valid:
                return [], structure_errors
            
            # Clean data
            df = df.fillna('')  # Replace NaN with empty strings
            df = df.astype(str)  # Convert all to strings for consistency
            
            gift_requests = []
            errors = []
            
            for index, row in df.iterrows():
                try:
                    # Create address
                    address = Address(
                        line1=row['address_line1'].strip(),
                        city=row['address_city'].strip(),
                        state=row['address_state'].strip(),
                        zip=row['address_zip'].strip(),
                        country=row['address_country'].strip()
                    )
                    
                    # Create recipient
                    recipient = Recipient(
                        fullName=row['fullName'].strip(),
                        email=row['email'].strip(),
                        phone=row['phone'].strip(),
                        address=address
                    )
                    
                    # Create gift
                    gift = Gift(
                        type=row['gift_type'].strip(),
                        templateId=row['templateId'].strip(),
                        message=row['message'].strip(),
                        deliveryDate=row['deliveryDate'].strip()
                    )
                    
                    # Create meta (use provided values or from Excel)
                    meta = Meta(
                        campaignId=campaign_id or row.get('campaignId', '').strip() or None,
                        orderSource=order_source
                    )
                    
                    # Create gift request
                    gift_request = GiftRequest(
                        recipient=recipient,
                        gift=gift,
                        meta=meta
                    )
                    
                    gift_requests.append(gift_request)
                    
                except ValidationError as e:
                    error_msg = f"Row {index + 2}: {self._format_validation_error(e)}"
                    errors.append(error_msg)
                except Exception as e:
                    error_msg = f"Row {index + 2}: Unexpected error - {str(e)}"
                    errors.append(error_msg)
            
            return gift_requests, errors
            
        except Exception as e:
            return [], [f"Failed to process Excel file: {str(e)}"]
    
    def _format_validation_error(self, error: ValidationError) -> str:
        """
        Format Pydantic validation errors into readable messages.
        """
        error_messages = []
        for err in error.errors():
            field = '.'.join(str(loc) for loc in err['loc'])
            message = err['msg']
            error_messages.append(f"{field}: {message}")
        return "; ".join(error_messages)
    
    def create_sample_excel(self) -> bytes:
        """
        Create a sample Excel file with proper structure and example data.
        """
        sample_data = {
            'fullName': ['John Doe', 'Jane Smith', 'Bob Johnson'],
            'email': ['john@example.com', 'jane@example.com', 'bob@example.com'],
            'phone': ['+1234567890', '+1987654321', '+1555123456'],
            'address_line1': ['123 Main St', '456 Oak Ave', '789 Pine Rd'],
            'address_city': ['New York', 'Los Angeles', 'Chicago'],
            'address_state': ['NY', 'CA', 'IL'],
            'address_zip': ['10001', '90210', '60601'],
            'address_country': ['USA', 'USA', 'USA'],
            'gift_type': ['thank_you_card', 'gift_card', 'thank_you_card'],
            'templateId': ['template1', 'template2', 'template1'],
            'message': [
                'Thank you for your support!',
                'Congratulations on your achievement!',
                'We appreciate your business!'
            ],
            'deliveryDate': ['2025-08-01', '2025-08-15', '2025-08-30'],
            'campaignId': ['campaign1', 'campaign2', 'campaign1'],
            'orderSource': ['Excel Upload', 'Excel Upload', 'Excel Upload']
        }
        
        df = pd.DataFrame(sample_data)
        
        # Create Excel file in memory
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Gifts')
            
            # Add some formatting
            worksheet = writer.sheets['Gifts']
            
            # Auto-adjust column widths
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        output.seek(0)
        return output.getvalue()