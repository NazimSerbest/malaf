"""
Greek Accent Normalization Utilities

This module provides utilities to normalize Greek accents, specifically converting
grave accents (`) to acute accents (´) and vice versa.

In Ancient Greek, grave accents typically appear at the end of words in specific
contexts, but both forms (acute and grave) refer to the same morphological form.
The LemmatizedAncientGreekXML corpus has separate entries for these variants,
but only acute-accented forms have lemma associations in many cases.

This normalization ensures that all variants are captured when:
1. Mining attested forms from the corpus
2. Generating paradigms from lemmas
3. Searching for forms in texts
"""

import unicodedata


# Greek accent mappings
GRAVE_TO_ACUTE = {
    '\u1f70': '\u03ac',  # ὰ → ά (alpha with grave → alpha with acute)
    '\u1f72': '\u03ad',  # ὲ → έ (epsilon with grave → epsilon with acute)
    '\u1f74': '\u03ae',  # ὴ → ή (eta with grave → eta with acute)
    '\u1f76': '\u03af',  # ὶ → ί (iota with grave → iota with acute)
    '\u1f78': '\u03cc',  # ὸ → ό (omicron with grave → omicron with acute)
    '\u1f7a': '\u03cd',  # ὺ → ύ (upsilon with grave → upsilon with acute)
    '\u1f7c': '\u03ce',  # ὼ → ώ (omega with grave → omega with acute)
}

ACUTE_TO_GRAVE = {v: k for k, v in GRAVE_TO_ACUTE.items()}


def normalize_grave_to_acute(text: str) -> str:
    """
    Convert all grave accents to acute accents in Greek text.
    
    This normalization is useful for:
    - Associating orphaned grave-accented forms with lemmas
    - Ensuring consistent form matching in searches
    
    Args:
        text: Greek text that may contain grave accents
        
    Returns:
        Text with all grave accents converted to acute accents
        
    Examples:
        >>> normalize_grave_to_acute('θεοὶ')
        'θεοί'
        >>> normalize_grave_to_acute('θεοὺς')
        'θεούς'
    """
    if not text:
        return text
    
    result = text
    for grave, acute in GRAVE_TO_ACUTE.items():
        result = result.replace(grave, acute)
    
    return result


def normalize_acute_to_grave(text: str) -> str:
    """
    Convert all acute accents to grave accents in Greek text.
    
    This is less commonly used but can be useful for generating
    all possible variants of a form.
    
    Args:
        text: Greek text that may contain acute accents
        
    Returns:
        Text with all acute accents converted to grave accents
        
    Examples:
        >>> normalize_acute_to_grave('θεοί')
        'θεοὶ'
        >>> normalize_acute_to_grave('θεούς')
        'θεοὺς'
    """
    if not text:
        return text
    
    result = text
    for acute, grave in ACUTE_TO_GRAVE.items():
        result = result.replace(acute, grave)
    
    return result


def generate_accent_variants(text: str) -> list:
    """
    Generate all accent variants (acute and grave) for a Greek form.
    
    This is useful when searching for forms in texts, as you want to match
    both acute and grave accented variants.
    
    Args:
        text: Greek text
        
    Returns:
        List of variants including:
        - The original text
        - Version with all grave → acute
        - Version with all acute → grave (if different from original)
        
    Examples:
        >>> generate_accent_variants('θεοί')
        ['θεοί', 'θεοὶ']
        >>> generate_accent_variants('θεοὺς')
        ['θεοὺς', 'θεούς']
    """
    if not text:
        return [text]
    
    variants = set([text])
    
    # Add acute version
    acute_version = normalize_grave_to_acute(text)
    variants.add(acute_version)
    
    # Add grave version
    grave_version = normalize_acute_to_grave(text)
    variants.add(grave_version)
    
    return sorted(list(variants))


def has_grave_accent(text: str) -> bool:
    """
    Check if text contains any grave accents.
    
    Args:
        text: Greek text to check
        
    Returns:
        True if text contains at least one grave accent, False otherwise
    """
    if not text:
        return False
    
    return any(grave in text for grave in GRAVE_TO_ACUTE.keys())


def has_acute_accent(text: str) -> bool:
    """
    Check if text contains any acute accents.
    
    Args:
        text: Greek text to check
        
    Returns:
        True if text contains at least one acute accent, False otherwise
    """
    if not text:
        return False
    
    return any(acute in text for acute in ACUTE_TO_GRAVE.keys())


def get_accent_info(text: str) -> dict:
    """
    Get detailed information about accents in Greek text.
    
    Args:
        text: Greek text to analyze
        
    Returns:
        Dictionary with accent information:
        - has_grave: bool
        - has_acute: bool
        - grave_positions: list of (char, position) tuples
        - acute_positions: list of (char, position) tuples
    """
    if not text:
        return {
            'has_grave': False,
            'has_acute': False,
            'grave_positions': [],
            'acute_positions': []
        }
    
    grave_positions = []
    acute_positions = []
    
    for i, char in enumerate(text):
        if char in GRAVE_TO_ACUTE:
            grave_positions.append((char, i))
        elif char in ACUTE_TO_GRAVE:
            acute_positions.append((char, i))
    
    return {
        'has_grave': len(grave_positions) > 0,
        'has_acute': len(acute_positions) > 0,
        'grave_positions': grave_positions,
        'acute_positions': acute_positions
    }


if __name__ == '__main__':
    # Test the functions
    print("Testing Greek Accent Normalization\n" + "="*50)
    
    test_forms = [
        'θεοί',   # acute
        'θεοὶ',   # grave
        'θεούς',  # acute
        'θεοὺς',  # grave
        'θεός',   # acute
        'Θεὸν',   # grave
    ]
    
    for form in test_forms:
        print(f"\nForm: {form}")
        
        # Show Unicode codepoints
        codepoints = ' '.join([f"U+{ord(c):04X}" for c in form])
        print(f"  Codepoints: {codepoints}")
        
        # Show accent info
        info = get_accent_info(form)
        print(f"  Has grave: {info['has_grave']}")
        print(f"  Has acute: {info['has_acute']}")
        
        # Show normalized versions
        acute_version = normalize_grave_to_acute(form)
        grave_version = normalize_acute_to_grave(form)
        print(f"  Normalized to acute: {acute_version}")
        print(f"  Normalized to grave: {grave_version}")
        
        # Show all variants
        variants = generate_accent_variants(form)
        print(f"  All variants: {variants}")










