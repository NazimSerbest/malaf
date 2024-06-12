import re
import logging
import requests
from typing import List, Dict, Any, Optional
from django.db import transaction
from django.db.models import Q, F
from core.models import PS, Tag, QU
from urllib.parse import urlparse, urljoin
import time

logger = logging.getLogger(__name__)


class HyperlinkService:
    """Service for handling hyperlink-related operations"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def detect_broken_hyperlinks(self, model_name: str = None, check_urls: bool = True) -> Dict[str, Any]:
        """Detect broken hyperlinks in the database"""
        try:
            broken_links = []
            overlapping_tags = []
            
            # Check PS model
            if model_name is None or model_name == 'ps':
                ps_broken = self._check_model_hyperlinks(PS, 'content_text', check_urls)
                broken_links.extend(ps_broken)
                ps_overlapping = self._check_overlapping_tags(PS, 'content_text')
                overlapping_tags.extend(ps_overlapping)
                ps_inconsistent = self._check_inconsistent_z_index(PS, 'content_text')
                overlapping_tags.extend(ps_inconsistent)
            
            # Check QU model
            if model_name is None or model_name == 'qu':
                qu_fields = ['answer']
                for field in qu_fields:
                    qu_broken = self._check_model_hyperlinks(QU, field, check_urls)
                    broken_links.extend(qu_broken)
                    qu_overlapping = self._check_overlapping_tags(QU, field)
                    overlapping_tags.extend(qu_overlapping)
                    qu_inconsistent = self._check_inconsistent_z_index(QU, field)
                    overlapping_tags.extend(qu_inconsistent)
            
            # Check Tag model
            if model_name is None or model_name == 'tag':
                tag_broken = self._check_tag_hyperlinks(check_urls)
                broken_links.extend(tag_broken)
            
            return {
                'success': True,
                'broken_links': broken_links,
                'overlapping_tags': overlapping_tags,
                'total_broken': len(broken_links),
                'total_overlapping': len(overlapping_tags)
            }
            
        except Exception as e:
            logger.error(f"Broken hyperlink detection failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def fix_hyperlinks(self, old_code: str, new_code: str) -> Dict[str, Any]:
        """Fix hyperlinks by replacing old code with new code"""
        try:
            updated_counts = {
                'ps': 0,
                'qu': 0,
                'tags': 0
            }
            
            with transaction.atomic():
                # Update PS.content_text
                ps_records = PS.objects.filter(content_text__icontains=old_code)
                ps_updated = 0
                for record in ps_records:
                    record.content_text = record.content_text.replace(old_code, new_code)
                    record.save()
                    ps_updated += 1
                updated_counts['ps'] = ps_updated
                
                # Update QU fields
                qu_fields = ['answer']
                qu_updated = 0
                for field in qu_fields:
                    qu_records = QU.objects.filter(**{f'{field}__icontains': old_code})
                    for record in qu_records:
                        setattr(record, field, getattr(record, field).replace(old_code, new_code))
                        record.save()
                        qu_updated += 1
                updated_counts['qu'] = qu_updated
                
                # Update Tag.fileable_under
                tags_updated = Tag.objects.filter(fileable_under=old_code).count()
                Tag.objects.filter(fileable_under=old_code).update(fileable_under=new_code)
                updated_counts['tags'] = tags_updated
            
            total_updated = sum(updated_counts.values())
            
            logger.info(f"Hyperlinks fixed: {old_code} -> {new_code}, {total_updated} records updated")
            
            return {
                'success': True,
                'updated_counts': updated_counts,
                'total_updated': total_updated
            }
            
        except Exception as e:
            logger.error(f"Hyperlink fix failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def extract_hyperlinks_from_text(self, text: str) -> List[Dict[str, str]]:
        """Extract all hyperlinks from text"""
        if not text:
            return []
        
        # Pattern to match <a href="...">text</a>
        pattern = r'<a\s+href="([^"]*)"[^>]*>(.*?)</a>'
        matches = re.findall(pattern, text, re.IGNORECASE)
        
        hyperlinks = []
        for href, link_text in matches:
            hyperlinks.append({
                'href': href,
                'text': link_text.strip(),
                'type': self._classify_hyperlink(href)
            })
        
        return hyperlinks
    
    def validate_url(self, url: str, timeout: int = 10) -> Dict[str, Any]:
        """Validate if a URL is accessible"""
        try:
            # Basic URL validation
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return {
                    'valid': False,
                    'error': 'Invalid URL format',
                    'accessible': False
                }
            
            # Check if URL is accessible
            response = self.session.head(url, timeout=timeout, allow_redirects=True)
            
            return {
                'valid': response.status_code < 400,
                'status_code': response.status_code,
                'final_url': response.url,
                'accessible': response.status_code < 400
            }
            
        except requests.exceptions.Timeout:
            return {
                'valid': True,
                'error': 'Timeout',
                'accessible': False
            }
        except requests.exceptions.ConnectionError:
            return {
                'valid': True,
                'error': 'Connection error',
                'accessible': False
            }
        except requests.exceptions.RequestException as e:
            return {
                'valid': True,
                'error': str(e),
                'accessible': False
            }
        except Exception as e:
            return {
                'valid': False,
                'error': str(e),
                'accessible': False
            }
    
    def get_hyperlink_statistics(self) -> Dict[str, Any]:
        """Get statistics about hyperlinks in the database"""
        try:
            # Count hyperlinks in PS
            ps_with_hyperlinks = PS.objects.filter(content_text__icontains='<a href').count()
            total_ps = PS.objects.count()
            
            # Count hyperlinks in QU
            qu_with_hyperlinks = QU.objects.filter(
                Q(answer__icontains='<a href')
            ).count()
            total_qu = QU.objects.count()
            
            # Count tags with URLs
            tags_with_urls = Tag.objects.filter(url__isnull=False).exclude(url='').count()
            total_tags = Tag.objects.count()
            
            # Get most common external domains
            external_domains = self._get_external_domains()
            
            return {
                'success': True,
                'statistics': {
                    'ps': {
                        'with_hyperlinks': ps_with_hyperlinks,
                        'total': total_ps,
                        'percentage': (ps_with_hyperlinks / total_ps * 100) if total_ps > 0 else 0
                    },
                    'qu': {
                        'with_hyperlinks': qu_with_hyperlinks,
                        'total': total_qu,
                        'percentage': (qu_with_hyperlinks / total_qu * 100) if total_qu > 0 else 0
                    },
                    'tags': {
                        'with_urls': tags_with_urls,
                        'total': total_tags,
                        'percentage': (tags_with_urls / total_tags * 100) if total_tags > 0 else 0
                    },
                    'external_domains': external_domains[:10]  # Top 10
                }
            }
            
        except Exception as e:
            logger.error(f"Hyperlink statistics generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _check_model_hyperlinks(self, model, field_name: str, check_urls: bool) -> List[Dict[str, Any]]:
        """Check hyperlinks in a specific model field"""
        broken_links = []
        
        # Get records with hyperlinks
        queryset = model.objects.filter(**{f'{field_name}__icontains': '<a href'})
        
        for record in queryset:
            text = getattr(record, field_name)
            if not text:
                continue
            
            hyperlinks = self.extract_hyperlinks_from_text(text)
            
            for link in hyperlinks:
                if link['type'] == 'external' and check_urls:
                    # Check external URLs
                    validation = self.validate_url(link['href'])
                    if not validation['accessible']:
                        broken_links.append({
                            'model': model.__name__,
                            'record_id': record.id,
                            'record_name': getattr(record, 'name', str(record.id)),
                            'field': field_name,
                            'href': link['href'],
                            'text': link['text'],
                            'error': validation.get('error', 'Unknown error')
                        })
                elif link['type'] == 'internal':
                    # Check internal tag references
                    tag_code = link['href']
                    if not Tag.objects.filter(code=tag_code).exists():
                        broken_links.append({
                            'model': model.__name__,
                            'record_id': record.id,
                            'record_name': getattr(record, 'name', str(record.id)),
                            'field': field_name,
                            'href': link['href'],
                            'text': link['text'],
                            'error': f'Tag "{tag_code}" not found'
                        })
        
        return broken_links
    
    def _check_overlapping_tags(self, model, field_name: str) -> List[Dict[str, Any]]:
        """Check for overlapping tags in a specific model field"""
        overlapping_tags = []
        
        # Get records with tag patterns
        queryset = model.objects.filter(**{f'{field_name}__icontains': '[object='})
        
        for record in queryset:
            text = getattr(record, field_name)
            if not text:
                continue
            
            # Check for nested tags first (most problematic)
            nested_pattern = r'\[object=([^\]]+)\][^[]*\[object=([^\]]+)\][^[]*\[\/object\][^[]*\[\/object\]'
            nested_matches = list(re.finditer(nested_pattern, text))
            
            for match in nested_matches:
                outer_tag = match.group(1)
                inner_tag = match.group(2)
                overlapping_tags.append({
                    'model': model.__name__,
                    'record_id': record.id,
                    'record_name': getattr(record, 'name', str(record.id)),
                    'field': field_name,
                    'tag1': outer_tag,
                    'tag2': inner_tag,
                    'position': match.start(),
                    'overlap_length': 0,
                    'gap_size': 0,
                    'context': text[max(0, match.start()-20):min(len(text), match.end()+20)],
                    'type': 'nested'
                })
            
            # Find all tag patterns in the text
            tag_pattern = r'\[object=([^\]]+)\]'
            tag_matches = list(re.finditer(tag_pattern, text))
            
            if len(tag_matches) < 2:
                continue
            
            # Check for overlapping tags
            for i in range(len(tag_matches) - 1):
                current_match = tag_matches[i]
                next_match = tag_matches[i + 1]
                
                # Check if tags overlap (current tag ends after next tag starts)
                current_end = current_match.end()
                next_start = next_match.start()
                
                if current_end > next_start:
                    # Tags overlap
                    overlapping_tags.append({
                        'model': model.__name__,
                        'record_id': record.id,
                        'record_name': getattr(record, 'name', str(record.id)),
                        'field': field_name,
                        'tag1': current_match.group(1),
                        'tag2': next_match.group(1),
                        'position': current_match.start(),
                        'overlap_length': current_end - next_start,
                        'gap_size': 0,
                        'context': text[max(0, current_match.start()-20):min(len(text), next_match.end()+20)],
                        'type': 'overlap'
                    })
                elif current_end == next_start:
                    # Adjacent tags with no gap (can cause display issues)
                    overlapping_tags.append({
                        'model': model.__name__,
                        'record_id': record.id,
                        'record_name': getattr(record, 'name', str(record.id)),
                        'field': field_name,
                        'tag1': current_match.group(1),
                        'tag2': next_match.group(1),
                        'position': current_match.start(),
                        'overlap_length': 0,
                        'gap_size': 0,
                        'context': text[max(0, current_match.start()-20):min(len(text), next_match.end()+20)],
                        'type': 'adjacent'
                    })
                elif next_start - current_end <= 5:
                    # Tags very close together (within 5 characters)
                    overlapping_tags.append({
                        'model': model.__name__,
                        'record_id': record.id,
                        'record_name': getattr(record, 'name', str(record.id)),
                        'field': field_name,
                        'tag1': current_match.group(1),
                        'tag2': next_match.group(1),
                        'position': current_match.start(),
                        'overlap_length': 0,
                        'gap_size': next_start - current_end,
                        'context': text[max(0, current_match.start()-20):min(len(text), next_match.end()+20)],
                        'type': 'close'
                    })
        
        return overlapping_tags
    
    def _check_inconsistent_z_index(self, model, field_name: str) -> List[Dict[str, Any]]:
        """Check for inconsistent z-index ordering in tags"""
        inconsistent_tags = []
        
        # Get records with tag patterns
        queryset = model.objects.filter(**{f'{field_name}__icontains': '[object='})
        
        for record in queryset:
            text = getattr(record, field_name)
            if not text:
                continue
            
            # Find all tag patterns and extract tag codes and z-indexes
            tag_pattern = r'\[object=([^\]]+)\]'
            tag_matches = list(re.finditer(tag_pattern, text))
            
            # Group tags by their base code (without z-index)
            tag_groups = {}
            
            for match in tag_matches:
                full_tag = match.group(1)
                
                # Parse the tag to extract base code and z-index
                # Handle both single tags: Tag_00ya_1 and multiple tags: Tag_00ya_1|Tag_00yb_1
                tag_parts = full_tag.split('|')
                
                for tag_part in tag_parts:
                    # Extract base code and z-index
                    # Pattern: Tag_00ya_1 -> base: Tag_00ya, z_index: 1
                    z_index_match = re.match(r'^(.+)_(\d+)$', tag_part.strip())
                    if z_index_match:
                        base_code = z_index_match.group(1)
                        z_index = int(z_index_match.group(2))
                        
                        if base_code not in tag_groups:
                            tag_groups[base_code] = []
                        
                        tag_groups[base_code].append({
                            'full_tag': full_tag,
                            'tag_part': tag_part.strip(),
                            'base_code': base_code,
                            'z_index': z_index,
                            'position': match.start(),
                            'match': match
                        })
            
            # Check for inconsistent z-index ordering
            for base_code, tags in tag_groups.items():
                if len(tags) > 1:
                    # Sort by z-index to check for gaps or duplicates
                    sorted_tags = sorted(tags, key=lambda x: x['z_index'])
                    
                    # Check for gaps in z-index sequence
                    expected_z_index = 1
                    has_gaps = False
                    z_indices = [tag['z_index'] for tag in sorted_tags]
                    
                    for z_index in z_indices:
                        if z_index != expected_z_index:
                            has_gaps = True
                            break
                        expected_z_index += 1
                    
                    if has_gaps:
                        inconsistent_tags.append({
                            'model': model.__name__,
                            'record_id': record.id,
                            'record_name': getattr(record, 'name', str(record.id)),
                            'field': field_name,
                            'base_code': base_code,
                            'tags': sorted_tags,
                            'z_indices': z_indices,
                            'context': text[max(0, sorted_tags[0]['position']-20):min(len(text), sorted_tags[-1]['position']+50)],
                            'type': 'inconsistent_z_index',
                            'issue': f'Z-index sequence has gaps: {z_indices}'
                        })
        
        return inconsistent_tags
    
    def fix_inconsistent_z_index(self, model_name: str = None) -> Dict[str, Any]:
        """Fix inconsistent z-index ordering in tags"""
        try:
            from django.db import transaction
            
            fixed_counts = {
                'ps': 0,
                'qu': 0
            }
            
            with transaction.atomic():
                # Fix PS model
                if model_name is None or model_name == 'ps':
                    ps_records = PS.objects.filter(content_text__icontains='[object=')
                    for record in ps_records:
                        if self._fix_record_z_index(record, 'content_text'):
                            fixed_counts['ps'] += 1
                
                # Fix QU model
                if model_name is None or model_name == 'qu':
                    qu_records = QU.objects.filter(answer__icontains='[object=')
                    for record in qu_records:
                        if self._fix_record_z_index(record, 'answer'):
                            fixed_counts['qu'] += 1
            
            total_fixed = sum(fixed_counts.values())
            
            logger.info(f"Fixed inconsistent z-index ordering: {total_fixed} records updated")
            
            return {
                'success': True,
                'fixed_counts': fixed_counts,
                'total_fixed': total_fixed
            }
            
        except Exception as e:
            logger.error(f"Z-index fix failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _fix_record_z_index(self, record, field_name: str) -> bool:
        """Fix z-index ordering for a single record"""
        text = getattr(record, field_name)
        if not text:
            return False
        
        # Find all tag patterns and extract tag codes and z-indexes
        tag_pattern = r'\[object=([^\]]+)\]'
        tag_matches = list(re.finditer(tag_pattern, text))
        
        if not tag_matches:
            return False
        
        # Group tags by their base code (without z-index)
        tag_groups = {}
        
        for match in tag_matches:
            full_tag = match.group(1)
            
            # Parse the tag to extract base code and z-index
            # Handle both single tags: Tag_00ya_1 and multiple tags: Tag_00ya_1|Tag_00yb_1
            tag_parts = full_tag.split('|')
            
            for tag_part in tag_parts:
                # Extract base code and z-index
                # Pattern: Tag_00ya_1 -> base: Tag_00ya, z_index: 1
                z_index_match = re.match(r'^(.+)_(\d+)$', tag_part.strip())
                if z_index_match:
                    base_code = z_index_match.group(1)
                    z_index = int(z_index_match.group(2))
                    
                    if base_code not in tag_groups:
                        tag_groups[base_code] = []
                    
                    tag_groups[base_code].append({
                        'full_tag': full_tag,
                        'tag_part': tag_part.strip(),
                        'base_code': base_code,
                        'z_index': z_index,
                        'position': match.start(),
                        'match': match
                    })
        
        # Fix z-index ordering for each group
        modified = False
        new_text = text
        
        for base_code, tags in tag_groups.items():
            if len(tags) > 1:
                # Sort by position in text to maintain original order
                sorted_tags = sorted(tags, key=lambda x: x['position'])
                
                # Create new z-index sequence starting from 1
                for i, tag_info in enumerate(sorted_tags):
                    old_tag_part = tag_info['tag_part']
                    new_z_index = i + 1
                    new_tag_part = f"{tag_info['base_code']}_{new_z_index}"
                    
                    # Replace the tag part in the full tag
                    old_full_tag = tag_info['full_tag']
                    new_full_tag = old_full_tag.replace(old_tag_part, new_tag_part)
                    
                    # Replace in the text
                    new_text = new_text.replace(old_full_tag, new_full_tag, 1)
                    modified = True
        
        if modified:
            setattr(record, field_name, new_text)
            record.save()
        
        return modified
    
    def _check_tag_hyperlinks(self, check_urls: bool) -> List[Dict[str, Any]]:
        """Check hyperlinks in Tag model"""
        broken_links = []
        
        tags_with_urls = Tag.objects.filter(url__isnull=False).exclude(url='')
        
        for tag in tags_with_urls:
            if check_urls:
                validation = self.validate_url(tag.url)
                if not validation['accessible']:
                    broken_links.append({
                        'model': 'Tag',
                        'record_id': tag.id,
                        'record_name': f"{tag.code} - {tag.name}",
                        'field': 'url',
                        'href': tag.url,
                        'text': tag.name,
                        'error': validation.get('error', 'Unknown error')
                    })
        
        return broken_links
    
    def _classify_hyperlink(self, href: str) -> str:
        """Classify hyperlink as internal or external"""
        if href.startswith('http'):
            return 'external'
        else:
            return 'internal'
    
    def _get_external_domains(self) -> List[Dict[str, Any]]:
        """Get most common external domains"""
        domain_counts = {}
        
        # Check PS records
        ps_records = PS.objects.filter(content_text__icontains='<a href')
        for record in ps_records:
            hyperlinks = self.extract_hyperlinks_from_text(record.content_text)
            for link in hyperlinks:
                if link['type'] == 'external':
                    domain = urlparse(link['href']).netloc
                    domain_counts[domain] = domain_counts.get(domain, 0) + 1
        
        # Check QU records
        qu_fields = ['answer']
        for field in qu_fields:
            qu_records = QU.objects.filter(**{f'{field}__icontains': '<a href'})
            for record in qu_records:
                text = getattr(record, field)
                hyperlinks = self.extract_hyperlinks_from_text(text)
                for link in hyperlinks:
                    if link['type'] == 'external':
                        domain = urlparse(link['href']).netloc
                        domain_counts[domain] = domain_counts.get(domain, 0) + 1
        
        # Convert to list and sort
        domains = [{'domain': domain, 'count': count} for domain, count in domain_counts.items()]
        domains.sort(key=lambda x: x['count'], reverse=True)
        
        return domains
