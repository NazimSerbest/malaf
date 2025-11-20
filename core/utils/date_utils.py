"""
Date conversion utilities for UnifiedAnnotation denormalization.
Handles century to ISO date conversion with BC/AD support.
"""
import re
from typing import Optional, Tuple


def century_to_date_range(century_num: int, is_certain: bool = True) -> Tuple[Optional[str], Optional[int]]:
    """
    Convert a century number to ISO date string and numeric representation.

    Args:
        century_num: Century number (negative for BC, positive for AD)
        is_certain: Whether the date is certain (affects certainty flag)

    Returns:
        Tuple of (iso_date_string, numeric_date)

    Examples:
        century_to_date_range(-2, True) -> ("-0150-06-15T12:00:00Z", -15006151200)
        century_to_date_range(1, True) -> ("0050-06-15T12:00:00Z", 5006151200)
    """
    if century_num == 0:
        return None, None

    # Handle BC/AD conversion as per user specification:
    # -2 century BC -> -150 (middle of 2nd century BC)
    # +2 century AD -> +150 (middle of 2nd century AD)
    if century_num < 0:
        # BC: century -2 becomes -150 (150 BC)
        year = abs(century_num) * 100 - 50
        numeric_year = -year
    else:
        # AD: century +2 becomes +150 (150 AD)
        year = century_num * 100 - 50
        numeric_year = year

    # Create ISO string with zero-padded year
    iso_date = "06-15T12:00:00Z"  # Middle of year, noon
    if numeric_year < 0:
        iso_year = f"-{abs(numeric_year):04d}"
    else:
        iso_year = f"{numeric_year:04d}"

    iso_string = f"{iso_year}-{iso_date}"

    # Create numeric representation: ±YYYYMMDDHHMM
    # For -150: -015006151200
    # For +150: 015006151200
    if numeric_year < 0:
        numeric_value = int(f"-{abs(numeric_year):04d}06151200")
    else:
        numeric_value = int(f"{numeric_year:04d}06151200")

    return iso_string, numeric_value


def century_to_earliest_date(century_num: int, is_certain: bool = True) -> Tuple[Optional[str], Optional[int]]:
    """
    Convert a century number to the EARLIEST date in that century (start of century).

    Args:
        century_num: Century number (negative for BC, positive for AD)
        is_certain: Whether the date is certain

    Returns:
        Tuple of (iso_date_string, numeric_date)

    Examples:
        century_to_earliest_date(-5, True) -> ("-0500-01-01T00:00:00Z", -50001010000)  # Start of 5th century BC
        century_to_earliest_date(2, True) -> ("0101-01-01T00:00:00Z", 10101010000)    # Start of 2nd century AD
    """
    if century_num == 0:
        return None, None

    if century_num < 0:
        # BC: century -5 means 5th century BC, starts at 500 BC
        start_year = abs(century_num) * 100
        numeric_year = -start_year
    else:
        # AD: century +2 means 2nd century AD, starts at 101 AD
        start_year = (century_num - 1) * 100 + 1
        numeric_year = start_year

    # Earliest date: January 1st, 00:00:00
    iso_date = "01-01T00:00:00Z"
    if numeric_year < 0:
        iso_year = f"-{abs(numeric_year):04d}"
    else:
        iso_year = f"{numeric_year:04d}"

    iso_string = f"{iso_year}-{iso_date}"

    # Numeric representation: ±YYYYMMDDHHMMSS
    if numeric_year < 0:
        numeric_value = int(f"-{abs(numeric_year):04d}01010000")
    else:
        numeric_value = int(f"{numeric_year:04d}01010000")

    return iso_string, numeric_value


def century_to_latest_date(century_num: int, is_certain: bool = True) -> Tuple[Optional[str], Optional[int]]:
    """
    Convert a century number to the LATEST date in that century (end of century).

    Args:
        century_num: Century number (negative for BC, positive for AD)
        is_certain: Whether the date is certain

    Returns:
        Tuple of (iso_date_string, numeric_date)

    Examples:
        century_to_latest_date(-5, True) -> ("-0400-12-31T23:59:59Z", -40012312359)  # End of 5th century BC
        century_to_latest_date(2, True) -> ("0200-12-31T23:59:59Z", 20012312359)    # End of 2nd century AD
    """
    if century_num == 0:
        return None, None

    if century_num < 0:
        # BC: century -5 means 5th century BC, ends at 400 BC
        end_year = abs(century_num) * 100 - 99
        numeric_year = -end_year
    else:
        # AD: century +2 means 2nd century AD, ends at 200 AD
        end_year = century_num * 100
        numeric_year = end_year

    # Latest date: December 31st, 23:59:59
    iso_date = "12-31T23:59:59Z"
    if numeric_year < 0:
        iso_year = f"-{abs(numeric_year):04d}"
    else:
        iso_year = f"{numeric_year:04d}"

    iso_string = f"{iso_year}-{iso_date}"

    # Numeric representation: ±YYYYMMDDHHMMSS
    if numeric_year < 0:
        numeric_value = int(f"-{abs(numeric_year):04d}12312359")
    else:
        numeric_value = int(f"{numeric_year:04d}12312359")

    return iso_string, numeric_value


def parse_century_string(century_str: str) -> Tuple[Optional[int], bool]:
    """
    Parse a century string like "5 B.C.?" into century number and certainty.

    Args:
        century_str: String like "5 B.C.?", "2 A.D.", "-3"

    Returns:
        Tuple of (century_number, is_certain)

    Examples:
        parse_century_string("5 B.C.?") -> (-5, False)
        parse_century_string("2 A.D.") -> (2, True)
        parse_century_string("-3") -> (-3, True)
    """
    if not century_str:
        return None, True

    s = century_str.strip()

    # Check for uncertainty marker
    is_certain = '?' not in s and 'uncertain' not in s.lower()

    # Normalize common prefixes and parentheses
    if s.startswith('(') and s.endswith(')'):
        s = s[1:-1].strip()
    s = s.replace('c. ', '').replace('ca. ', '')

    # Remove uncertainty markers for parsing
    s = s.replace('?', '').strip()

    # Detect BC/AD
    is_bc = 'B.C.' in s or 'BC' in s or 'BCE' in s
    is_ad = 'A.D.' in s or 'AD' in s or 'CE' in s

    # Extract first integer
    m = re.search(r'(-?\d+)', s)
    if not m:
        return None, True

    n = int(m.group(1))

    # Apply BC/AD logic
    if is_bc and not is_ad:
        century_num = -abs(n)  # Ensure negative
    elif is_ad or n > 0:
        century_num = abs(n)   # Ensure positive
    else:
        century_num = n  # Keep as-is for negative inputs

    return century_num, is_certain


def century_to_earliest_date(century_num: int, is_certain: bool) -> Tuple[str, int]:
    """
    Converts a century number to the earliest date in that century.

    Args:
        century_num: Century number (negative for BC, positive for AD)
        is_certain: Whether the date is certain

    Returns:
        Tuple of (iso_string, numeric_value)
    """
    if century_num < 0:
        # BC centuries: -1 = 1st century BC (100 BC - 1 BC)
        # So -1 should give us 100 BC (earliest in 1st century BC)
        # -2 should give us 200 BC (earliest in 2nd century BC)
        year = abs(century_num) * 100
        numeric_year = -year
    else:
        # AD centuries: 1 = 1st century AD (1 AD - 100 AD)
        # So 1 should give us 1 AD (earliest in 1st century AD)
        # 2 should give us 101 AD (earliest in 2nd century AD)
        year = (century_num - 1) * 100 + 1
        numeric_year = year

    # Create ISO string
    iso_date = "01-01T00:00:00Z"  # Start of year
    if numeric_year < 0:
        iso_year = f"-{abs(numeric_year):04d}"
    else:
        iso_year = f"{numeric_year:04d}"

    iso_string = f"{iso_year}-{iso_date}"

    # Create numeric representation: ±YYYYMMDDHHMM
    if numeric_year < 0:
        numeric_value = int(f"-{abs(numeric_year):04d}01010000")
    else:
        numeric_value = int(f"{numeric_year:04d}01010000")

    return iso_string, numeric_value


def century_to_latest_date(century_num: int, is_certain: bool) -> Tuple[str, int]:
    """
    Converts a century number to the latest date in that century.

    Args:
        century_num: Century number (negative for BC, positive for AD)
        is_certain: Whether the date is certain

    Returns:
        Tuple of (iso_string, numeric_value)
    """
    if century_num < 0:
        # BC centuries: -1 = 1st century BC (100 BC - 1 BC)
        # So -1 should give us 1 BC (latest in 1st century BC)
        # -2 should give us 101 BC (latest in 2nd century BC)
        year = abs(century_num) * 100 - 99
        numeric_year = -year
    else:
        # AD centuries: 1 = 1st century AD (1 AD - 100 AD)
        # So 1 should give us 100 AD (latest in 1st century AD)
        # 2 should give us 200 AD (latest in 2nd century AD)
        year = century_num * 100
        numeric_year = year

    # Create ISO string
    iso_date = "12-31T23:59:59Z"  # End of year
    if numeric_year < 0:
        iso_year = f"-{abs(numeric_year):04d}"
    else:
        iso_year = f"{numeric_year:04d}"

    iso_string = f"{iso_year}-{iso_date}"

    # Create numeric representation: ±YYYYMMDDHHMM
    if numeric_year < 0:
        numeric_value = int(f"-{abs(numeric_year):04d}12312359")
    else:
        numeric_value = int(f"{numeric_year:04d}12312359")

    return iso_string, numeric_value


def get_ps_date_range_info(ps_record) -> Tuple[Optional[str], Optional[int], Optional[str], Optional[int], bool]:
    """
    Extract date range information from a PS record's century fields.

    Args:
        ps_record: PS model instance

    Returns:
        Tuple of (earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain)
    """
    # Get earliest date (earliest date in the earliest century)
    earliest_iso, earliest_numeric = None, None
    if ps_record.century_earliest:
        earliest_century_num, _ = parse_century_string(ps_record.century_earliest)
        if earliest_century_num is not None:
            earliest_iso, earliest_numeric = century_to_earliest_date(earliest_century_num, True)

    # Get latest date (latest date in the latest century)
    latest_iso, latest_numeric = None, None
    if ps_record.century_latest:
        latest_century_num, _ = parse_century_string(ps_record.century_latest)
        if latest_century_num is not None:
            latest_iso, latest_numeric = century_to_latest_date(latest_century_num, True)

    # Determine overall certainty (if either date is uncertain, mark as uncertain)
    is_certain = True
    if ps_record.century_earliest:
        _, earliest_certain = parse_century_string(ps_record.century_earliest)
        is_certain = is_certain and earliest_certain
    if ps_record.century_latest:
        _, latest_certain = parse_century_string(ps_record.century_latest)
        is_certain = is_certain and latest_certain

    return earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain


def get_ps_date_info(ps_record) -> Tuple[Optional[str], Optional[int], bool]:
    """
    Extract single date information from a PS record's century fields.
    DEPRECATED: Use get_ps_date_range_info for proper range handling.

    Args:
        ps_record: PS model instance

    Returns:
        Tuple of (iso_date_string, numeric_date, is_certain)
    """
    # For backward compatibility, return the earliest date or latest if earliest is null
    earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain = get_ps_date_range_info(ps_record)

    # Prefer earliest, fall back to latest
    iso_date = earliest_iso or latest_iso
    numeric_date = earliest_numeric or latest_numeric

    return iso_date, numeric_date, is_certain


def parse_ps_name_for_author_title(name: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Parse PS name field to extract author and title.

    PS name format: "Author|Title|Passage_Level1.Passage_Level2.Passage_Level3"

    Args:
        name: PS name field value

    Returns:
        Tuple of (author, title)

    Examples:
        "Herodotus|Histories|1.1.1" -> ("Herodotus", "Histories")
        "Plato|Republic" -> ("Plato", "Republic")
        "Unknown Work" -> (None, "Unknown Work")
    """
    if not name:
        return None, None

    # Split by | to get author|title|passage parts
    parts = name.split('|')

    if len(parts) >= 2:
        # First part is author, second is title
        author = parts[0].strip() if parts[0].strip() else None
        title = parts[1].strip() if parts[1].strip() else None
        return author, title
    elif len(parts) == 1:
        # Only one part, treat as title
        return None, parts[0].strip()
    else:
        return None, None
