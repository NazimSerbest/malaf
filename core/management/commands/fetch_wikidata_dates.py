"""
Management command to fetch author dates from Wikidata for a list of authors
Reads from CSV and outputs results with date fields
"""

import requests
import re
import time
import csv
from datetime import datetime
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Fetch author dates from Wikidata for authors listed in CSV'

    def add_arguments(self, parser):
        parser.add_argument(
            '--input-csv',
            type=str,
            required=True,
            help='Input CSV file containing authors (with "author" column)'
        )
        parser.add_argument(
            '--output-csv',
            type=str,
            default='author_dates_from_wikidata.csv',
            help='Output CSV file with author and date fields'
        )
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

    def handle(self, *args, **options):
        input_csv = options['input_csv']
        output_csv = options['output_csv']
        dry_run = options['dry_run']
        limit = options['limit']
        delay = options['delay']
        min_confidence = options['min_confidence']

        # Read the input CSV
        authors_to_process = []
        try:
            with open(input_csv, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    author = row.get('author', '').strip()
                    if author:
                        authors_to_process.append(author)
        except FileNotFoundError:
            self.stdout.write(
                self.style.ERROR(f'Input CSV file not found: {input_csv}')
            )
            return 1
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error reading input CSV file: {e}')
            )
            return 1

        if limit:
            authors_to_process = authors_to_process[:limit]

        self.stdout.write(f"Processing {len(authors_to_process)} authors from {input_csv}")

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
                        # Use actual dates when available, fall back to centuries
                        if birth_year and death_year:
                            # We have both dates - use them directly
                            earliest_iso, earliest_num, latest_iso, latest_num, _ = self.dates_to_date_fields(birth_year, death_year)
                        elif birth_year:
                            # Only birth date - use birth date as earliest, calculate century for latest
                            century_latest = self.year_to_century(death_year or birth_year)
                            earliest_iso, earliest_num, _, _, _ = self.year_to_date_fields(birth_year, 'earliest')
                            _, _, latest_iso, latest_num, _ = self.centuries_to_date_fields(None, century_latest)
                        elif death_year:
                            # Only death date - calculate century for earliest, use death date as latest
                            century_earliest = self.year_to_century(birth_year or death_year)
                            _, _, earliest_iso, earliest_num, _ = self.centuries_to_date_fields(century_earliest, None)
                            latest_iso, latest_num, _, _, _ = self.year_to_date_fields(death_year, 'latest')
                        else:
                            # No structured dates in Wikidata - try Wikipedia parsing as fallback
                            wiki_birth_year, wiki_death_year = self.extract_dates_from_wikipedia(wikidata_result['q_id'])
                            if wiki_birth_year or wiki_death_year:
                                self.stdout.write(f"  ℹ No structured Wikidata dates, trying Wikipedia parsing...")
                                birth_year, death_year = wiki_birth_year, wiki_death_year
                                # Recalculate with Wikipedia dates
                                if birth_year and death_year:
                                    earliest_iso, earliest_num, latest_iso, latest_num, _ = self.dates_to_date_fields(birth_year, death_year)
                                elif birth_year:
                                    century_latest = self.year_to_century(death_year or birth_year)
                                    earliest_iso, earliest_num, _, _, _ = self.year_to_date_fields(birth_year, 'earliest')
                                    _, _, latest_iso, latest_num, _ = self.centuries_to_date_fields(None, century_latest)
                                elif death_year:
                                    century_earliest = self.year_to_century(birth_year or death_year)
                                    _, _, earliest_iso, earliest_num, _ = self.centuries_to_date_fields(century_earliest, None)
                                    latest_iso, latest_num, _, _, _ = self.year_to_date_fields(death_year, 'latest')
                            else:
                                # Fall back to century calculation using author knowledge
                                century_earliest, century_latest = self.estimate_centuries_from_author_name(author_name)
                                earliest_iso, earliest_num, latest_iso, latest_num, _ = self.centuries_to_date_fields(century_earliest, century_latest)

                        # Update result with the calculated dates
                        result.update({
                            'date_earliest_iso': earliest_iso,
                            'date_earliest_num': earliest_num,
                            'date_latest_iso': latest_iso,
                            'date_latest_num': latest_num,
                            'status': 'found_dates'
                        })

                        if not dry_run:
                            # Note: In this version, we only generate CSV, not update database
                            # Database updates will be done separately after CSV review
                            pass

                        self.stdout.write(
                            self.style.SUCCESS(
                                f"  ✓ Found dates: {birth_year}-{death_year} → {earliest_iso} to {latest_iso} "
                                f"(confidence: {wikidata_result['confidence']:.2f})"
                            )
                        )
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
        """Search Wikidata for author with multiple strategies"""
        try:
            time.sleep(delay)  # Rate limiting

            # Strategy 1: Original cleaned name
            result = self._search_wikidata_single(author_name)
            if result and result['confidence'] >= 0.7:
                return result

            # Strategy 2: Try without Roman numerals and titles
            simplified_name = self._simplify_author_name(author_name)
            if simplified_name != author_name:
                result = self._search_wikidata_single(simplified_name)
                if result and result['confidence'] >= 0.6:
                    return result

            # Strategy 3: Try with "ancient" or "author" suffix
            ancient_name = f"{author_name} ancient"
            result = self._search_wikidata_single(ancient_name)
            if result and result['confidence'] >= 0.5:
                return result

            # Strategy 4: Try with just first part of name
            first_part = author_name.split()[0] if author_name.split() else author_name
            if len(first_part) > 3 and first_part != author_name:
                result = self._search_wikidata_single(first_part)
                if result and result['confidence'] >= 0.8:  # Higher threshold for partial matches
                    return result

            # Return best result found, even if confidence is lower
            return result

        except Exception as e:
            self.stdout.write(f"Error searching Wikidata for {author_name}: {e}")
            return None

    def _search_wikidata_single(self, search_term):
        """Single Wikidata search"""
        try:
            search_url = "https://www.wikidata.org/w/api.php"
            params = {
                'action': 'wbsearchentities',
                'format': 'json',
                'language': 'en',
                'search': search_term,
                'limit': 15,  # Increased limit
                'type': 'item'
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
                    score = self.calculate_author_confidence_score(search_term, item)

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
            return None

    def _simplify_author_name(self, author_name):
        """Simplify author name by removing Roman numerals, titles, etc."""
        import re

        # Remove Roman numerals at end
        name = re.sub(r'\s+[IVXLCDM]+\s*$', '', author_name)

        # Remove common suffixes
        suffixes = ['phil.', 'rhet.', 'epic.', 'hist.', 'poet.', 'trag.', 'comed.', 'gram.', 'jur.', 'med.']
        for suffix in suffixes:
            name = re.sub(rf'\s+{suffix}$', '', name, flags=re.IGNORECASE)

        # Remove parentheses content
        name = re.sub(r'\s*\([^)]*\)', '', name)

        # Clean extra spaces
        name = re.sub(r'\s+', ' ', name).strip()

        return name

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

    def extract_dates_from_wikipedia(self, q_id):
        """Extract birth/death dates from Wikipedia page when Wikidata doesn't have them"""
        try:
            # Get Wikipedia page title from Wikidata
            entity_url = f"https://www.wikidata.org/wiki/Special:EntityData/{q_id}.json"
            response = requests.get(entity_url, headers={"User-Agent": "MalafBot/1.0 (contact@example.com)"}, timeout=10)
            response.raise_for_status()

            data = response.json()
            if 'entities' in data and q_id in data['entities']:
                entity = data['entities'][q_id]
                if 'sitelinks' in entity and 'enwiki' in entity['sitelinks']:
                    wiki_title = entity['sitelinks']['enwiki']['title']

                    # Get Wikipedia page content
                    wiki_content = self.get_wikipedia_page_content_by_title(wiki_title)
                    if wiki_content:
                        return self.extract_dates_from_wikipedia_content(wiki_content)

            return None, None

        except Exception as e:
            self.stdout.write(f"Error extracting dates from Wikipedia for {q_id}: {e}")
            return None, None

    def get_wikipedia_page_content_by_title(self, title):
        """Get Wikipedia page content by title"""
        try:
            content_url = "https://en.wikipedia.org/w/api.php"
            content_params = {
                'action': 'query',
                'format': 'json',
                'prop': 'revisions',
                'rvprop': 'content',
                'titles': title,
                'rvsection': 0  # Get the infobox section
            }

            response = requests.get(content_url, params=content_params,
                                  headers={"User-Agent": "MalafBot/1.0 (contact@example.com)"},
                                  timeout=15)
            response.raise_for_status()

            data = response.json()

            if 'query' in data and 'pages' in data['query']:
                for page_id, page_data in data['query']['pages'].items():
                    if page_id != '-1' and 'revisions' in page_data:
                        content = page_data['revisions'][0]['*']
                        return content

            return None

        except Exception as e:
            self.stdout.write(f"Error getting Wikipedia content for {title}: {e}")
            return None

    def extract_dates_from_wikipedia_content(self, wiki_content):
        """Extract birth/death dates from Wikipedia content (infobox + text)"""
        birth_year = None
        death_year = None

        # First try infobox patterns
        infobox_patterns = [
            r'\|\s*birth_date\s*=\s*\{\{Birth date\|(\d+)\|(\d+)\|(\d+)',  # {{Birth date|year|month|day}}
            r'\|\s*death_date\s*=\s*\{\{Death date\|(\d+)\|(\d+)\|(\d+)',  # {{Death date|year|month|day}}
            r'\|\s*birth_year\s*=\s*(\d+)',  # Simple year
            r'\|\s*death_year\s*=\s*(\d+)',  # Simple year
            r'\|\s*birth_date\s*=\s*(\d+)\s*BC',  # BC dates
            r'\|\s*death_date\s*=\s*(\d+)\s*BC',  # BC dates
            r'\|\s*birth_date\s*=\s*c\.\s*(\d+)\s*BC',  # circa BC
            r'\|\s*death_date\s*=\s*c\.\s*(\d+)\s*BC',  # circa BC
            r'\|\s*birth_date\s*=\s*(\d+)\s*AD',  # AD dates
            r'\|\s*death_date\s*=\s*(\d+)\s*AD',  # AD dates
        ]

        for pattern in infobox_patterns:
            matches = re.findall(pattern, wiki_content, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    year = int(match[0])
                else:
                    year = int(match)

                # Handle BC dates
                if 'BC' in pattern or 'bce' in pattern.lower():
                    year = -abs(year)

                if 'birth' in pattern:
                    birth_year = birth_year or year
                elif 'death' in pattern:
                    death_year = death_year or year

        # If no dates found in infobox, try comprehensive text patterns
        if not birth_year and not death_year:
            # Look for birth/death mentions in the article text with more patterns
            text_patterns = [
                # Direct birth/death mentions
                r'born.*?(\d+)\s*BC',  # "born 460 BC"
                r'born.*?(\d+)\s*AD',  # "born 100 AD"
                r'born.*?(\d+)(?:\s|$)',  # "born 460" (assume BC for ancient)
                r'died.*?(\d+)\s*BC',  # "died 380 BC"
                r'died.*?(\d+)\s*AD',  # "died 380 AD"
                r'died.*?(\d+)(?:\s|$)',  # "died 380" (assume BC for ancient)
                r'lived.*?(\d+)\s*BC',  # "lived 5th century BC"
                r'lived.*?(\d+)\s*AD',  # "lived 1st century AD"
                r'floruit.*?(\d+)\s*BC',  # "floruit 400 BC"
                r'floruit.*?(\d+)\s*AD',  # "floruit 100 AD"
                r'active.*?(\d+)\s*BC',  # "active 400 BC"
                r'active.*?(\d+)\s*AD',  # "active 100 AD"
                # Lifespan patterns
                r'lifespan.*?(\d+)\s*BC.*?(\d+)\s*BC',  # "lifespan 460 BC - 380 BC"
                r'lifespan.*?(\d+)\s*AD.*?(\d+)\s*AD',  # "lifespan 100 AD - 180 AD"
                r'(\d+)\s*BC.*?(\d+)\s*BC',  # "460 BC - 380 BC"
                r'(\d+)\s*AD.*?(\d+)\s*AD',  # "100 AD - 180 AD"
                # Century patterns
                r'(\d+)(?:st|nd|rd|th)\s+century\s+BC.*?author',  # "5th century BC author"
                r'(\d+)(?:st|nd|rd|th)\s+century\s+AD.*?author',  # "1st century AD author"
                # Date ranges in various formats
                r'(\d+)\s*BC\s*-\s*(\d+)\s*BC',  # "460 BC - 380 BC"
                r'(\d+)\s*AD\s*-\s*(\d+)\s*AD',  # "100 AD - 180 AD"
                r'c\.\s*(\d+)\s*BC',  # "c. 460 BC"
                r'c\.\s*(\d+)\s*AD',  # "c. 100 AD"
            ]

            for pattern in text_patterns:
                matches = re.findall(pattern, wiki_content, re.IGNORECASE)
                for match in matches:
                    if isinstance(match, tuple) and len(match) == 2:
                        # Handle ranges like "460 BC - 380 BC"
                        year1, year2 = int(match[0]), int(match[1])
                        if 'BC' in pattern:
                            year1, year2 = -abs(year1), -abs(year2)
                        elif 'AD' in pattern:
                            pass  # Already AD
                        else:
                            # Assume BC for ancient authors
                            if year1 < 100:
                                year1, year2 = -abs(year1), -abs(year2)

                        birth_year = birth_year or year1
                        death_year = death_year or year2
                    else:
                        # Single year patterns
                        year = int(match)

                        # Handle BC/AD in pattern
                        if 'BC' in pattern:
                            year = -abs(year)
                        elif 'AD' not in pattern and year < 100:  # Assume ancient dates are BC
                            year = -abs(year)

                        # Determine if birth or death based on context
                        if 'born' in pattern or 'birth' in pattern:
                            birth_year = birth_year or year
                        elif 'died' in pattern or 'death' in pattern:
                            death_year = death_year or year
                        elif 'floruit' in pattern or 'active' in pattern:
                            # For floruit/active, estimate birth as ~20 years before, death as ~20 years after
                            if not birth_year:
                                birth_year = year - 20
                            if not death_year:
                                death_year = year + 20

        # Final fallback: look for century mentions in various contexts
        if not birth_year and not death_year:
            century_patterns = [
                r'(\d+)(?:st|nd|rd|th)\s+century\s+BC',  # "5th century BC"
                r'(\d+)(?:st|nd|rd|th)\s+century\s+AD',  # "1st century AD"
                r'(\d+)(?:st|nd|rd|th)\s+century',  # "5th century" (assume BC for ancient)
                r'(\d+)(?:st|nd|rd|th)\s+century\s+BC.*?poet',  # "5th century BC poet"
                r'(\d+)(?:st|nd|rd|th)\s+century\s+BC.*?author',  # "5th century BC author"
                r'(\d+)(?:st|nd|rd|th)\s+century\s+AD.*?poet',  # "1st century AD poet"
                r'(\d+)(?:st|nd|rd|th)\s+century\s+AD.*?author',  # "1st century AD author"
            ]

            for pattern in century_patterns:
                matches = re.findall(pattern, wiki_content, re.IGNORECASE)
                for match in matches:
                    century = int(match)
                    if 'BC' in pattern:
                        # Place in middle of century BC
                        birth_year = -(century * 100 - 50) if not birth_year else birth_year
                        death_year = -(century * 100 - 150) if not death_year else death_year
                    elif 'AD' in pattern:
                        # Place in middle of century AD
                        birth_year = (century * 100 - 150) if not birth_year else birth_year
                        death_year = (century * 100 - 50) if not death_year else death_year
                    else:
                        # Assume BC for ancient authors
                        birth_year = -(century * 100 - 50) if not birth_year else birth_year
                        death_year = -(century * 100 - 150) if not death_year else death_year

        return birth_year, death_year

    def estimate_centuries_from_author_name(self, author_name):
        """Estimate centuries based on author name patterns for ancient authors"""
        # This is a fallback for when we can't find dates anywhere
        # Based on common knowledge of when various authors lived

        author_lower = author_name.lower()

        # Roman Republic/Early Empire authors
        if any(term in author_lower for term in ['cicero', 'caesar', 'sallust', 'livy', 'tacitus']):
            return "1", "1"  # 1st century BC to 1st century AD

        # Augustan Age / Early Empire
        if any(term in author_lower for term in ['virgil', 'horace', 'ovid', 'propertius']):
            return "1", "1"  # 1st century BC

        # High Empire
        if any(term in author_lower for term in ['pliny', 'suetonius', 'juvenal']):
            return "1", "2"  # 1st-2nd century AD

        # Late Empire
        if any(term in author_lower for term in ['amminanus', 'zosimus']):
            return "4", "5"  # 4th-5th century AD

        # Greek Classical
        if any(term in author_lower for term in ['thucydides', 'xenophon', 'demosthenes']):
            return "-5", "-4"  # 5th-4th century BC

        # Hellenistic
        if any(term in author_lower for term in ['polybius', 'plutarch']):
            return "-2", "2"  # 2nd century BC to 2nd century AD

        # Default for unknown ancient authors
        return "-1", "5"  # 1st century BC to 5th century AD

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

    def year_to_century(self, year):
        """Convert a year to century string"""
        if year is None:
            return None
        if year < 0:  # BC
            century_num = abs(year) // 100 + 1
            return f"-{century_num}"
        else:  # AD
            century_num = (year - 1) // 100 + 1
            return f"{century_num}"

    def year_to_date_fields(self, year, date_type):
        """Convert a year to date fields (earliest/latest within that year)"""
        if year is None:
            return None, None, None, None, True

        if date_type == 'earliest':
            # Start of the year
            iso = f"{year:04d}-01-01T00:00:00Z"
            numeric = int(f"{year:04d}01010000")
            return iso, numeric, None, None, True
        else:  # latest
            # End of the year
            iso = f"{year:04d}-12-31T23:59:59Z"
            numeric = int(f"{year:04d}12312359")
            return None, None, iso, numeric, True

    def dates_to_date_fields(self, birth_year, death_year):
        """Convert birth/death years directly to date fields"""
        earliest_iso, earliest_num, _, _, _ = self.year_to_date_fields(birth_year, 'earliest')
        _, _, latest_iso, latest_num, _ = self.year_to_date_fields(death_year, 'latest')
        return earliest_iso, earliest_num, latest_iso, latest_num, True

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
