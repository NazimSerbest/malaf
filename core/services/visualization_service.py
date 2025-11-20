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
    
    def get_tag_details_data(self, tag_id: int) -> Dict[str, Any]:
        """Get detailed connection data for a specific tag - optimized for popup display"""
        try:
            from core.models import UnifiedAnnotation

            # Get the tag
            tag = Tag.objects.get(id=tag_id)

            connections_data = []

            # Hierarchical connections (tag->tag) involving this tag
            tag_annotations = UnifiedAnnotation.objects.filter(
                source_type='tag', target_type='tag'
            ).filter(
                Q(source_id=tag_id) | Q(target_id=tag_id)
            ).select_related()

            for annotation in tag_annotations:
                source_tag = annotation.get_source_object()
                target_tag = annotation.get_target_object()

                if not source_tag or not target_tag:
                    continue

                connections_data.append({
                    'source': source_tag.id,
                    'target': target_tag.id,
                    'source_code': source_tag.id,
                    'target_code': target_tag.id,
                    'type': 'hierarchical',
                    'source_name': source_tag.name,
                    'target_name': target_tag.name,
                })

            # PS connections to this tag
            ps_annotations = UnifiedAnnotation.objects.filter(
                source_type='ps', target_type='tag', target_id=tag_id
            ).select_related()

            for annotation in ps_annotations:
                ps_record = annotation.get_source_object()

                if not ps_record:
                    continue

                connections_data.append({
                    'source': f'ps_{ps_record.id}',
                    'target': tag.id,
                    'target_code': tag.id,
                    'type': 'ps_connection',
                    'source_name': ps_record.name,
                    'target_name': tag.name,
                })

            # QU connections to this tag
            qu_annotations = UnifiedAnnotation.objects.filter(
                source_type='qu', target_type='tag', target_id=tag_id
            ).select_related()

            for annotation in qu_annotations:
                qu_record = annotation.get_source_object()

                if not qu_record:
                    continue

                connections_data.append({
                    'source': f'qu_{qu_record.id}',
                    'target': tag.id,
                    'target_code': tag.id,
                    'type': 'qu_connection',
                    'source_name': qu_record.name,
                    'target_name': tag.name,
                })

            return {
                'success': True,
                'tag': {
                    'id': tag.id,
                    'name': tag.name,
                    'rgb': tag.rgb
                },
                'connections': connections_data,
                'total_connections': len(connections_data)
            }

        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with id {tag_id} not found'
            }
        except Exception as e:
            logger.error(f"Tag details data generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

    def get_tag_visualization_data(self, mode: str = 'hierarchical', tag_id: str = None, search_term: str = None) -> Dict[str, Any]:
        """Get tag visualization data for different modes using the new UnifiedAnnotation system"""
        try:
            from core.models import UnifiedAnnotation
            from core.services.tag_service import TagService

            # Get all tags
            tags_query = Tag.objects.all()
            if search_term:
                tags_query = tags_query.filter(
                    Q(name__icontains=search_term) | Q(id__icontains=search_term)
                )

            tags = list(tags_query.values('id', 'name', 'rgb', 'url'))

            # Get descendant counts for node sizing
            tag_service = TagService()
            descendant_result = tag_service.get_descendant_counts_for_all_tags()
            if not descendant_result.get('success'):
                logger.warning(f"Failed to get descendant counts: {descendant_result.get('error', 'Unknown error')}")
                # Fall back to using 1 as default descendant count
                descendant_counts = {tag['id']: 1 for tag in tags}
            else:
                descendant_counts = descendant_result['descendant_counts']

            # Calculate connection counts for each tag (for filtering and display)
            tag_connection_counts = {}
            for tag in tags:
                tag_connection_counts[tag['id']] = {
                    'connections': 0,
                    'hierarchical_connections': 0,
                    'ps_connections': 0,
                    'qu_connections': 0,
                    'descendants': descendant_counts.get(tag['id'], 1)  # Include descendant count
                }

            # Get connections data
            connections_data = []

            # Hierarchical connections using UnifiedAnnotation (tag->tag)
            if mode in ['hierarchical', 'combined']:
                tag_annotations = UnifiedAnnotation.objects.filter(
                    source_type='tag', target_type='tag'
                ).select_related()

                for annotation in tag_annotations:
                    source_tag = annotation.get_source_object()
                    target_tag = annotation.get_target_object()

                    if not source_tag or not target_tag:
                        continue

                    # Update connection counts for all tags (don't filter by tag_id)
                    if source_tag.id in tag_connection_counts:
                        tag_connection_counts[source_tag.id]['hierarchical_connections'] += 1
                        tag_connection_counts[source_tag.id]['connections'] += 1
                    if target_tag.id in tag_connection_counts:
                        tag_connection_counts[target_tag.id]['hierarchical_connections'] += 1
                        tag_connection_counts[target_tag.id]['connections'] += 1

                    connections_data.append({
                        'source': source_tag.id,
                        'target': target_tag.id,
                        'source_code': source_tag.id,
                        'target_code': target_tag.id,
                        'type': 'hierarchical',
                        'source_name': source_tag.name,
                        'target_name': target_tag.name,
                    })

            # PS connections using UnifiedAnnotation
            if mode in ['ps_connections', 'combined']:
                ps_annotations = UnifiedAnnotation.objects.filter(
                    source_type='ps', target_type='tag'
                ).select_related()

                for annotation in ps_annotations:
                    ps_record = annotation.get_source_object()
                    tag_record = annotation.get_target_object()

                    if not ps_record or not tag_record:
                        continue

                    # Update connection counts for all tags (don't filter by tag_id)

                    # Update connection counts
                    if tag_record.id in tag_connection_counts:
                        tag_connection_counts[tag_record.id]['ps_connections'] += 1
                        tag_connection_counts[tag_record.id]['connections'] += 1

                    connections_data.append({
                        'source': f'ps_{ps_record.id}',
                        'target': tag_record.id,
                        'target_code': tag_record.id,
                        'type': 'ps_connection',
                        'source_name': ps_record.name,
                        'target_name': tag_record.name,
                    })

            # QU connections using UnifiedAnnotation
            if mode in ['qu_connections', 'combined']:
                qu_annotations = UnifiedAnnotation.objects.filter(
                    source_type='qu', target_type='tag'
                ).select_related()

                for annotation in qu_annotations:
                    qu_record = annotation.get_source_object()
                    tag_record = annotation.get_target_object()

                    if not qu_record or not tag_record:
                        continue

                    # Update connection counts for all tags (don't filter by tag_id)

                    # Update connection counts
                    if tag_record.id in tag_connection_counts:
                        tag_connection_counts[tag_record.id]['qu_connections'] += 1
                        tag_connection_counts[tag_record.id]['connections'] += 1

                    connections_data.append({
                        'source': f'qu_{qu_record.id}',
                        'target': tag_record.id,
                        'target_code': tag_record.id,
                        'type': 'qu_connection',
                        'source_name': qu_record.name,
                        'target_name': tag_record.name,
                    })

            # Add connection counts and descendant counts to tags
            for tag in tags:
                counts = tag_connection_counts.get(tag['id'], {})
                tag.update(counts)
                # Override connections with descendants for node sizing
                tag['connections'] = counts.get('descendants', 1)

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
    
    def get_tag_ps_connections(self, tag_id: str = None) -> Dict[str, Any]:
        """Get PS connections for a specific tag using the UnifiedAnnotation system"""
        try:
            from core.models import UnifiedAnnotation

            if tag_id:
                tag = Tag.objects.get(id=int(tag_id))
                ps_annotations = UnifiedAnnotation.objects.filter(
                    source_type='ps', target_type='tag', target_id=tag.id
                )
            else:
                ps_annotations = UnifiedAnnotation.objects.filter(
                    source_type='ps', target_type='tag'
                )

            ps_entries = []
            for annotation in ps_annotations:
                ps_record = annotation.get_source_object()
                if ps_record:
                    ps_entries.append({
                        'id': ps_record.id,
                        'name': ps_record.name,
                        'content_text': ps_record.content_text
                    })

            return {
                'success': True,
                'ps_entries': ps_entries,
                'total_connections': len(ps_entries)
            }

        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with id {tag_id} not found'
            }
        except Exception as e:
            logger.error(f"PS connections generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_tag_qu_connections(self, tag_id: str = None) -> Dict[str, Any]:
        """Get QU connections for a specific tag using the UnifiedAnnotation system"""
        try:
            from core.models import UnifiedAnnotation

            if tag_id:
                tag = Tag.objects.get(id=int(tag_id))
                qu_annotations = UnifiedAnnotation.objects.filter(
                    source_type='qu', target_type='tag', target_id=tag.id
                )
            else:
                qu_annotations = UnifiedAnnotation.objects.filter(
                    source_type='qu', target_type='tag'
                )

            qu_entries = []
            for annotation in qu_annotations:
                qu_record = annotation.get_source_object()
                if qu_record:
                    qu_entries.append({
                        'id': qu_record.id,
                        'name': qu_record.name,
                        'answer': qu_record.answer
                    })

            return {
                'success': True,
                'qu_entries': qu_entries,
                'total_connections': len(qu_entries)
            }

        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with id {tag_id} not found'
            }
        except Exception as e:
            logger.error(f"QU connections generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_visualization_statistics(self) -> Dict[str, Any]:
        """Get visualization statistics using the UnifiedAnnotation system"""
        try:
            total_tags = Tag.objects.count()

            # Count tags with children using UnifiedAnnotation (tag->tag relationships)
            tags_with_children = UnifiedAnnotation.objects.filter(
                source_type='tag', target_type='tag'
            ).values('source_id').distinct().count()

            # Count PS and QU records with annotations
            ps_with_tags = UnifiedAnnotation.objects.filter(
                source_type='ps', target_type='tag'
            ).values('source_id').distinct().count()

            qu_with_tags = UnifiedAnnotation.objects.filter(
                source_type='qu', target_type='tag'
            ).values('source_id').distinct().count()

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

    def get_hyperlink_preview_visualization_data(self, tag_id: str) -> Dict[str, Any]:
        """Get focused tag visualization data for hyperlink preview - grandparents, grandchildren, and hierarchical connections only (no PS/QU)"""
        import time
        start_time = time.time()
        try:
            from core.models import UnifiedAnnotation

            # Get the root tag
            root_tag = Tag.objects.get(id=tag_id)
            logger.info(f"Starting visualization data generation for tag {tag_id} ({root_tag.name})")

            # Get all related tag IDs in a single optimized query
            # Use a recursive CTE-like approach with limited depth to avoid performance issues
            related_tag_ids = set()
            visited_ids = set()

            # Start with direct relationships
            current_level_ids = {root_tag.id}

            # Level 1: direct parents and children
            parent_ids = set()
            child_ids = set()

            # Get all hierarchical connections involving the root tag
            root_connections = UnifiedAnnotation.objects.filter(
                source_type='tag', target_type='tag'
            ).filter(
                Q(source_id=root_tag.id) | Q(target_id=root_tag.id)
            ).values_list('source_id', 'target_id')

            for source_id, target_id in root_connections:
                if source_id == root_tag.id:
                    child_ids.add(target_id)
                else:
                    parent_ids.add(source_id)

            related_tag_ids.update([root_tag.id] + list(parent_ids) + list(child_ids))

            # Level 2: grandparents and grandchildren (limited to avoid explosion)
            grandparent_ids = set()
            grandchild_ids = set()

            if parent_ids:
                grandparent_connections = UnifiedAnnotation.objects.filter(
                    source_type='tag', target_type='tag', target_id__in=list(parent_ids)
                ).values_list('source_id', flat=True)[:10]  # Limit to 10 grandparents
                grandparent_ids.update(grandparent_connections)

            if child_ids:
                grandchild_connections = UnifiedAnnotation.objects.filter(
                    source_type='tag', target_type='tag', source_id__in=list(child_ids)
                ).values_list('target_id', flat=True)[:10]  # Limit to 10 grandchildren
                grandchild_ids.update(grandchild_connections)

            related_tag_ids.update(grandparent_ids)
            related_tag_ids.update(grandchild_ids)

            # Limit total tags to prevent performance issues (max 50 tags for visualization)
            if len(related_tag_ids) > 50:
                # Keep root, parents, children, and sample from grandparents/grandchildren
                priority_ids = {root_tag.id} | parent_ids | child_ids
                remaining_slots = 50 - len(priority_ids)
                extra_ids = (grandparent_ids | grandchild_ids) - priority_ids
                if remaining_slots > 0:
                    priority_ids.update(list(extra_ids)[:remaining_slots])
                related_tag_ids = priority_ids

            # Get all related tags in a single query
            related_tags = list(Tag.objects.filter(id__in=related_tag_ids).values('id', 'name', 'rgb', 'url'))

            # Get all hierarchical connections between related tags in a single query
            connections_data = []
            if len(related_tag_ids) > 1:
                tag_connections = UnifiedAnnotation.objects.filter(
                    source_type='tag', target_type='tag',
                    source_id__in=related_tag_ids, target_id__in=related_tag_ids
                )

                # Build a lookup dict for faster tag access
                tag_lookup = {tag['id']: tag for tag in related_tags}

                for annotation in tag_connections:
                    source_tag = tag_lookup.get(annotation.source_id)
                    target_tag = tag_lookup.get(annotation.target_id)

                    if source_tag and target_tag:
                        connections_data.append({
                            'source': source_tag['id'],
                            'target': target_tag['id'],
                            'type': 'hierarchical',
                            'source_name': source_tag['name'],
                            'target_name': target_tag['name'],
                        })

            # Calculate simple connection counts (just based on degree in this subgraph)
            tag_connection_counts = {}
            for tag in related_tags:
                connection_count = sum(1 for conn in connections_data
                                     if conn['source'] == tag['id'] or conn['target'] == tag['id'])
                tag_connection_counts[tag['id']] = {
                    'connections': max(1, connection_count),  # At least 1 for visibility
                    'hierarchical_connections': connection_count,
                    'descendants': max(1, connection_count)  # Use connection count as size proxy
                }

            # Prepare final tags data
            tags_data = []
            for tag in related_tags:
                counts = tag_connection_counts.get(tag['id'], {'connections': 1, 'hierarchical_connections': 0, 'descendants': 1})
                tag_data = dict(tag)
                tag_data.update(counts)
                tags_data.append(tag_data)

            end_time = time.time()
            logger.info(f"Visualization data generation completed in {end_time - start_time:.2f} seconds. Tags: {len(tags_data)}, Connections: {len(connections_data)}")

            return {
                'success': True,
                'tags': tags_data,
                'connections': connections_data,
                'root_tag_id': root_tag.id,
                'total_tags': len(tags_data),
                'total_connections': len(connections_data)
            }

        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with id {tag_id} not found'
            }
        except Exception as e:
            logger.error(f"Hyperlink preview visualization data generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
