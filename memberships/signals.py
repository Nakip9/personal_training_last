import os
import requests
import logging
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)

from coaching.payment_automation import PaymentAutomationService

@receiver(post_save, sender="payments.Payment")
def handle_payment_succeeded(sender, instance, **kwargs):
    """Activate membership and call EmailJS when a payment succeeds."""
    if instance.status != "succeeded":
        return

    PaymentAutomationService.process_successful_payment(instance.id)
