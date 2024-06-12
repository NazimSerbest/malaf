"""
Service for splitting PS records by line count.
"""
from typing import List, Tuple, Dict, Any
import logging

logger = logging.getLogger(__name__)


class PSLineSplittingService:
    """Service to split PS records by line count."""
    
    def __init__(self, lines_per_chunk: int = 25):
        self.lines_per_chunk = lines_per_chunk
        
    def count_lines(self, text: str) -> int:
        """Count the number of lines in text."""
        if not text:
            return 0
        return text.count('\n') + 1
        
    def split_text_by_lines(self, text: str) -> List[Tuple[str, str]]:
        """
        Split text into chunks of specified line count.
        For verse records, skip the first line (title) and start counting from the second line.
        
        Args:
            text: The text to split
            
        Returns:
            List of tuples (chunk_text, line_range)
        """
        if not text:
            return []
            
        lines = text.split('\n')
        total_lines = len(lines)
        
        if total_lines <= self.lines_per_chunk:
            return [(text, f"1-{total_lines}")]
        
        # For verse records, start from the second line (skip title)
        # First chunk includes title + first 24 lines of actual content
        # Subsequent chunks contain 25 lines each
        chunks = []
        
        # First chunk: title + first 24 lines of content
        first_chunk_lines = lines[0:min(25, total_lines)]  # Include title + up to 24 more lines
        first_chunk_text = '\n'.join(first_chunk_lines)
        first_chunk_range = f"1-{len(first_chunk_lines)}"
        chunks.append((first_chunk_text, first_chunk_range))
        
        # Remaining chunks: 25 lines each, starting from line 25 (which is actually line 24 of content)
        # Only create additional chunks if there are enough lines remaining
        remaining_lines = total_lines - 25
        if remaining_lines >= self.lines_per_chunk:  # Only if we have at least 25 more lines
            for i in range(25, total_lines, self.lines_per_chunk):
                end_line = min(i + self.lines_per_chunk, total_lines)
                chunk_lines = lines[i:end_line]
                chunk_text = '\n'.join(chunk_lines)
                
                # Only create chunk if it has at least 25 lines OR it's the last chunk with remaining content
                if len(chunk_lines) >= self.lines_per_chunk or (i + len(chunk_lines) == total_lines and len(chunk_lines) > 0):
                    # Create line range string (content lines only, excluding title)
                    start_line_num = i  # This is the actual line number in the content
                    end_line_num = end_line - 1  # Adjust for 0-based indexing
                    line_range = f"{start_line_num}-{end_line_num}"
                    
                    chunks.append((chunk_text, line_range))
            
        return chunks
        
    def analyze_ps_record(self, ps_record) -> Dict[str, Any]:
        """
        Analyze a PS record for splitting.
        
        Args:
            ps_record: PS model instance
            
        Returns:
            Dictionary with analysis results
        """
        if not ps_record.content_text:
            return {
                'can_split': False,
                'reason': 'No content text',
                'line_count': 0,
                'chunks': []
            }
            
        line_count = self.count_lines(ps_record.content_text)
        
        # For verse records, we need MORE than 25 lines total because:
        # - First line is typically a title
        # - We need at least 25 lines of actual content
        # - So we need at least 26 lines total, but we want MORE than 25 lines of content
        # - Therefore, we need at least 27 lines total (title + 26+ content lines)
        if line_count <= self.lines_per_chunk + 1:  # +1 for title line
            return {
                'can_split': False,
                'reason': f'Only {line_count} lines (≤ {self.lines_per_chunk + 1}, need title + >{self.lines_per_chunk} content lines)',
                'line_count': line_count,
                'chunks': []
            }
            
        chunks = self.split_text_by_lines(ps_record.content_text)
        
        return {
            'can_split': True,
            'reason': f'{line_count} lines (> {self.lines_per_chunk})',
            'line_count': line_count,
            'chunk_count': len(chunks),
            'chunks': chunks
        }
        
    def create_chunk_records_data(self, ps_record, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Create data for new PS records from chunks.
        
        Args:
            ps_record: Original PS record
            analysis: Analysis result from analyze_ps_record
            
        Returns:
            List of dictionaries with data for new PS records
        """
        if not analysis['can_split']:
            return []
            
        new_records = []
        
        for i, (chunk_text, line_range) in enumerate(analysis['chunks']):
            # Create new record data
            new_record_data = {
                'name': None,  # Will be auto-generated
                'author': ps_record.author,
                'title': ps_record.title,
                'passage_level1': ps_record.passage_level1,
                'passage_level1_number': ps_record.passage_level1_number,
                'passage_level2': 'line',  # Set to 'line' as specified
                'passage_level2_number': line_range,  # e.g., "1-25", "26-50", etc.
                'passage_level3': ps_record.passage_level3,
                'passage_level3_number': ps_record.passage_level3_number,
                'content_text': chunk_text,
                'source': ps_record.source,
                'lang': ps_record.lang,
                'date': ps_record.date,
                'form': ps_record.form,
            }
            
            new_records.append(new_record_data)
            
        return new_records
        
    def validate_splitting_criteria(self, ps_record) -> Tuple[bool, str]:
        """
        Validate if a PS record meets the splitting criteria.
        
        Args:
            ps_record: PS model instance
            
        Returns:
            Tuple of (is_valid, reason)
        """
        # Check if form is Verse
        if ps_record.form != 'Verse':
            return False, f"Form is '{ps_record.form}', not 'Verse'"
            
        # Check if passage_level2 is empty/null
        if ps_record.passage_level2 is not None and ps_record.passage_level2 != '':
            return False, f"passage_level2 is not empty: '{ps_record.passage_level2}'"
            
        # Check if passage_level1 is not Fragment
        if ps_record.passage_level1 == 'Fragment':
            return False, f"passage_level1 is 'Fragment'"
            
        # Check if content_text has more than 25 lines
        line_count = self.count_lines(ps_record.content_text or '')
        if line_count <= 25:
            return False, f"Only {line_count} lines (≤ 25)"
            
        return True, f"Valid: {line_count} lines, form='Verse', passage_level2 empty, passage_level1='{ps_record.passage_level1}'"
