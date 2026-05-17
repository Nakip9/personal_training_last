import os
from pathlib import Path
from dotenv import load_dotenv
import dj_database_url

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-placeholder-key")

DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() in {"1", "true", "yes"}

ALLOWED_HOSTS = [host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",") if host.strip()]
# Add support for CSRF trusted origins in production
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in os.getenv("DJANGO_CSRF_TRUSTED_HOSTS", "").split(",") if host.strip()]

if DEBUG:
    # Relax CSRF for easier local development/demo
    CSRF_TRUSTED_ORIGINS += [
        "http://localhost:8000", 
        "http://127.0.0.1:8000",
        "http://*.127.0.0.1",
        "https://*.127.0.0.1",
    ]
    CSRF_COOKIE_SECURE = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_HTTPONLY = False
    # Use sessions for CSRF storage - more robust for local dev
    CSRF_USE_SESSIONS = True
    CSRF_COOKIE_SAMESITE = 'Lax'

INSTALLED_APPS = [
    "unfold",  # Unfold must be before admin
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",  # WhiteNoise
    "django.contrib.staticfiles",
    "rest_framework",
    "core",
    "accounts",
    "memberships",
    "payments",
    "coaching",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # WhiteNoise
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "gymfit_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site_settings",
            ],
        },
    },
]

WSGI_APPLICATION = "gymfit_project.wsgi.application"
ASGI_APPLICATION = "gymfit_project.asgi.application"

# Database configuration: Use DATABASE_URL for production, fallback to SQLite
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "core:home"
LOGIN_URL = "accounts:login"

STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

# ── Django REST Framework ──────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# ── EmailJS Configuration (Backend API) ──────────────────────────────────────
# Resend Configuration
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "re_gasqAQQB_2dKDspwxSJCFEPY9opSXveMT")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "onboarding@resend.dev")

# Keep EmailJS as fallback or for reference if needed, but primary is Resend now
EMAILJS_SERVICE_ID = os.getenv("EMAILJS_SERVICE_ID", "service_oz0flsl")
EMAILJS_TEMPLATE_ID_CONFIRMATION = os.getenv("EMAILJS_TEMPLATE_ID_CONFIRMATION", "template_2a0rcwk")
EMAILJS_TEMPLATE_ID_WELCOME = os.getenv("EMAILJS_TEMPLATE_ID_WELCOME", "template_welcome_new")  # New Welcome Template
EMAILJS_TEMPLATE_ID_SESSION = os.getenv("EMAILJS_TEMPLATE_ID_SESSION", "template_rgzclnf")
EMAILJS_PUBLIC_KEY = os.getenv("EMAILJS_PUBLIC_KEY", "bJsgKtI1cjFe3izyE")
EMAILJS_PRIVATE_KEY = os.getenv("EMAILJS_PRIVATE_KEY", "lgSLeW0t-NIZVypfQbR3t")

# Email Configuration (Expert Choice: EmailJS REST API)
EMAILJS_SERVICE_ID = os.getenv("EMAILJS_SERVICE_ID", "service_81h2ez6")
EMAILJS_TEMPLATE_ID_CONFIRMATION = os.getenv("EMAILJS_TEMPLATE_ID_CONFIRMATION", "template_01hjdbf")
EMAILJS_PUBLIC_KEY = os.getenv("EMAILJS_PUBLIC_KEY", "RY3xlqiDEi3MCgz_a")
EMAILJS_PRIVATE_KEY = os.getenv("EMAILJS_PRIVATE_KEY", "Ngu06xTIPkHKpZLZ6bzI7")

# Fallback to console in development
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = "onboarding@resend.dev"

# Site Settings
SITE_URL = os.getenv("SITE_URL", "http://127.0.0.1:8000")
SITE_NAME = "Coach Jafri PT"
SITE_TAGLINE = os.getenv("SITE_TAGLINE", "Personalized Training. Proven Results. Your Journey Starts Here.")

# ── Django Admin Branding ──────────────────────────────────────────────────────
ADMIN_SITE_HEADER = "Coach Jafri PT — Admin"
ADMIN_SITE_TITLE = "Coach Jafri PT"
ADMIN_INDEX_TITLE = "Coaching Dashboard"

UNFOLD = {
    "SITE_TITLE": "Coach Jafri PT",
    "SITE_HEADER": "Coach Jafri PT Admin",
    "SITE_SYMBOL": "fitness_center",  # Material symbol
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "DASHBOARD": {
        "navigation": [
            {
                "title": "Quick Links",
                "items": [
                    {
                        "title": "Add Session",
                        "link": "/admin/coaching/coachingsession/add/",
                        "icon": "add_circle",
                    },
                    {
                        "title": "Pending Payments",
                        "link": "/admin/payments/payment/?status__exact=created",
                        "icon": "pending_actions",
                    },
                ],
            },
        ],
    },
    "COLORS": {
        "primary": {
            "50": "250 250 250",
            "100": "245 245 245",
            "200": "231 231 231",
            "300": "213 213 213",
            "400": "163 163 163",
            "500": "115 115 115",
            "600": "82 82 82",
            "700": "64 64 64",
            "800": "38 38 38",
            "900": "23 23 23",
            "950": "10 10 10",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": "Navigation",
                "items": [
                    {
                        "title": "Dashboard",
                        "icon": "dashboard",
                        "link": "/admin/",
                    },
                    {
                        "title": "Users & Groups",
                        "icon": "people",
                        "link": "/admin/auth/user/",
                    },
                ],
            },
            {
                "title": "Coaching",
                "items": [
                    {
                        "title": "Sessions",
                        "icon": "event",
                        "link": "/admin/coaching/coachingsession/",
                    },
                    {
                        "title": "Coach Profile",
                        "icon": "person",
                        "link": "/admin/coaching/coach/",
                    },
                    {
                        "title": "Availability",
                        "icon": "schedule",
                        "link": "/admin/coaching/coachavailability/",
                    },
                ],
            },
            {
                "title": "Memberships",
                "items": [
                    {
                        "title": "Memberships",
                        "icon": "card_membership",
                        "link": "/admin/memberships/membership/",
                    },
                    {
                        "title": "Plans",
                        "icon": "list_alt",
                        "link": "/admin/memberships/membershipplan/",
                    },
                ],
            },
            {
                "title": "Payments",
                "items": [
                    {
                        "title": "Transactions",
                        "icon": "payments",
                        "link": "/admin/payments/payment/",
                    },
                    {
                        "title": "Requests",
                        "icon": "request_quote",
                        "link": "/admin/payments/paymentrequest/",
                    },
                ],
            },
        ],
    },
}

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}
