"""
Service for parsing XML files and creating author-title mappings for verse works.
"""
import xml.etree.ElementTree as ET
from typing import Dict, Set, Tuple
import logging

logger = logging.getLogger(__name__)


class VerseMappingService:
    """Service to parse XML files and create mappings for verse works."""
    
    def __init__(self):
        self.verse_works = set()  # Set of (author, title) tuples
        
    def parse_tlg_xml(self, xml_path: str) -> None:
        """Parse TLG XML file and extract verse works."""
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
            
            for author in root.findall('author'):
                author_name = author.get('name', '').strip()
                if not author_name:
                    continue
                    
                for work in author.findall('work'):
                    work_name = work.get('name', '').strip()
                    if not work_name:
                        continue
                        
                    # Check if this work has a verse tag
                    verse_tag = work.find('verse')
                    if verse_tag is not None:
                        self.verse_works.add((author_name, work_name))
                        logger.debug(f"Found verse work: {author_name} - {work_name}")
                        
        except Exception as e:
            logger.error(f"Error parsing TLG XML file {xml_path}: {e}")
            raise
            
    def parse_phi_xml(self, xml_path: str) -> None:
        """Parse PHI XML file and extract verse works."""
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
            
            for author in root.findall('author'):
                author_name = author.get('name', '').strip()
                if not author_name:
                    continue
                    
                for work in author.findall('work'):
                    work_name = work.get('name', '').strip()
                    if not work_name:
                        continue
                        
                    # Check if this work has a verse tag
                    verse_tag = work.find('verse')
                    if verse_tag is not None:
                        self.verse_works.add((author_name, work_name))
                        logger.debug(f"Found verse work: {author_name} - {work_name}")
                        
        except Exception as e:
            logger.error(f"Error parsing PHI XML file {xml_path}: {e}")
            raise
            
    def load_verse_mappings(self, tlg_path: str, phi_path: str) -> None:
        """Load verse mappings from both TLG and PHI XML files."""
        logger.info("Loading verse mappings from XML files...")
        
        self.parse_tlg_xml(tlg_path)
        tlg_count = len([w for w in self.verse_works if w[0]])  # Count after TLG
        
        self.parse_phi_xml(phi_path)
        total_count = len(self.verse_works)
        
        logger.info(f"Loaded {total_count} verse works total ({tlg_count} from TLG, {total_count - tlg_count} from PHI)")
        
    def is_verse_work(self, author: str, title: str) -> bool:
        """Check if an author-title pair is a verse work."""
        if not author or not title:
            return False
            
        # Normalize the strings for comparison
        normalized_author = author.strip()
        normalized_title = title.strip()
        
        return (normalized_author, normalized_title) in self.verse_works
        
    def get_verse_works_count(self) -> int:
        """Get the total number of verse works loaded."""
        return len(self.verse_works)
        
    def get_verse_works_list(self) -> list:
        """Get a list of all verse works as (author, title) tuples."""
        return list(self.verse_works)
        
    def save_mapping_to_file(self, output_path: str) -> None:
        """Save the verse mapping to a text file for debugging."""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("Author-Title pairs for verse works:\n")
                f.write("=" * 50 + "\n")
                for author, title in sorted(self.verse_works):
                    f.write(f"{author} | {title}\n")
            logger.info(f"Verse mapping saved to {output_path}")
        except Exception as e:
            logger.error(f"Error saving mapping to file: {e}")
            raise
