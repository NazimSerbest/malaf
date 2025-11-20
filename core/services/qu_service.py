"""
QU Service - Handles QU record operations and business logic
"""

import logging
import re
from typing import Dict, Any, List, Optional, Tuple
from django.db.models import Q
from django.urls import reverse
from core.models import PS, Tag, QU

logger = logging.getLogger(__name__)


class QUService:
    """Service for QU record operations"""
    
    def __init__(self):
        pass
    
    def get_qu_records(self, filters: Dict[str, Any] = None) -> List[QU]:
        """Get QU records with optional filtering"""
        queryset = QU.objects.all()
        
        if filters:
            if 'name' in filters:
                name_query = Q()
                for name in filters['name']:
                    name_query = name_query | Q(name__icontains=name)
                queryset = queryset.filter(name_query)
            
            if 'answer' in filters:
                queryset = queryset.filter(answer__icontains=filters['answer'])
            
            if 'id_min' in filters:
                queryset = queryset.filter(id__gte=filters['id_min'])
            
            if 'id_max' in filters:
                queryset = queryset.filter(id__lte=filters['id_max'])
        
        return list(queryset)
    
    def search_qu_by_hyperlink(self, table: str, code: str) -> Dict[str, Any]:
        """Search QU records by hyperlink reference using the new standoff annotation system"""
        try:
            search_pattern = f'{table}_{code}_'
            
            # Search in QU table using the new annotation system
            qu_queryset = QU.objects.none()  # Start with empty queryset
            
            if table.lower() == 'tag' and code:
                # Use the new annotation system for tag searches
                from core.models import UnifiedAnnotation, Tag
                try:
                    tag = Tag.objects.get(id=code)
                    # Get all QU records that have annotations with this tag
                    annotated_qu_ids = UnifiedAnnotation.objects.filter(
                        source_type='qu', target_type='tag', target_id=tag.id
                    ).values_list('source_id', flat=True).distinct()
                    qu_queryset = QU.objects.filter(id__in=annotated_qu_ids)
                except Tag.DoesNotExist:
                    pass
            elif table.lower() == 'ps' and code:
                # Use the new annotation system for PS searches
                from core.models import UnifiedAnnotation, PS
                try:
                    ps_record = PS.objects.get(id=code)
                    # Get all QU records that have annotations with this PS record
                    annotated_qu_ids = UnifiedAnnotation.objects.filter(
                        source_type='qu', target_type='ps', target_id=ps_record.id
                    ).values_list('source_id', flat=True).distinct()
                    qu_queryset = QU.objects.filter(id__in=annotated_qu_ids)
                except PS.DoesNotExist:
                    pass
            else:
                # Fallback to old bracket system for other searches or if code is not found
                qu_queryset = QU.objects.filter(
                    Q(name__icontains=search_pattern) |
                    Q(answer__icontains=search_pattern)
                )
            
            # Search in PS table using the new annotation system
            from core.models import PS
            ps_queryset = PS.objects.none()  # Start with empty queryset
            
            if table.lower() == 'tag' and code:
                # Use the new annotation system for tag searches
                from core.models import UnifiedAnnotation, Tag
                try:
                    tag = Tag.objects.get(id=code)
                    # Get all PS records that have annotations with this tag
                    annotated_ps_ids = UnifiedAnnotation.objects.filter(
                        source_type='ps', target_type='tag', target_id=tag.id
                    ).values_list('source_id', flat=True).distinct()
                    ps_queryset = PS.objects.filter(id__in=annotated_ps_ids)
                except Tag.DoesNotExist:
                    pass
            else:
                # For non-tag searches, search in content_text field only
                ps_queryset = PS.objects.filter(
                    Q(content_text__icontains=search_pattern)
                )
            
            # Search in Tag table
            tag_queryset = Tag.objects.filter(
                Q(name__icontains=search_pattern) |
                Q(fileable_under__icontains=search_pattern)
            )
            
            return {
                'success': True,
                'qu_results': list(qu_queryset),
                'ps_results': list(ps_queryset),
                'tag_results': list(tag_queryset),
                'search_pattern': search_pattern
            }
            
        except Exception as e:
            logger.error(f"QU hyperlink search failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def update_qu_record(self, qu_id: int, field: str, value: str) -> Dict[str, Any]:
        """Update a QU record field"""
        try:
            qu = QU.objects.get(id=qu_id)
            setattr(qu, field, value)
            qu.save()
            
            return {
                'success': True,
                'message': f'QU record {qu.name} updated successfully'
            }
        except QU.DoesNotExist:
            return {
                'success': False,
                'error': f'QU record with ID {qu_id} not found'
            }
        except Exception as e:
            logger.error(f"Error updating QU record: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def save_inline_edit(self, qu_id: int, field: str, value: str) -> Dict[str, Any]:
        """Save inline edit for QU record with hyperlink processing"""
        try:
            qu = QU.objects.get(id=qu_id)
            
            # Update the field
            if field == 'answer':
                qu.answer = value
                qu.save()
                
                # Process the answer to show hyperlinks properly
                text_with_links, object_names = self._parse_hyperlinks(qu.answer, 'qu')
                
                # Add inline-hyperlink class to content-hyperlink spans for hover functionality
                text_with_links = re.sub(r'<span class="content-hyperlink"', '<span class="content-hyperlink inline-hyperlink"', text_with_links)
                
                # Add object-id attributes to spans for matching
                for obj_info in object_names:
                    if obj_info.get('code'):
                        # Find spans that contain this object and add the data attribute
                        pattern = rf'<span class="content-hyperlink inline-hyperlink"[^>]*>([^<]*)</span>'
                        def replace_with_code(match):
                            span_content = match.group(1)
                            if span_content == obj_info['snippet']:
                                return f'<span class="content-hyperlink inline-hyperlink" data-code="{obj_info["code"]}">{span_content}</span>'
                            return match.group(0)
                        text_with_links = re.sub(pattern, replace_with_code, text_with_links)
                
                # Clean the content while preserving line breaks
                text_with_links = text_with_links.strip()
                text_with_links = re.sub(r'[ \t]+', ' ', text_with_links)
                
                names_html = ''
                if object_names:
                    # Group hyperlinks by RGB color and deduplicate by name
                    color_groups = {}
                    for obj in object_names:
                        color = obj.get('rgb', '#666666')
                        if color not in color_groups:
                            color_groups[color] = []
                        if obj['name'] not in [existing['name'] for existing in color_groups[color]]:
                            color_groups[color].append(obj)
                    
                    # Create HTML for grouped hyperlinks
                    for color, objects in color_groups.items():
                        names_html += f'<div class="hyperlink-group" style="color: {color};">'
                        for obj in objects:
                            names_html += f'<span class="hyperlink-name" data-code="{obj["code"]}">{obj["name"]}</span>'
                        names_html += '</div>'
                
                return {
                    'success': True,
                    'html': text_with_links,
                    'names_html': names_html,
                    'object_count': len(object_names)
                }
            else:
                # For non-answer fields, just update and return success
                setattr(qu, field, value)
                qu.save()
                
                return {
                    'success': True,
                    'message': f'QU record {qu.name} updated successfully'
                }
            
        except QU.DoesNotExist:
            return {
                'success': False,
                'error': 'QU object not found'
            }
        except Exception as e:
            logger.error(f"Error saving inline edit: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_qu_statistics(self) -> Dict[str, Any]:
        """Get QU record statistics"""
        total_qu = QU.objects.count()
        qu_with_tags = QU.objects.filter(answer__icontains='[object=').count()
        
        return {
            'success': True,
            'statistics': {
                'total_qu': total_qu,
                'qu_with_tags': qu_with_tags,
                'qu_without_tags': total_qu - qu_with_tags,
                'percentage_tagged': (qu_with_tags / total_qu * 100) if total_qu > 0 else 0
            }
        }
    
    def _parse_hyperlinks(self, text: str, current_table: str = None) -> Tuple[str, List[Dict[str, Any]]]:
        """Parse hyperlinks in format [object=Table_Code_Instance]Snippet[/object]"""
        if not text:
            return text, []
        
        pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
        object_names = []
        seen_objects = set()
        
        def replace_hyperlink(match):
            nonlocal object_names, seen_objects
            object_specs = match.group(1)
            hyperlink_text = match.group(2)
            object_list = [obj.strip() for obj in object_specs.split('|')]
            
            # Collect colors for this hyperlink
            colors_for_hyperlink = []
            hyperlink_objects = []
            
            for obj_spec in object_list:
                obj_parts = obj_spec.split('_')
                if len(obj_parts) >= 3:
                    table_name = obj_parts[0]
                    code = obj_parts[1]
                    instance = obj_parts[2]
                    
                    # Create unique identifier for deduplication
                    unique_id = f"{table_name}_{code}_{instance}"
                    
                    # Use the search_by_hyperlink URL for all tables
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table={table_name}&code={code}'
                    
                    if table_name.lower() == 'tag':
                        try:
                            # For tags, try to get by code directly first
                            ph = Tag.objects.get(id=code)
                            if ph.name:
                                rgb_color = ph.rgb if ph.rgb else '#666666'
                                colors_for_hyperlink.append(rgb_color)
                                hyperlink_objects.append({
                                    'name': ph.name, 
                                    'rgb': rgb_color, 
                                    'url': url,
                                    'unique_id': unique_id,
                                    'table_name': table_name,
                                    'code': code,
                                    'instance': instance
                                })
                        except Tag.DoesNotExist:
                            pass
                    elif table_name.lower() == 'ps':
                        try:
                            ps = PS.objects.get(id=code)
                            if ps.name:
                                colors_for_hyperlink.append('#666666')
                                hyperlink_objects.append({
                                    'name': ps.name, 
                                    'rgb': '#666666', 
                                    'url': url,
                                    'unique_id': unique_id,
                                    'table_name': table_name,
                                    'code': code,
                                    'instance': instance
                                })
                        except PS.DoesNotExist:
                            pass
                    elif table_name.lower() == 'qu':
                        try:
                            qu = QU.objects.get(id=code)
                            if qu.name:
                                colors_for_hyperlink.append('#666666')
                                hyperlink_objects.append({
                                    'name': qu.name, 
                                    'rgb': '#666666', 
                                    'url': url,
                                    'unique_id': unique_id,
                                    'table_name': table_name,
                                    'code': code,
                                    'instance': instance
                                })
                        except QU.DoesNotExist:
                            pass
            
            # Add objects to the list only if not seen before
            for obj in hyperlink_objects:
                if obj['unique_id'] not in seen_objects:
                    object_names.append({
                        'name': obj['name'], 
                        'rgb': obj['rgb'], 
                        'url': obj['url'],
                        'table_name': obj.get('table_name', ''),
                        'code': obj.get('code', ''),
                        'instance': obj.get('instance', ''),
                        'snippet': hyperlink_text
                    })
                    seen_objects.add(obj['unique_id'])
            
            # Create colored span for the hyperlink text
            if colors_for_hyperlink:
                # Mix colors if multiple
                if len(colors_for_hyperlink) == 1:
                    mixed_color = colors_for_hyperlink[0]
                else:
                    mixed_color = self._mix_colors(colors_for_hyperlink)
                
                # Escape HTML in hyperlink text
                escaped_hyperlink_text = hyperlink_text.replace('<', '&lt;').replace('>', '&gt;')
                
                return f'<span class="content-hyperlink" style="color: {mixed_color}; font-weight: bold;">{escaped_hyperlink_text}</span>'
            else:
                # No valid objects found, return original text
                return hyperlink_text
        
        # Replace all hyperlinks in the text
        processed_text = re.sub(pattern, replace_hyperlink, text)
        
        return processed_text, object_names
    
    def _mix_colors(self, colors: List[str]) -> str:
        """Mix multiple colors to create a single color"""
        if not colors:
            return '#666666'
        
        if len(colors) == 1:
            return colors[0]
        
        # Convert hex colors to RGB
        rgb_colors = []
        for color in colors:
            if color.startswith('#'):
                color = color[1:]
                r = int(color[0:2], 16)
                g = int(color[2:4], 16)
                b = int(color[4:6], 16)
                rgb_colors.append((r, g, b))
        
        if not rgb_colors:
            return '#666666'
        
        # Average the RGB values
        avg_r = sum(r for r, g, b in rgb_colors) // len(rgb_colors)
        avg_g = sum(g for r, g, b in rgb_colors) // len(rgb_colors)
        avg_b = sum(b for r, g, b in rgb_colors) // len(rgb_colors)
        
        # Convert back to hex
        return f'#{avg_r:02x}{avg_g:02x}{avg_b:02x}'
