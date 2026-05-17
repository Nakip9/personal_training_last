from django.contrib import admin
from unfold.admin import ModelAdmin
from unfold.decorators import display

from .models import Payment, PaymentRequest


@admin.register(Payment)
class PaymentAdmin(ModelAdmin):
    list_display = ("user", "plan", "amount", "colored_status", "stripe_payment_intent", "created_at")
    list_filter = ("status", "plan")
    search_fields = ("user__username", "plan__name", "stripe_payment_intent")
    actions = ["mark_as_succeeded"]
    compressed_fields = True

    @admin.action(description="Mark selected payments as Succeeded (Manual)")
    def mark_as_succeeded(self, request, queryset):
        from django.contrib import messages
        updated = 0
        for payment in queryset:
            if payment.status != 'succeeded':
                payment.status = 'succeeded'
                payment.save()  # This will trigger the post_save signal in coaching/signals.py
                updated += 1
        self.message_user(request, f"{updated} payment(s) marked as succeeded.", messages.SUCCESS)

    @display(description="Status", label=True)
    def colored_status(self, obj):
        colors = {
            "succeeded": "success",
            "pending": "warning",
            "failed": "danger",
            "created": "info",
        }
        return obj.get_status_display(), colors.get(obj.status, "neutral")


@admin.register(PaymentRequest)
class PaymentRequestAdmin(ModelAdmin):
    list_display = ("user", "plan", "phone_number", "colored_status", "created_at")
    list_filter = ("status", "plan")
    search_fields = ("phone_number", "plan__name", "user__username")
    actions = ["mark_as_contacted", "approve_and_create_payment", "approve_and_mark_as_paid"]
    compressed_fields = True

    @display(description="Status", label=True)
    def colored_status(self, obj):
        colors = {
            "pending": "warning",
            "contacted": "success",
        }
        return obj.get_status_display(), colors.get(obj.status, "neutral")

    @admin.action(description="Approve and Mark as PAID (One-click)")
    def approve_and_mark_as_paid(self, request, queryset):
        from .models import Payment
        from memberships.models import Membership
        from django.contrib import messages
        
        count = 0
        for req in queryset:
            if req.status == 'pending':
                # Find or create membership
                membership = Membership.objects.filter(
                    user=req.user, 
                    plan=req.plan, 
                    status='pending'
                ).first()
                
                if not membership:
                    membership = Membership.objects.create(
                        user=req.user,
                        plan=req.plan,
                        status='pending'
                    )
                
                # Create Succeeded Payment
                Payment.objects.create(
                    user=req.user,
                    plan=req.plan,
                    membership=membership,
                    amount=req.plan.price,
                    status='succeeded'  # Mark as paid immediately
                )
                req.status = 'contacted'
                req.save()
                count += 1
        
        self.message_user(request, f"{count} requests approved and marked as PAID.", messages.SUCCESS)

    @admin.action(description="Mark selected requests as contacted")
    def mark_as_contacted(self, request, queryset):
        from django.contrib import messages

        updated = queryset.exclude(status="contacted").update(status="contacted")
        self.message_user(request, f"{updated} payment request(s) marked as contacted.", messages.SUCCESS)

    @admin.action(description="Approve and Create Payment")
    def approve_and_create_payment(self, request, queryset):
        from .models import Payment
        from memberships.models import Membership
        from django.contrib import messages
        
        count = 0
        for req in queryset:
            if req.status == 'pending':
                # Find or create membership
                membership = Membership.objects.filter(
                    user=req.user, 
                    plan=req.plan, 
                    status='pending'
                ).first()
                
                if not membership:
                    membership = Membership.objects.create(
                        user=req.user,
                        plan=req.plan,
                        status='pending'
                    )
                
                # Create Payment
                Payment.objects.create(
                    user=req.user,
                    plan=req.plan,
                    membership=membership,
                    amount=req.plan.price,
                    status='created'
                )
                req.status = 'contacted'
                req.save()
                count += 1
        
        self.message_user(request, f"{count} payment requests approved and payments created.", messages.SUCCESS)
