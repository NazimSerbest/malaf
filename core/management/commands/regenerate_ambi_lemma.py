#!/usr/bin/env python3
"""
Regenerate ambi_lemma field using Morpheus service for proper Betacode conversion.
This fixes corrupted ambi_lemma data that contains artifacts like α—)νθρωποῦ.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import UnifiedAnnotation
from core.services.morpheus_service import MorpheusService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Regenerate ambi_lemma field using Morpheus service for proper Betacode conversion'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be regenerated without making changes',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of records to process at once',
        )
        parser.add_argument(
            '--snippet',
            type=str,
            help='Regenerate for a specific snippet text',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        batch_size = options['batch_size']
        snippet_filter = options['snippet']
        
        self.stdout.write("Starting ambi_lemma regeneration...")
        
        # Disable cache invalidation during regeneration
        from django.core.cache import cache
        cache.set('cleanup_operation_in_progress', True, timeout=3600)
        
        try:
            # Find records that need regeneration
            if snippet_filter:
                # Regenerate for specific snippet
                annotations = UnifiedAnnotation.objects.filter(
                    snippet__icontains=snippet_filter
                ).values_list('snippet', flat=True).distinct()
                self.stdout.write(f"Found {len(annotations)} unique snippets containing '{snippet_filter}'")
            else:
                # Find records with corrupted ambi_lemma data
                annotations = UnifiedAnnotation.objects.filter(
                    ambi_lemma__regex=r'[—_]'  # Contains artifacts
                ).values_list('snippet', flat=True).distinct()
                self.stdout.write(f"Found {len(annotations)} unique snippets with corrupted ambi_lemma data")
            
            if dry_run:
                self.stdout.write("DRY RUN - No changes will be made")
                # Show some examples
                for snippet in list(annotations)[:5]:
                    # Get one annotation for this snippet to show current state
                    sample_annotation = UnifiedAnnotation.objects.filter(snippet=snippet).first()
                    if sample_annotation:
                        self.stdout.write(f"Snippet: {snippet[:100]}...")
                        self.stdout.write(f"Current ambi_lemma: {sample_annotation.ambi_lemma}")
                        self.stdout.write("-" * 50)
                return
            
            # Initialize Morpheus service
            morpheus_service = MorpheusService()
            
            # Process in batches
            total_processed = 0
            total_regenerated = 0
            annotations_list = list(annotations)
            
            for batch_start in range(0, len(annotations_list), batch_size):
                batch = annotations_list[batch_start:batch_start + batch_size]
                
                with transaction.atomic():
                    for snippet in batch:
                        try:
                            # Get all annotations for this snippet
                            snippet_annotations = UnifiedAnnotation.objects.filter(
                                snippet=snippet
                            )
                            
                            # Regenerate morphological data for this snippet
                            self.stdout.write(f"Processing snippet: {snippet[:100]}...")
                            
                            # Use Morpheus service to get proper morphological analysis
                            # Try Greek analysis first, then Latin
                            morpheus_result = None
                            try:
                                morpheus_result = morpheus_service.analyze_greek_form(snippet)
                            except Exception:
                                try:
                                    morpheus_result = morpheus_service.analyze_latin_lemma(snippet)
                                except Exception:
                                    pass
                            
                            if morpheus_result and morpheus_result.get('success'):
                                # Extract lemmas from Morpheus result
                                lemmas = []
                                
                                # Get lemmas from disambiguation data
                                if 'disambiguation' in morpheus_result and morpheus_result['disambiguation']:
                                    for form, form_lemmas in morpheus_result['disambiguation'].items():
                                        if form_lemmas:
                                            lemmas.extend(form_lemmas)
                                
                                # If no disambiguation, try to extract from analysis
                                if not lemmas and 'analysis' in morpheus_result:
                                    for analysis_item in morpheus_result['analysis']:
                                        if 'lemma' in analysis_item:
                                            lemmas.append(analysis_item['lemma'])
                                
                                # Remove duplicates and clean up
                                lemmas = list(set([lemma for lemma in lemmas if lemma and lemma.strip()]))
                                
                                if lemmas:
                                    # Create proper ambi_lemma string
                                    new_ambi_lemma = ' | '.join(lemmas)
                                    
                                    # Update all annotations for this snippet
                                    updated_count = snippet_annotations.update(
                                        ambi_lemma=new_ambi_lemma
                                    )
                                    
                                    total_regenerated += updated_count
                                    self.stdout.write(f"  Updated {updated_count} annotations with: {new_ambi_lemma}")
                                else:
                                    self.stdout.write(f"  No lemmas found for snippet")
                            else:
                                self.stdout.write(f"  No Morpheus analysis available")
                            
                            total_processed += 1
                            
                        except Exception as e:
                            self.stdout.write(f"Error processing snippet: {e}")
                            logger.error(f"Error regenerating ambi_lemma for snippet: {e}")
                
                self.stdout.write(f"Processed {min(batch_start + batch_size, len(annotations_list))} snippets")
            
            self.stdout.write(
                self.style.SUCCESS(
                    f"Regeneration completed! Processed {total_processed} snippets, regenerated {total_regenerated} annotations"
                )
            )
            
        finally:
            # Re-enable cache invalidation and perform batch invalidation
            cache.delete('cleanup_operation_in_progress')
            
            # Perform batch cache invalidation at the end
            self.stdout.write("Performing batch cache invalidation...")
            try:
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
