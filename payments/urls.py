from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("history/", views.request_history, name="history"),
    path("checkout/<int:payment_id>/", views.checkout, name="checkout"),
    path("process/<int:payment_id>/", views.process_mock_payment, name="process_mock_payment"),
    path("webhook/stripe/", views.stripe_webhook, name="stripe-webhook"),
]
