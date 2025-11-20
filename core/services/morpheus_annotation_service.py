"""
Morpheus Annotation Service

This service handles the creation of annotations with Morpheus morphological analysis
and disambiguation information stored in the ambiguity field.
"""

import logging
from typing import List, Dict, Tuple, Optional
from django.db import transaction
from core.models import UnifiedAnnotation, PS, Tag
from core.services.morpheus_service import morpheus_service

logger = logging.getLogger(__name__)


class MorpheusAnnotationService:
    """
    Service for creating annotations with Morpheus morphological analysis
    and disambiguation information.
    """
    
    def __init__(self):
        self.morpheus_service = morpheus_service
    
    def create_annotations_from_lemma(self, lemma: str, language: str, ps_records: List[int], tag_id: int, user=None) -> Dict:
        """
        Create annotations for all possible forms of a lemma using Morpheus.
        
        Args:
            lemma: The lemma to analyze
            language: 'greek' or 'latin'
            ps_records: List of PS record IDs to annotate
            tag_id: Tag ID to use for annotations
            user: User creating the annotations
            
        Returns:
            Dict with creation results and statistics
        """
        try:
            # Get Morpheus analysis
            if language == 'greek':
                analysis_result = self.morpheus_service.analyze_greek_lemma(lemma)
            elif language == 'latin':
                analysis_result = self.morpheus_service.analyze_latin_lemma(lemma)
            else:
                raise ValueError(f"Unsupported language: {language}")
            
            if not analysis_result['success']:
                return {
                    'success': False,
                    'error': analysis_result.get('error', 'Morpheus analysis failed'),
                    'annotations_created': 0,
                    'ambiguous_annotations': 0
                }
            
            # Get the tag
            try:
                tag = Tag.objects.get(id=tag_id)
            except Tag.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Tag with ID {tag_id} not found',
                    'annotations_created': 0,
                    'ambiguous_annotations': 0
                }
            
            # Get PS records
            ps_objects = PS.objects.filter(id__in=ps_records)
            if not ps_objects.exists():
                return {
                    'success': False,
                    'error': 'No PS records found',
                    'annotations_created': 0,
                    'ambiguous_annotations': 0
                }
            
            # Create annotations for each form
            annotations_created = 0
            ambiguous_annotations = 0
            
            with transaction.atomic():
                for form in analysis_result['forms']:
                    # Check if this form is ambiguous
                    is_ambiguous = form in analysis_result.get('disambiguation', {})
                    
                    # Create ambiguity data
                    ambiguity_data = None
                    if is_ambiguous:
                        ambiguity_data = {
                            'lemmas': analysis_result['disambiguation'][form],
                            'disambiguated_lemma': None  # To be filled later
                        }
                        ambiguous_annotations += 1
                    
                    # Create morphological analysis data
                    morphological_data = None
                    if form in analysis_result.get('analysis', {}):
                        morphological_data = analysis_result['analysis'][form]
                    
                    # Find this form in all PS records
                    for ps in ps_objects:
                        positions = self._find_form_positions(ps.content_text, form)
                        
                        for start_offset, end_offset in positions:
                            # Check if annotation already exists
                            existing = UnifiedAnnotation.objects.filter(
                                source_type='ps',
                                source_id=ps.id,
                                start_offset=start_offset,
                                end_offset=end_offset,
                                target_type='tag',
                                target_id=tag.id
                            ).first()
                            
                            if existing:
                                continue  # Skip existing annotations
                            
                            # Create new annotation with ambiguity data
                            UnifiedAnnotation.objects.create(
                                source_type='ps',
                                source_id=ps.id,
                                source_name=ps.name,
                                target_type='tag',
                                target_id=tag.id,
                                target_name=tag.name,
                                start_offset=start_offset,
                                end_offset=end_offset,
                                snippet=form,
                                annotation_type='Semi-Auto',
                                created_by=user,
                                ambi_lemma=ambiguity_data,
                                disambiguated_lemma=None if is_ambiguous else lemma,
                                morphological_analysis=morphological_data
                            )
                            annotations_created += 1
            
            return {
                'success': True,
                'annotations_created': annotations_created,
                'ambiguous_annotations': ambiguous_annotations,
                'total_forms': len(analysis_result['forms']),
                'language': language,
                'lemma': lemma
            }
            
        except Exception as e:
            logger.error(f"Error creating Morpheus annotations: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'annotations_created': 0,
                'ambiguous_annotations': 0
            }
    
    def _find_form_positions(self, text: str, form: str) -> List[Tuple[int, int]]:
        """
        Find all positions of a form in text.
        
        Args:
            text: The text to search in
            form: The form to find
            
        Returns:
            List of (start_offset, end_offset) tuples
        """
        positions = []
        start = 0
        
        while True:
            pos = text.find(form, start)
            if pos == -1:
                break
            
            positions.append((pos, pos + len(form)))
            start = pos + 1
        
        return positions
    
    def disambiguate_annotation(self, annotation_id: int, selected_lemma: str, user=None) -> Dict:
        """
        Disambiguate an annotation by selecting the correct lemma.
        
        Args:
            annotation_id: ID of the annotation to disambiguate
            selected_lemma: The lemma selected by the user/system
            user: User performing the disambiguation
            
        Returns:
            Dict with disambiguation results
        """
        try:
            annotation = UnifiedAnnotation.objects.get(id=annotation_id)
            
            if not annotation.ambi_lemma:
                return {
                    'success': False,
                    'error': 'Annotation is not ambiguous'
                }
            
            # Parse the pipe-separated lemmas from ambi_lemma field
            possible_lemmas = [lemma.strip() for lemma in annotation.ambi_lemma.split('|')]
            
            if selected_lemma not in possible_lemmas:
                return {
                    'success': False,
                    'error': f'Selected lemma "{selected_lemma}" is not in the list of possible lemmas'
                }
            
            # Update the annotation with the disambiguated lemma
            annotation.disambiguated_lemma = selected_lemma
            annotation.updated_by = user
            annotation.save()
            
            return {
                'success': True,
                'annotation_id': annotation_id,
                'disambiguated_lemma': selected_lemma
            }
            
        except UnifiedAnnotation.DoesNotExist:
            return {
                'success': False,
                'error': f'Annotation with ID {annotation_id} not found'
            }
        except Exception as e:
            logger.error(f"Error disambiguating annotation: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_ambiguous_annotations(self, ps_id: Optional[int] = None) -> List[Dict]:
        """
        Get all annotations that have ambiguity (multiple possible lemmas).
        
        Args:
            ps_id: Optional PS record ID to filter by
            
        Returns:
            List of annotation data with ambiguity information
        """
        queryset = UnifiedAnnotation.objects.filter(
            ambi_lemma__isnull=False,
            disambiguated_lemma__isnull=True
        )
        
        if ps_id:
            queryset = queryset.filter(source_type='ps', source_id=ps_id)
        
        annotations = []
        for annotation in queryset:
            annotations.append({
                'id': annotation.id,
                'snippet': annotation.snippet,
                'source_name': annotation.source_name,
                'target_name': annotation.target_name,
                'ambiguity': annotation.ambi_lemma,
                'morphological_analysis': annotation.morphological_analysis,
                'created_at': annotation.created_at
            })
        
        return annotations
    
    def batch_disambiguate(self, disambiguation_data: List[Dict], user=None) -> Dict:
        """
        Batch disambiguate multiple annotations.
        
        Args:
            disambiguation_data: List of {'annotation_id': int, 'selected_lemma': str}
            user: User performing the disambiguation
            
        Returns:
            Dict with batch disambiguation results
        """
        successful = 0
        failed = 0
        errors = []
        
        with transaction.atomic():
            for item in disambiguation_data:
                result = self.disambiguate_annotation(
                    item['annotation_id'], 
                    item['selected_lemma'], 
                    user
                )
                
                if result['success']:
                    successful += 1
                else:
                    failed += 1
                    errors.append({
                        'annotation_id': item['annotation_id'],
                        'error': result['error']
                    })
        
        return {
            'success': True,
            'successful': successful,
            'failed': failed,
            'errors': errors
        }


# Global instance
morpheus_annotation_service = MorpheusAnnotationService()


morpheus_annotation_service = MorpheusAnnotationService()


morpheus_annotation_service = MorpheusAnnotationService()

