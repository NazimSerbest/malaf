from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    
    def ready(self):
        """Register signals when the app is ready"""
        from django.conf import settings
        if getattr(settings, 'PS_PS2_SYNC_ENABLED', True):
            import core.signals
        # Always register tag hierarchy invalidation signals
        try:
            import core.tag_signals  # noqa: F401
        except Exception:
            # Avoid crashing app startup if optional pieces fail
            pass
        # Always register stats cache invalidation signals
        try:
            import core.signals  # noqa: F401
        except Exception:
            # Avoid crashing app startup if signals fail
            pass
