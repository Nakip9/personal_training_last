"""
Admin site branding configuration.

The branding values are read from settings (ADMIN_SITE_HEADER, ADMIN_SITE_TITLE,
ADMIN_INDEX_TITLE) and applied in gymfit_project/urls.py at startup.

This module is kept for reference and can be imported explicitly if needed.
"""
from django.conf import settings
from django.contrib import admin


def configure_admin():
    """Apply custom admin branding from settings."""
    admin.site.site_header = getattr(settings, "ADMIN_SITE_HEADER", "Coach Jafri PT — Admin")
    admin.site.site_title = getattr(settings, "ADMIN_SITE_TITLE", "Coach Jafri PT")
    admin.site.index_title = getattr(settings, "ADMIN_INDEX_TITLE", "Coaching Dashboard")
