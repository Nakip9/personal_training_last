"""
Payment automation system — Single-Coach Edition
Handles post-payment triggers and session notifications.
"""
import logging
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
from django.db import transaction

from memberships.models import Membership
from payments.models import Payment
from .models import NotificationLog
from .email_service import send_emailjs_notification, send_resend_email

logger = logging.getLogger(__name__)


SITE_NAME = getattr(settings, 'SITE_NAME', 'Coach Jafri PT')


class PaymentAutomationService:

    @staticmethod
    def process_successful_payment(payment_id, **kwargs):
        try:
            with transaction.atomic():
                payment = Payment.objects.select_related('user', 'plan', 'membership').get(id=payment_id)

                if payment.status != 'succeeded':
                    logger.warning(f"Payment {payment_id} is not in succeeded status")
                    return False

                membership = payment.membership
                
                # Activation logic
                membership.status = 'active'
                
                # Check if this payment was already processed for this specific membership
                # to prevent duplicate emails from multiple triggers (Signal + View).
                # We use a simple check: if it's already active, we still want to ensure
                # the email is sent if this is the first successful payment attempt.
                
                # Set end date if not already set (for new activations)
                if not membership.end_date:
                    membership.end_date = timezone.now() + timezone.timedelta(days=payment.plan.duration_days)
                
                # Check for existing notification to avoid duplicate emails
                already_sent = NotificationLog.objects.filter(
                    user=payment.user,
                    notification_type='payment_success',
                    message__icontains=payment.plan.name
                ).exists()

                membership.save(update_fields=['status', 'end_date'])

                user = payment.user
                
                if not already_sent:
                    # Log and send
                    logger.info(f"Finalizing payment {payment_id}: Sending confirmation to {user.email}")
                    PaymentAutomationService._send_confirmation_email(payment)
                    PaymentAutomationService._create_payment_notification(payment)
                    PaymentAutomationService._schedule_follow_up_notifications(payment)
                else:
                    logger.info(f"Email already sent for payment {payment_id}, skipping duplicate.")

                logger.info(f"Processed payment automation for payment {payment_id}")
                return True

        except Payment.DoesNotExist:
            logger.error(f"Payment {payment_id} not found")
            return False
        except Exception as e:
            logger.error(f"Error processing payment automation for {payment_id}: {e}")
            return False

    @staticmethod
    def _send_confirmation_email(payment):
        try:
            membership = payment.membership
            user = payment.user
            
            # Prepare data for EmailJS and HTML
            template_params = {
                'to_email': user.email,
                'user_name': user.get_full_name() or user.username,
                'name': user.get_full_name() or user.username, # For "From Name" in template
                'email': user.email, # For "Reply To" in template
                'title': f"Payment Receipt: {payment.plan.name}", # For the Subject line
                'plan_name': payment.plan.name,
                'amount': f"{payment.currency.upper()} {payment.amount}",
                'start_date': membership.start_date.strftime("%B %d, %Y"),
                'end_date': membership.end_date.strftime("%B %d, %Y") if membership.end_date else "TBD",
            }
            
            subject = f"Payment Confirmation — {payment.plan.name} Membership"
            html_content = f"<h1>Thank you, {template_params['user_name']}!</h1><p>Your payment for {template_params['plan_name']} was successful.</p>"
            
            # This will now prioritize EmailJS
            logger.info(f"Attempting EmailJS send to {user.email}...")
            success = send_resend_email(user.email, subject, html_content, template_params=template_params)
            
            if success:
                logger.info(f"Email successfully dispatched for payment {payment.id}")
            else:
                logger.error(f"Email dispatch FAILED for payment {payment.id}")
                
        except Exception as e:
            logger.error(f"Critical error in _send_confirmation_email for payment {payment.id}: {e}")

    @staticmethod
    def _create_payment_notification(payment):
        try:
            NotificationLog.objects.create(
                user=payment.user,
                notification_type='payment_success',
                title='Payment Received',
                message=(
                    f'Your payment of {payment.currency.upper()} {payment.amount} '
                    f'for {payment.plan.name} has been processed. Your membership is now active.'
                ),
                email_sent=True,
            )
        except Exception as e:
            logger.error(f"Failed to create payment notification for payment {payment.id}: {e}")

    @staticmethod
    def _schedule_follow_up_notifications(payment):
        try:
            membership = payment.membership
            if membership.end_date:
                expiry_reminder_date = membership.end_date - timezone.timedelta(days=7)
                if expiry_reminder_date > timezone.now():
                    NotificationLog.objects.create(
                        user=payment.user,
                        notification_type='membership_expiring',
                        title='Membership Expiring Soon',
                        message=(
                            f'Your {payment.plan.name} membership will expire on '
                            f'{membership.end_date.strftime("%Y-%m-%d")}. '
                            f'Renew now to continue your training.'
                        ),
                        email_sent=False,
                    )
            NotificationLog.objects.create(
                user=payment.user,
                notification_type='feedback_request',
                title='How was your first session?',
                message='We hope you enjoyed your first training session! Please share your feedback.',
                email_sent=False,
            )
        except Exception as e:
            logger.error(f"Failed to schedule follow-up notifications for payment {payment.id}: {e}")


class SessionNotificationService:

    @staticmethod
    def send_session_scheduled_notification(session):
        try:
            user = session.membership.user
            
            # Use EmailJS if configured
            if settings.EMAILJS_SERVICE_ID and settings.EMAILJS_TEMPLATE_ID_SESSION:
                template_params = {
                    'to_email': user.email,
                    'email': user.email,  # For Reply-To field
                    'user_name': user.get_full_name() or user.username,
                    'scheduled_time': session.scheduled_start.strftime("%Y-%m-%d at %I:%M %p"),
                    'site_name': SITE_NAME,
                }
                success = send_emailjs_notification(
                    settings.EMAILJS_TEMPLATE_ID_SESSION, 
                    template_params
                )
                if success:
                    # Log and return
                    NotificationLog.objects.create(
                        user=user,
                        notification_type='session_scheduled',
                        title='Session Scheduled',
                        message=f'Your training session has been scheduled for {session.scheduled_start.strftime("%Y-%m-%d at %H:%M")}.',
                        email_sent=True,
                    )
                    return

            context = {
                'user': user,
                'session': session,
                'membership': session.membership,
                'site_name': SITE_NAME,
            }
            subject = f"Session Scheduled — {session.scheduled_start.strftime('%Y-%m-%d %H:%M')}"
            try:
                html_message = render_to_string('coaching/emails/session_scheduled.html', context)
                plain_message = render_to_string('coaching/emails/session_scheduled.txt', context)
                send_mail(
                    subject=subject,
                    message=plain_message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    html_message=html_message,
                    fail_silently=False,
                )
            except Exception:
                # Template may not exist yet — fall back to plain text
                send_mail(
                    subject=subject,
                    message=(
                        f'Hello {user.get_full_name() or user.username},\n\n'
                        f'Your training session has been scheduled for '
                        f'{session.scheduled_start.strftime("%Y-%m-%d at %H:%M")}.\n\n'
                        f'See you then!\n{SITE_NAME}'
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=True,
                )

            NotificationLog.objects.create(
                user=user,
                notification_type='session_scheduled',
                title='Session Scheduled',
                message=f'Your training session has been scheduled for {session.scheduled_start.strftime("%Y-%m-%d at %H:%M")}.',
                email_sent=True,
            )
            logger.info(f"Session scheduled notification sent for session {session.id}")
        except Exception as e:
            logger.error(f"Failed to send session scheduled notification for session {session.id}: {e}")

    @staticmethod
    def send_session_reminder(session):
        try:
            user = session.membership.user
            subject = "Session Reminder — Starting in 1 hour"
            send_mail(
                subject=subject,
                message=(
                    f'Hello {user.get_full_name() or user.username},\n\n'
                    f'Your training session starts in 1 hour at '
                    f'{session.scheduled_start.strftime("%H:%M")}.\n\n'
                    f'{SITE_NAME}'
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
            NotificationLog.objects.create(
                user=user,
                notification_type='session_reminder',
                title='Session Reminder',
                message=f'Your training session starts in 1 hour at {session.scheduled_start.strftime("%H:%M")}.',
                email_sent=True,
            )
            logger.info(f"Session reminder sent for session {session.id}")
        except Exception as e:
            logger.error(f"Failed to send session reminder for session {session.id}: {e}")

    @staticmethod
    def send_session_cancelled_notification(session, reason=""):
        try:
            user = session.membership.user
            message = f'Your training session scheduled for {session.scheduled_start.strftime("%Y-%m-%d at %H:%M")} has been cancelled.'
            if reason:
                message += f' Reason: {reason}'

            send_mail(
                subject=f"Session Cancelled — {session.scheduled_start.strftime('%Y-%m-%d %H:%M')}",
                message=f'Hello {user.get_full_name() or user.username},\n\n{message}\n\n{SITE_NAME}',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
            NotificationLog.objects.create(
                user=user,
                notification_type='session_cancelled',
                title='Session Cancelled',
                message=message,
                email_sent=True,
            )
            logger.info(f"Session cancelled notification sent for session {session.id}")
        except Exception as e:
            logger.error(f"Failed to send session cancelled notification for session {session.id}: {e}")


def handle_stripe_webhook(event):
    """Handle Stripe webhook events."""
    try:
        if event['type'] == 'payment_intent.succeeded':
            payment_intent_id = event['data']['object']['id']
            try:
                payment = Payment.objects.get(stripe_payment_intent=payment_intent_id)
                payment.status = 'succeeded'
                payment.save(update_fields=['status'])
                PaymentAutomationService.process_successful_payment(payment.id)
                logger.info(f"Processed successful payment webhook for payment {payment.id}")
            except Payment.DoesNotExist:
                logger.warning(f"Payment not found for Stripe intent {payment_intent_id}")

        elif event['type'] == 'payment_intent.payment_failed':
            payment_intent_id = event['data']['object']['id']
            try:
                payment = Payment.objects.get(stripe_payment_intent=payment_intent_id)
                payment.status = 'failed'
                payment.save(update_fields=['status'])
                NotificationLog.objects.create(
                    user=payment.user,
                    notification_type='payment_failed',
                    title='Payment Failed',
                    message=f'Your payment for {payment.plan.name} could not be processed. Please try again or contact support.',
                    email_sent=False,
                )
                logger.info(f"Processed failed payment webhook for payment {payment.id}")
            except Payment.DoesNotExist:
                logger.warning(f"Payment not found for Stripe intent {payment_intent_id}")

    except Exception as e:
        logger.error(f"Error processing Stripe webhook: {e}")
        raise
