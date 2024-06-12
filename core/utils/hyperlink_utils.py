"""
Shared utility functions for hyperlink parsing and formatting.
Extracted from admin.py to eliminate code duplication.
"""
import re
from typing import List, Dict, Any


class HyperlinkUtils:
    """Utility class for hyperlink parsing and formatting operations."""
    
    @staticmethod
    def parse_hyperlinks(text: str) -> List[Dict[str, str]]:
        """
        Parse hyperlinks from text and return structured data.
        
        Args:
            text: Text containing hyperlinks in various formats
            
        Returns:
            List of dictionaries with 'url', 'text', and 'type' keys
        """
        if not text:
            return []
        
        hyperlinks = []
        
        # Pattern for markdown-style links [text](url)
        markdown_pattern = r'\[([^\]]+)\]\(([^)]+)\)'
        markdown_matches = re.findall(markdown_pattern, text)
        for text_match, url_match in markdown_matches:
            hyperlinks.append({
                'url': url_match.strip(),
                'text': text_match.strip(),
                'type': 'markdown'
            })
        
        # Pattern for HTML-style links <a href="url">text</a>
        html_pattern = r'<a\s+href=["\']([^"\']+)["\'][^>]*>([^<]+)</a>'
        html_matches = re.findall(html_pattern, text, re.IGNORECASE)
        for url_match, text_match in html_matches:
            hyperlinks.append({
                'url': url_match.strip(),
                'text': text_match.strip(),
                'type': 'html'
            })
        
        # Pattern for plain URLs
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        url_matches = re.findall(url_pattern, text)
        for url_match in url_matches:
            # Avoid duplicates if URL was already captured in markdown/HTML
            if not any(link['url'] == url_match for link in hyperlinks):
                hyperlinks.append({
                    'url': url_match.strip(),
                    'text': url_match.strip(),
                    'type': 'plain'
                })
        
        return hyperlinks
    
    @staticmethod
    def format_hyperlinks_display(hyperlinks: List[Dict[str, str]], max_display: int = 3) -> str:
        """
        Format hyperlinks for display in admin interface.
        
        Args:
            hyperlinks: List of hyperlink dictionaries
            max_display: Maximum number of links to display
            
        Returns:
            Formatted string for display
        """
        if not hyperlinks:
            return "No hyperlinks"
        
        display_links = hyperlinks[:max_display]
        formatted_links = []
        
        for link in display_links:
            if link['type'] == 'plain':
                # Truncate long URLs for display
                display_text = link['text']
                if len(display_text) > 50:
                    display_text = display_text[:47] + "..."
                formatted_links.append(f'<a href="{link["url"]}" target="_blank">{display_text}</a>')
            else:
                formatted_links.append(f'<a href="{link["url"]}" target="_blank">{link["text"]}</a>')
        
        result = ", ".join(formatted_links)
        
        if len(hyperlinks) > max_display:
            result += f" ... and {len(hyperlinks) - max_display} more"
        
        return result
    
    @staticmethod
    def get_hyperlink_count(hyperlinks: List[Dict[str, str]]) -> int:
        """
        Get the count of hyperlinks.
        
        Args:
            hyperlinks: List of hyperlink dictionaries
            
        Returns:
            Number of hyperlinks
        """
        return len(hyperlinks)
    
    @staticmethod
    def validate_hyperlink_url(url: str) -> bool:
        """
        Validate if a URL is properly formatted.
        
        Args:
            url: URL to validate
            
        Returns:
            True if URL is valid, False otherwise
        """
        if not url:
            return False
        
        # Basic URL validation pattern
        url_pattern = r'^https?://[^\s<>"{}|\\^`\[\]]+$'
        return bool(re.match(url_pattern, url))
