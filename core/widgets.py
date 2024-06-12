from django import forms
from django.utils.html import format_html
from django.urls import reverse
from django.contrib.admin.widgets import AdminTextareaWidget
from django.utils.safestring import mark_safe
import json


class HyperlinkTextareaWidget(AdminTextareaWidget):
    """
    Custom textarea widget that provides hyperlink functionality
    """
    
    def __init__(self, attrs=None, model_name=None, allow_new_creation=True):
        super().__init__(attrs)
        self.model_name = model_name
        self.allow_new_creation = allow_new_creation
    
    class Media:
        css = {
            'all': ('admin/css/hyperlink_widget.css',)
        }
        js = ('admin/js/hyperlink_widget.js',)
    
    def render(self, name, value, attrs=None, renderer=None):
        # Get the base textarea
        textarea_html = super().render(name, value, attrs, renderer)
        
        # Add hyperlink controls
        controls_html = self._render_hyperlink_controls(name)
        
        return mark_safe(f"""
            <div class="hyperlink-textarea-container">
                {textarea_html}
                {controls_html}
            </div>
        """)
    
    def _render_hyperlink_controls(self, field_name):
        """Render the hyperlink control buttons and dropdown"""
        return format_html("""
            <div class="hyperlink-controls">
                <button type="button" class="hyperlink-btn" data-field="{field_name}">
                    Add Hyperlink
                </button>
                <button type="button" class="remove-hyperlink-btn" data-field="{field_name}">
                    Remove Hyperlink
                </button>
                <div class="hyperlink-dropdown" id="dropdown-{field_name}" style="display: none;">
                    <div class="hyperlink-table-filter">
                        <select class="table-filter-select">
                            <option value="">All Tables</option>
                            <option value="PS">PS</option>
                            <option value="Tag">Tag</option>
                            <option value="QU">QU</option>
                        </select>
                    </div>
                    <div class="hyperlink-search">
                        <input type="text" placeholder="Search..." class="hyperlink-search-input">
                    </div>
                    <div class="hyperlink-options">
                        <!-- Options will be populated by JavaScript -->
                    </div>
                    <div class="hyperlink-new-option" style="display: none;">
                        <button type="button" class="create-new-btn">Create New</button>
                    </div>
                </div>
            </div>
        """, field_name=field_name)


class FileableUnderWidget(forms.TextInput):
    """
    Special widget for the "Fileable-under" field that only allows Tag links
    """
    
    class Media:
        css = {
            'all': ('admin/css/fileable_under_widget.css',)
        }
        js = ('admin/js/fileable_under_widget.js',)
    
    def render(self, name, value, attrs=None, renderer=None):
        # Get the base input
        input_html = super().render(name, value, attrs, renderer)
        
        # Add special controls for fileable-under
        controls_html = self._render_fileable_controls(name)
        
        return mark_safe(f"""
            <div class="fileable-under-container">
                {input_html}
                {controls_html}
            </div>
        """)
    
    def _render_fileable_controls(self, field_name):
        """Render the fileable-under control buttons"""
        return format_html("""
            <div class="fileable-controls">
                <button type="button" class="fileable-link-btn add-tag-btn" data-field="{field_name}" title="Add Tag Link">
                    +
                </button>
                <button type="button" class="fileable-link-btn remove-tag-btn" data-field="{field_name}" title="Remove Tag Link" style="background: #dc3545;">
                    -
                </button>
                <div class="fileable-dropdown" id="fileable-dropdown-{field_name}" style="display: none;">
                    <div class="fileable-search">
                        <input type="text" placeholder="Search tags..." class="fileable-search-input">
                    </div>
                    <div class="fileable-options">
                        <!-- Tag options will be populated by JavaScript -->
                    </div>
                    <div class="fileable-new-option">
                        <button type="button" class="create-tag-btn">Create New Tag</button>
                    </div>
                </div>
            </div>
        """, field_name=field_name) 


class RGBDropdownWidget(forms.Select):
    """
    Custom dropdown widget for RGB color selection that mimics the list view dropdown
    """
    
    def __init__(self, attrs=None, choices=None):
        # Provide default choices if none are provided
        if choices is None:
            choices = [
                ('', 'Select a color...'),
                ('#FF0000', 'Red'),
                ('#00FF00', 'Green'), 
                ('#0000FF', 'Blue'),
                ('#FFFF00', 'Yellow'),
                ('#FF00FF', 'Magenta'),
                ('#00FFFF', 'Cyan'),
                ('#FFA500', 'Orange'),
                ('#800080', 'Purple'),
                ('#008000', 'Dark Green'),
                ('#000080', 'Navy'),
                ('#800000', 'Maroon'),
                ('#808000', 'Olive'),
                ('#008080', 'Teal'),
                ('#C0C0C0', 'Silver'),
                ('#808080', 'Gray'),
                ('#000000', 'Black'),
                ('#FFFFFF', 'White'),
                ('#FF4500', 'Orange Red'),
                ('#FF6347', 'Tomato'),
                ('#FF7F50', 'Coral'),
                ('#FF8C00', 'Dark Orange'),
                ('#FFD700', 'Gold'),
                ('#FFC0CB', 'Pink'),
                ('#FFB6C1', 'Light Pink'),
                ('#F0E68C', 'Khaki'),
                ('#F5F5DC', 'Beige'),
                ('#E6E6FA', 'Lavender'),
                ('#DDA0DD', 'Plum'),
                ('#D3D3D3', 'Light Gray'),
                ('#A9A9A9', 'Dark Gray')
            ]
        super().__init__(attrs, choices=choices)
    
    class Media:
        css = {
            'all': ()
        }
    
    def render(self, name, value, attrs=None, renderer=None):
        # Get the code from the form instance if available
        code = getattr(self, 'code', 'new')
        
        # Use the same colors as the list view
        colors = [
            ('#FF0000', 'Red'),
            ('#00FF00', 'Green'), 
            ('#0000FF', 'Blue'),
            ('#FFFF00', 'Yellow'),
            ('#FF00FF', 'Magenta'),
            ('#00FFFF', 'Cyan'),
            ('#FFA500', 'Orange'),
            ('#800080', 'Purple'),
            ('#008000', 'Dark Green'),
            ('#000080', 'Navy'),
            ('#800000', 'Maroon'),
            ('#808000', 'Olive'),
            ('#008080', 'Teal'),
            ('#C0C0C0', 'Silver'),
            ('#808080', 'Gray'),
            ('#000000', 'Black'),
            ('#FFFFFF', 'White'),
            ('#FF4500', 'Orange Red'),
            ('#FF6347', 'Tomato'),
            ('#FF7F50', 'Coral'),
            ('#FF8C00', 'Dark Orange'),
            ('#FFD700', 'Gold'),
            ('#FFC0CB', 'Pink'),
            ('#FFB6C1', 'Light Pink'),
            ('#F0E68C', 'Khaki'),
            ('#F5F5DC', 'Beige'),
            ('#E6E6FA', 'Lavender'),
            ('#DDA0DD', 'Plum'),
            ('#D3D3D3', 'Light Gray'),
            ('#A9A9A9', 'Dark Gray')
        ]
        
        # Create custom dropdown options with colored divs (same as list view)
        dropdown_options = ''
        for color, color_name in colors:
            dropdown_options += f'''
                <div onclick="event.preventDefault(); event.stopPropagation(); selectColor('{code}', '{color}')" 
                     onmousedown="event.preventDefault(); event.stopPropagation();"
                     style="background-color: white !important; 
                            color: black !important; 
                            padding: 8px 12px !important; 
                            cursor: pointer !important; 
                            border-bottom: 1px solid #eee !important; 
                            font-weight: normal !important; 
                            font-size: 12px !important; 
                            display: flex !important; 
                            align-items: center !important; 
                            gap: 8px !important;
                            user-select: none !important;
                            width: 100% !important;
                            box-sizing: border-box !important;
                            min-height: 20px !important;">
                    <div style="width: 16px !important; height: 16px !important; background-color: {color} !important; border: 1px solid #ccc !important; border-radius: 2px !important; flex-shrink: 0 !important;"></div>
                    <span style="flex: 1 !important; white-space: nowrap !important; overflow: hidden !important; text-overflow: ellipsis !important; min-width: 0 !important;">{color_name}</span>
                    <span style="font-size: 10px !important; color: #666 !important; flex-shrink: 0 !important; margin-left: 4px !important;">{color}</span>
                </div>
            '''
        
        # Generate the same HTML structure as the list view
        html_content = f'''
            <div data-tag-code="{code}" style="display: flex !important; align-items: center !important; gap: 8px !important; width: fit-content !important; max-width: 150px !important;">
                <div class="rgb-color-square-clickable" 
                     onclick="event.preventDefault(); event.stopPropagation(); toggleColorDropdown('{code}')" 
                     onmousedown="event.preventDefault(); event.stopPropagation();"
                     style="background-color: {value or '#ccc'} !important; 
                            width: 30px !important; 
                            height: 30px !important; 
                            border: 2px solid #ccc !important; 
                            border-radius: 4px !important; 
                            box-shadow: 0 1px 3px rgba(0,0,0,0.2) !important; 
                            cursor: pointer !important; 
                            position: relative !important;
                            flex-shrink: 0 !important;
                            display: inline-block !important;
                            margin: 0 !important;
                            vertical-align: middle !important;">
                </div>
                <span class="rgb-code-text" style="min-width: 90px !important; font-family: 'Courier New', monospace !important; font-size: 12px !important; color: #666 !important; font-weight: 500 !important;">
                    {value or 'None'}
                </span>
                <input type="hidden" name="{name}" value="{value or ''}">
                <div id="color-dropdown-{code}" 
                     style="display: none !important; position: fixed !important; background: white !important; border: 1px solid #ccc !important; border-radius: 4px !important; z-index: 1000 !important; box-shadow: 0 2px 8px rgba(0,0,0,0.2) !important; width: 225px !important; max-height: 300px !important; overflow-y: auto !important;"
                     onmousedown="event.preventDefault(); event.stopPropagation();">
                    {dropdown_options}
                </div>
            </div>
            <script>
                (function() {{
                    const colorSquare = document.querySelector('[data-tag-code="{code}"] .rgb-color-square-clickable');
                    const dropdown = document.getElementById('color-dropdown-{code}');
                    
                    function positionDropdown() {{
                        if (!colorSquare || !dropdown) return;
                        const rect = colorSquare.getBoundingClientRect();
                        const dropdownHeight = 300; // max-height
                        const viewportHeight = window.innerHeight;
                        const spaceBelow = viewportHeight - rect.bottom;
                        const spaceAbove = rect.top;
                        
                        // Determine vertical positioning
                        let topPosition;
                        if (spaceBelow >= dropdownHeight) {{
                            // Enough space below - position below the button
                            topPosition = rect.bottom + 5;
                        }} else if (spaceAbove >= dropdownHeight) {{
                            // Not enough space below, but enough above - position above the button
                            topPosition = rect.top - dropdownHeight - 5;
                        }} else {{
                            // Not enough space in either direction - position in the middle of available space
                            if (spaceBelow > spaceAbove) {{
                                // More space below, use what's available
                                topPosition = rect.bottom + 5;
                                dropdown.style.maxHeight = spaceBelow + 'px';
                            }} else {{
                                // More space above, use what's available
                                topPosition = rect.top - spaceAbove - 5;
                                dropdown.style.maxHeight = spaceAbove + 'px';
                            }}
                        }}
                        
                        dropdown.style.top = topPosition + 'px';
                        
                        // Horizontal positioning - center on the color square
                        const leftPosition = rect.left + (rect.width / 2) - 112.5; // 112.5 is half of dropdown width (225px)
                        dropdown.style.left = leftPosition + 'px';
                    }}
                    
                    // Override the global toggleColorDropdown function for this specific dropdown
                    window.toggleColorDropdown_{code} = function() {{
                        const display = window.getComputedStyle(dropdown).display;
                        if (display === 'none' || display === '') {{
                            positionDropdown();
                            dropdown.style.display = 'block';
                        }} else {{
                            dropdown.style.display = 'none';
                        }}
                    }};
                    
                    // Override the global selectColor function for this specific dropdown
                    window.selectColor_{code} = function(color) {{
                        // Update the color square background
                        if (colorSquare) {{
                            colorSquare.style.backgroundColor = color;
                        }}
                        
                        // Update the RGB text
                        const rgbText = document.querySelector('[data-tag-code="{code}"] .rgb-code-text');
                        if (rgbText) {{
                            rgbText.textContent = color || 'None';
                        }}
                        
                        // Update the hidden input
                        const hiddenInput = document.querySelector('[data-tag-code="{code}"] input[type="hidden"]');
                        if (hiddenInput) {{
                            hiddenInput.value = color || '';
                        }}
                        
                        // Close the dropdown
                        dropdown.style.display = 'none';
                    }};
                    
                    // Update the onclick handlers to use the specific functions
                    colorSquare.onclick = function(e) {{
                        e.preventDefault();
                        e.stopPropagation();
                        window.toggleColorDropdown_{code}();
                    }};
                    
                    // Update dropdown option onclick handlers
                    const options = dropdown.querySelectorAll('div[onclick*="selectColor"]');
                    options.forEach(option => {{
                        const color = option.getAttribute('onclick').match(/selectColor\('[^']*', '([^']*)'\)/)[1];
                        option.onclick = function(e) {{
                            e.preventDefault();
                            e.stopPropagation();
                            window.selectColor_{code}(color);
                        }};
                    }});
                    
                    // Close dropdown when clicking outside
                    document.addEventListener('click', function(e) {{
                        if (!colorSquare.contains(e.target) && !dropdown.contains(e.target)) {{
                            dropdown.style.display = 'none';
                        }}
                    }});
                    
                    // Reposition dropdown on scroll/resize
                    window.addEventListener('scroll', function() {{
                        if (window.getComputedStyle(dropdown).display === 'block') positionDropdown();
                    }}, true);
                    window.addEventListener('resize', function() {{
                        if (window.getComputedStyle(dropdown).display === 'block') positionDropdown();
                    }});
                }})();
            </script>
        '''
        
        return mark_safe(html_content) 