from typing import List, Tuple


class AnnotationService:
    """Utility service for common annotation operations used by frontend."""

    def find_snippet_positions(self, text: str, snippet: str, case_sensitive: bool = False) -> List[Tuple[int, int]]:
        """Return all (start, end) offsets of snippet in text.

        - If case_sensitive is False (default), performs case-insensitive matching.
        - Overlapping matches are supported.
        """
        if not text or not snippet:
            return []

        haystack = text if case_sensitive else text.lower()
        needle = snippet if case_sensitive else snippet.lower()

        positions: List[Tuple[int, int]] = []
        start = 0
        while True:
            idx = haystack.find(needle, start)
            if idx == -1:
                break
            positions.append((idx, idx + len(snippet)))
            # Move one character forward to allow overlapping matches
            start = idx + 1

        return positions


