import logging
import datetime
import os
from dotenv import load_dotenv

# Load environment variables
env_path = os.path.join(os.path.dirname(__file__), '.env')
if os.path.exists(env_path):
    load_dotenv(env_path)
    # logger is not initialized yet, will use print for early debug if needed
else:
    print(f"CRITICAL: .env file NOT FOUND at {env_path}")

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Catalyst.Notifications")

# Brevo configuration
BREVO_API_KEY = os.getenv("BREVO_API_KEY")
BREVO_SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL")
BREVO_SENDER_NAME = os.getenv("BREVO_SENDER_NAME", "Catalyst AI")

# Try to import Brevo SDK
try:
    import sib_api_v3_sdk
    from sib_api_v3_sdk.rest import ApiException
    
    configuration = sib_api_v3_sdk.Configuration()
    if BREVO_API_KEY and BREVO_API_KEY != "your_brevo_api_key_here":
        configuration.api_key['api-key'] = BREVO_API_KEY
        api_instance = sib_api_v3_sdk.TransactionalEmailsApi(sib_api_v3_sdk.ApiClient(configuration))
        sms_instance = sib_api_v3_sdk.TransactionalSMSApi(sib_api_v3_sdk.ApiClient(configuration))
        logger.info("Brevo SDK initialized successfully.")
    else:
        api_instance = None
        sms_instance = None
        logger.warning(f"Brevo API key not configured correctly. Key present: {bool(BREVO_API_KEY)}")
except ImportError:
    api_instance = None
    sms_instance = None
    logger.error("sib-api-v3-sdk package NOT FOUND in current environment.")
except Exception as e:
    api_instance = None
    sms_instance = None
    logger.error(f"Unexpected error during Brevo initialization: {e}")

def send_sms(phone: str, message: str) -> bool:
    """
    Send SMS via Brevo.
    Falls back to logging if Brevo not configured.
    """
    if not phone:
        return False
    
    # Clean phone number
    phone = phone.replace(" ", "").replace("-", "")
    if not phone.startswith("+"):
        phone = f"+1{phone}"
    
    if sms_instance:
        try:
            send_transac_sms = sib_api_v3_sdk.SendTransacSms(
                sender="Catalyst",
                recipient=phone,
                content=message,
                type="transactional"
            )
            api_response = sms_instance.send_transac_sms(send_transac_sms)
            success_msg = f"SMS sent to {phone}: {api_response}"
            logger.info(success_msg)
            
            # Persist to log file
            with open("notifications.log", "a") as f:
                f.write(f"[BREVO SMS] {datetime.datetime.now()} | {success_msg}\n")
            return True
        except Exception as e:
            error_msg = f"Failed to send SMS to {phone}: {e}"
            logger.error(error_msg)
            with open("notifications.log", "a") as f:
                f.write(f"[BREVO ERROR] {datetime.datetime.now()} | {error_msg}\n")
            return False
    else:
        # Mock SMS
        logger.info(f"[MOCK SMS] To: {phone} | Message: {message}")
        with open("notifications.log", "a") as f:
            f.write(f"[MOCK SMS] {datetime.datetime.now()} | To: {phone} | {message}\n")
        return True

def send_email(email: str, subject: str, message: str) -> bool:
    """
    Send transactional email via Brevo.
    """
    if not email:
        return False
        
    if api_instance and BREVO_SENDER_EMAIL and BREVO_SENDER_EMAIL != "your_authorized_sender_email_here":
        try:
            html_msg = message.replace('\n', '<br>')
            disclaimer = "<br><hr><p style='font-size: 10px; color: #666;'><i>Fine print: This research digest is provided for informational purposes only and does not constitute financial, investment, or legal advice. Trading stocks and options involves significant risk. Always consult with a qualified financial advisor before making any investment decisions.</i></p>"
            send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
                to=[{"email": email}],
                sender={"email": BREVO_SENDER_EMAIL, "name": BREVO_SENDER_NAME},
                subject=subject,
                html_content=f"<html><body><p>{html_msg}</p>{disclaimer}</body></html>"
            )
            api_response = api_instance.send_transac_email(send_smtp_email)
            success_msg = f"Email sent to {email}: {api_response}"
            logger.info(success_msg)
            
            # Persist to log file for tracking
            with open("notifications.log", "a") as f:
                f.write(f"[BREVO EMAIL] {datetime.datetime.now()} | {success_msg}\n")
            return True
        except Exception as e:
            error_msg = f"Failed to send Email to {email}: {e}"
            logger.error(error_msg)
            with open("notifications.log", "a") as f:
                f.write(f"[BREVO ERROR] {datetime.datetime.now()} | {error_msg}\n")
            return False
    else:
        # Mock Email
        logger.info(f"[MOCK EMAIL] To: {email} | Subject: {subject}")
        with open("notifications.log", "a") as f:
            f.write(f"[MOCK EMAIL] {datetime.datetime.now()} | To: {email} | Subject: {subject}\n{message}\n\n")
        return True

def send_alert(user_contact: str, topic: str, message: str, channel: str = "email"):
    """
    Send alert via Email or SMS (using Brevo).
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Auto-detect channel if not specified
    if "@" in user_contact:
        channel = "email"
    elif user_contact.replace("+", "").replace("-", "").replace(" ", "").isdigit():
        channel = "sms"
    
    if channel == "sms":
        success = send_sms(user_contact, f"🚨 {topic}\n{message}")
    else:
        success = send_email(user_contact, topic, message)
    
    alert_log = f"""
    ================================================================================
    [ALERT DISPATCHED] - {timestamp}
    CHANNEL: {channel.upper()}
    TO:      {user_contact}
    TOPIC:   {topic}
    MESSAGE: {message}
    STATUS:  {'SUCCESS' if success else 'FAILED'}
    ================================================================================
    """
    
    logger.info(alert_log)
    
    with open("notifications.log", "a") as f:
        f.write(alert_log + "\n")

    return success
