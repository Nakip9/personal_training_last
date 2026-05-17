from __future__ import annotations

import json
import stripe
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

from .models import Payment, PaymentRequest
from .forms import MockPaymentForm
from coaching.payment_automation import handle_stripe_webhook, PaymentAutomationService
from coaching.email_service import send_resend_email
from django.utils import timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.urls import reverse

@login_required
def request_history(request):
    requests = PaymentRequest.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "payments/request_history.html", {"requests": requests})

@login_required
def checkout(request, payment_id):
    payment = get_object_or_404(Payment, id=payment_id, user=request.user)
    
    if payment.status == "succeeded":
        messages.info(request, "This payment has already been successfully processed.")
        return redirect("memberships:membership_detail", pk=payment.membership.pk)
    
    if payment.status != "created":
        messages.error(request, f"This payment cannot be processed (Current status: {payment.status}).")
        return redirect("memberships:my_memberships")

    form = MockPaymentForm()
    return render(request, "payments/checkout.html", {"payment": payment, "form": form})

@login_required
def process_mock_payment(request, payment_id):
    payment = get_object_or_404(Payment, id=payment_id, user=request.user)
    
    if payment.status == "succeeded":
        messages.info(request, "This payment has already been successfully processed.")
        return redirect("memberships:membership_detail", pk=payment.membership.pk)
    
    if payment.status != "created":
        messages.error(request, f"This payment cannot be processed (Current status: {payment.status}).")
        return redirect("memberships:my_memberships")

    if request.method == "POST":
        form = MockPaymentForm(request.POST)
        if form.is_valid():
            # Mock payment success
            payment.status = "succeeded"
            payment.save()  # This triggers the signal
            
            # Explicitly call the automation service to ensure email is sent immediately
            # and to handle any potential signal delays/failures.
            PaymentAutomationService.process_successful_payment(payment.id)
            
            messages.success(request, "Payment successful! Your membership is now active and a confirmation email has been sent.")
            return redirect("memberships:membership_detail", pk=payment.membership.pk)
    else:
        return redirect("payments:checkout", payment_id=payment_id)

    return render(request, "payments/checkout.html", {"payment": payment, "form": form})

@csrf_exempt
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    endpoint_secret = settings.STRIPE_WEBHOOK_SECRET

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, endpoint_secret
        )
    except ValueError as e:
        # Invalid payload
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError as e:
        # Invalid signature
        return HttpResponse(status=400)

    handle_stripe_webhook(event)

    return HttpResponse(status=200)
