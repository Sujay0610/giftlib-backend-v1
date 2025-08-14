from app.models import VerificationLog, UserEmailConfig
from app.database import SessionLocal
import os
import resend
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()


class VerificationService:
    def __init__(self):
        # Default configuration from environment variables (fallback)
        self.default_resend_api_key = os.getenv("RESEND_API_KEY")
        self.default_from_email = os.getenv("FROM_EMAIL", "noreply@yourdomain.com")
        self.default_sending_domain = os.getenv("SENDING_DOMAIN", "yourdomain.com")
        self.email_service = os.getenv("EMAIL_SERVICE", "resend")
        
        # Default email enabled status
        self.default_email_enabled = bool(self.default_resend_api_key and 
                                         self.default_resend_api_key != "your_resend_api_key_here")
        
        if self.default_email_enabled:
            # Initialize Resend client with default configuration
            resend.api_key = self.default_resend_api_key
            print(f"✅ Default Resend API configured with domain: {self.default_sending_domain}")
        else:
            print("⚠️ Default RESEND_API_KEY not configured - users must configure their own")
            print("📧 To enable email verification:")
            print("   1. Sign up at https://resend.com")
            print("   2. Add your domain and verify DNS records")
            print("   3. Generate an API key")
            print("   4. Configure it in the Email Configuration section of the app")
    
    def get_user_config(self, db, user_id):
        """Get user-specific email configuration"""
        user_config = db.query(UserEmailConfig).filter(UserEmailConfig.user_id == user_id).first()
        return user_config
    
    def get_configuration_status(self, user_id=None):
        """Get the current email configuration status for API documentation
        
        Args:
            user_id: Optional user ID to get user-specific configuration
            
        Returns:
            Dictionary with configuration status
        """
        if user_id:
            # Get user-specific configuration
            db = SessionLocal()
            try:
                user_config = self.get_user_config(db, user_id)
                if user_config:
                    # User has custom configuration
                    return {
                        "email_enabled": bool(user_config.resend_api_key),
                        "email_service": self.email_service,
                        "from_email": user_config.from_email,
                        "sending_domain": user_config.sending_domain,
                        "resend_configured": bool(user_config.resend_api_key and user_config.resend_api_key != "your_resend_api_key_here"),
                        "from_email_configured": bool(user_config.from_email and user_config.from_email != "noreply@yourdomain.com"),
                        "sending_domain_configured": bool(user_config.sending_domain and user_config.sending_domain != "yourdomain.com"),
                        "is_custom_config": True
                    }
            finally:
                db.close()
                
        # Return default configuration if no user_id or no user-specific config found
        return {
            "email_enabled": self.default_email_enabled,
            "email_service": self.email_service,
            "from_email": self.default_from_email if self.default_email_enabled else "Not configured",
            "sending_domain": self.default_sending_domain if self.default_email_enabled else "Not configured",
            "resend_configured": bool(self.default_resend_api_key and self.default_resend_api_key != "your_resend_api_key_here"),
            "from_email_configured": bool(self.default_from_email and self.default_from_email != "noreply@yourdomain.com"),
            "sending_domain_configured": bool(self.default_sending_domain and self.default_sending_domain != "yourdomain.com"),
            "is_custom_config": False
        }
    
    def update_configuration(self, resend_api_key=None, from_email=None, sending_domain=None, user_id=None):
        """Update the email configuration
        
        Args:
            resend_api_key: Resend API key
            from_email: From email address
            sending_domain: Sending domain
            user_id: Optional user ID for user-specific configuration
            
        Returns:
            Updated configuration status
        """
        if user_id:
            # Update user-specific configuration
            db = SessionLocal()
            try:
                # Get or create user config
                user_config = self.get_user_config(db, user_id)
                if not user_config:
                    user_config = UserEmailConfig(user_id=user_id)
                    db.add(user_config)
                
                # Update fields
                if resend_api_key is not None:
                    user_config.resend_api_key = resend_api_key
                
                if from_email is not None:
                    user_config.from_email = from_email
                
                if sending_domain is not None:
                    user_config.sending_domain = sending_domain
                
                db.commit()
                
                # Return updated configuration
                return self.get_configuration_status(user_id)
            finally:
                db.close()
        else:
            # Update default configuration
            if resend_api_key:
                self.default_resend_api_key = resend_api_key
                os.environ["RESEND_API_KEY"] = resend_api_key
                resend.api_key = resend_api_key
            
            if from_email:
                self.default_from_email = from_email
                os.environ["FROM_EMAIL"] = from_email
            
            if sending_domain:
                self.default_sending_domain = sending_domain
                os.environ["SENDING_DOMAIN"] = sending_domain
            
            # Update default email enabled status
            self.default_email_enabled = bool(self.default_resend_api_key and 
                                             self.default_resend_api_key != "your_resend_api_key_here")
            
            return self.get_configuration_status()
    
    def test_email_configuration(self, resend_api_key=None, from_email=None, test_email=None, sending_domain=None, user_id=None):
        """Test email configuration by sending a test email
        
        Args:
            resend_api_key: Resend API key (optional if using user_id)
            from_email: From email address (optional if using user_id)
            test_email: Email address to send test to
            sending_domain: Sending domain (optional)
            user_id: Optional user ID for user-specific configuration
            
        Returns:
            Dictionary with test results
        """
        try:
            # Store original API key
            original_api_key = resend.api_key
            
            # Determine which configuration to use
            if user_id:
                db = SessionLocal()
                try:
                    user_config = self.get_user_config(db, user_id)
                    if user_config and user_config.resend_api_key:
                        # Use user-specific configuration
                        resend_api_key = user_config.resend_api_key
                        from_email = user_config.from_email
                        if not sending_domain and user_config.sending_domain:
                            sending_domain = user_config.sending_domain
                finally:
                    db.close()
            
            # If no user config or explicit params provided, use provided params
            if not resend_api_key:
                return {
                    "success": False,
                    "message": "No Resend API key provided",
                    "details": {
                        "error": "Missing Resend API key"
                    }
                }
                
            if not from_email:
                return {
                    "success": False,
                    "message": "No From email address provided",
                    "details": {
                        "error": "Missing From email address"
                    }
                }
                
            if not test_email:
                return {
                    "success": False,
                    "message": "No test email address provided",
                    "details": {
                        "error": "Missing test email address"
                    }
                }
            
            # Set API key for this test
            resend.api_key = resend_api_key
            
            # Send test email
            response = resend.Emails.send({
                "from": from_email,
                "to": [test_email],
                "subject": "GiftLib Email Configuration Test",
                "html": f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <meta charset="utf-8">
                    <title>Email Configuration Test</title>
                    <style>
                        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px; }}
                        .header {{ background: #f8f9fa; padding: 20px; border-radius: 8px; margin-bottom: 20px; text-align: center; }}
                        .success {{ background: #d4edda; color: #155724; padding: 15px; border-radius: 5px; margin: 20px 0; }}
                    </style>
                </head>
                <body>
                    <div class="header">
                        <h2>🎁 GiftLib Email Configuration Test</h2>
                    </div>
                    
                    <div class="success">
                        <h3>✅ Success!</h3>
                        <p>Your email configuration is working correctly.</p>
                    </div>
                    
                    <p><strong>Configuration Details:</strong></p>
                    <ul>
                        <li><strong>From Email:</strong> {from_email}</li>
                        <li><strong>Sending Domain:</strong> {sending_domain or 'Not specified'}</li>
                        <li><strong>User-specific config:</strong> {"Yes" if user_id else "No"}</li>
                        <li><strong>Test Time:</strong> {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC</li>
                    </ul>
                    
                    <p>You can now use this configuration for your GiftLib email verification system.</p>
                    
                    <div style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; font-size: 12px; color: #666;">
                        <p>This is an automated test email from GiftLib.</p>
                    </div>
                </body>
                </html>
                """,
                "text": f"""
                GiftLib Email Configuration Test
                
                ✅ Success! Your email configuration is working correctly.
                
                Configuration Details:
                - From Email: {from_email}
                - Sending Domain: {sending_domain or 'Not specified'}
                - User-specific config: {"Yes" if user_id else "No"}
                - Test Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC
                
                You can now use this configuration for your GiftLib email verification system.
                
                This is an automated test email from GiftLib.
                """
            })
            
            # Restore original API key
            resend.api_key = original_api_key
            
            return {
                "success": True,
                "message": "Test email sent successfully",
                "details": {
                    "message_id": response.get("id"),
                    "recipient": test_email
                }
            }
            
        except Exception as e:
            # Restore original API key in case of error
            if 'original_api_key' in locals():
                resend.api_key = original_api_key
            
            return {
                "success": False,
                "message": f"Failed to send test email: {str(e)}",
                "details": {
                    "error": str(e)
                }
            }
    
    async def send_verification(self, gift_id: str, email: str, recipient_name: str, base_url: str = "http://localhost:8000", user_id=None):
        """
        Send email verification request to recipient using Resend API.
        
        Args:
            gift_id: Gift ID
            email: Recipient email address
            recipient_name: Recipient name
            base_url: Base URL for verification links
            user_id: Optional user ID for user-specific configuration
        """
        # Get user-specific configuration if available
        from_email = self.default_from_email
        email_enabled = self.default_email_enabled
        
        if user_id:
            db = SessionLocal()
            try:
                user_config = self.get_user_config(db, user_id)
                if user_config and user_config.resend_api_key:
                    # Use user-specific configuration
                    resend.api_key = user_config.resend_api_key
                    from_email = user_config.from_email
                    email_enabled = True
                else:
                    # Fall back to default configuration
                    resend.api_key = self.default_resend_api_key
            finally:
                db.close()
        else:
            # Use default configuration
            resend.api_key = self.default_resend_api_key
        
        if not email_enabled:
            print(f"📧 Email verification skipped for {email} (gift {gift_id}) - API key not configured")
            self._log_verification(gift_id, "email", "skipped", email)
            return
        
        await self._send_email_verification(gift_id, email, recipient_name, base_url, from_email)
    
    async def _send_email_verification(self, gift_id: str, email: str, recipient_name: str, base_url: str, from_email=None):
        """
        Send email verification using Resend API.
        """
        subject = "Gift Delivery Confirmation Required"
        
        # Create verification URLs
        verify_url = f"{base_url}/api/verify-gift?gift_id={gift_id}&verified=true"
        cancel_url = f"{base_url}/api/verify-gift?gift_id={gift_id}&verified=false"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Gift Delivery Confirmation</title>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #f8f9fa; padding: 20px; border-radius: 8px; margin-bottom: 20px; }}
                .button {{ display: inline-block; padding: 12px 24px; margin: 10px 5px; text-decoration: none; border-radius: 5px; font-weight: bold; }}
                .confirm {{ background: #28a745; color: white; }}
                .cancel {{ background: #dc3545; color: white; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; font-size: 12px; color: #666; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h2>🎁 Gift Delivery Confirmation Required</h2>
            </div>
            
            <p>Hi {recipient_name},</p>
            
            <p>We'd like to send you a thank-you gift!</p>
            
            <p>Please confirm that your address is correct by clicking one of the buttons below:</p>
            
            <div style="text-align: center; margin: 30px 0;">
                <a href="{verify_url}" class="button confirm">✅ YES, my address is correct</a>
                <a href="{cancel_url}" class="button cancel">❌ NO, please cancel</a>
            </div>
            
            <p><strong>Gift ID:</strong> {gift_id}</p>
            
            <div class="footer">
                <p>Best regards,<br>The Gift Team</p>
                <p>If you have any questions, please contact our support team.</p>
            </div>
        </body>
        </html>
        """
        
        text_content = f"""
        Hi {recipient_name},
        
        We'd like to send you a thank-you gift!
        
        Please confirm that your address is correct by visiting one of these links:
        
        ✅ YES, my address is correct: {verify_url}
        ❌ NO, please cancel: {cancel_url}
        
        Gift ID: {gift_id}
        
        Best regards,
        The Gift Team
        """
        
        try:
            if not email_enabled:
                print(f"📧 Email sending skipped for {email} - API not configured")
                status = "skipped"
            else:
                # Send email using Resend
                response = resend.Emails.send({
                    "from": from_email,
                    "to": [email],
                    "subject": subject,
                    "html": html_content,
                    "text": text_content
                })
                
                print(f"📧 Email sent successfully to {email}. Message ID: {response.get('id', 'unknown')}")
                status = "sent"
            
        except Exception as e:
            print(f"❌ Failed to send email to {email}: {str(e)}")
            status = "failed"
        
        # Log verification attempt
        self._log_verification(gift_id, "email", status, email)
    
    def _log_verification(self, gift_id: str, action: str, status: str, recipient_email: str = None):
        """
        Log verification attempt to database.
        """
        db = SessionLocal()
        try:
            log = VerificationLog(
                gift_id=gift_id,
                action=action,  # Changed from channel to action to match updated model
                details=f"Status: {status}" + (f", Email: {recipient_email}" if recipient_email else ""),
                created_at=datetime.utcnow()  # Changed from timestamp to created_at
            )
            db.add(log)
            db.commit()
            print(f"📝 Logged {action} verification for gift {gift_id}: {status}")
            if recipient_email:
                print(f"   Sent to: {recipient_email}")
        except Exception as e:
            print(f"❌ Failed to log verification: {e}")
        finally:
            db.close()