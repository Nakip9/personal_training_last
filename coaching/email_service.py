import requests
import logging
import resend
from django.conf import settings

logger = logging.getLogger(__name__)

from django.core.mail import EmailMultiAlternatives
from django.utils.html import strip_tags

def send_resend_email(to_email, subject, html_content, template_params=None):
    """
    Expert Unified Email Service.
    Primary: EmailJS REST API.
    Fallback: Standard SMTP / Console.
    """
    # 1. Try EmailJS REST API (Recommended for free tier without domain)
    if settings.EMAILJS_SERVICE_ID and template_params:
        success = send_emailjs_notification(
            settings.EMAILJS_TEMPLATE_ID_CONFIRMATION, 
            template_params
        )
        if success:
            logger.info(f"Email sent via EmailJS to {to_email}")
            return True

    # 2. Try Standard SMTP / Console (Redundancy)
    try:
        from django.core.mail import EmailMultiAlternatives
        from django.utils.html import strip_tags
        text_content = strip_tags(html_content)
        msg = EmailMultiAlternatives(subject, text_content, settings.DEFAULT_FROM_EMAIL, [to_email])
        msg.attach_alternative(html_content, "text/html")
        msg.send()
        logger.info(f"Email sent via Django Backend to {to_email}")
        return True
    except Exception as e:
        logger.error(f"All email methods failed for {to_email}: {e}")
        return False

def send_emailjs_notification(template_id, template_params):
    """
    Sends an email using EmailJS REST API from the backend.
    """
    url = "https://api.emailjs.com/api/v1.0/email/send"
    
    payload = {
        "service_id": settings.EMAILJS_SERVICE_ID,
        "template_id": template_id,
        "user_id": settings.EMAILJS_PUBLIC_KEY,
        "template_params": template_params,
    }
    
    # Include private key if provided
    if settings.EMAILJS_PRIVATE_KEY:
        payload["accessToken"] = settings.EMAILJS_PRIVATE_KEY

    try:
        response = requests.post(url, json=payload)
        if response.status_code == 200:
            logger.info(f"EmailJS notification sent successfully using template {template_id}")
            return True
        elif response.status_code == 403:
            logger.error("EmailJS Error (403): API access from non-browser environments is disabled. Please enable it in your EmailJS Security settings.")
            return False
        else:
            logger.error(f"EmailJS error: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Failed to call EmailJS API: {e}")
        return False
