from django.contrib import admin
from django.core.exceptions import ValidationError
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import display

from .models import Membership, MembershipBenefit, MembershipNote, MembershipPlan


class MembershipBenefitInline(TabularInline):
    model = MembershipBenefit
    extra = 1


@admin.register(MembershipPlan)
class MembershipPlanAdmin(ModelAdmin):
    list_display = ("name", "price", "duration_days", "billing_cycle", "is_active", "featured")
    list_filter = ("is_active", "featured", "billing_cycle")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [MembershipBenefitInline]
    compressed_fields = True


@admin.register(Membership)
class MembershipAdmin(ModelAdmin):
    list_display = (
        "user",
        "plan",
        "status",
        "scheduled_time",
        "time_slot_display",
        "membership_progress",
        "days_left_display",
        "start_date",
        "end_date",
    )
    list_filter = ("status", "plan")
    search_fields = ("user__username", "user__first_name", "user__last_name", "plan__name")
    readonly_fields = ("end_date", "days_left_display", "time_slot_display", "postponed_remaining_days")
    list_editable = ("status", "scheduled_time")
    actions = ["activate_membership", "postpone_membership", "resume_membership", "cancel_membership"]
    ordering = ("-start_date",)
    compressed_fields = True

    @admin.action(description="Expert: Activate Selected (Process Start)")
    def activate_membership(self, request, queryset):
        from django.contrib import messages
        count = 0
        for m in queryset:
            if m.status == 'pending':
                m.status = 'active'
                m.save()
                count += 1
        self.message_user(request, f"{count} memberships activated.", messages.SUCCESS)

    @admin.action(description="Expert: Postpone Selected (Freeze Time)")
    def postpone_membership(self, request, queryset):
        from django.contrib import messages
        count = 0
        for m in queryset:
            try:
                m.postpone()
                count += 1
            except ValidationError as e:
                self.message_user(request, f"Error for {m}: {e.message}", messages.ERROR)
        self.message_user(request, f"{count} memberships postponed.", messages.SUCCESS)

    @admin.action(description="Expert: Resume Selected (Restore Time)")
    def resume_membership(self, request, queryset):
        from django.contrib import messages
        count = 0
        for m in queryset:
            try:
                m.resume()
                count += 1
            except ValidationError as e:
                self.message_user(request, f"Error for {m}: {e.message}", messages.ERROR)
        self.message_user(request, f"{count} memberships resumed.", messages.SUCCESS)

    @admin.action(description="Expert: Cancel Selected (End Plan)")
    def cancel_membership(self, request, queryset):
        from django.contrib import messages
        count = 0
        for m in queryset:
            m.cancel()
            count += 1
        self.message_user(request, f"{count} memberships canceled.", messages.SUCCESS)

    fieldsets = (
        (
            "Trainee & Plan",
            {
                "fields": ("user", "plan", "status"),
                "description": (
                    "⚠️ Status transitions: Pending → Active (via payment). "
                    "Active → Postponed or Canceled. "
                    "Postponed → Active (re-assigns a new scheduled_time first)."
                ),
            },
        ),
        (
            "Dates",
            {
                "fields": ("start_date", "end_date", "days_left_display"),
            },
        ),
        (
            "Session Scheduling",
            {
                "fields": ("scheduled_time", "duration_minutes", "time_slot_display"),
                "description": (
                    "Set the daily session start time. "
                    "The system will prevent double-booking against other Active memberships."
                ),
            },
        ),
        (
            "Postpone State",
            {
                "fields": ("postponed_remaining_days",),
                "classes": ("collapse",),
                "description": "Automatically populated when a membership is postponed.",
            },
        ),
        (
            "Coach Communication",
            {
                "fields": ("coach_notes",),
                "description": "Permanent sticky instructions shown at the top of the trainee's dashboard.",
            },
        ),
    )

    # ------------------------------------------------------------------
    # Custom display columns
    # ------------------------------------------------------------------

    @display(description="Session Window")
    def time_slot_display(self, obj):
        if obj.status == "postponed":
            return "Hidden (postponed)"
        slot = obj.time_slot
        if slot == "Not Scheduled":
            return "Not Scheduled"
        return slot

    @display(description="Progress")
    def membership_progress(self, obj):
        if obj.status == "active":
            total_days = obj.plan.duration_days
            left_days = obj.days_left
            if total_days > 0:
                percentage = int((left_days / total_days) * 100)
                # Visual bar using characters
                filled = int(percentage / 10)
                bar = "█" * filled + "░" * (10 - filled)
                return f"{bar} {percentage}%"
        return "—"

    @display(description="Days Left", label=True)
    def days_left_display(self, obj):
        days = obj.days_left
        if obj.status == "postponed":
            return f"⏸ {days} days", "info"
        if obj.status == "active":
            color = "success" if days > 7 else "danger"
            return f"▶ {days} days", color
        return "—", "neutral"

    # ------------------------------------------------------------------
    # Enforce full_clean() on every admin save so clean() runs
    # ------------------------------------------------------------------

    def save_model(self, request, obj, form, change):
        try:
            obj.full_clean()
        except ValidationError as e:
            # Re-raise so Django admin shows the error inline
            from django.contrib.admin.utils import flatten_fieldsets
            from django.core.exceptions import ValidationError as VE
            raise VE(e.messages)
        super().save_model(request, obj, form, change)

    # ------------------------------------------------------------------
    # Status transition guard
    # ------------------------------------------------------------------

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if obj is not None:
            status_field = form.base_fields.get("status")
            if status_field:
                current = obj.status
                # Define allowed transitions
                allowed = {
                    "pending": ["pending", "active", "canceled"],
                    "active": ["active", "postponed", "canceled", "expired"],
                    "postponed": ["postponed", "active", "canceled"],
                    "canceled": ["canceled"],
                    "expired": ["expired"],
                }
                valid_statuses = allowed.get(current, [s for s, _ in Membership.STATUS_CHOICES])
                status_field.choices = [
                    (value, label)
                    for value, label in Membership.STATUS_CHOICES
                    if value in valid_statuses
                ]
        return form


@admin.register(MembershipNote)
class MembershipNoteAdmin(ModelAdmin):
    list_display = ("membership", "author", "short_content", "created_at")
    list_filter = ("author", "created_at")
    search_fields = ("content", "membership__user__username")
    readonly_fields = ("created_at",)
    compressed_fields = True

    @display(description="Content")
    def short_content(self, obj):
        return obj.content[:80] + ("…" if len(obj.content) > 80 else "")
