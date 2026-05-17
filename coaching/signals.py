"""
Django signals for the Coaching Management System — Single-Coach Edition
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone
from django.contrib.auth import get_user_model

from payments.models import Payment
from .models import CoachingSession, NotificationLog, Coach
from .payment_automation import PaymentAutomationService, SessionNotificationService

User = get_user_model()


@receiver(post_save, sender=User)
def create_coach_for_superuser(sender, instance, created, **kwargs):
    """Ensure the first superuser becomes the coach."""
    if instance.is_superuser:
        if not Coach.objects.exists():
            Coach.objects.create(
                user=instance,
                specialization="Lead Coach & Administrator",
                bio="Primary system administrator and lead coach."
            )
        else:
            coach = Coach.objects.first()
            if coach.user != instance and not coach.user.is_active:
                # If existing coach is inactive, swap to new superuser
                coach.user = instance
                coach.save()

    # If user is in Moderator group, ensure they have staff access
    if instance.groups.filter(name='Moderator').exists() and not instance.is_staff:
        User.objects.filter(pk=instance.pk).update(is_staff=True)


@receiver(post_save, sender=Payment)
def handle_payment_success(sender, instance, created, **kwargs):
    """Trigger automation workflows when a payment succeeds."""
    if instance.status == 'succeeded' and not created:
        PaymentAutomationService.process_successful_payment(instance.id)


@receiver(post_save, sender=CoachingSession)
def handle_session_created(sender, instance, created, **kwargs):
    """Send notification when a new session is scheduled."""
    if created and instance.status == 'scheduled':
        SessionNotificationService.send_session_scheduled_notification(instance)


@receiver(pre_save, sender=CoachingSession)
def handle_session_status_change(sender, instance, **kwargs):
    """Queue notifications for status changes before saving."""
    if not instance.pk:
        return

    try:
        old = CoachingSession.objects.get(pk=instance.pk)

        if old.status != 'cancelled' and instance.status == 'cancelled':
            def _send_cancel():
                SessionNotificationService.send_session_cancelled_notification(
                    instance,
                    reason=getattr(instance, '_cancellation_reason', '')
                )
            instance._send_cancellation_notification = _send_cancel

        if (old.scheduled_start != instance.scheduled_start or
                old.scheduled_end != instance.scheduled_end):
            def _send_reschedule():
                NotificationLog.objects.create(
                    user=instance.membership.user,
                    notification_type='session_rescheduled',
                    title='Session Rescheduled',
                    message=(
                        f'Your session has been rescheduled to '
                        f'{instance.scheduled_start.strftime("%Y-%m-%d at %H:%M")}.'
                    )
                )
            instance._send_reschedule_notification = _send_reschedule

    except CoachingSession.DoesNotExist:
        pass


@receiver(post_save, sender=CoachingSession)
def handle_session_post_save_notifications(sender, instance, created, **kwargs):
    """Fire queued notifications after save."""
    if hasattr(instance, '_send_cancellation_notification'):
        instance._send_cancellation_notification()
        delattr(instance, '_send_cancellation_notification')

    if hasattr(instance, '_send_reschedule_notification'):
        instance._send_reschedule_notification()
        delattr(instance, '_send_reschedule_notification')

    if not created and instance.status == 'completed':
        NotificationLog.objects.get_or_create(
            user=instance.membership.user,
            notification_type='feedback_request',
            defaults={
                'title': 'How was your session?',
                'message': 'Please share your feedback about your recent training session.',
                'email_sent': False,
            }
        )
