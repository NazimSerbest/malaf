import re
import logging
from typing import List, Dict, Any, Optional
from django.db import transaction
from django.db.models import Q, F
from core.models import Tag, PS, QU, UnifiedAnnotation
from collections import defaultdict

logger = logging.getLogger(__name__)


class TagService:
    """Service for handling tag-related operations"""
    
    def __init__(self):
        pass
    
    def create_tag(self, name: str, code: str = None, fileable_under: str = None, 
                   rgb: str = None, url: str = None) -> Dict[str, Any]:
        """Create a new tag"""
        try:
            # Generate code if not provided
            if not code:
                code = self._generate_code_from_name(name)
            
            # Check if code already exists
            if Tag.objects.filter(code=code).exists():
                return {
                    'success': False,
                    'error': f'Tag with code "{code}" already exists'
                }
            
            # Create the tag
            tag = Tag.objects.create(
                name=name,
                code=code,
                fileable_under=fileable_under,
                rgb=rgb,
                url=url
            )
            
            logger.info(f"Tag created: {tag.code} - {tag.name}")
            return {
                'success': True,
                'tag': tag,
                'message': f'Tag "{tag.name}" created successfully'
            }
            
        except Exception as e:
            logger.error(f"Tag creation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def update_tag(self, tag_id: int, **kwargs) -> Dict[str, Any]:
        """Update an existing tag"""
        try:
            tag = Tag.objects.get(id=tag_id)
            
            # Check if code is being changed and if it conflicts
            if 'code' in kwargs and kwargs['code'] != tag.code:
                if Tag.objects.filter(code=kwargs['code']).exists():
                    return {
                        'success': False,
                        'error': f'Tag with code "{kwargs["code"]}" already exists'
                    }
            
            # Update fields
            for field, value in kwargs.items():
                if hasattr(tag, field):
                    setattr(tag, field, value)
            
            tag.save()
            
            logger.info(f"Tag updated: {tag.code} - {tag.name}")
            return {
                'success': True,
                'tag': tag,
                'message': f'Tag "{tag.name}" updated successfully'
            }
            
        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with ID {tag_id} not found'
            }
        except Exception as e:
            logger.error(f"Tag update failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def delete_tag(self, tag_id: int) -> Dict[str, Any]:
        """Delete a tag and update all references"""
        try:
            tag = Tag.objects.get(id=tag_id)
            old_code = tag.code
            
            # Check if tag is referenced anywhere
            references = self._find_tag_references(tag.code)
            
            if references['total_references'] > 0:
                return {
                    'success': False,
                    'error': f'Cannot delete tag "{tag.name}" - it is referenced in {references["total_references"]} places',
                    'references': references
                }
            
            # Delete the tag
            tag_name = tag.name
            tag.delete()
            
            logger.info(f"Tag deleted: {old_code} - {tag_name}")
            return {
                'success': True,
                'message': f'Tag "{tag_name}" deleted successfully'
            }
            
        except Tag.DoesNotExist:
            return {
                'success': False,
                'error': f'Tag with ID {tag_id} not found'
            }
        except Exception as e:
            logger.error(f"Tag deletion failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def search_tags(self, query: str, limit: int = 50) -> List[Tag]:
        """Search tags by name or code"""
        if not query:
            return Tag.objects.all()[:limit]
        
        return Tag.objects.filter(
            Q(name__icontains=query) | Q(code__icontains=query)
        )[:limit]
    
    def get_tag_hierarchy(self) -> Dict[str, Any]:
        """Build tag hierarchy using UnifiedAnnotation edges (source_type='tag', target_type='tag').

        Returns nodes with RGB for frontend coloring. Uses a cache key 'tag_hierarchy_v1'
        but builds internal adjacency from UA caches to avoid heavy ORM loops.
        """
        try:
            from django.core.cache import cache

            cache_key = 'tag_hierarchy_v1'
            cached = None
            try:
                cached = cache.get(cache_key)
            except Exception:
                cached = None
            if cached is not None:
                return {'success': True, **cached}

            # Load all tags (id, name, rgb, url)
            tags = list(Tag.objects.only('id', 'name', 'rgb', 'url').order_by('name'))
            id_to_node = {
                t.id: {
                    'id': t.id,
                    'name': t.name,
                    'code': f'tag_{t.id:03d}_{t.name.replace(" ", "")}',
                    'rgb': t.rgb or '#666666',
                    'url': t.url,
                    'children': []
                }
                for t in tags
            }

            # Get UA-based parent->children adjacency
            parent_to_children = cache.get('ua_tag_parent_children_v1')
            if parent_to_children is None:
                built = self.build_unified_annotation_hierarchy_cache()
                if not built.get('success'):
                    return built
                parent_to_children = {k: list(v) for k, v in built['parent_to_children'].items()}

            # Compute children set and roots
            all_ids = set(id_to_node.keys())
            children_ids = set()
            for parent_id_str, child_list in parent_to_children.items():
                try:
                    parent_id = int(parent_id_str)
                except Exception:
                    continue
                for cid in child_list or []:
                    children_ids.add(int(cid))

            root_ids = [i for i in all_ids if i not in children_ids]

            # Build hierarchy recursively
            def build_children(parent_id):
                child_ids = parent_to_children.get(str(parent_id)) or parent_to_children.get(parent_id) or []
                nodes = []
                for cid in child_ids:
                    cid_int = int(cid)
                    node = id_to_node.get(cid_int)
                    if not node:
                        continue
                    # Create a shallow copy to avoid cross-branch child list sharing
                    node_copy = {
                        'id': node['id'],
                        'name': node['name'],
                        'code': node['code'],
                        'rgb': node['rgb'],
                        'url': node['url'],
                        'children': build_children(cid_int)
                    }
                    nodes.append(node_copy)
                nodes.sort(key=lambda x: (x['name'] or '').lower())
                return nodes

            hierarchy = []
            for rid in sorted(root_ids):
                root = id_to_node.get(rid)
                if not root:
                    continue
                hierarchy.append({
                    'id': root['id'],
                    'name': root['name'],
                    'code': root['code'],
                    'rgb': root['rgb'],
                    'url': root['url'],
                    'children': build_children(rid)
                })

            result = {'hierarchy': hierarchy, 'total_tags': len(tags)}
            try:
                cache.set(cache_key, result, None)
            except Exception:
                pass

            return {'success': True, **result}
        except Exception as e:
            logger.error(f"Tag hierarchy generation failed: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def get_cached_tag_hierarchy(self) -> Dict[str, Any]:
        """Return cached tag hierarchy payload, rebuilding if missing.

        Ensures callers always get a successful structure {'success': True, 'hierarchy': [...], 'total_tags': N}
        """
        try:
            from django.core.cache import cache
            cache_key = 'tag_hierarchy_v1'
            cached = None
            try:
                cached = cache.get(cache_key)
            except Exception:
                cached = None
            if cached is not None:
                return {'success': True, **cached}
            # Rebuild via existing API
            return self.get_tag_hierarchy()
        except Exception as e:
            logger.error(f"Fetching cached tag hierarchy failed: {str(e)}")
            return {'success': False, 'error': str(e)}

    def build_unified_annotation_hierarchy_cache(self) -> Dict[str, Any]:
        """Build and cache tag hierarchy adjacency from UnifiedAnnotation (source_type='tag').

        Produces two cached items:
        - 'ua_tag_parent_children_v1': {parent_id: [child_id, ...]}
        - 'ua_tag_name_to_ids_v1': {name: [id, ...]}
        """
        try:
            from django.core.cache import cache
            # Build name map
            tags = list(Tag.objects.only('id', 'name'))
            name_to_ids = {}
            for t in tags:
                if t.name:
                    name_to_ids.setdefault(t.name, set()).add(t.id)

            # Build parent->children from UA in one bulk read
            parent_to_children = {}
            edges = UnifiedAnnotation.objects.filter(
                source_type='tag',
                target_type='tag'
            ).values_list('target_id', 'source_id')  # (parent_id, child_id)
            for parent_id, child_id in edges:
                parent_to_children.setdefault(int(parent_id), set()).add(int(child_id))

            cache.set('ua_tag_parent_children_v1', {k: list(v) for k, v in parent_to_children.items()}, None)
            cache.set('ua_tag_name_to_ids_v1', {k: list(v) for k, v in name_to_ids.items()}, None)
            return {'success': True, 'parent_to_children': parent_to_children, 'name_to_ids': name_to_ids}
        except Exception as e:
            logger.error(f"Building UA hierarchy cache failed: {str(e)}")
            return {'success': False, 'error': str(e)}

    def get_descendant_ids_for_names(self, tag_names: List[str]) -> Dict[str, Any]:
        """Get transitive descendant tag IDs (including the tag itself) for given tag names.

        Uses a cached parent->children adjacency built from Tag.fileable_under markup
        (fast, Tag-only) and traverses it to include all depths. Avoids UnifiedAnnotation.

        Returns {'success': True, 'by_name': {name: set_of_ids}, 'all_ids': set_of_all_ids}
        If a name is not found, its set will be empty.
        """
        try:
            # Try to load UA-based adjacency and name map from cache, build if missing
            from django.core.cache import cache
            parent_to_children = cache.get('ua_tag_parent_children_v1')
            name_to_ids = cache.get('ua_tag_name_to_ids_v1')

            if parent_to_children is None or name_to_ids is None:
                built = self.build_unified_annotation_hierarchy_cache()
                if not built.get('success'):
                    return built
                parent_to_children = {k: set(v) for k, v in built['parent_to_children'].items()}
                name_to_ids = {k: set(v) for k, v in built['name_to_ids'].items()}
            else:
                parent_to_children = {int(k): set(v) for k, v in parent_to_children.items()} if isinstance(parent_to_children, dict) else {}
                name_to_ids = {k: set(v) for k, v in name_to_ids.items()} if isinstance(name_to_ids, dict) else {}

            # DFS to collect descendants
            def collect_descendants(start_ids):
                collected = set()
                stack = list(start_ids)
                while stack:
                    current = stack.pop()
                    if current in collected:
                        continue
                    collected.add(current)
                    for child in parent_to_children.get(current, ()):  # may be empty
                        if child not in collected:
                            stack.append(child)
                return collected

            result_by_name = {}
            all_ids = set()
            for name in tag_names:
                start_ids = name_to_ids.get(name, set())
                descendants = collect_descendants(start_ids)
                result_by_name[name] = descendants
                all_ids |= descendants

            return {'success': True, 'by_name': result_by_name, 'all_ids': all_ids}
        except Exception as e:
            logger.error(f"Computing descendant ids for names failed: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def preview_cleanup_duplicate_tags(self) -> Dict[str, Any]:
        """Preview cleanup of duplicate tags without making changes"""
        try:
            from core.models import PS
            
            # Find duplicates by name
            duplicates = self._find_duplicate_tags()
            
            if not duplicates:
                return {
                    'success': True,
                    'preview': {
                        'would_clean': 0,
                        'total_records': PS.objects.count(),
                        'preview_data': []
                    }
                }
            
            # Count total PS records
            total_records = PS.objects.count()
            
            # Generate preview data for first few duplicates
            preview_data = []
            would_clean = 0
            
            for duplicate_group in duplicates[:5]:  # Show first 5 groups
                primary_tag = duplicate_group[0]
                duplicate_tags = duplicate_group[1:]
                
                for duplicate_tag in duplicate_tags:
                    # Find a sample PS record that uses this duplicate tag
                    sample_ps = PS.objects.filter(content_text__icontains=duplicate_tag.code).first()
                    
                    if sample_ps:
                        # Show what the text would look like before and after
                        original_text = sample_ps.content_text
                        cleaned_text = original_text.replace(duplicate_tag.code, primary_tag.code)
                        
                        preview_data.append({
                            'ps_name': sample_ps.name,
                            'original': original_text[:200] + '...' if len(original_text) > 200 else original_text,
                            'cleaned': cleaned_text[:200] + '...' if len(cleaned_text) > 200 else cleaned_text,
                            'duplicate_tag': duplicate_tag.name,
                            'primary_tag': primary_tag.name
                        })
                    
                    would_clean += 1
            
            return {
                'success': True,
                'preview': {
                    'would_clean': would_clean,
                    'total_records': total_records,
                    'preview_data': preview_data
                }
            }
            
        except Exception as e:
            logger.error(f"Duplicate tag cleanup preview failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def cleanup_duplicate_tags(self) -> Dict[str, Any]:
        """Clean up duplicate tags and merge references"""
        try:
            # Find duplicates by name
            duplicates = self._find_duplicate_tags()
            
            if not duplicates:
                return {
                    'success': True,
                    'message': 'No duplicate tags found',
                    'merged_count': 0
                }
            
            merged_count = 0
            
            with transaction.atomic():
                for duplicate_group in duplicates:
                    # Keep the first tag, merge others into it
                    primary_tag = duplicate_group[0]
                    duplicate_tags = duplicate_group[1:]
                    
                    for duplicate_tag in duplicate_tags:
                        # Update all references to use the primary tag
                        self._update_tag_references(duplicate_tag.code, primary_tag.code)
                        
                        # Delete the duplicate tag
                        duplicate_tag.delete()
                        merged_count += 1
            
            logger.info(f"Cleaned up {merged_count} duplicate tags")
            return {
                'success': True,
                'message': f'Successfully merged {merged_count} duplicate tags',
                'merged_count': merged_count
            }
            
        except Exception as e:
            logger.error(f"Duplicate tag cleanup failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _generate_code_from_name(self, name: str) -> str:
        """Generate a unique code from the given name"""
        # Remove special characters and spaces, keep only alphanumeric
        clean_name = re.sub(r'[^a-zA-Z0-9]', '', name)
        
        # Start with 00 prefix
        base_code = f"00{clean_name}"
        
        # Check if this code already exists
        existing_codes = Tag.objects.filter(code__startswith=f"00{clean_name}").values_list('code', flat=True)
        
        if base_code not in existing_codes:
            return base_code
        
        # Find the next available number
        used_numbers = []
        for code in existing_codes:
            # Extract the number part after the base name
            match = re.match(rf'00{clean_name}(\d+)', code)
            if match:
                used_numbers.append(int(match.group(1)))
        
        if not used_numbers:
            # If no numbered codes exist, start with 01
            next_number = 1
        else:
            # Find the next available number
            next_number = max(used_numbers) + 1
        
        return f"{next_number:02d}{clean_name}"
    
    def _find_tag_references(self, tag_code: str) -> Dict[str, Any]:
        """Find all references to a tag across the database"""
        references = {
            'ps': 0,
            'qu': 0,
            'tags': 0,
            'total_references': 0
        }
        
        # Count references in PS.content_text
        ps_count = PS.objects.filter(content_text__icontains=tag_code).count()
        references['ps'] = ps_count
        
        # Count references in QU fields
        qu_count = QU.objects.filter(
            Q(answer__icontains=tag_code)
        ).count()
        references['qu'] = qu_count
        
        # Count references in Tag.fileable_under
        tag_count = Tag.objects.filter(fileable_under=tag_code).count()
        references['tags'] = tag_count
        
        references['total_references'] = ps_count + qu_count + tag_count
        
        return references
    
    def _update_tag_references(self, old_code: str, new_code: str) -> Dict[str, int]:
        """Update all references from old_code to new_code"""
        updated_counts = {
            'ps': 0,
            'qu': 0,
            'tags': 0
        }
        
        # Update PS.content_text
        ps_updated = PS.objects.filter(content_text__icontains=old_code).count()
        for ps in PS.objects.filter(content_text__icontains=old_code):
            ps.content_text = ps.content_text.replace(old_code, new_code)
            ps.save()
        updated_counts['ps'] = ps_updated
        
        # Update QU fields
        qu_updated = QU.objects.filter(
            Q(answer__icontains=old_code)
        ).count()
        
        for field in ['answer']:
            for qu in QU.objects.filter(**{f'{field}__icontains': old_code}):
                setattr(qu, field, getattr(qu, field).replace(old_code, new_code))
                qu.save()
        updated_counts['qu'] = qu_updated
        
        # Update Tag.fileable_under
        tags_updated = Tag.objects.filter(fileable_under=old_code).count()
        Tag.objects.filter(fileable_under=old_code).update(fileable_under=new_code)
        updated_counts['tags'] = tags_updated
        
        return updated_counts
    
    def _find_duplicate_tags(self) -> List[List[Tag]]:
        """Find groups of duplicate tags by name"""
        from django.db.models import Count
        
        # Find tags with duplicate names
        duplicate_names = Tag.objects.values('name').annotate(
            count=Count('id')
        ).filter(count__gt=1).values_list('name', flat=True)
        
        duplicate_groups = []
        for name in duplicate_names:
            tags = Tag.objects.filter(name=name).order_by('id')
            duplicate_groups.append(list(tags))
        
        return duplicate_groups
    
    def get_tag_statistics(self) -> Dict[str, Any]:
        """Get statistics about tags"""
        try:
            total_tags = Tag.objects.count()
            tags_with_fileable_under = Tag.objects.filter(fileable_under__isnull=False).count()
            tags_with_rgb = Tag.objects.filter(rgb__isnull=False).count()
            tags_with_url = Tag.objects.filter(url__isnull=False).count()
            
            # Get top referenced tags
            top_referenced = []
            for tag in Tag.objects.all()[:10]:  # Check top 10 tags
                references = self._find_tag_references(tag.code)
                if references['total_references'] > 0:
                    top_referenced.append({
                        'tag': tag,
                        'references': references['total_references']
                    })
            
            # Sort by reference count
            top_referenced.sort(key=lambda x: x['references'], reverse=True)
            
            return {
                'success': True,
                'statistics': {
                    'total_tags': total_tags,
                    'tags_with_fileable_under': tags_with_fileable_under,
                    'tags_with_rgb': tags_with_rgb,
                    'tags_with_url': tags_with_url,
                    'top_referenced_tags': top_referenced[:5]  # Top 5
                }
            }
            
        except Exception as e:
            logger.error(f"Tag statistics generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
