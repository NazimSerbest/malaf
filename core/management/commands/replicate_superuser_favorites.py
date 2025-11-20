"""
Replicate superuser's favorites to other users.
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from core.models import UserFavorite
import logging

logger = logging.getLogger(__name__)

User = get_user_model()


class Command(BaseCommand):
    help = 'Replicate the superuser\'s favorites to other users'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without actually making changes',
        )
        parser.add_argument(
            '--target-users',
            nargs='+',
            type=str,
            help='Specific usernames to replicate favorites to (instead of finding 5 users)',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        # Find the superuser
        try:
            superuser = User.objects.filter(is_superuser=True).first()
            if not superuser:
                raise CommandError("No superuser found in the system.")
        except Exception as e:
            raise CommandError(f"Error finding superuser: {e}")

        self.stdout.write(f"Found superuser: {superuser.username} (ID: {superuser.id})")

        # Get superuser's favorites
        superuser_favorites = UserFavorite.objects.filter(user=superuser)
        favorites_count = superuser_favorites.count()

        if favorites_count == 0:
            raise CommandError(f"Superuser {superuser.username} has no favorites to replicate.")

        self.stdout.write(f"Superuser has {favorites_count} favorites to replicate")

        # Find target users
        if options['target_users']:
            target_usernames = options['target_users']
            target_users = []
            for username in target_usernames:
                try:
                    user = User.objects.get(username=username)
                    target_users.append(user)
                except User.DoesNotExist:
                    self.stderr.write(f"Warning: User '{username}' not found, skipping")
                except Exception as e:
                    self.stderr.write(f"Error finding user '{username}': {e}")
        else:
            # Find 5 non-superuser users (excluding the superuser)
            target_users = list(User.objects.filter(is_superuser=False).exclude(id=superuser.id)[:5])

            if len(target_users) < 5:
                self.stdout.write(
                    self.style.WARNING(f"Warning: Only found {len(target_users)} non-superuser users")
                )

        if not target_users:
            raise CommandError("No target users found to replicate favorites to.")

        self.stdout.write(f"Will replicate favorites to {len(target_users)} users:")
        for user in target_users:
            self.stdout.write(f"  - {user.username} (ID: {user.id})")

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No changes will be made"))
            return

        # Replicate favorites to each target user
        total_replicated = 0

        for target_user in target_users:
            self.stdout.write(f"\nProcessing user: {target_user.username}")

            # Get existing favorites for this user to avoid duplicates
            existing_favorites = UserFavorite.objects.filter(user=target_user)

            # Track what we've added
            added_count = 0

            for superuser_fav in superuser_favorites:
                # Check if this favorite already exists for the target user
                exists = False

                if superuser_fav.favorite_type == 'text':
                    exists = existing_favorites.filter(
                        favorite_type='text',
                        author=superuser_fav.author,
                        title=superuser_fav.title
                    ).exists()
                elif superuser_fav.favorite_type == 'tag':
                    exists = existing_favorites.filter(
                        favorite_type='tag',
                        tag_code=superuser_fav.tag_code
                    ).exists()

                if not exists:
                    # Create the favorite for this user
                    try:
                        UserFavorite.objects.create(
                            user=target_user,
                            favorite_type=superuser_fav.favorite_type,
                            author=superuser_fav.author,
                            title=superuser_fav.title,
                            tag_name=superuser_fav.tag_name,
                            tag_code=superuser_fav.tag_code,
                            tag_hierarchy_path=superuser_fav.tag_hierarchy_path,
                            display_name=superuser_fav.display_name
                        )
                        added_count += 1
                        self.stdout.write(f"  ✓ Added: {superuser_fav.display_name}")
                    except Exception as e:
                        self.stderr.write(f"  ✗ Error adding {superuser_fav.display_name}: {e}")
                else:
                    self.stdout.write(f"  - Skipped (already exists): {superuser_fav.display_name}")

            self.stdout.write(f"Added {added_count} new favorites to {target_user.username}")
            total_replicated += added_count

        # Invalidate favorites cache for all affected users
        try:
            from django.core.cache import cache
            # Clear cache for superuser (in case it changed)
            cache.delete(f'user_favorites_{superuser.id}')
            # Clear cache for all target users
            for user in target_users:
                cache.delete(f'user_favorites_{user.id}')
            self.stdout.write("\nCleared favorites cache for all affected users")
        except Exception as e:
            self.stderr.write(f"Warning: Could not clear favorites cache: {e}")

        self.stdout.write(
            self.style.SUCCESS(
                f"\nSuccessfully replicated {total_replicated} favorites "
                f"from superuser to {len(target_users)} users"
            )
        )
