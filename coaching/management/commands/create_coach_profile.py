"""
Management command: create_coach_profile

Creates a single Coach profile for the superuser/admin.
This system uses a single-coach model — the admin IS the coach.

Usage:
    python manage.py create_coach_profile
    python manage.py create_coach_profile --username admin
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from coaching.models import Coach

User = get_user_model()


class Command(BaseCommand):
    help = "Create a Coach profile for the admin/superuser (single-coach model)"

    def add_arguments(self, parser):
        parser.add_argument(
            '--username',
            type=str,
            default=None,
            help='Username of the user to create a Coach profile for. '
                 'Defaults to the first superuser found.',
        )
        parser.add_argument(
            '--specialization',
            type=str,
            default='Personal Training',
            help='Coach specialization (default: Personal Training)',
        )

    def handle(self, *args, **options):
        username = options['username']
        specialization = options['specialization']

        if username:
            try:
                user = User.objects.get(username=username)
            except User.DoesNotExist:
                raise CommandError(f'User "{username}" does not exist.')
        else:
            # Default: first superuser
            user = User.objects.filter(is_superuser=True).order_by('date_joined').first()
            if not user:
                # Fall back to first staff user
                user = User.objects.filter(is_staff=True).order_by('date_joined').first()
            if not user:
                raise CommandError(
                    'No superuser or staff user found. '
                    'Create one first with: python manage.py createsuperuser'
                )

        coach, created = Coach.objects.get_or_create(
            user=user,
            defaults={
                'specialization': specialization,
                'is_active': True,
                'max_daily_sessions': 10,
            }
        )

        if created:
            self.stdout.write(
                self.style.SUCCESS(
                    f'✓ Coach profile created for {user.get_full_name() or user.username} '
                    f'(specialization: {specialization})'
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f'Coach profile already exists for {user.get_full_name() or user.username}'
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nCoach ID: {coach.pk} | User: {user.username} | '
                f'Active: {coach.is_active}'
            )
        )
