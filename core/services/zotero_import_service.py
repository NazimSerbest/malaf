"""
Zotero Import Service
Handles importing bibliographic data from Zotero export formats:
- BetterBibTeX JSON
- BetterBibTeX (BibTeX format)
- CSV (Zotero export)
- TEI (Text Encoding Initiative)
"""
import json
import csv
import re
from typing import Dict, List, Any, Optional
from django.core.files.uploadedfile import UploadedFile
from core.models import SS
from django.contrib.auth import get_user_model
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class ZoteroImportService:
    """Service for importing Zotero bibliographic data"""
    
    def __init__(self):
        self.errors = []
        self.warnings = []
    
    def import_file(self, file: UploadedFile, format_type: str, user=None) -> Dict[str, Any]:
        """
        Import a Zotero export file
        
        Args:
            file: Uploaded file object
            format_type: 'betterbibtex_json', 'betterbibtex', 'csv', or 'tei'
            user: User performing the import
        
        Returns:
            Dict with success status, records_created, records_updated, errors
        """
        self.errors = []
        self.warnings = []
        self.prevented_duplicates = []  # Track prevented duplicates
        records_created = 0
        records_updated = 0
        
        try:
            if format_type == 'betterbibtex_json':
                data = self._parse_betterbibtex_json(file)
            elif format_type == 'betterbibtex':
                data = self._parse_betterbibtex(file)
            elif format_type == 'csv':
                data = self._parse_csv(file)
            elif format_type == 'tei':
                data = self._parse_tei(file)
            else:
                return {
                    'success': False,
                    'error': f'Unsupported format: {format_type}',
                    'records_created': 0,
                    'records_updated': 0
                }
            
            # Process each record
            for item_data in data:
                try:
                    ss, created, is_duplicate = self._create_or_update_ss(item_data, user)
                    if is_duplicate:
                        # Build description of prevented duplicate
                        authors_str = ', '.join([
                            f"{a.get('last', '')}, {a.get('first', '')}".strip(', ')
                            for a in (item_data.get('authors') or [])
                        ]) or 'Unknown authors'
                        title = item_data.get('title') or 'Untitled'
                        year = item_data.get('publication_year') or 'Unknown year'
                        
                        self.prevented_duplicates.append({
                            'authors': authors_str,
                            'title': title,
                            'year': year,
                            'existing_id': ss.id
                        })
                    elif created:
                        records_created += 1
                    else:
                        records_updated += 1
                except Exception as e:
                    self.errors.append(f"Error processing item: {str(e)}")
                    logger.error(f"Error processing Zotero item: {str(e)}", exc_info=True)
            
            return {
                'success': True,
                'records_created': records_created,
                'records_updated': records_updated,
                'prevented_duplicates': self.prevented_duplicates,
                'errors': self.errors,
                'warnings': self.warnings
            }
            
        except Exception as e:
            logger.error(f"Zotero import failed: {str(e)}", exc_info=True)
            return {
                'success': False,
                'error': str(e),
                'records_created': records_created,
                'records_updated': records_updated,
                'errors': self.errors
            }
    
    def _parse_betterbibtex_json(self, file: UploadedFile) -> List[Dict[str, Any]]:
        """Parse BetterBibTeX JSON format"""
        file.seek(0)
        content = file.read().decode('utf-8')
        data = json.loads(content)
        
        items = []
        # BetterBibTeX JSON can be a list or an object with 'items' key
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict) and 'items' in data:
            items = data['items']
        else:
            raise ValueError("Invalid BetterBibTeX JSON format")
        
        parsed_items = []
        for item in items:
            parsed_items.append(self._parse_betterbibtex_item(item))
        
        return parsed_items
    
    def _parse_betterbibtex_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Parse a single BetterBibTeX JSON item"""
        result = {
            'zotero_key': item.get('key', ''),
            'item_type': item.get('itemType', 'book'),
            'title': item.get('title', ''),
            'short_title': item.get('shortTitle', ''),
            'authors': self._parse_creators(item.get('creators', []), 'author'),
            'editors': self._parse_creators(item.get('creators', []), 'editor'),
            'translator': self._parse_translator(item.get('creators', [])),
            'publication_year': self._parse_year(item.get('date', '')),
            'date': item.get('date', ''),
            'publication_title': item.get('publicationTitle', ''),
            'publisher': item.get('publisher', ''),
            'publisher_place': item.get('place', ''),
            'volume': item.get('volume', ''),
            'issue': item.get('issue', ''),
            'pages': item.get('pages', ''),
            'num_pages': self._parse_integer(item.get('numPages', '')),
            'doi': item.get('DOI', ''),
            'isbn': item.get('ISBN', ''),
            'issn': item.get('ISSN', ''),
            'url': item.get('url', ''),
            'abstract': item.get('abstractNote', ''),
            'keywords': item.get('tags', []),
            'language': item.get('language', ''),
            'zotero_collections': item.get('collections', []),
            'zotero_tags': [tag.get('tag', '') for tag in item.get('tags', []) if isinstance(tag, dict)],
            'zotero_notes': item.get('notes', ''),
            'zotero_uri': item.get('uri', ''),
            'citation_key': item.get('citationKey', ''),
            'date_added': self._parse_datetime(item.get('dateAdded', '')),
            'date_modified': self._parse_datetime(item.get('dateModified', '')),
            'extra_data': {k: v for k, v in item.items() if k not in [
                'key', 'itemType', 'title', 'shortTitle', 'creators', 'date',
                'publicationTitle', 'publisher', 'place', 'volume', 'issue',
                'pages', 'numPages', 'DOI', 'ISBN', 'ISSN', 'url', 'abstractNote',
                'tags', 'language', 'collections', 'notes', 'citationKey',
                'dateAdded', 'dateModified', 'uri'
            ]}
        }
        
        return result
    
    def _parse_creators(self, creators: List[Dict], creator_type: str) -> List[Dict[str, str]]:
        """Parse creators (authors/editors) from Zotero format"""
        result = []
        for creator in creators:
            if creator.get('creatorType') == creator_type:
                result.append({
                    'first': creator.get('firstName', ''),
                    'last': creator.get('lastName', '')
                })
        return result
    
    def _parse_translator(self, creators: List[Dict]) -> str:
        """Parse translator from creators"""
        translators = []
        for creator in creators:
            if creator.get('creatorType') == 'translator':
                first = creator.get('firstName', '')
                last = creator.get('lastName', '')
                if first and last:
                    translators.append(f"{first} {last}")
                elif last:
                    translators.append(last)
        return ', '.join(translators) if translators else ''
    
    def _normalize_authors_for_comparison(self, authors: List[Dict]) -> str:
        """Normalize authors list for duplicate comparison"""
        if not authors:
            return ''
        
        # Sort authors by last name, then first name for consistent comparison
        normalized = []
        for author in authors:
            last = (author.get('last') or '').strip().lower()
            first = (author.get('first') or '').strip().lower()
            if last or first:
                normalized.append(f"{last}|{first}")
        
        # Sort and join for consistent comparison
        normalized.sort()
        return ';'.join(normalized)
    
    def _check_duplicate_by_content(self, item_data: Dict[str, Any]) -> Optional[SS]:
        """
        Check if a record with same authors, title, and publication_year already exists
        
        Returns:
            Existing SS record if duplicate found, None otherwise
        """
        # Need all three fields to check for duplicates
        if not item_data.get('authors') or not item_data.get('title') or not item_data.get('publication_year'):
            return None
        
        # Normalize the incoming data
        normalized_authors = self._normalize_authors_for_comparison(item_data['authors'])
        normalized_title = (item_data['title'] or '').strip().lower()
        publication_year = item_data['publication_year']
        
        if not normalized_authors or not normalized_title or not publication_year:
            return None
        
        # Find existing records with same year
        candidates = SS.objects.filter(publication_year=publication_year)
        
        for candidate in candidates:
            # Normalize candidate's authors
            candidate_authors = self._normalize_authors_for_comparison(candidate.authors or [])
            candidate_title = (candidate.title or '').strip().lower()
            
            # Compare normalized values
            if (candidate_authors == normalized_authors and 
                candidate_title == normalized_title):
                return candidate
        
        return None
    
    def _parse_year(self, date_str: str) -> Optional[int]:
        """Extract year from date string"""
        if not date_str:
            return None
        
        # Try to extract 4-digit year
        match = re.search(r'\b(\d{4})\b', date_str)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                pass
        
        return None
    
    def _parse_datetime(self, date_str: str) -> Optional[datetime]:
        """Parse datetime string from Zotero"""
        if not date_str:
            return None
        
        # Zotero uses ISO 8601 format
        try:
            # Try parsing with timezone
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except ValueError:
            try:
                # Try parsing without timezone
                return datetime.fromisoformat(date_str)
            except ValueError:
                return None
    
    def _parse_integer(self, value) -> Optional[int]:
        """Parse integer value, returning None for empty/invalid values"""
        if not value or value == '':
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            try:
                stripped = value.strip()
                return int(stripped) if stripped else None
            except (ValueError, AttributeError):
                return None
        return None
    
    def _clean_item_data(self, item_data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean item data to ensure proper types and handle empty values"""
        cleaned = {}
        
        # Integer fields that should be None if empty
        integer_fields = ['num_pages', 'publication_year']
        for field in integer_fields:
            value = item_data.get(field)
            cleaned[field] = self._parse_integer(value)
        
        # String fields - convert empty strings to None for nullable fields
        nullable_string_fields = [
            'zotero_key', 'zotero_uri', 'short_title', 'translator', 'date', 'publication_title',
            'publisher', 'publisher_place', 'volume', 'issue', 'pages',
            'doi', 'isbn', 'issn', 'url', 'abstract', 'language',
            'citation_key', 'zotero_notes'
        ]
        for field in nullable_string_fields:
            value = item_data.get(field)
            cleaned[field] = None if (value == '' or value is None) else value
        
        # Required fields
        cleaned['item_type'] = item_data.get('item_type', 'book')
        cleaned['title'] = item_data.get('title') or None
        
        # JSON/list fields - ensure they're lists/dicts
        json_fields = {
            'authors': [],
            'editors': [],
            'keywords': [],
            'zotero_collections': [],
            'zotero_tags': [],
            'zotero_attachments': [],
            'extra_data': {}
        }
        for field, default in json_fields.items():
            value = item_data.get(field)
            cleaned[field] = value if value is not None else default
        
        # Datetime fields
        cleaned['date_added'] = item_data.get('date_added')
        cleaned['date_modified'] = item_data.get('date_modified')
        
        return cleaned
    
    def _parse_betterbibtex(self, file: UploadedFile) -> List[Dict[str, Any]]:
        """Parse BetterBibTeX (BibTeX format)"""
        file.seek(0)
        content = file.read().decode('utf-8')
        
        # Simple BibTeX parser
        items = []
        pattern = r'@(\w+)\{([^,]+),\s*((?:[^@]|@(?![a-zA-Z]))+)\}'
        matches = re.finditer(pattern, content, re.DOTALL)
        
        for match in matches:
            entry_type = match.group(1).lower()
            citation_key = match.group(2).strip()
            fields_str = match.group(3)
            
            # Parse fields
            fields = {}
            field_pattern = r'(\w+)\s*=\s*\{([^}]*)\}'
            for field_match in re.finditer(field_pattern, fields_str):
                key = field_match.group(1).lower()
                value = field_match.group(2)
                fields[key] = value
            
            # Map BibTeX fields to SS model
            item = {
                'item_type': self._map_bibtex_type(entry_type),
                'citation_key': citation_key,
                'title': fields.get('title', ''),
                'authors': self._parse_bibtex_authors(fields.get('author', '')),
                'editors': self._parse_bibtex_authors(fields.get('editor', '')),
                'publication_year': self._parse_year(fields.get('year', '')),
                'publisher': fields.get('publisher', ''),
                'publication_title': fields.get('journal', '') or fields.get('booktitle', ''),
                'volume': fields.get('volume', ''),
                'issue': fields.get('number', ''),
                'pages': fields.get('pages', ''),
                'doi': fields.get('doi', ''),
                'isbn': fields.get('isbn', ''),
                'issn': fields.get('issn', ''),
                'url': fields.get('url', ''),
                'abstract': fields.get('abstract', ''),
                'extra_data': {'bibtex_type': entry_type, 'citation_key': citation_key}
            }
            
            items.append(item)
        
        return items
    
    def _map_bibtex_type(self, bibtex_type: str) -> str:
        """Map BibTeX entry type to Zotero item type"""
        mapping = {
            'article': 'journalArticle',
            'book': 'book',
            'inbook': 'bookSection',
            'incollection': 'bookSection',
            'inproceedings': 'conferencePaper',
            'phdthesis': 'thesis',
            'mastersthesis': 'thesis',
            'techreport': 'report',
            'misc': 'document',
        }
        return mapping.get(bibtex_type.lower(), 'book')
    
    def _parse_bibtex_authors(self, authors_str: str) -> List[Dict[str, str]]:
        """Parse authors from BibTeX format (Last, First and Last, First)"""
        if not authors_str:
            return []
        
        authors = []
        # Split by 'and'
        author_list = [a.strip() for a in authors_str.split(' and ')]
        
        for author in author_list:
            # Try "Last, First" format
            if ',' in author:
                parts = [p.strip() for p in author.split(',', 1)]
                authors.append({
                    'last': parts[0],
                    'first': parts[1] if len(parts) > 1 else ''
                })
            else:
                # Try "First Last" format
                parts = author.rsplit(' ', 1)
                if len(parts) == 2:
                    authors.append({
                        'first': parts[0],
                        'last': parts[1]
                    })
                else:
                    authors.append({
                        'last': author,
                        'first': ''
                    })
        
        return authors
    
    def _parse_csv(self, file: UploadedFile) -> List[Dict[str, Any]]:
        """Parse Zotero CSV export"""
        file.seek(0)
        content = file.read().decode('utf-8-sig')  # Handle BOM
        reader = csv.DictReader(content.splitlines())
        
        items = []
        for row in reader:
            item = {
                'zotero_key': row.get('Key', ''),
                'item_type': row.get('Item Type', 'book'),
                'title': row.get('Title', ''),
                'short_title': row.get('Short Title', ''),
                'authors': self._parse_csv_creators(row.get('Author', ''), 'author'),
                'editors': self._parse_csv_creators(row.get('Editor', ''), 'editor'),
                'publication_year': self._parse_year(row.get('Date', '')),
                'date': row.get('Date', ''),
                'publication_title': row.get('Publication Title', ''),
                'publisher': row.get('Publisher', ''),
                'publisher_place': row.get('Place Published', ''),
                'volume': row.get('Volume', ''),
                'issue': row.get('Issue', ''),
                'pages': row.get('Pages', ''),
                'doi': row.get('DOI', ''),
                'isbn': row.get('ISBN', ''),
                'issn': row.get('ISSN', ''),
                'url': row.get('URL', ''),
                'abstract': row.get('Abstract Note', ''),
                'language': row.get('Language', ''),
                'zotero_tags': [t.strip() for t in row.get('Tags', '').split(';') if t.strip()],
                'date_added': self._parse_datetime(row.get('Date Added', '')),
                'date_modified': self._parse_datetime(row.get('Date Modified', '')),
            }
            
            items.append(item)
        
        return items
    
    def _parse_csv_creators(self, creators_str: str, creator_type: str) -> List[Dict[str, str]]:
        """Parse creators from CSV format (Last, First; Last, First)"""
        if not creators_str:
            return []
        
        creators = []
        # Split by semicolon
        creator_list = [c.strip() for c in creators_str.split(';')]
        
        for creator in creator_list:
            if ',' in creator:
                parts = [p.strip() for p in creator.split(',', 1)]
                creators.append({
                    'last': parts[0],
                    'first': parts[1] if len(parts) > 1 else ''
                })
            else:
                creators.append({
                    'last': creator,
                    'first': ''
                })
        
        return creators
    
    def _parse_tei(self, file: UploadedFile) -> List[Dict[str, Any]]:
        """Parse TEI (Text Encoding Initiative) format"""
        try:
            import xml.etree.ElementTree as ET
        except ImportError:
            raise ValueError("XML parsing not available")
        
        file.seek(0)
        content = file.read().decode('utf-8')
        root = ET.fromstring(content)
        
        items = []
        # TEI uses <biblStruct> or <bibl> elements
        for bibl in root.findall('.//{http://www.tei-c.org/ns/1.0}biblStruct') + root.findall('.//{http://www.tei-c.org/ns/1.0}bibl'):
            item = self._parse_tei_bibl(bibl)
            if item:
                items.append(item)
        
        return items
    
    def _parse_tei_bibl(self, bibl_elem) -> Optional[Dict[str, Any]]:
        """Parse a single TEI biblStruct element"""
        try:
            ns = {'tei': 'http://www.tei-c.org/ns/1.0'}
            
            # Extract title
            title_elem = bibl_elem.find('.//tei:title', ns)
            title = title_elem.text if title_elem is not None else ''
            
            # Extract authors
            authors = []
            for author in bibl_elem.findall('.//tei:author', ns):
                pers_name = author.find('.//tei:persName', ns)
                if pers_name is not None:
                    surname = pers_name.find('tei:surname', ns)
                    forename = pers_name.find('tei:forename', ns)
                    authors.append({
                        'last': surname.text if surname is not None else '',
                        'first': forename.text if forename is not None else ''
                    })
            
            # Extract publication info
            pub_place_elem = bibl_elem.find('.//tei:pubPlace', ns)
            publisher_elem = bibl_elem.find('.//tei:publisher', ns)
            date_elem = bibl_elem.find('.//tei:date', ns)
            
            item = {
                'title': title,
                'authors': authors,
                'publisher_place': pub_place_elem.text if pub_place_elem is not None else '',
                'publisher': publisher_elem.text if publisher_elem is not None else '',
                'publication_year': self._parse_year(date_elem.get('when', '') if date_elem is not None else ''),
                'date': date_elem.get('when', '') if date_elem is not None else '',
                'item_type': 'book',  # Default, TEI doesn't always specify
            }
            
            return item
            
        except Exception as e:
            self.warnings.append(f"Error parsing TEI biblStruct: {str(e)}")
            return None
    
    def _create_or_update_ss(self, item_data: Dict[str, Any], user=None) -> tuple:
        """
        Create or update an SS record
        
        Returns:
            (ss_instance, created, is_duplicate) tuple
            is_duplicate: True if prevented due to duplicate rule, False otherwise
        """
        # Clean the item data first
        item_data = self._clean_item_data(item_data)
        
        # FIRST: Check for content-based duplicate (authors + title + year)
        content_duplicate = self._check_duplicate_by_content(item_data)
        if content_duplicate:
            # Return the existing record and mark as duplicate (not created)
            return (content_duplicate, False, True)
        
        # Determine lookup key - SS.id will be the final unique identifier
        # Priority: DOI > ISBN > Citation Key > Zotero Key + User
        lookup_key = None
        if item_data.get('doi'):
            # DOI is globally unique when available
            lookup_key = {'doi': item_data['doi']}
        elif item_data.get('isbn'):
            # ISBN is globally unique when available
            lookup_key = {'isbn': item_data['isbn']}
        elif item_data.get('citation_key'):
            # Citation keys may have duplicates - SS.id distinguishes them
            lookup_key = {'citation_key': item_data['citation_key']}
        elif item_data.get('zotero_key') and user:
            # Use zotero_key + user for same-user re-imports
            # Note: zotero_key is unique within a library, not globally
            lookup_key = {'zotero_key': item_data['zotero_key'], 'imported_by': user}
        
        # Try to find existing record
        ss = None
        if lookup_key:
            try:
                ss = SS.objects.get(**lookup_key)
            except SS.DoesNotExist:
                pass
            except SS.MultipleObjectsReturned:
                ss = SS.objects.filter(**lookup_key).first()
        
        # Generate citation_key if not present (allow duplicates - SS.id will distinguish records)
        if not item_data.get('citation_key') and item_data.get('authors') and item_data.get('publication_year'):
            first_author = item_data['authors'][0] if item_data['authors'] else {}
            last_name = first_author.get('last', '')
            year = item_data.get('publication_year')
            if last_name and year:
                item_data['citation_key'] = f"{last_name}{year}"
                # Note: Duplicates are allowed - SS.id will distinguish records
        
        # Create or update
        if ss:
            # Update existing record
            for key, value in item_data.items():
                # Only update non-None values
                if value is not None:
                    setattr(ss, key, value)
            if user:
                ss.imported_by = user
            ss.save()
            return (ss, False, False)  # Updated, not a duplicate
        else:
            # Create new record
            # Build create_data, ensuring required fields have values
            create_data = {}
            for key, value in item_data.items():
                if value is not None:
                    create_data[key] = value
                elif key == 'title':
                    # Title is nullable but we'll use empty string if None
                    create_data[key] = ''
                elif key == 'item_type':
                    # item_type has default, but ensure it's set
                    create_data[key] = 'book'
                # Other nullable fields will use model defaults
            
            if user:
                create_data['imported_by'] = user
            ss = SS.objects.create(**create_data)
            return (ss, True, False)  # Created, not a duplicate

