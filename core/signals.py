"""
Django signals for automatic synchronization between PS and PS2 models
"""

from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db import transaction
from core.models import PS, PS2
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=PS)
def sync_ps_to_ps2(sender, instance, created, **kwargs):
    """
    Automatically create or update PS2 record when PS record is created or updated.
    This ensures that every PS record has a corresponding PS2 record.
    """
    try:
        with transaction.atomic():
            # Check if PS2 record already exists
            existing_ps2 = PS2.objects.filter(name=instance.name).first()
            
            if created:
                # New PS record created - create corresponding PS2 record
                if not existing_ps2:
                    PS2.objects.create(
                        name=instance.name,
                        editions='',
                        commentaries=''
                    )
                    logger.info(f"Created PS2 record for new PS: {instance.name}")
                else:
                    logger.warning(f"PS2 record already exists for new PS: {instance.name}")
            else:
                # PS record updated - ensure PS2 record exists
                if not existing_ps2:
                    PS2.objects.create(
                        name=instance.name,
                        editions='',
                        commentaries=''
                    )
                    logger.info(f"Created missing PS2 record for updated PS: {instance.name}")
                else:
                    logger.debug(f"PS2 record exists for updated PS: {instance.name}")
                
    except Exception as e:
        logger.error(f"Error syncing PS to PS2 for {instance.name}: {str(e)}")
        # Don't raise the exception to avoid breaking the PS save operation


@receiver(post_delete, sender=PS)
def delete_ps2_on_ps_delete(sender, instance, **kwargs):
    """
    Automatically delete PS2 record when corresponding PS record is deleted.
    This maintains referential integrity.
    """
    try:
        with transaction.atomic():
            PS2.objects.filter(name=instance.name).delete()
            logger.info(f"Deleted PS2 record for deleted PS: {instance.name}")
            
    except Exception as e:
        logger.error(f"Error deleting PS2 record for PS {instance.name}: {str(e)}")


@receiver(post_save, sender=PS2)
def validate_ps2_ps_relationship(sender, instance, created, **kwargs):
    """
    Validate that PS2 record has a corresponding PS record.
    This is a safety check to ensure data integrity.
    """
    try:
        if created:
            # Check if corresponding PS record exists
            ps_exists = PS.objects.filter(name=instance.name).exists()
            if not ps_exists:
                logger.warning(f"PS2 record created without corresponding PS record: {instance.name}")
                
    except Exception as e:
        logger.error(f"Error validating PS2-PS relationship for {instance.name}: {str(e)}")


def sync_all_ps_to_ps2():
    """
    Utility function to sync all existing PS records to PS2.
    This can be used for initial synchronization or data repair.
    """
    try:
        with transaction.atomic():
            ps_records = PS.objects.all()
            created_count = 0
            
            for ps_record in ps_records:
                ps2_record, created = PS2.objects.get_or_create(
                    name=ps_record.name,
                    defaults={
                        'editions': '',
                        'commentaries': ''
                    }
                )
                if created:
                    created_count += 1
            
            logger.info(f"Sync completed: {created_count} PS2 records created for {ps_records.count()} PS records")
            return {
                'success': True,
                'ps_count': ps_records.count(),
                'ps2_created': created_count
            }
            
    except Exception as e:
        logger.error(f"Error in bulk PS to PS2 sync: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }
