"""
Visualization Service - Handles tag visualization and hierarchy operations
"""

import logging
import re
from typing import Dict, Any, List, Optional
from django.db.models import Q
from core.models import PS, Tag, QU

logger = logging.getLogger(__name__)


class VisualizationService:
    """Service for tag visualization and hierarchy operations"""
    
    def __init__(self):
        pass
    
    def get_tag_hierarchy(self) -> Dict[str, Any]:
        """Get tag hierarchy using Tag-only service (avoids N+1 and non-tag tables)."""
        try:
            from core.services.tag_service import TagService
            service = TagService()
            result = service.get_tag_hierarchy()
            if result.get('success'):
                return result
            return {'success': False, 'error': result.get('error', 'Unknown error')}
        except Exception as e:
            logger.error(f"Tag hierarchy generation failed: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def get_tag_visualization_data(self, mode: str = 'hierarchical', tag_code: str = None, search_term: str = None) -> Dict[str, Any]:
        """Get tag visualization data for different modes using the new standoff annotation system"""
        try:
            from core.models import TagAnnotation, UnifiedAnnotation, QUAnnotation
            
            # Get all tags
            tags_query = Tag.objects.all()
            if search_term:
                tags_query = tags_query.filter(
                    Q(name__icontains=search_term) | Q(code__icontains=search_term)
                )
            
            tags = list(tags_query.values('id', 'code', 'name', 'rgb', 'url'))
            
            # Calculate connection counts for each tag
            tag_connection_counts = {}
            for tag in tags:
                tag_connection_counts[tag['code']] = {
                    'connections': 0,
                    'hierarchical_connections': 0,
                    'ps_connections': 0,
                    'qu_connections': 0
                }
            
            # Get connections data
            connections_data = []
            
            # Hierarchical connections using UnifiedAnnotation (tag->tag)
            if mode in ['hierarchical', 'combined']:
                tag_annotations = UnifiedAnnotation.objects.filter(target_type='tag')
                
                for annotation in tag_annotations:
                    target_obj = annotation.get_target_object()
                    if target_obj is None:
                        continue
                    # Resolve source tag on demand
                    src_tag = annotation.get_source_object() if hasattr(annotation, 'get_source_object') else None
                    if tag_code and ((src_tag and src_tag.code != tag_code) and target_obj.code != tag_code):
                        continue
                    
                    # Update connection counts
                    if src_tag and src_tag.code in tag_connection_counts:
                        tag_connection_counts[src_tag.code]['hierarchical_connections'] += 1
                        tag_connection_counts[src_tag.code]['connections'] += 1
                    if target_obj.code in tag_connection_counts:
                        tag_connection_counts[target_obj.code]['hierarchical_connections'] += 1
                        tag_connection_counts[target_obj.code]['connections'] += 1
                    
                    if src_tag:
                        connections_data.append({
                            'source': src_tag.id,
                            'target': target_obj.id,
                            'source_code': src_tag.code,
                            'target_code': target_obj.code,
                            'type': 'hierarchical',
                            'source_name': src_tag.name,
                            'target_name': target_obj.name,
                        })
            
            # PS connections using UnifiedAnnotation
            if mode in ['ps_connections', 'combined']:
                ps_annotations = UnifiedAnnotation.objects.select_related('text_record', 'tag')
                
                for annotation in ps_annotations:
                    if tag_code and annotation.tag.code != tag_code:
                        continue
                    
                    # Update connection counts
                    if annotation.tag.code in tag_connection_counts:
                        tag_connection_counts[annotation.tag.code]['ps_connections'] += 1
                        tag_connection_counts[annotation.tag.code]['connections'] += 1
                    
                    connections_data.append({
                        'source': f'ps_{annotation.text_record.id}',
                        'target': annotation.tag.id,
                        'target_code': annotation.tag.code,
                        'type': 'ps_connection',
                        'source_name': annotation.text_record.name,
                        'target_name': annotation.tag.name,
                    })
            
            # QU connections using QUAnnotation
            if mode in ['qu_connections', 'combined']:
                qu_annotations = QUAnnotation.objects.select_related('text_record', 'tag')
                
                for annotation in qu_annotations:
                    if tag_code and annotation.tag.code != tag_code:
                        continue
                    
                    # Update connection counts
                    if annotation.tag.code in tag_connection_counts:
                        tag_connection_counts[annotation.tag.code]['qu_connections'] += 1
                        tag_connection_counts[annotation.tag.code]['connections'] += 1
                    
                    connections_data.append({
                        'source': f'qu_{annotation.text_record.id}',
                        'target': annotation.tag.id,
                        'target_code': annotation.tag.code,
                        'type': 'qu_connection',
                        'source_name': annotation.text_record.name,
                        'target_name': annotation.tag.name,
                    })
            
            # Add connection counts to tags
            for tag in tags:
                counts = tag_connection_counts.get(tag['code'], {})
                tag.update(counts)
            
            return {
                'success': True,
                'tags': tags,
                'connections': connections_data,
                'mode': mode,
                'total_tags': len(tags),
                'total_connections': len(connections_data)
            }
            
        except Exception as e:
            logger.error(f"Tag visualization data generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_tag_ps_connections(self, tag_code: str = None) -> Dict[str, Any]:
        """Get PS connections for a specific tag using the new annotation system"""
        try:
            from core.models import UnifiedAnnotation
            
            if tag_code:
                tag = Tag.objects.get(id=tag_code)
                ps_annotations = UnifiedAnnotation.objects.filter(tag=tag).select_related('text_record')
            else:
                ps_annotations = UnifiedAnnotation.objects.all().select_related('text_record', 'tag')
            
            ps_entries = []
            for annotation in ps_annotations:
                ps_entries.append({
                    'id': annotation.text_record.id,
                    'name': annotation.text_record.name,
                    'content_text': annotation.text_record.content_text or annotation.text_record.content_text
                })
            
            return {
                'success': True,
                'ps_entries': ps_entries,
                'total_connections': len(ps_entries)
            }
            
        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with code {tag_code} not found'
            }
        except Exception as e:
            logger.error(f"PS connections generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_tag_qu_connections(self, tag_code: str = None) -> Dict[str, Any]:
        """Get QU connections for a specific tag using the new annotation system"""
        try:
            from core.models import QUAnnotation
            
            if tag_code:
                tag = Tag.objects.get(id=tag_code)
                qu_annotations = QUAnnotation.objects.filter(tag=tag).select_related('text_record')
            else:
                qu_annotations = QUAnnotation.objects.filter(tag__isnull=False).select_related('text_record', 'tag')
            
            qu_entries = []
            for annotation in qu_annotations:
                qu_entries.append({
                    'id': annotation.text_record.id,
                    'name': annotation.text_record.name,
                    'answer': annotation.text_record.answer
                })
            
            return {
                'success': True,
                'qu_entries': qu_entries,
                'total_connections': len(qu_entries)
            }
            
        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with code {tag_code} not found'
            }
        except Exception as e:
            logger.error(f"QU connections generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_visualization_statistics(self) -> Dict[str, Any]:
        """Get visualization statistics using the new annotation system"""
        try:
            from core.models import TagAnnotation, UnifiedAnnotation, QUAnnotation
            
            total_tags = Tag.objects.count()
            
            # Count tags with children using TagAnnotation
            tags_with_children = TagAnnotation.objects.values('source_tag').distinct().count()
            
            # Count PS and QU records with annotations
            ps_with_tags = UnifiedAnnotation.objects.values('text_record').distinct().count()
            qu_with_tags = QUAnnotation.objects.filter(tag__isnull=False).values('text_record').distinct().count()
            
            return {
                'success': True,
                'statistics': {
                    'total_tags': total_tags,
                    'tags_with_children': tags_with_children,
                    'root_tags': total_tags - tags_with_children,
                    'ps_with_tags': ps_with_tags,
                    'qu_with_tags': qu_with_tags,
                    'total_connections': ps_with_tags + qu_with_tags
                }
            }
            
        except Exception as e:
            logger.error(f"Visualization statistics generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
