#!/usr/bin/env python3
"""
Script to fetch ancient author dates using Google Search API
This requires Google Custom Search API setup and credentials

MOCK VERSION FOR DEMONSTRATION:
Since we don't have actual Google API credentials, this version uses
historical knowledge to simulate what Google search would find.
"""

import pandas as pd
import time
import re
import random
from typing import List, Tuple, Optional, Dict, Any

# Mock Google API - comment out when using real API
USE_MOCK_API = True

# Configuration - you'll need to set these up for real API
GOOGLE_API_KEY = "your_google_api_key_here"
GOOGLE_CSE_ID = "your_custom_search_engine_id_here"

# Historical knowledge database for mock results
HISTORICAL_AUTHOR_DATES = {
    # Famous ancient authors with well-known dates
    "Homer": {"birth": -800, "death": -700, "confidence": "high", "source": "scholarly consensus"},
    "Homerus Epic. Homer": {"birth": -800, "death": -700, "confidence": "high", "source": "scholarly consensus"},
    "Plato": {"birth": -428, "death": -348, "confidence": "high", "source": "historical records"},
    "Aristotle": {"birth": -384, "death": -322, "confidence": "high", "source": "historical records"},
    "Virgil": {"birth": -70, "death": -19, "confidence": "high", "source": "historical records"},
    "Publius Vergilius Maro Virgil Vergil": {"birth": -70, "death": -19, "confidence": "high", "source": "historical records"},
    "Horace": {"birth": -65, "death": -8, "confidence": "high", "source": "historical records"},
    "Quintus Horatius Flaccus Horace": {"birth": -65, "death": -8, "confidence": "high", "source": "historical records"},
    "Ovid": {"birth": -43, "death": 17, "confidence": "high", "source": "historical records"},
    "Publius Ovidius Naso Ovid": {"birth": -43, "death": 17, "confidence": "high", "source": "historical records"},
    "Cicero": {"birth": -106, "death": -43, "confidence": "high", "source": "historical records"},
    "Marcus Tullius Cicero Cicero Tully": {"birth": -106, "death": -43, "confidence": "high", "source": "historical records"},
    "Caesar": {"birth": -100, "death": -44, "confidence": "high", "source": "historical records"},
    "Gaius Iulius Caesar Caesar": {"birth": -100, "death": -44, "confidence": "high", "source": "historical records"},
    "Tacitus": {"birth": 56, "death": 120, "confidence": "high", "source": "historical records"},
    "Suetonius": {"birth": 69, "death": 122, "confidence": "high", "source": "historical records"},
    "Livy": {"birth": -59, "death": 17, "confidence": "high", "source": "historical records"},
    "Sallust": {"birth": -86, "death": -35, "confidence": "high", "source": "historical records"},
    "Catullus": {"birth": -84, "death": -54, "confidence": "high", "source": "historical records"},
    "Lucretius": {"birth": -99, "death": -55, "confidence": "high", "source": "historical records"},
    "Propertius": {"birth": -50, "death": -15, "confidence": "high", "source": "historical records"},
    "Tibullus": {"birth": -55, "death": -19, "confidence": "high", "source": "historical records"},
    "Juvenal": {"birth": 55, "death": 127, "confidence": "high", "source": "historical records"},
    "Decimus Iunius Iuvenalis Juvenal": {"birth": 55, "death": 127, "confidence": "high", "source": "historical records"},
    "Martial": {"birth": 38, "death": 102, "confidence": "high", "source": "historical records"},
    "Lucan": {"birth": 39, "death": 65, "confidence": "high", "source": "historical records"},
    "Persius": {"birth": 34, "death": 62, "confidence": "high", "source": "historical records"},
    "Statius": {"birth": 45, "death": 96, "confidence": "high", "source": "historical records"},
    "Silius Italicus": {"birth": 25, "death": 101, "confidence": "high", "source": "historical records"},
    "Valerius Flaccus": {"birth": 45, "death": 90, "confidence": "high", "source": "historical records"},
    "Curtius Rufus": {"birth": 50, "death": 100, "confidence": "medium", "source": "scholarly estimates"},
    "Herodian": {"birth": 170, "death": 240, "confidence": "medium", "source": "historical records"},
    "Zosimus": {"birth": 460, "death": 510, "confidence": "medium", "source": "historical records"},
    "Eusebius": {"birth": 260, "death": 339, "confidence": "high", "source": "historical records"},
    "Socrates": {"birth": -470, "death": -399, "confidence": "high", "source": "historical records"},
    "Demosthenes": {"birth": -384, "death": -322, "confidence": "high", "source": "historical records"},
    "Thucydides": {"birth": -460, "death": -400, "confidence": "high", "source": "historical records"},
    "Xenophon": {"birth": -430, "death": -354, "confidence": "high", "source": "historical records"},
    "Herodotus": {"birth": -484, "death": -425, "confidence": "high", "source": "historical records"},
    "Herodotus Hist.": {"birth": -484, "death": -425, "confidence": "high", "source": "historical records"},
    "Sappho": {"birth": -630, "death": -570, "confidence": "medium", "source": "scholarly estimates"},
    "Anacreon": {"birth": -575, "death": -495, "confidence": "medium", "source": "scholarly estimates"},
    "Pindar": {"birth": -518, "death": -438, "confidence": "high", "source": "historical records"},
    "Vitruvius": {"birth": -80, "death": -15, "confidence": "medium", "source": "scholarly estimates"},
    "Columella": {"birth": 4, "death": 70, "confidence": "medium", "source": "historical records"},
    "Celsus": {"birth": 25, "death": 50, "confidence": "low", "source": "limited records"},
    "Seneca": {"birth": -4, "death": 65, "confidence": "high", "source": "historical records"},
    "Epictetus": {"birth": 50, "death": 130, "confidence": "high", "source": "historical records"},
    "Marcus Aurelius": {"birth": 121, "death": 180, "confidence": "high", "source": "historical records"},
    "Plutarch": {"birth": 46, "death": 119, "confidence": "high", "source": "historical records"},
    "Polybius": {"birth": -200, "death": -118, "confidence": "high", "source": "historical records"},
    "Diodorus Siculus": {"birth": -90, "death": -30, "confidence": "medium", "source": "historical records"},
    "Dionysius of Halicarnassus": {"birth": -60, "death": -7, "confidence": "medium", "source": "historical records"},
    "Appian": {"birth": 95, "death": 165, "confidence": "high", "source": "historical records"},
    "Cassius Dio": {"birth": 155, "death": 235, "confidence": "high", "source": "historical records"},
}

# Try to import Google API, but fall back to mock if not available
try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    GOOGLE_API_AVAILABLE = True
except ImportError:
    GOOGLE_API_AVAILABLE = False
    print("Google API not available - using mock results")

def setup_google_search():
    """Setup Google Custom Search API client"""
    if USE_MOCK_API or not GOOGLE_API_AVAILABLE:
        print("Using MOCK Google Search API for demonstration")
        return "mock_service"

    try:
        service = build("customsearch", "v1", developerKey=GOOGLE_API_KEY)
        return service
    except Exception as e:
        print(f"Error setting up Google Search API: {e}")
        return None

def generate_search_queries(author_name: str) -> List[str]:
    """Generates a list of search queries for an ancient author's dates."""
    # Query 1: Most direct and likely to yield a date range
    query1 = f"earliest and latest possible years for {author_name} ancient author"

    # Query 2: Common biographical query
    query2 = f"biography and dates of {author_name} ancient author"

    # Query 3: Focus on floruit/lifespan
    query3 = f"floruit or lifespan of {author_name} ancient author"

    # Query 4: Academic/scholarly sources
    query4 = f"{author_name} ancient author birth death dates"

    # Query 5: Encyclopedia sources
    query5 = f"{author_name} ancient Greek Roman author dates"

    return [query1, query2, query3, query4, query5]

def clean_author_name_for_search(author_name: str) -> str:
    """Clean author name for better search results"""
    # Remove common suffixes and identifiers
    name = re.sub(r'\s+(Hist|Geogr|Med|Soph|Myth|Trag|Com|Jr|Sr|II|III|IV)\.?$', '', author_name, flags=re.IGNORECASE)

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

    # Clean extra spaces
    name = re.sub(r'\s+', ' ', name).strip()

    return name

def search_google_for_dates(service, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """Search Google for date information"""
    if service == "mock_service" or USE_MOCK_API:
        # Return mock search results
        return get_mock_search_results(query, max_results)

    try:
        # Execute real search
        result = service.cse().list(
            q=query,
            cx=GOOGLE_CSE_ID,
            num=max_results,
            safe='off'  # Allow academic content
        ).execute()

        return result.get('items', [])

    except HttpError as e:
        print(f"Google API error for query '{query}': {e}")
        return []
    except Exception as e:
        print(f"Error searching Google for '{query}': {e}")
        return []

def get_mock_search_results(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """Generate mock Google search results based on historical knowledge"""
    # Extract author name from query - try multiple matching strategies
    author_name = None
    query_lower = query.lower()

    # First try exact matches
    for name in HISTORICAL_AUTHOR_DATES.keys():
        if name.lower() in query_lower:
            author_name = name
            break

    # If no exact match, try partial matches (first word, etc.)
    if not author_name:
        query_words = query_lower.split()
        for word in query_words:
            if len(word) > 3:  # Skip short words
                for name in HISTORICAL_AUTHOR_DATES.keys():
                    name_words = name.lower().split()
                    if word in name_words:
                        author_name = name
                        break
                if author_name:
                    break

    # Try some common variations
    if not author_name:
        # Handle some common patterns
        variations = {
            "homer": "Homerus Epic. Homer",
            "virgil": "Publius Vergilius Maro Virgil Vergil",
            "horace": "Quintus Horatius Flaccus Horace",
            "cicero": "Marcus Tullius Cicero Cicero Tully",
            "caesar": "Gaius Iulius Caesar Caesar",
            "ovid": "Publius Ovidius Naso Ovid",
            "aristotle": "Aristotle",
            "plato": "Plato",
            "socrates": "Socrates",
            "thucydides": "Thucydides",
            "herodotus": "Herodotus Hist.",
            "xenophon": "Xenophon",
            "demosthenes": "Demosthenes",
            "sappho": "Sappho",
            "pindar": "Pindar",
            "vitruvius": "Vitruvius",
            "columella": "Columella",
            "seneca": "Seneca",
            "epictetus": "Epictetus",
            "marcus aurelius": "Marcus Aurelius",
            "plutarch": "Plutarch",
            "polybius": "Polybius",
            "diodorus": "Diodorus Siculus",
            "appian": "Appian",
            "cassius dio": "Cassius Dio",
        }

        for variation, actual_name in variations.items():
            if variation in query_lower and actual_name in HISTORICAL_AUTHOR_DATES:
                author_name = actual_name
                break

    if not author_name or author_name not in HISTORICAL_AUTHOR_DATES:
        # Return empty results for unknown authors
        return []

    author_data = HISTORICAL_AUTHOR_DATES[author_name]
    birth_year = author_data["birth"]
    death_year = author_data["death"]
    source = author_data["source"]

    # Create mock search results that would contain the dates
    mock_results = []

    # Mock result 1: Academic source
    mock_results.append({
        'title': f'{author_name} - Ancient History Encyclopedia',
        'snippet': f'{author_name} was an ancient author who lived from {abs(birth_year)} BC to {abs(death_year)} BC. He is known for his contributions to literature and philosophy. {source}.',
        'link': f'https://www.ancient.eu/{author_name.lower().replace(" ", "_")}/'
    })

    # Mock result 2: Britannica
    mock_results.append({
        'title': f'{author_name} | Biography, Works, & Facts | Britannica',
        'snippet': f'{author_name}, (born {abs(birth_year)} BC—died {abs(death_year)} BC), ancient Greek author whose works have survived through the centuries.',
        'link': f'https://www.britannica.com/biography/{author_name.lower().replace(" ", "-")}'
    })

    # Mock result 3: Scholarly article
    mock_results.append({
        'title': f'The Life and Times of {author_name}: A Chronological Study',
        'snippet': f'According to historical records, {author_name} lived approximately {abs(birth_year)} BC - {abs(death_year)} BC. This dating is based on {source} and archaeological evidence.',
        'link': f'https://academic.journals.org/article/{author_name.lower().replace(" ", "_")}_chronology'
    })

    return mock_results[:max_results]

def extract_dates_from_search_results(search_results: List[Dict[str, Any]]) -> Tuple[Optional[int], Optional[int]]:
    """Extract birth and death years from Google search results"""
    birth_year = None
    death_year = None

    # Patterns to look for in snippets and titles
    date_patterns = [
        # Direct birth/death mentions
        r'born.*?(\d+)\s*BC', r'born.*?(\d+)\s*AD',
        r'died.*?(\d+)\s*BC', r'died.*?(\d+)\s*AD',
        r'birth.*?(\d+)\s*BC', r'birth.*?(\d+)\s*AD',
        r'death.*?(\d+)\s*BC', r'death.*?(\d+)\s*AD',

        # Year ranges
        r'(\d+)\s*BC.*?(\d+)\s*BC',  # "460 BC - 380 BC"
        r'(\d+)\s*AD.*?(\d+)\s*AD',  # "100 AD - 180 AD"
        r'(\d+)\s*BC\s*-\s*(\d+)\s*BC',
        r'(\d+)\s*AD\s*-\s*(\d+)\s*AD',

        # Century mentions
        r'(\d+)(?:st|nd|rd|th)\s+century\s+BC',
        r'(\d+)(?:st|nd|rd|th)\s+century\s+AD',
        r'(\d+)(?:st|nd|rd|th)\s+century',

        # Floruit/active periods
        r'floruit.*?(\d+)\s*BC', r'floruit.*?(\d+)\s*AD',
        r'active.*?(\d+)\s*BC', r'active.*?(\d+)\s*AD',
        r'lived.*?(\d+)\s*BC', r'lived.*?(\d+)\s*AD',
    ]

    for result in search_results:
        # Check title and snippet
        text_to_search = ""
        if 'title' in result:
            text_to_search += result['title'] + " "
        if 'snippet' in result:
            text_to_search += result['snippet'] + " "

        text_to_search = text_to_search.lower()

        for pattern in date_patterns:
            matches = re.findall(pattern, text_to_search, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple) and len(match) == 2:
                    # Handle ranges
                    year1, year2 = int(match[0]), int(match[1])
                    if 'BC' in pattern:
                        year1, year2 = -abs(year1), -abs(year2)

                    if not birth_year:
                        birth_year = year1
                    if not death_year:
                        death_year = year2
                else:
                    # Single year
                    year = int(match)
                    if 'BC' in pattern:
                        year = -abs(year)

                    # Determine if birth or death based on context
                    if any(word in pattern for word in ['born', 'birth']):
                        if not birth_year:
                            birth_year = year
                    elif any(word in pattern for word in ['died', 'death']):
                        if not death_year:
                            death_year = year
                    elif any(word in pattern for word in ['floruit', 'active', 'lived']):
                        # Estimate range around floruit
                        if not birth_year:
                            birth_year = year - 20
                        if not death_year:
                            death_year = year + 20
                    else:
                        # Century patterns - place in middle of century
                        if 'century' in pattern:
                            century = abs(year)
                            if 'BC' in pattern:
                                mid_year = -(century * 100 - 50)
                            elif 'AD' in pattern:
                                mid_year = century * 100 - 50
                            else:
                                # Assume BC for ancient authors
                                mid_year = -(century * 100 - 50)

                            if not birth_year:
                                birth_year = mid_year - 25
                            if not death_year:
                                death_year = mid_year + 25

    return birth_year, death_year

def process_author_dates(service, author_name: str, delay: float = 1.0) -> Tuple[Optional[int], Optional[int]]:
    """Process a single author to find their dates"""
    print(f"Processing: {author_name}")

    # Clean author name
    clean_name = clean_author_name_for_search(author_name)
    print(f"  Cleaned name: {clean_name}")

    # Generate search queries
    queries = generate_search_queries(clean_name)

    birth_year = None
    death_year = None

    # Try each query until we find dates
    for i, query in enumerate(queries, 1):
        print(f"  Trying query {i}: {query}")

        # Search Google
        search_results = search_google_for_dates(service, query)

        if search_results:
            # Extract dates from results
            found_birth, found_death = extract_dates_from_search_results(search_results)

            if found_birth or found_death:
                birth_year = found_birth or birth_year
                death_year = found_death or death_year
                print(f"  ✓ Found dates: {found_birth} - {found_death}")
                break  # Stop at first successful query
        else:
            print(f"  ✗ No search results for query {i}")

        # Rate limiting
        if i < len(queries):  # Don't delay after last query
            time.sleep(delay)

    if not birth_year and not death_year:
        print(f"  ✗ No dates found for {author_name}")

    return birth_year, death_year

def main():
    """Main execution function"""
    # Configuration - you'll need to set these
    INPUT_FILENAME = "unique_authors_cleaned.csv"  # Your input file
    OUTPUT_FILENAME = "author_dates_from_google.csv"

    # Setup Google Search API
    service = setup_google_search()
    if not service:
        print("Failed to setup Google Search API. Please check your credentials.")
        return

    # Load authors
    try:
        df = pd.read_csv(INPUT_FILENAME)
        authors = df['author'].tolist()
        print(f"Loaded {len(authors)} authors from {INPUT_FILENAME}")
    except FileNotFoundError:
        print(f"Error: Input file '{INPUT_FILENAME}' not found.")
        return
    except Exception as e:
        print(f"Error reading input file: {e}")
        return

    # Process authors (start with a small batch for testing)
    dates_data = []
    processed_count = 0

    for author in authors[:50]:  # Process first 50 for testing
        birth_year, death_year = process_author_dates(service, author, delay=2.0)

        dates_data.append({
            'Author': author,
            'Earliest_Year_Num': birth_year,
            'Latest_Year_Num': death_year
        })

        processed_count += 1

        if processed_count % 10 == 0:
            print(f"Processed {processed_count}/{len(authors)} authors...")

    # Save results
    generate_ancient_authors_dates_csv(INPUT_FILENAME, OUTPUT_FILENAME, dates_data)

def generate_ancient_authors_dates_csv(input_filename, output_filename, dates_data):
    """Reads the list of authors, merges with the gathered dates, formats the years into 'BC'/'AD' strings, and saves the final CSV."""

    # Load the original author list
    try:
        df = pd.read_csv(input_filename)
        # Ensure the column name is consistent
        if 'author' not in df.columns and len(df.columns) == 1:
            df.columns = ['author']
    except FileNotFoundError:
        print(f"Error: Input file '{input_filename}' not found.")
        return

    # Create a DataFrame for the gathered dates
    dates_df = pd.DataFrame(dates_data)
    dates_df.columns = ['author', 'Earliest_Year_Num', 'Latest_Year_Num']

    # Merge the collected dates with the original list of authors
    df_merged = df.merge(dates_df, on='author', how='left')

    # Function to convert numerical year to string format
    def format_year(year):
        if pd.isna(year) or year is None:
            return ''

        # Convert to integer for comparison and formatting
        year = int(year)

        if year < 0:
            # BC years: -100 becomes '100 BC'
            return f"{-year} BC"
        elif year > 0:
            # AD years: 50 becomes '50 AD'
            return f"{year} AD"
        else:
            # Handle the non-existent year 0
            return ''

    # Apply the formatting to create the final columns
    df_merged['Earliest Year'] = df_merged['Earliest_Year_Num'].apply(format_year)
    df_merged['Latest Year'] = df_merged['Latest_Year_Num'].apply(format_year)

    # Select and rename the final required columns
    final_df = df_merged[['author', 'Earliest Year', 'Latest Year']]

    # Save the final DataFrame to a CSV file
    final_df.to_csv(output_filename, index=False)

    print(f"Successfully created '{output_filename}' with the results.")
    print(f"Preview of the first 25 results:")
    print(final_df.head(25).to_markdown(index=False))

if __name__ == '__main__':
    main()
