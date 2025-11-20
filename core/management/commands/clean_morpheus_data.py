"""
Management command to clean up Morpheus data artifacts in the database.
This fixes issues with Betacode conversion artifacts like α—)νθρωποῦ.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import UnifiedAnnotation
import re
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clean up Morpheus data artifacts in ambi_lemma and morphological_analysis fields'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be cleaned without making changes',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of records to process at once',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        batch_size = options['batch_size']
        
        self.stdout.write("Starting Morpheus data cleanup...")
        
        # Disable cache invalidation during cleanup to prevent performance issues
        from django.core.cache import cache
        cache.set('cleanup_operation_in_progress', True, timeout=3600)  # 1 hour timeout
        
        try:
            # Find records with specific legacy artifacts
            # Look for em-dashes (—) and underscores (_) that are clearly artifacts
            artifacts_pattern = r'[—_]'
            
            # Count affected records
            ambi_lemma_issues = UnifiedAnnotation.objects.filter(
                ambi_lemma__regex=artifacts_pattern
            ).count()
            
            morphology_issues = UnifiedAnnotation.objects.filter(
                morphological_analysis__regex=artifacts_pattern
            ).count()
            
            self.stdout.write(f"Found {ambi_lemma_issues} records with ambi_lemma artifacts")
            self.stdout.write(f"Found {morphology_issues} records with morphological_analysis artifacts")
            
            if dry_run:
                self.stdout.write("DRY RUN - No changes will be made")
                return
            
            # Clean ambi_lemma field
            cleaned_ambi = 0
            if ambi_lemma_issues > 0:
                self.stdout.write("Cleaning ambi_lemma field...")
                
                for batch_start in range(0, ambi_lemma_issues, batch_size):
                    with transaction.atomic():
                        batch = UnifiedAnnotation.objects.filter(
                            ambi_lemma__regex=artifacts_pattern
                        )[batch_start:batch_start + batch_size]
                        
                        for annotation in batch:
                            if annotation.ambi_lemma:
                                # Clean the ambi_lemma field
                                cleaned_lemma = self._clean_morpheus_text(annotation.ambi_lemma)
                                if cleaned_lemma != annotation.ambi_lemma:
                                    annotation.ambi_lemma = cleaned_lemma
                                    annotation.save(update_fields=['ambi_lemma'])
                                    cleaned_ambi += 1
                        
                        self.stdout.write(f"Processed {min(batch_start + batch_size, ambi_lemma_issues)} ambi_lemma records")
            
            # Clean morphological_analysis field
            cleaned_morphology = 0
            if morphology_issues > 0:
                self.stdout.write("Cleaning morphological_analysis field...")
                
                for batch_start in range(0, morphology_issues, batch_size):
                    with transaction.atomic():
                        batch = UnifiedAnnotation.objects.filter(
                            morphological_analysis__regex=artifacts_pattern
                        )[batch_start:batch_start + batch_size]
                        
                        for annotation in batch:
                            if annotation.morphological_analysis:
                                # Clean the morphological_analysis field
                                cleaned_analysis = self._clean_morpheus_text(annotation.morphological_analysis)
                                if cleaned_analysis != annotation.morphological_analysis:
                                    annotation.morphological_analysis = cleaned_analysis
                                    annotation.save(update_fields=['morphological_analysis'])
                                    cleaned_morphology += 1
                        
                        self.stdout.write(f"Processed {min(batch_start + batch_size, morphology_issues)} morphological_analysis records")
        
            self.stdout.write(
                self.style.SUCCESS(
                    f"Cleanup completed! Cleaned {cleaned_ambi} ambi_lemma records and {cleaned_morphology} morphological_analysis records"
                )
            )
            
        finally:
            # Re-enable cache invalidation and perform batch invalidation
            cache.delete('cleanup_operation_in_progress')
            
            # Perform batch cache invalidation at the end
            self.stdout.write("Performing batch cache invalidation...")
            try:
                from django.core.cache import cache
                cache.delete('tag_hierarchy_v1')
                cache.delete('tag_ps_relationships')
                try:
                    cache.delete_pattern('tag_ps_relationships_*')
                except Exception:
                    pass
                
                # Invalidate stats cache
                cache.delete('homepage_stats')
                
                self.stdout.write("Cache invalidation completed!")
            except Exception as e:
                self.stdout.write(f"Warning: Cache invalidation failed: {e}")

    def _clean_morpheus_text(self, text: str) -> str:
        """Clean Morpheus text by removing specific legacy artifacts while preserving content."""
        if not text:
            return text
        
        # Handle pipe-separated lemmas (for ambi_lemma field)
        if '|' in text:
            parts = [part.strip() for part in text.split('|')]
            cleaned_parts = []
            
            for part in parts:
                if part:
                    # Clean each lemma part individually
                    cleaned_part = self._clean_single_lemma(part)
                    if cleaned_part:  # Only add non-empty parts
                        cleaned_parts.append(cleaned_part)
            
            return ' | '.join(cleaned_parts)
        else:
            # Single lemma or morphological analysis
            return self._clean_single_lemma(text)
    
    def _clean_single_lemma(self, text: str) -> str:
        """Clean a single lemma by removing specific legacy artifacts."""
        if not text:
            return text
        
        cleaned = text
        
        # Remove the specific legacy artifact pattern: α—)νθρωποῦ
        # This pattern has em-dash (—) in the middle of what should be a clean lemma
        # Remove em-dashes that are clearly artifacts (not part of proper Greek text)
        cleaned = cleaned.replace('—', '')
        
        # Remove other Betacode conversion artifacts
        # Remove underscores that are clearly artifacts (not part of proper Greek)
        cleaned = re.sub(r'^_+|_+$', '', cleaned)  # Leading/trailing underscores
        cleaned = re.sub(r'\b_\b', '', cleaned)    # Standalone underscores
        
        # Clean up multiple spaces
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        
        return cleaned



This fixes issues with Betacode conversion artifacts like α—)νθρωποῦ.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import UnifiedAnnotation
import re
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clean up Morpheus data artifacts in ambi_lemma and morphological_analysis fields'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be cleaned without making changes',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of records to process at once',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        batch_size = options['batch_size']
        
        self.stdout.write("Starting Morpheus data cleanup...")
        
        # Disable cache invalidation during cleanup to prevent performance issues
        from django.core.cache import cache
        cache.set('cleanup_operation_in_progress', True, timeout=3600)  # 1 hour timeout
        
        try:
            # Find records with specific legacy artifacts
            # Look for em-dashes (—) and underscores (_) that are clearly artifacts
            artifacts_pattern = r'[—_]'
            
            # Count affected records
            ambi_lemma_issues = UnifiedAnnotation.objects.filter(
                ambi_lemma__regex=artifacts_pattern
            ).count()
            
            morphology_issues = UnifiedAnnotation.objects.filter(
                morphological_analysis__regex=artifacts_pattern
            ).count()
            
            self.stdout.write(f"Found {ambi_lemma_issues} records with ambi_lemma artifacts")
            self.stdout.write(f"Found {morphology_issues} records with morphological_analysis artifacts")
            
            if dry_run:
                self.stdout.write("DRY RUN - No changes will be made")
                return
            
            # Clean ambi_lemma field
            cleaned_ambi = 0
            if ambi_lemma_issues > 0:
                self.stdout.write("Cleaning ambi_lemma field...")
                
                for batch_start in range(0, ambi_lemma_issues, batch_size):
                    with transaction.atomic():
                        batch = UnifiedAnnotation.objects.filter(
                            ambi_lemma__regex=artifacts_pattern
                        )[batch_start:batch_start + batch_size]
                        
                        for annotation in batch:
                            if annotation.ambi_lemma:
                                # Clean the ambi_lemma field
                                cleaned_lemma = self._clean_morpheus_text(annotation.ambi_lemma)
                                if cleaned_lemma != annotation.ambi_lemma:
                                    annotation.ambi_lemma = cleaned_lemma
                                    annotation.save(update_fields=['ambi_lemma'])
                                    cleaned_ambi += 1
                        
                        self.stdout.write(f"Processed {min(batch_start + batch_size, ambi_lemma_issues)} ambi_lemma records")
            
            # Clean morphological_analysis field
            cleaned_morphology = 0
            if morphology_issues > 0:
                self.stdout.write("Cleaning morphological_analysis field...")
                
                for batch_start in range(0, morphology_issues, batch_size):
                    with transaction.atomic():
                        batch = UnifiedAnnotation.objects.filter(
                            morphological_analysis__regex=artifacts_pattern
                        )[batch_start:batch_start + batch_size]
                        
                        for annotation in batch:
                            if annotation.morphological_analysis:
                                # Clean the morphological_analysis field
                                cleaned_analysis = self._clean_morpheus_text(annotation.morphological_analysis)
                                if cleaned_analysis != annotation.morphological_analysis:
                                    annotation.morphological_analysis = cleaned_analysis
                                    annotation.save(update_fields=['morphological_analysis'])
                                    cleaned_morphology += 1
                        
                        self.stdout.write(f"Processed {min(batch_start + batch_size, morphology_issues)} morphological_analysis records")
        
            self.stdout.write(
                self.style.SUCCESS(
                    f"Cleanup completed! Cleaned {cleaned_ambi} ambi_lemma records and {cleaned_morphology} morphological_analysis records"
                )
            )
            
        finally:
            # Re-enable cache invalidation and perform batch invalidation
            cache.delete('cleanup_operation_in_progress')
            
            # Perform batch cache invalidation at the end
            self.stdout.write("Performing batch cache invalidation...")
            try:
                from django.core.cache import cache
                cache.delete('tag_hierarchy_v1')
                cache.delete('tag_ps_relationships')
                try:
                    cache.delete_pattern('tag_ps_relationships_*')
                except Exception:
                    pass
                
                # Invalidate stats cache
                cache.delete('homepage_stats')
                
                self.stdout.write("Cache invalidation completed!")
            except Exception as e:
                self.stdout.write(f"Warning: Cache invalidation failed: {e}")

    def _clean_morpheus_text(self, text: str) -> str:
        """Clean Morpheus text by removing specific legacy artifacts while preserving content."""
        if not text:
            return text
        
        # Handle pipe-separated lemmas (for ambi_lemma field)
        if '|' in text:
            parts = [part.strip() for part in text.split('|')]
            cleaned_parts = []
            
            for part in parts:
                if part:
                    # Clean each lemma part individually
                    cleaned_part = self._clean_single_lemma(part)
                    if cleaned_part:  # Only add non-empty parts
                        cleaned_parts.append(cleaned_part)
            
            return ' | '.join(cleaned_parts)
        else:
            # Single lemma or morphological analysis
            return self._clean_single_lemma(text)
    
    def _clean_single_lemma(self, text: str) -> str:
        """Clean a single lemma by removing specific legacy artifacts."""
        if not text:
            return text
        
        cleaned = text
        
        # Remove the specific legacy artifact pattern: α—)νθρωποῦ
        # This pattern has em-dash (—) in the middle of what should be a clean lemma
        # Remove em-dashes that are clearly artifacts (not part of proper Greek text)
        cleaned = cleaned.replace('—', '')
        
        # Remove other Betacode conversion artifacts
        # Remove underscores that are clearly artifacts (not part of proper Greek)
        cleaned = re.sub(r'^_+|_+$', '', cleaned)  # Leading/trailing underscores
        cleaned = re.sub(r'\b_\b', '', cleaned)    # Standalone underscores
        
        # Clean up multiple spaces
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        
        return cleaned
