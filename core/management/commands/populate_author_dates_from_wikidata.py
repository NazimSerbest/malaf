"""
Management command to populate author dates from Wikidata
Fetches birth/death dates for classical authors and converts to century format
"""

import requests
import re
import time
import csv
from datetime import datetime
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import PS
from core.utils.date_utils import get_ps_date_range_info


class Command(BaseCommand):
    help = 'Populate author dates from Wikidata for PS records with missing date fields'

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
            help='Limit number of authors to process'
        )
        parser.add_argument(
            '--delay',
            type=float,
            default=1.0,
            help='Delay between API calls (seconds)'
        )
        parser.add_argument(
            '--min-confidence',
            type=float,
            default=0.6,
            help='Minimum confidence score for Wikidata matches (0.0-1.0)'
        )
        parser.add_argument(
            '--output-csv',
            type=str,
            default='author_dates_results.csv',
            help='Output CSV file with author and date fields'
        )
        parser.add_argument(
            '--exclude-patterns',
            type=str,
            nargs='*',
            default=['Schol', 'Anonym'],
            help='Author name patterns to exclude'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        limit = options['limit']
        delay = options['delay']
        min_confidence = options['min_confidence']
        output_csv = options['output_csv']
        exclude_patterns = options['exclude_patterns']

        # Get unique authors with missing date fields
        authors_queryset = PS.objects.filter(
            date_earliest_iso__isnull=True
        )

        # Exclude patterns
        for pattern in exclude_patterns:
            authors_queryset = authors_queryset.exclude(author__icontains=pattern)

        # Get distinct author names by using a set to properly deduplicate
        author_names = authors_queryset.values_list('author', flat=True)
        authors_set = set()
        for author in author_names:
            if author:  # Skip None/empty
                authors_set.add(author.strip())  # Strip whitespace

        authors_to_process = list(authors_set)

        if limit:
            authors_to_process = authors_to_process[:limit]
        self.stdout.write(f"Found {len(authors_to_process)} unique authors to process")

        results = []
        processed_count = 0
        updated_count = 0

        for author_name in authors_to_process:
            self.stdout.write(f"Processing: {author_name}")

            # Try original name first
            wikidata_result = self.search_wikidata_for_author(author_name, delay)

            # If no good result with original name, try cleaned name
            if not wikidata_result or wikidata_result['confidence'] < min_confidence:
                cleaned_name = self.clean_author_name_for_wikidata(author_name)
                if cleaned_name != author_name:  # Only try if different
                    self.stdout.write(f"  Retrying with cleaned name: {cleaned_name}")
                    cleaned_result = self.search_wikidata_for_author(cleaned_name, delay)
                    if cleaned_result and (not wikidata_result or cleaned_result['confidence'] > wikidata_result['confidence']):
                        wikidata_result = cleaned_result

            # Process the result
            result = {
                'author': author_name,
                'date_earliest_iso': None,
                'date_earliest_num': None,
                'date_latest_iso': None,
                'date_latest_num': None,
                'status': 'no_match'
            }

            if wikidata_result and wikidata_result['confidence'] >= min_confidence:
                # Get detailed Wikidata entity data
                entity_data = self.get_wikidata_entity_data(wikidata_result['q_id'])

                if entity_data:
                    # Parse birth/death dates
                    birth_year, death_year = self.extract_dates_from_wikidata(entity_data)

                    if birth_year or death_year:
                        # Convert to century format
                        century_earliest, century_latest = self.convert_dates_to_centuries(birth_year, death_year)

                        if century_earliest or century_latest:
                            # Convert centuries to ISO and numeric dates for CSV output
                            earliest_iso, earliest_num, latest_iso, latest_num, _ = self.centuries_to_date_fields(century_earliest, century_latest)

                            result.update({
                                'date_earliest_iso': earliest_iso,
                                'date_earliest_num': earliest_num,
                                'date_latest_iso': latest_iso,
                                'date_latest_num': latest_num,
                                'status': 'found_dates'
                            })

                            if not dry_run:
                                # Update all PS records for this author
                                updated = self.update_ps_records_for_author(
                                    author_name, century_earliest, century_latest
                                )
                                updated_count += updated

                            self.stdout.write(
                                self.style.SUCCESS(
                                    f"  ✓ Found dates: {birth_year}-{death_year} → {earliest_iso} to {latest_iso} "
                                    f"(confidence: {wikidata_result['confidence']:.2f})"
                                )
                            )
                        else:
                            result['status'] = 'date_conversion_failed'
                    else:
                        result['status'] = 'no_dates_in_wikidata'
                        self.stdout.write(
                            self.style.WARNING(f"  ✗ No birth/death dates found in Wikidata entity")
                        )
                else:
                    result['status'] = 'entity_data_failed'
            elif wikidata_result:
                result['status'] = 'low_confidence'
                self.stdout.write(
                    self.style.WARNING(
                        f"  ✗ Low confidence match ({wikidata_result['confidence']:.2f} < {min_confidence})"
                    )
                )
            else:
                result['status'] = 'no_wikidata_match'
                self.stdout.write(
                    self.style.WARNING(f"  ✗ No Wikidata match found")
                )

            results.append(result)

            processed_count += 1

            # Progress update
            if processed_count % 10 == 0:
                self.stdout.write(f"Processed {processed_count}/{len(authors_to_process)} authors...")

        # Summary
        self.stdout.write(f"\n{'='*60}")
        self.stdout.write(f"SUMMARY:")
        self.stdout.write(f"Total authors processed: {len(authors_to_process)}")
        self.stdout.write(f"Records updated: {updated_count}")
        self.stdout.write(f"Authors with dates found: {len([r for r in results if r.get('status') == 'found_dates'])}")
        self.stdout.write(f"Low confidence matches: {len([r for r in results if r.get('status') == 'low_confidence'])}")
        self.stdout.write(f"No matches found: {len([r for r in results if r.get('status') == 'no_wikidata_match'])}")

        # Export results to CSV
        self.export_results_to_csv(results, output_csv)

    def clean_author_name_for_wikidata(self, author_name):
        """Clean author name for Wikidata search, handling verbose database names"""
        if not author_name:
            return ""

        # Convert to string if needed
        name = str(author_name).strip()

        # Remove common academic suffixes and identifiers
        name = re.sub(r'\s+(Hist|Geogr|Med|Soph|Myth|Trag|Com|Jr|Sr|II|III|IV)\.?$', '', name, flags=re.IGNORECASE)

        # Handle repeated names like "Cicero Cicero Tully" -> "Cicero"
        words = name.split()
        if len(words) > 2:
            # Remove duplicates (case-insensitive)
            seen = set()
            deduped = []
            for word in words:
                word_lower = word.lower()
                if word_lower not in seen:
                    seen.add(word_lower)
                    deduped.append(word)
            name = ' '.join(deduped)

        # Remove parentheses content
        name = re.sub(r'\s*\([^)]*\)', '', name)

        # Clean up extra spaces
        name = re.sub(r'\s+', ' ', name).strip()

        return name

    def search_wikidata_for_author(self, author_name, delay=1.0):
        """Search Wikidata for author and return result with confidence score"""
        try:
            time.sleep(delay)  # Rate limiting

            # Wikidata search API
            search_url = "https://www.wikidata.org/w/api.php"
            params = {
                'action': 'wbsearchentities',
                'format': 'json',
                'language': 'en',
                'search': author_name,
                'limit': 10,
                'type': 'item'  # Focus on items (people, places, etc.)
            }

            response = requests.get(
                search_url,
                params=params,
                headers={"User-Agent": "MalafBot/1.0 (contact@example.com)"},
                timeout=10
            )
            response.raise_for_status()

            data = response.json()

            if 'search' in data and data['search']:
                # Score each result for author relevance
                best_result = None
                best_score = 0.0

                for item in data['search']:
                    score = self.calculate_author_confidence_score(author_name, item)

                    if score > best_score:
                        best_score = score
                        best_result = {
                            'q_id': item['id'],
                            'label': item.get('label', ''),
                            'description': item.get('description', ''),
                            'confidence': best_score
                        }

                return best_result

            return None

        except Exception as e:
            self.stdout.write(f"Error searching Wikidata for {author_name}: {e}")
            return None

    def calculate_author_confidence_score(self, original_name, wikidata_item):
        """Calculate confidence score for Wikidata author match"""
        score = 0.0

        label = wikidata_item.get('label', '').lower()
        description = wikidata_item.get('description', '').lower()
        original_lower = original_name.lower()

        # Exact name match gets high score
        if label == original_lower:
            score += 1.0

        # Partial name match
        original_words = set(original_lower.split())
        label_words = set(label.split())
        word_overlap = len(original_words & label_words)

        if word_overlap > 0:
            score += 0.5 * (word_overlap / len(original_words))

        # Author-related keywords in description
        author_keywords = [
            'philosopher', 'historian', 'poet', 'writer', 'playwright', 'author',
            'mathematician', 'astronomer', 'scientist', 'emperor', 'king', 'queen',
            'statesman', 'orator', 'jurist', 'lawyer', 'bishop', 'pope',
            'ancient', 'classical', 'roman', 'greek', 'byzantine'
        ]

        description_has_keywords = any(keyword in description for keyword in author_keywords)
        if description_has_keywords:
            score += 0.3

        # Penalize disambiguation pages or unlikely matches
        if 'disambiguation' in description or 'wikimedia' in description:
            score -= 0.5

        return max(0.0, min(1.0, score))

    def get_wikidata_entity_data(self, q_id):
        """Get detailed Wikidata entity data including birth/death dates"""
        try:
            entity_url = f"https://www.wikidata.org/wiki/Special:EntityData/{q_id}.json"

            response = requests.get(
                entity_url,
                headers={"User-Agent": "MalafBot/1.0 (contact@example.com)"},
                timeout=10
            )
            response.raise_for_status()

            data = response.json()

            if 'entities' in data and q_id in data['entities']:
                return data['entities'][q_id]

            return None

        except Exception as e:
            self.stdout.write(f"Error getting Wikidata entity {q_id}: {e}")
            return None

    def extract_dates_from_wikidata(self, entity_data):
        """Extract birth and death dates from Wikidata entity"""
        birth_year = None
        death_year = None

        try:
            claims = entity_data.get('claims', {})

            # P569 = date of birth, P570 = date of death
            if 'P569' in claims:  # date of birth
                birth_claims = claims['P569']
                for claim in birth_claims:
                    if 'mainsnak' in claim and 'datavalue' in claim['mainsnak']:
                        date_value = claim['mainsnak']['datavalue']['value']
                        if 'time' in date_value:
                            time_str = date_value['time']
                            # Wikidata time format: +YYYY-MM-DDTHH:MM:SSZ
                            if time_str and (time_str.startswith('+') or time_str.startswith('-')):
                                try:
                                    year_part = time_str.split('-')[0].replace('+', '')
                                    if year_part:  # Check if not empty
                                        year = int(year_part)
                                        birth_year = year
                                        break
                                except (ValueError, IndexError):
                                    continue

            if 'P570' in claims:  # date of death
                death_claims = claims['P570']
                for claim in death_claims:
                    if 'mainsnak' in claim and 'datavalue' in claim['mainsnak']:
                        date_value = claim['mainsnak']['datavalue']['value']
                        if 'time' in date_value:
                            time_str = date_value['time']
                            # Wikidata time format: +YYYY-MM-DDTHH:MM:SSZ
                            if time_str and (time_str.startswith('+') or time_str.startswith('-')):
                                try:
                                    year_part = time_str.split('-')[0].replace('+', '')
                                    if year_part:  # Check if not empty
                                        year = int(year_part)
                                        death_year = year
                                        break
                                except (ValueError, IndexError):
                                    continue

        except Exception as e:
            self.stdout.write(f"Error parsing dates from Wikidata entity: {e}")

        return birth_year, death_year

    def convert_dates_to_centuries(self, birth_year, death_year):
        """Convert birth/death years to century strings"""
        century_earliest = None
        century_latest = None

        if birth_year is not None:
            if birth_year < 0:  # BC
                century_num = abs(birth_year) // 100 + 1
                century_earliest = f"-{century_num}"
            else:  # AD
                century_num = (birth_year - 1) // 100 + 1
                century_earliest = f"{century_num}"

        if death_year is not None:
            if death_year < 0:  # BC
                century_num = abs(death_year) // 100 + 1
                century_latest = f"-{century_num}"
            else:  # AD
                century_num = (death_year - 1) // 100 + 1
                century_latest = f"{century_num}"

        # If we only have one date, use it for both (approximation)
        if birth_year is not None and death_year is None:
            century_latest = century_earliest
        elif death_year is not None and birth_year is None:
            century_earliest = century_latest

        return century_earliest, century_latest

    def centuries_to_date_fields(self, century_earliest, century_latest):
        """Convert century strings to the four date fields using the same logic as the migration"""
        from core.utils.date_utils import parse_century_string, century_to_earliest_date, century_to_latest_date

        earliest_iso, earliest_num = None, None
        latest_iso, latest_num = None, None

        if century_earliest:
            # Parse century string to number first
            century_num, _ = parse_century_string(century_earliest)
            if century_num is not None:
                earliest_iso, earliest_num = century_to_earliest_date(century_num, True)

        if century_latest:
            # Parse century string to number first
            century_num, _ = parse_century_string(century_latest)
            if century_num is not None:
                latest_iso, latest_num = century_to_latest_date(century_num, True)

        # Return certainty as True for now
        return earliest_iso, earliest_num, latest_iso, latest_num, True

    def century_to_numeric(self, century_str):
        """Convert century string to numeric value (DEPRECATED helper)"""
        from core.utils.date_utils import parse_century_string
        century_num, _ = parse_century_string(century_str)
        return century_num

    def update_ps_records_for_author(self, author_name, century_earliest, century_latest):
        """Update all PS records for an author with the new century data"""
        import warnings

        # Get all PS records for this author that don't already have NEW date data
        ps_records = PS.objects.filter(
            author=author_name,
            date_earliest_iso__isnull=True
        )

        updated_count = 0

        for ps_record in ps_records:
            # DEPRECATED: Legacy century fields - will be removed in future version
            warnings.warn(
                "Populating legacy century fields. These will be removed in a future version. "
                "Use new date_earliest_iso/date_latest_iso fields instead.",
                DeprecationWarning,
                stacklevel=2
            )

            # Update the century fields (DEPRECATED - for backward compatibility only)
            ps_record.century_earliest = century_earliest
            ps_record.century_latest = century_latest

            # Calculate numeric versions of century fields (DEPRECATED)
            if century_earliest:
                ps_record.century_earliest_num = self.century_to_numeric(century_earliest)
            if century_latest:
                ps_record.century_latest_num = self.century_to_numeric(century_latest)

            # PRIORITY: Populate the NEW date fields using the utility function
            earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain = get_ps_date_range_info(ps_record)

            ps_record.date_earliest_iso = earliest_iso
            ps_record.date_earliest_num = earliest_numeric
            ps_record.date_latest_iso = latest_iso
            ps_record.date_latest_num = latest_numeric

            ps_record.save()
            updated_count += 1

        return updated_count

    def export_results_to_csv(self, results, filename):
        """Export results to CSV with author and date fields"""
        fieldnames = [
            'author', 'date_earliest_iso', 'date_earliest_num',
            'date_latest_iso', 'date_latest_num', 'status'
        ]

        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

            writer.writeheader()
            for result in results:
                writer.writerow(result)

        self.stdout.write(f"Results exported to {filename}")
