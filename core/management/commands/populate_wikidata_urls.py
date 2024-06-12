"""
Management command to populate Wikidata Q-ID URLs for Tag records
Enhanced with confidence heuristics, dry-run logging, and type filtering
"""

import requests
import time
import re
import json
import csv
from datetime import datetime
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import Tag


class Command(BaseCommand):
    help = 'Populate Wikidata Q-ID URLs for Tag records with confidence heuristics'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes'
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limit number of tags to process'
        )
        parser.add_argument(
            '--start-from',
            type=int,
            default=0,
            help='Start processing from this tag ID'
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Verbose output'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force update even if URL already exists'
        )
        parser.add_argument(
            '--confidence-threshold',
            type=float,
            default=0.7,
            help='Minimum confidence score to auto-accept (0.0-1.0)'
        )
        parser.add_argument(
            '--export-log',
            type=str,
            help='Export detailed log to JSON file'
        )
        parser.add_argument(
            '--export-csv',
            type=str,
            help='Export suggestions to CSV file for review'
        )
        parser.add_argument(
            '--interactive',
            action='store_true',
            help='Interactive mode for manual approval of matches'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        limit = options['limit']
        start_from = options['start_from']
        verbose = options['verbose']
        force = options['force']
        confidence_threshold = options['confidence_threshold']
        export_log = options['export_log']
        export_csv = options['export_csv']
        interactive = options['interactive']

        # Initialize logging
        log_data = {
            'timestamp': datetime.now().isoformat(),
            'settings': {
                'dry_run': dry_run,
                'limit': limit,
                'confidence_threshold': confidence_threshold,
                'force': force,
                'interactive': interactive
            },
            'results': [],
            'summary': {}
        }

        # Get tags to process
        queryset = Tag.objects.filter(id__gte=start_from)
        if not force:
            queryset = queryset.filter(url__isnull=True)
        
        if limit:
            queryset = queryset[:limit]
        
        total_tags = queryset.count()
        self.stdout.write(f"Processing {total_tags} tags...")

        updated_count = 0
        skipped_count = 0
        error_count = 0
        low_confidence_count = 0
        manual_approved_count = 0

        # Prepare CSV export if requested
        csv_data = []
        if export_csv:
            csv_data.append(['tag_id', 'tag_name', 'fileable_under', 'confidence', 'q_id', 'label', 'description', 'action'])

        for i, tag in enumerate(queryset, 1):
            if verbose:
                self.stdout.write(f"Processing {i}/{total_tags}: {tag.name}")

            result = {
                'tag_id': tag.id,
                'tag_name': tag.name,
                'fileable_under': tag.fileable_under,
                'confidence': 0.0,
                'q_id': None,
                'label': None,
                'description': None,
                'action': 'skipped',
                'error': None
            }

            try:
                # Search Wikidata for this tag with confidence scoring
                search_result = self.search_wikidata_with_confidence(tag.name, tag.fileable_under)
                
                if search_result:
                    q_id = search_result['q_id']
                    confidence = search_result['confidence']
                    label = search_result['label']
                    description = search_result['description']
                    
                    result.update({
                        'confidence': confidence,
                        'q_id': q_id,
                        'label': label,
                        'description': description
                    })
                    
                    # Interactive mode for manual approval
                    if interactive and confidence < confidence_threshold:
                        approved = self.interactive_approval(tag.name, search_result)
                        if approved:
                            confidence = 1.0  # Mark as approved
                            result['confidence'] = confidence
                            result['action'] = 'manual_approved'
                            manual_approved_count += 1
                        else:
                            result['action'] = 'manual_rejected'
                            skipped_count += 1
                            continue
                    
                    if confidence >= confidence_threshold:
                        url = f"https://www.wikidata.org/wiki/{q_id}"
                        
                        if dry_run:
                            self.stdout.write(f"Would update {tag.name} -> {url} (confidence: {confidence:.2f})")
                            result['action'] = 'would_update'
                        else:
                            # Check if URL already exists
                            existing_tag = Tag.objects.filter(url=url).exclude(id=tag.id).first()
                            if existing_tag:
                                self.stdout.write(
                                    self.style.WARNING(
                                        f"URL {url} already exists for tag '{existing_tag.name}', skipping '{tag.name}'"
                                    )
                                )
                                result['action'] = 'duplicate_url'
                                skipped_count += 1
                                continue
                            
                            tag.url = url
                            tag.save()
                            self.stdout.write(f"Updated {tag.name} -> {url} (confidence: {confidence:.2f})")
                            result['action'] = 'updated'
                        
                        updated_count += 1
                    else:
                        self.stdout.write(
                            self.style.WARNING(
                                f"Low confidence match for '{tag.name}': {label} (confidence: {confidence:.2f})"
                            )
                        )
                        result['action'] = 'low_confidence'
                        low_confidence_count += 1
                        skipped_count += 1
                else:
                    if verbose:
                        self.stdout.write(f"No Wikidata match found for '{tag.name}'")
                    result['action'] = 'no_match'
                    skipped_count += 1

                # Rate limiting - be respectful to Wikidata API
                time.sleep(1)

            except Exception as e:
                error_msg = f"Error processing {tag.name}: {str(e)}"
                self.stdout.write(self.style.ERROR(error_msg))
                result['error'] = str(e)
                result['action'] = 'error'
                error_count += 1

            # Add to CSV if requested
            if export_csv:
                csv_data.append([
                    result['tag_id'],
                    result['tag_name'],
                    result['fileable_under'] or '',
                    f"{result['confidence']:.2f}",
                    result['q_id'] or '',
                    result['label'] or '',
                    result['description'] or '',
                    result['action']
                ])

            log_data['results'].append(result)

        # Export CSV if requested
        if export_csv:
            with open(export_csv, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerows(csv_data)
            self.stdout.write(f"CSV exported to {export_csv}")

        # Update summary
        log_data['summary'] = {
            'total_processed': total_tags,
            'updated': updated_count,
            'skipped': skipped_count,
            'errors': error_count,
            'low_confidence': low_confidence_count,
            'manual_approved': manual_approved_count
        }

        # Export JSON log if requested
        if export_log:
            with open(export_log, 'w', encoding='utf-8') as f:
                json.dump(log_data, f, indent=2, ensure_ascii=False)
            self.stdout.write(f"Detailed log exported to {export_log}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Completed: {updated_count} updated, {skipped_count} skipped ({low_confidence_count} low confidence, {manual_approved_count} manual), {error_count} errors"
            )
        )

    def interactive_approval(self, tag_name, search_result):
        """
        Interactive approval for low-confidence matches
        """
        self.stdout.write(f"\n--- Manual Review Required ---")
        self.stdout.write(f"Tag: {tag_name}")
        self.stdout.write(f"Wikidata Match: {search_result['label']}")
        self.stdout.write(f"Description: {search_result['description']}")
        self.stdout.write(f"Q-ID: {search_result['q_id']}")
        self.stdout.write(f"URL: https://www.wikidata.org/wiki/{search_result['q_id']}")
        self.stdout.write(f"Confidence: {search_result['confidence']:.2f}")
        
        while True:
            response = input("\nApprove this match? (y/n/s for skip/q to quit): ").lower().strip()
            if response in ['y', 'yes']:
                return True
            elif response in ['n', 'no']:
                return False
            elif response in ['s', 'skip']:
                return False
            elif response in ['q', 'quit']:
                self.stdout.write("Exiting...")
                exit(0)
            else:
                self.stdout.write("Please enter y/n/s/q")

    def search_wikidata_with_confidence(self, tag_name, fileable_under=None):
        """
        Search Wikidata for a tag name and return result with confidence score
        """
        try:
            # Clean the tag name for better matching
            clean_name = self.clean_tag_name(tag_name)
            
            # Wikidata search API
            search_url = "https://www.wikidata.org/w/api.php"
            params = {
                'action': 'wbsearchentities',
                'format': 'json',
                'language': 'en',
                'search': clean_name,
                'limit': 10
            }
            
            response = requests.get(search_url, params=params, headers={"User-Agent": "MalafBot/1.0 (https://example.com/contact)"}, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if 'search' in data and data['search']:
                # Score each result
                best_result = None
                best_score = 0.0
                
                for item in data['search']:
                    score = self.calculate_confidence_score(
                        tag_name, clean_name, item, fileable_under
                    )
                    
                    if score > best_score:
                        best_score = score
                        best_result = item
                
                if best_result and best_score > 0:
                    return {
                        'q_id': best_result['id'],
                        'label': best_result.get('label', ''),
                        'description': best_result.get('description', ''),
                        'confidence': best_score
                    }
            
            return None
            
        except Exception as e:
            return None

    def calculate_confidence_score(self, original_name, clean_name, wikidata_item, fileable_under=None):
        """
        Calculate confidence score for a Wikidata match
        """
        score = 0.0
        
        # Get item details
        label = wikidata_item.get('label', '').lower()
        description = wikidata_item.get('description', '').lower()
        aliases = [alias.lower() for alias in wikidata_item.get('aliases', [])]
        
        # Exact label match (highest confidence)
        if label == clean_name.lower():
            score += 0.8
        elif clean_name.lower() in label:
            score += 0.6
        elif label in clean_name.lower():
            score += 0.5
        
        # Alias match
        if clean_name.lower() in aliases:
            score += 0.4
        
        # Description relevance (basic keyword matching)
        desc_keywords = self.extract_keywords_from_description(description)
        name_keywords = self.extract_keywords_from_name(clean_name)
        
        if desc_keywords and name_keywords:
            overlap = len(set(desc_keywords) & set(name_keywords))
            if overlap > 0:
                score += min(0.3, overlap * 0.1)
        
        # Type filtering based on fileable_under
        if fileable_under:
            type_score = self.check_type_relevance(wikidata_item, fileable_under)
            score += type_score * 0.2  # Type relevance is weighted less
        
        # Sitelinks presence (indicates notability)
        if wikidata_item.get('sitelinks'):
            score += 0.1
        
        return min(1.0, score)

    def extract_keywords_from_description(self, description):
        """Extract meaningful keywords from Wikidata description"""
        if not description:
            return []
        
        # Remove common stop words
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
        words = re.findall(r'\b\w+\b', description.lower())
        return [w for w in words if len(w) > 2 and w not in stop_words]

    def extract_keywords_from_name(self, name):
        """Extract keywords from tag name"""
        if not name:
            return []
        
        # Split on common separators and clean
        words = re.findall(r'\b\w+\b', name.lower())
        return [w for w in words if len(w) > 2]

    def check_type_relevance(self, wikidata_item, fileable_under):
        """
        Check if the Wikidata item's type is relevant to the fileable_under field
        """
        if not fileable_under:
            return 0.0
        
        # Simple keyword matching between fileable_under and description
        description = wikidata_item.get('description', '').lower()
        fileable_keywords = self.extract_keywords_from_name(fileable_under)
        
        if fileable_keywords and description:
            overlap = len(set(fileable_keywords) & set(description.split()))
            return min(1.0, overlap * 0.3)
        
        return 0.0

    def clean_tag_name(self, name):
        """
        Clean tag name for better Wikidata matching
        """
        # Remove common prefixes/suffixes that might interfere
        clean = name.strip()
        
        # Remove parenthetical information
        clean = re.sub(r'\s*\([^)]*\)', '', clean)
        
        # Remove trailing punctuation
        clean = re.sub(r'[.,;:!?]+$', '', clean)
        
        # Handle common abbreviations
        replacements = {
            'St.': 'Saint',
            'St ': 'Saint ',
            'Mt.': 'Mount',
            'Mt ': 'Mount ',
        }
        
        for abbrev, full in replacements.items():
            clean = clean.replace(abbrev, full)
        
        return clean.strip()
