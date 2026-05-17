from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.conf import settings

from coaching.email_service import send_emailjs_notification, send_resend_email
from .forms import LoginForm, RegistrationForm


class GymfitLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.request.user
        
        # Send Login Notification Email using Resend
        subject = f"New Login to your {getattr(settings, 'SITE_NAME', 'Coach Jafri PT')} account"
        html_content = f"""
            <h1>Hello, {user.get_full_name() or user.username}!</h1>
            <p>We just wanted to let you know that your account was recently accessed.</p>
            <p><strong>Time:</strong> {form.request.session.get('last_login', 'Just now')}</p>
            <p>If this wasn't you, please contact us immediately to secure your account.</p>
            <p>Best regards,<br>The Coach Jafri Team</p>
        """
        send_resend_email(user.email, subject, html_content)
        return response


class GymfitLogoutView(LogoutView):
    next_page = reverse_lazy("core:home")


def register(request):
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            
            # Send Welcome Email using Resend
            subject = f"Welcome to {getattr(settings, 'SITE_NAME', 'Coach Jafri PT')}!"
            html_content = f"""
                <h1>Welcome, {user.get_full_name() or user.username}!</h1>
                <p>We are thrilled to have you join our fitness community.</p>
                <p>Your account has been successfully created. You can now log in and explore our training plans.</p>
                <p><a href="{request.build_absolute_uri(reverse_lazy('accounts:login'))}">Login to your account</a></p>
                <p>Best regards,<br>The Coach Jafri Team</p>
            """
            send_resend_email(user.email, subject, html_content)

            login(request, user)
            messages.success(request, "Welcome to the club! Your account has been created.")
            return redirect("core:home")
    else:
        form = RegistrationForm()
    return render(request, "accounts/register.html", {"form": form})
