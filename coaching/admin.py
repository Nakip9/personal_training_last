"""
Django Admin — Coaching Management System (Single-Coach Edition)
The admin IS the coach. Coach profile is a singleton.
"""
from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from unfold.admin import ModelAdmin, TabularInline, StackedInline
from unfold.decorators import display

from .models import (
    Coach, CoachAvailability, CoachingSession, SessionAttendance,
    SessionFeedback, EnhancedMembershipNote, NotificationLog
)


# ── Inlines ────────────────────────────────────────────────────────────────────

class CoachAvailabilityInline(TabularInline):
    model = CoachAvailability
    extra = 1
    fields = ['day_of_week', 'start_time', 'end_time', 'is_active']


class SessionAttendanceInline(StackedInline):
    model = SessionAttendance
    extra = 0
    fields = ['status', 'check_in_time', 'check_out_time', 'notes']


class SessionFeedbackInline(TabularInline):
    model = SessionFeedback
    extra = 0
    readonly_fields = ['author', 'created_at']
    fields = ['author', 'content', 'rating', 'is_coach_feedback', 'created_at']


# ── Coach Profile (singleton) ──────────────────────────────────────────────────

@admin.register(Coach)
class CoachAdmin(ModelAdmin):
    list_display = ['full_name_display', 'specialization', 'is_active', 'created_at']
    search_fields = ['user__first_name', 'user__last_name', 'user__email', 'specialization']
    readonly_fields = ['created_at']
    compressed_fields = True

    fieldsets = (
        ('Profile', {
            'fields': ('user', 'specialization', 'bio'),
            'description': 'There is only one coach in this system — the admin/superuser.',
        }),
        ('Settings', {
            'fields': ('max_daily_sessions', 'is_active'),
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',),
        }),
    )

    @display(description='Coach Name', header=True)
    def full_name_display(self, obj):
        return obj.full_name, obj.specialization

    def has_add_permission(self, request):
        # Only allow creating a coach profile if none exists yet
        return not Coach.objects.exists()


# ── Availability Schedule ──────────────────────────────────────────────────────

@admin.register(CoachAvailability)
class CoachAvailabilityAdmin(ModelAdmin):
    list_display = ['day_of_week', 'start_time', 'end_time', 'is_active']
    list_filter = ['day_of_week', 'is_active']
    ordering = ['day_of_week', 'start_time']
    compressed_fields = True


# ── Coaching Sessions ──────────────────────────────────────────────────────────

@admin.register(CoachingSession)
class CoachingSessionAdmin(ModelAdmin):
    list_display = [
        'get_trainee', 'scheduled_start', 'scheduled_end',
        'status', 'duration_display', 'created_at'
    ]
    list_filter = ['status', 'scheduled_start', 'created_at']
    search_fields = [
        'membership__user__username',
        'membership__user__first_name',
        'membership__user__last_name',
    ]
    readonly_fields = ['created_at', 'updated_at', 'duration_minutes', 'is_past_due']
    list_editable = ['status', 'scheduled_start', 'scheduled_end']
    date_hierarchy = 'scheduled_start'
    inlines = [SessionAttendanceInline, SessionFeedbackInline]
    compressed_fields = True

    fieldsets = (
        ('Session', {
            'fields': ('membership', 'status'),
        }),
        ('Scheduling', {
            'fields': ('scheduled_start', 'scheduled_end', 'actual_start', 'actual_end'),
        }),
        ('Notes & Feedback', {
            'fields': ('session_notes', 'coach_feedback', 'trainee_feedback', 'rating'),
        }),
        ('Computed', {
            'fields': ('duration_minutes', 'is_past_due'),
            'classes': ('collapse',),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('membership__user')

    @display(description='Trainee', header=True)
    def get_trainee(self, obj):
        return obj.membership.user.get_full_name() or obj.membership.user.username, obj.membership.plan.name

    @display(description='Duration')
    def duration_display(self, obj):
        return f"{obj.duration_minutes} min"

    def view_membership_link(self, obj):
        url = reverse('admin:memberships_membership_change', args=[obj.membership.pk])
        return format_html('<a href="{}">View Membership</a>', url)
    view_membership_link.short_description = 'Membership'


# ── Session Attendance ─────────────────────────────────────────────────────────

@admin.register(SessionAttendance)
class SessionAttendanceAdmin(ModelAdmin):
    list_display = ['session_info', 'status', 'check_in_time', 'check_out_time', 'was_late']
    list_filter = ['status']
    readonly_fields = ['was_late', 'minutes_late']
    compressed_fields = True

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('session__membership__user')

    @display(description='Session')
    def session_info(self, obj):
        return f"{obj.session.membership.user.get_full_name() or obj.session.membership.user.username} — {obj.session.scheduled_start.strftime('%Y-%m-%d %H:%M')}"


# ── Session Feedback ───────────────────────────────────────────────────────────

@admin.register(SessionFeedback)
class SessionFeedbackAdmin(ModelAdmin):
    list_display = ['session_info', 'author', 'rating', 'is_coach_feedback', 'created_at']
    list_filter = ['is_coach_feedback', 'rating', 'created_at']
    readonly_fields = ['created_at']
    compressed_fields = True

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('session__membership__user', 'author')

    @display(description='Session')
    def session_info(self, obj):
        return f"{obj.session.membership.user.get_full_name() or obj.session.membership.user.username} — {obj.session.scheduled_start.strftime('%Y-%m-%d %H:%M')}"


# ── Enhanced Notes ─────────────────────────────────────────────────────────────

@admin.register(EnhancedMembershipNote)
class EnhancedMembershipNoteAdmin(ModelAdmin):
    list_display = ['membership_info', 'author', 'is_pinned', 'is_reply', 'created_at']
    list_filter = ['is_pinned', 'created_at']
    search_fields = ['membership__user__first_name', 'membership__user__last_name', 'content']
    readonly_fields = ['created_at', 'updated_at', 'is_coach_note']
    compressed_fields = True

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('membership__user', 'author')

    @display(description='Membership')
    def membership_info(self, obj):
        return f"{obj.membership.user.get_full_name() or obj.membership.user.username} — {obj.membership.plan.name}"

    @display(description='Reply', boolean=True)
    def is_reply(self, obj):
        return obj.parent_note is not None


# ── Notification Log ───────────────────────────────────────────────────────────

@admin.register(NotificationLog)
class NotificationLogAdmin(ModelAdmin):
    list_display = ['user', 'notification_type', 'title', 'email_sent', 'is_read_display', 'created_at']
    list_filter = ['notification_type', 'email_sent', 'created_at']
    search_fields = ['user__first_name', 'user__last_name', 'user__email', 'title']
    readonly_fields = ['created_at', 'is_read_display']
    compressed_fields = True

    fieldsets = (
        ('Notification', {
            'fields': ('user', 'notification_type', 'title', 'message'),
        }),
        ('Delivery', {
            'fields': ('email_sent', 'read_at', 'is_read_display'),
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',),
        }),
    )

    @display(boolean=True, description='Read')
    def is_read_display(self, obj):
        return obj.read_at is not None

    actions = ['mark_as_read']

    @admin.action(description='Mark selected notifications as read')
    def mark_as_read(self, request, queryset):
        updated = 0
        for n in queryset:
            if not n.read_at:
                n.mark_as_read()
                updated += 1
        self.message_user(request, f'{updated} notification(s) marked as read.')
