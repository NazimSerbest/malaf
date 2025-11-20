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
        # Register optimized_hxfilter signals early to ensure cache invalidation works
        try:
            import core.admin.ps.optimized_hxfilter  # noqa: F401
        except Exception:
            # Avoid crashing app startup if optional pieces fail
            pass

        # Register user activity logging signals
        try:
            import core.middleware.user_activity_middleware  # noqa: F401
        except Exception:
            # Avoid crashing app startup if middleware signals fail
            pass

        # Build complete tag-PS cache on startup if it doesn't exist
        import logging
        logger = logging.getLogger(__name__)

        try:
            from django.core.cache import cache
            from core.admin.ps.optimized_filter import OptimizedTagFilter

            # Check if comprehensive cache already exists
            existing_cache = cache.get('tag_ps_relationships')
            if existing_cache is None:
                logger.info('Building complete tag-PS relationship cache on application startup...')
                filter_instance = OptimizedTagFilter()
                tag_ps_cache = filter_instance.build_tag_ps_cache()
                logger.info(f'Startup cache build complete: {len(tag_ps_cache)} tags cached')
            else:
                logger.info(f'Using existing tag-PS cache with {len(existing_cache)} tags')

            # Also build tag hierarchy cache on startup
            try:
                hierarchy_cache = cache.get('ua_tag_parent_children_v1')
                if hierarchy_cache is None:
                    logger.info('Building tag hierarchy cache on application startup...')
                    from core.services.tag_service import TagService
                    tag_service = TagService()
                    hierarchy_result = tag_service.build_unified_annotation_hierarchy_cache()
                    if hierarchy_result.get('success'):
                        logger.info('Tag hierarchy cache built successfully')
                    else:
                        logger.warning(f'Failed to build tag hierarchy cache: {hierarchy_result.get("error")}')
                else:
                    logger.info('Using existing tag hierarchy cache')
            except Exception as e:
                logger.warning(f'Failed to build startup tag hierarchy cache: {e}')

        except Exception as e:
            # Don't crash app startup if cache building fails
            logger.warning(f'Failed to build startup caches: {e}')
            pass
