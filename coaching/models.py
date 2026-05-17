"""
Coaching Management System Models — Single-Coach Edition
The admin/superuser IS the coach. No multi-coach complexity.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from memberships.models import Membership, MembershipPlan


class Coach(models.Model):
    """
    Single coach profile — always the admin/superuser.
    There is exactly one Coach record in the system.
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='coach_profile'
    )
    specialization = models.CharField(max_length=200, blank=True)
    bio = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    max_daily_sessions = models.PositiveIntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if not self.pk and Coach.objects.exists():
            raise ValidationError("There can only be one coach profile in the system.")
        if not self.user.is_superuser:
            raise ValidationError("The coach must be a superuser (Admin).")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = 'Coach Profile'
        verbose_name_plural = 'Coach Profile'

    def __str__(self):
        return f"Coach {self.user.get_full_name() or self.user.username}"

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username

    @classmethod
    def get_solo(cls):
        """Return the single Coach instance, or None if not yet created."""
        return cls.objects.select_related('user').first()

    def get_availability_for_date(self, date):
        """Get availability slots for a specific day of the week."""
        day_name = date.strftime('%A').lower()
        return CoachAvailability.objects.filter(
            day_of_week=day_name,
            is_active=True
        )

    def is_available_at(self, start_time, end_time):
        """Check if the coach is free during the given time window."""
        day_name = start_time.strftime('%A').lower()
        has_slot = CoachAvailability.objects.filter(
            day_of_week=day_name,
            is_active=True,
            start_time__lte=start_time.time(),
            end_time__gte=end_time.time()
        ).exists()

        if not has_slot:
            return False

        # Check for conflicting sessions
        return not CoachingSession.objects.filter(
            status__in=['scheduled', 'in_progress'],
            scheduled_start__lt=end_time,
            scheduled_end__gt=start_time
        ).exists()


class CoachAvailability(models.Model):
    """
    The coach's weekly availability schedule.
    No FK to Coach — there is only one coach.
    """
    DAYS_OF_WEEK = [
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday'),
    ]

    day_of_week = models.CharField(max_length=10, choices=DAYS_OF_WEEK)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['day_of_week', 'start_time']
        unique_together = ['day_of_week', 'start_time', 'end_time']
        verbose_name = 'Availability Slot'
        verbose_name_plural = 'Availability Schedule'

    def __str__(self):
        return f"{self.get_day_of_week_display()} {self.start_time}–{self.end_time}"

    def clean(self):
        if self.start_time >= self.end_time:
            raise ValidationError("Start time must be before end time.")


class CoachingSession(models.Model):
    """
    Individual coaching sessions between the coach and a trainee.
    No coach FK — there is only one coach (the admin).
    """
    STATUS_CHOICES = [
        ('scheduled', 'Scheduled'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('no_show', 'No Show'),
        ('rescheduled', 'Rescheduled'),
    ]

    membership = models.ForeignKey(
        Membership,
        on_delete=models.CASCADE,
        related_name='coaching_sessions'
    )
    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField()
    actual_start = models.DateTimeField(blank=True, null=True)
    actual_end = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled')
    session_notes = models.TextField(blank=True, help_text="Session plan and objectives")
    coach_feedback = models.TextField(blank=True, help_text="Post-session feedback from coach")
    trainee_feedback = models.TextField(blank=True, help_text="Feedback from trainee")
    rating = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Session rating 1–5"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-scheduled_start']

    def __str__(self):
        trainee = self.membership.user.get_full_name() or self.membership.user.username
        date_str = self.scheduled_start.strftime('%Y-%m-%d %H:%M') if self.scheduled_start else "Unscheduled"
        return f"Session: {trainee} on {date_str}"

    @property
    def duration_minutes(self):
        if self.actual_start and self.actual_end:
            return int((self.actual_end - self.actual_start).total_seconds() / 60)
        if self.scheduled_start and self.scheduled_end:
            return int((self.scheduled_end - self.scheduled_start).total_seconds() / 60)
        return 0

    @property
    def is_past_due(self):
        return self.scheduled_end and timezone.now() > self.scheduled_end

    def clean(self):
        if self.scheduled_start and self.scheduled_end:
            if self.scheduled_start >= self.scheduled_end:
                raise ValidationError("Session start time must be before end time.")

            # Check for overlapping sessions (excluding self on update)
            overlapping = CoachingSession.objects.filter(
                status__in=['scheduled', 'confirmed', 'in_progress'],
                scheduled_start__lt=self.scheduled_end,
                scheduled_end__gt=self.scheduled_start
            ).exclude(pk=self.pk)

            if overlapping.exists():
                conflict = overlapping.first()
                raise ValidationError(
                    f"Schedule conflict: there is already a session from "
                    f"{conflict.scheduled_start.strftime('%H:%M')} to "
                    f"{conflict.scheduled_end.strftime('%H:%M')} "
                    f"with {conflict.membership.user.get_full_name() or conflict.membership.user.username}."
                )

    def check_in(self):
        self.actual_start = timezone.now()
        self.status = 'in_progress'
        self.save(update_fields=['actual_start', 'status'])

    def check_out(self):
        self.actual_end = timezone.now()
        self.status = 'completed'
        self.save(update_fields=['actual_end', 'status'])

    def save(self, *args, **kwargs):
        # Enforce expert validation on every save unless it's a partial update
        if not kwargs.get('update_fields'):
            self.full_clean()
        super().save(*args, **kwargs)

    def cancel(self, reason=""):
        self.status = 'cancelled'
        if reason:
            self.session_notes = f"Cancelled: {reason}"
        self.save(update_fields=['status', 'session_notes'])

    def reschedule(self, new_start, new_end):
        # Validate via a temporary instance
        tmp = CoachingSession(
            membership=self.membership,
            scheduled_start=new_start,
            scheduled_end=new_end
        )
        tmp.clean()
        self.scheduled_start = new_start
        self.scheduled_end = new_end
        self.status = 'scheduled'
        self.save(update_fields=['scheduled_start', 'scheduled_end', 'status'])


class SessionAttendance(models.Model):
    """
    Track session attendance and check-in/out times
    """
    ATTENDANCE_STATUS = [
        ('present', 'Present'),
        ('late', 'Late'),
        ('absent', 'Absent'),
        ('excused', 'Excused'),
    ]
    
    session = models.OneToOneField(
        CoachingSession,
        on_delete=models.CASCADE,
        related_name='attendance'
    )
    status = models.CharField(max_length=10, choices=ATTENDANCE_STATUS, default='present')
    check_in_time = models.DateTimeField(blank=True, null=True)
    check_out_time = models.DateTimeField(blank=True, null=True)
    notes = models.TextField(blank=True)
    
    def __str__(self):
        return f"Attendance: {self.session} - {self.get_status_display()}"
    
    @property
    def was_late(self):
        """Check if trainee was late"""
        if self.check_in_time and self.session.scheduled_start:
            return self.check_in_time > self.session.scheduled_start
        return False
    
    @property
    def minutes_late(self):
        """Calculate how many minutes late the trainee was"""
        if self.was_late:
            return int((self.check_in_time - self.session.scheduled_start).total_seconds() / 60)
        return 0


class SessionFeedback(models.Model):
    """
    Bi-directional feedback system for sessions
    """
    session = models.ForeignKey(
        CoachingSession,
        on_delete=models.CASCADE,
        related_name='feedback_entries'
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    content = models.TextField()
    rating = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Rating from 1-5"
    )
    is_coach_feedback = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        feedback_type = "Coach" if self.is_coach_feedback else "Trainee"
        return f"{feedback_type} feedback for {self.session}"


# Enhanced MembershipNote model (extends existing)
class EnhancedMembershipNote(models.Model):
    """
    Enhanced note system with threading and pinning capabilities
    """
    membership = models.ForeignKey(
        Membership,
        on_delete=models.CASCADE,
        related_name='enhanced_notes'
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    content = models.TextField()
    is_pinned = models.BooleanField(default=False, help_text="Pinned notes appear at the top")
    parent_note = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='replies'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-is_pinned', '-created_at']
    
    def __str__(self):
        note_type = "Pinned Note" if self.is_pinned else "Note"
        if self.parent_note:
            note_type = "Reply"
        return f"{note_type} by {self.author} on {self.membership}"
    
    @property
    def is_coach_note(self):
        """Check if note was written by a coach"""
        return self.author.is_staff or hasattr(self.author, 'coach_profile')
    
    def pin(self):
        """Pin this note"""
        self.is_pinned = True
        self.save(update_fields=['is_pinned'])
    
    def unpin(self):
        """Unpin this note"""
        self.is_pinned = False
        self.save(update_fields=['is_pinned'])


class NotificationLog(models.Model):
    """
    Track all notifications sent to users
    """
    NOTIFICATION_TYPES = [
        ('payment_success', 'Payment Success'),
        ('payment_failed', 'Payment Failed'),
        ('session_scheduled', 'Session Scheduled'),
        ('session_reminder', 'Session Reminder'),
        ('session_cancelled', 'Session Cancelled'),
        ('session_rescheduled', 'Session Rescheduled'),
        ('membership_expiring', 'Membership Expiring'),
        ('feedback_request', 'Feedback Request'),
    ]
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    email_sent = models.BooleanField(default=False)
    read_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_notification_type_display()} for {self.user}"
    
    def mark_as_read(self):
        """Mark notification as read"""
        if not self.read_at:
            self.read_at = timezone.now()
            self.save(update_fields=['read_at'])