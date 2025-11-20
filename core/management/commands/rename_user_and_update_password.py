"""
Rename a user and update their password.
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
import logging

logger = logging.getLogger(__name__)

User = get_user_model()


class Command(BaseCommand):
    help = 'Rename a user and update their password'

    def add_arguments(self, parser):
        parser.add_argument(
            'old_username',
            type=str,
            help='Current username to rename',
        )
        parser.add_argument(
            'new_username',
            type=str,
            help='New username',
        )
        parser.add_argument(
            'new_password',
            type=str,
            help='New password to set',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without actually making changes',
        )

    def handle(self, *args, **options):
        old_username = options['old_username']
        new_username = options['new_username']
        new_password = options['new_password']
        dry_run = options['dry_run']

        # Find the user to rename
        try:
            user = User.objects.get(username=old_username)
        except User.DoesNotExist:
            raise CommandError(f"User '{old_username}' not found.")
        except Exception as e:
            raise CommandError(f"Error finding user '{old_username}': {e}")

        self.stdout.write(f"Found user: {user.username} (ID: {user.id})")

        # Check if the new username already exists
        if User.objects.filter(username=new_username).exists():
            raise CommandError(f"Username '{new_username}' already exists. Cannot rename.")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No changes will be made"))
            self.stdout.write(f"Would rename: {old_username} → {new_username}")
            self.stdout.write(f"Would set password: [HIDDEN] → {new_password}")
            return

        # Update the username
        try:
            user.username = new_username
            user.save()
            self.stdout.write(f"✓ Renamed user: {old_username} → {new_username}")
        except Exception as e:
            raise CommandError(f"Error renaming user: {e}")

        # Update the password
        try:
            user.set_password(new_password)
            user.save()
            self.stdout.write(f"✓ Updated password for user: {new_username}")
        except Exception as e:
            raise CommandError(f"Error updating password: {e}")

        # Clear any cached data for this user
        try:
            from django.core.cache import cache
            # Clear favorites cache if it exists
            cache.delete(f'user_favorites_{user.id}')
            self.stdout.write("✓ Cleared user caches")
        except Exception as e:
            self.stderr.write(f"Warning: Could not clear user caches: {e}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully renamed user from '{old_username}' to '{new_username}' "
                f"and updated password"
            )
        )
