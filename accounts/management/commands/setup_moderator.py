from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

class Command(BaseCommand):
    help = 'Setup Moderator group with all permissions'

    def handle(self, *args, **options):
        group, created = Group.objects.get_or_create(name='Moderator')
        
        # Give all permissions to the Moderator group
        permissions = Permission.objects.all()
        group.permissions.set(permissions)
        
        self.stdout.write(self.style.SUCCESS(f'Successfully set up Moderator group with {permissions.count()} permissions'))
