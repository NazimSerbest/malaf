/**
 * Autocomplete functionality for UserFavorite admin form
 */

// Initialize autocomplete when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    initAutocomplete();
});

// Also try to initialize after a short delay in case of dynamic content
setTimeout(initAutocomplete, 1000);

// Also try when window loads
window.addEventListener('load', initAutocomplete);

function initAutocomplete() {
    // Find all autocomplete fields
    const autocompleteFields = document.querySelectorAll('.autocomplete-field');
    
    autocompleteFields.forEach(field => {
        setupAutocomplete(field);
    });
}

function setupAutocomplete(field) {
    const url = field.getAttribute('data-autocomplete-url');
    const minLength = parseInt(field.getAttribute('data-autocomplete-min-length')) || 2;
    const dependsOn = field.getAttribute('data-autocomplete-depends-on');
    
    if (!url) {
        console.log('No URL found for autocomplete field');
        return;
    }
    
    let timeout;
    let dropdown;
    
    // Create dropdown container
    dropdown = document.createElement('div');
    dropdown.className = 'autocomplete-dropdown';
    dropdown.style.cssText = `
        position: absolute;
        top: 100%;
        left: 0;
        right: 0;
        background: white;
        border: 1px solid #ccc;
        border-top: none;
        max-height: 200px;
        overflow-y: auto;
        z-index: 9999;
        display: none;
        width: 100%;
        box-shadow: 0 2px 5px rgba(0,0,0,0.1);
    `;
    
    // Position dropdown relative to field
    const fieldContainer = field.closest('.form-row') || field.parentNode;
    fieldContainer.style.position = 'relative';
    fieldContainer.style.zIndex = '1000';
    
    // Append to body for better z-index control
    document.body.appendChild(dropdown);
    
    // Update positioning to be relative to the field
    function updateDropdownPosition() {
        const fieldRect = field.getBoundingClientRect();
        
        dropdown.style.position = 'fixed';
        dropdown.style.top = fieldRect.bottom + 'px';
        dropdown.style.left = fieldRect.left + 'px';
        dropdown.style.width = fieldRect.width + 'px';
        dropdown.style.zIndex = '99999';
    }
    
    // Store the original showDropdown function
    const originalShowDropdown = showDropdown;
    
    // Add event listeners for position updates
    window.addEventListener('scroll', updateDropdownPosition);
    window.addEventListener('resize', updateDropdownPosition);
    
    console.log('Dropdown created and appended to body');
    
    // Handle input events
    field.addEventListener('input', function() {
        clearTimeout(timeout);
        const query = this.value.trim();
        
        if (query.length < minLength) {
            hideDropdown();
            return;
        }
        
        // Check dependencies
        if (dependsOn) {
            const dependentField = document.getElementById(dependsOn);
            if (!dependentField || !dependentField.value.trim()) {
                hideDropdown();
                return;
            }
        }
        
        timeout = setTimeout(() => {
            searchSuggestions(query, url, dropdown, field, dependsOn, showDropdown, hideDropdown, selectSuggestion);
        }, 300);
    });
    
    // Handle focus events
    field.addEventListener('focus', function() {
        if (this.value.trim().length >= minLength) {
            const query = this.value.trim();
            searchSuggestions(query, url, dropdown, field, dependsOn, showDropdown, hideDropdown, selectSuggestion);
        }
    });
    
    // Handle blur events (with delay to allow clicking on suggestions)
    field.addEventListener('blur', function() {
        setTimeout(() => {
            hideDropdown();
        }, 200);
    });
    
    // Handle key events
    field.addEventListener('keydown', function(e) {
        const items = dropdown.querySelectorAll('.autocomplete-item');
        const activeItem = dropdown.querySelector('.autocomplete-item.active');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            if (activeItem) {
                activeItem.classList.remove('active');
                const next = activeItem.nextElementSibling;
                if (next) {
                    next.classList.add('active');
                }
            } else if (items.length > 0) {
                items[0].classList.add('active');
            }
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            if (activeItem) {
                activeItem.classList.remove('active');
                const prev = activeItem.previousElementSibling;
                if (prev) {
                    prev.classList.add('active');
                }
            }
        } else if (e.key === 'Enter') {
            e.preventDefault();
            if (activeItem) {
                selectSuggestion(activeItem, field);
            }
        } else if (e.key === 'Escape') {
            hideDropdown();
        }
    });
    
    function hideDropdown() {
        dropdown.classList.remove('show');
        dropdown.style.display = 'none';
        dropdown.innerHTML = '';
    }
    
    function showDropdown() {
        console.log('Showing dropdown, current display:', dropdown.style.display);
        updateDropdownPosition();
        dropdown.classList.add('show');
        dropdown.style.display = 'block';
        console.log('Dropdown after show:', dropdown.offsetHeight, dropdown.offsetWidth);
    }
    
    function selectSuggestion(item, field) {
        const value = item.getAttribute('data-value');
        field.value = value;
        hideDropdown();
        field.focus();
    }
    
    // Pass selectSuggestion to the event handlers
    const selectSuggestionHandler = (item, field) => selectSuggestion(item, field);
}

function searchSuggestions(query, url, dropdown, field, dependsOn, showDropdown, hideDropdown, selectSuggestion) {
    // Build URL with parameters
    let searchUrl = url + '?q=' + encodeURIComponent(query);
    if (dependsOn) {
        const dependentField = document.getElementById(dependsOn);
        if (dependentField && dependentField.value.trim()) {
            searchUrl += '&author=' + encodeURIComponent(dependentField.value.trim());
        }
    }
    
    fetch(searchUrl)
        .then(response => {
            if (!response.ok) {
                throw new Error('Network response was not ok');
            }
            return response.json();
        })
        .then(data => {
            displaySuggestions(data.results, dropdown, field, showDropdown, hideDropdown, selectSuggestion);
        })
        .catch(error => {
            console.error('Autocomplete error:', error);
            hideDropdown();
        });
}

function displaySuggestions(results, dropdown, field, showDropdown, hideDropdown, selectSuggestion) {
    console.log('Displaying suggestions:', results);
    dropdown.innerHTML = '';
    
    if (!results || results.length === 0) {
        console.log('No results to display');
        const noResults = document.createElement('div');
        noResults.className = 'autocomplete-item no-results';
        noResults.textContent = 'No suggestions found';
        noResults.style.cssText = 'padding: 8px; color: #666; font-style: italic;';
        dropdown.appendChild(noResults);
        showDropdown();
        return;
    }
    
    results.forEach(result => {
        const item = document.createElement('div');
        item.className = 'autocomplete-item';
        item.setAttribute('data-value', result.text);
        item.style.cssText = `
            padding: 8px 12px;
            cursor: pointer;
            border-bottom: 1px solid #eee;
        `;
        
        // Create display content
        const text = document.createElement('span');
        text.textContent = result.text;
        text.style.fontWeight = 'bold';
        
        const count = document.createElement('span');
        count.textContent = ` (${result.count})`;
        count.style.color = '#666';
        count.style.fontSize = '0.9em';
        
        item.appendChild(text);
        item.appendChild(count);
        
        // Handle mouse events
        item.addEventListener('mouseenter', function() {
            dropdown.querySelectorAll('.autocomplete-item').forEach(i => i.classList.remove('active'));
            this.classList.add('active');
        });
        
        item.addEventListener('click', function() {
            selectSuggestion(this, field);
        });
        
        dropdown.appendChild(item);
    });
    
    console.log('About to show dropdown with', dropdown.children.length, 'items');
    showDropdown();
    console.log('Dropdown visibility after show:', dropdown.style.display, dropdown.offsetHeight);
}

// Add CSS for active state
if (!document.querySelector('#userfavorite-autocomplete-styles')) {
    const style = document.createElement('style');
    style.id = 'userfavorite-autocomplete-styles';
style.textContent = `
    .autocomplete-dropdown {
        z-index: 99999 !important;
        position: fixed !important;
        background: white !important;
        border: 1px solid #ccc !important;
        border-top: none !important;
        max-height: 200px !important;
        overflow-y: auto !important;
        display: none !important;
        box-shadow: 0 4px 8px rgba(0,0,0,0.2) !important;
    }
    
    .autocomplete-dropdown.show {
        display: block !important;
    }
    
    .autocomplete-item:hover,
    .autocomplete-item.active {
        background-color: #f0f0f0;
    }
    
    .autocomplete-item.no-results:hover {
        background-color: transparent;
    }
    
    .autocomplete-item {
        padding: 8px 12px;
        cursor: pointer;
        border-bottom: 1px solid #eee;
    }
    
    .autocomplete-item:last-child {
        border-bottom: none;
    }
    
    /* Ensure form rows with autocomplete have proper stacking context */
    .form-row:has(.autocomplete-field) {
        position: relative !important;
        z-index: 1000 !important;
    }
`;
    document.head.appendChild(style);
}

// Make initAutocomplete available globally for debugging
window.initUserFavoriteAutocomplete = initAutocomplete;

// Initialize autocomplete when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    initAutocomplete();
});

// Also try to initialize after a short delay in case of dynamic content
setTimeout(initAutocomplete, 1000);

// Also try when window loads
window.addEventListener('load', initAutocomplete);

function initAutocomplete() {
    // Find all autocomplete fields
    const autocompleteFields = document.querySelectorAll('.autocomplete-field');
    
    autocompleteFields.forEach(field => {
        setupAutocomplete(field);
    });
}

function setupAutocomplete(field) {
    const url = field.getAttribute('data-autocomplete-url');
    const minLength = parseInt(field.getAttribute('data-autocomplete-min-length')) || 2;
    const dependsOn = field.getAttribute('data-autocomplete-depends-on');
    
    if (!url) {
        console.log('No URL found for autocomplete field');
        return;
    }
    
    let timeout;
    let dropdown;
    
    // Create dropdown container
    dropdown = document.createElement('div');
    dropdown.className = 'autocomplete-dropdown';
    dropdown.style.cssText = `
        position: absolute;
        top: 100%;
        left: 0;
        right: 0;
        background: white;
        border: 1px solid #ccc;
        border-top: none;
        max-height: 200px;
        overflow-y: auto;
        z-index: 9999;
        display: none;
        width: 100%;
        box-shadow: 0 2px 5px rgba(0,0,0,0.1);
    `;
    
    // Position dropdown relative to field
    const fieldContainer = field.closest('.form-row') || field.parentNode;
    fieldContainer.style.position = 'relative';
    fieldContainer.style.zIndex = '1000';
    
    // Append to body for better z-index control
    document.body.appendChild(dropdown);
    
    // Update positioning to be relative to the field
    function updateDropdownPosition() {
        const fieldRect = field.getBoundingClientRect();
        
        dropdown.style.position = 'fixed';
        dropdown.style.top = fieldRect.bottom + 'px';
        dropdown.style.left = fieldRect.left + 'px';
        dropdown.style.width = fieldRect.width + 'px';
        dropdown.style.zIndex = '99999';
    }
    
    // Store the original showDropdown function
    const originalShowDropdown = showDropdown;
    
    // Add event listeners for position updates
    window.addEventListener('scroll', updateDropdownPosition);
    window.addEventListener('resize', updateDropdownPosition);
    
    console.log('Dropdown created and appended to body');
    
    // Handle input events
    field.addEventListener('input', function() {
        clearTimeout(timeout);
        const query = this.value.trim();
        
        if (query.length < minLength) {
            hideDropdown();
            return;
        }
        
        // Check dependencies
        if (dependsOn) {
            const dependentField = document.getElementById(dependsOn);
            if (!dependentField || !dependentField.value.trim()) {
                hideDropdown();
                return;
            }
        }
        
        timeout = setTimeout(() => {
            searchSuggestions(query, url, dropdown, field, dependsOn, showDropdown, hideDropdown, selectSuggestion);
        }, 300);
    });
    
    // Handle focus events
    field.addEventListener('focus', function() {
        if (this.value.trim().length >= minLength) {
            const query = this.value.trim();
            searchSuggestions(query, url, dropdown, field, dependsOn, showDropdown, hideDropdown, selectSuggestion);
        }
    });
    
    // Handle blur events (with delay to allow clicking on suggestions)
    field.addEventListener('blur', function() {
        setTimeout(() => {
            hideDropdown();
        }, 200);
    });
    
    // Handle key events
    field.addEventListener('keydown', function(e) {
        const items = dropdown.querySelectorAll('.autocomplete-item');
        const activeItem = dropdown.querySelector('.autocomplete-item.active');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            if (activeItem) {
                activeItem.classList.remove('active');
                const next = activeItem.nextElementSibling;
                if (next) {
                    next.classList.add('active');
                }
            } else if (items.length > 0) {
                items[0].classList.add('active');
            }
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            if (activeItem) {
                activeItem.classList.remove('active');
                const prev = activeItem.previousElementSibling;
                if (prev) {
                    prev.classList.add('active');
                }
            }
        } else if (e.key === 'Enter') {
            e.preventDefault();
            if (activeItem) {
                selectSuggestion(activeItem, field);
            }
        } else if (e.key === 'Escape') {
            hideDropdown();
        }
    });
    
    function hideDropdown() {
        dropdown.classList.remove('show');
        dropdown.style.display = 'none';
        dropdown.innerHTML = '';
    }
    
    function showDropdown() {
        console.log('Showing dropdown, current display:', dropdown.style.display);
        updateDropdownPosition();
        dropdown.classList.add('show');
        dropdown.style.display = 'block';
        console.log('Dropdown after show:', dropdown.offsetHeight, dropdown.offsetWidth);
    }
    
    function selectSuggestion(item, field) {
        const value = item.getAttribute('data-value');
        field.value = value;
        hideDropdown();
        field.focus();
    }
    
    // Pass selectSuggestion to the event handlers
    const selectSuggestionHandler = (item, field) => selectSuggestion(item, field);
}

function searchSuggestions(query, url, dropdown, field, dependsOn, showDropdown, hideDropdown, selectSuggestion) {
    // Build URL with parameters
    let searchUrl = url + '?q=' + encodeURIComponent(query);
    if (dependsOn) {
        const dependentField = document.getElementById(dependsOn);
        if (dependentField && dependentField.value.trim()) {
            searchUrl += '&author=' + encodeURIComponent(dependentField.value.trim());
        }
    }
    
    fetch(searchUrl)
        .then(response => {
            if (!response.ok) {
                throw new Error('Network response was not ok');
            }
            return response.json();
        })
        .then(data => {
            displaySuggestions(data.results, dropdown, field, showDropdown, hideDropdown, selectSuggestion);
        })
        .catch(error => {
            console.error('Autocomplete error:', error);
            hideDropdown();
        });
}

function displaySuggestions(results, dropdown, field, showDropdown, hideDropdown, selectSuggestion) {
    console.log('Displaying suggestions:', results);
    dropdown.innerHTML = '';
    
    if (!results || results.length === 0) {
        console.log('No results to display');
        const noResults = document.createElement('div');
        noResults.className = 'autocomplete-item no-results';
        noResults.textContent = 'No suggestions found';
        noResults.style.cssText = 'padding: 8px; color: #666; font-style: italic;';
        dropdown.appendChild(noResults);
        showDropdown();
        return;
    }
    
    results.forEach(result => {
        const item = document.createElement('div');
        item.className = 'autocomplete-item';
        item.setAttribute('data-value', result.text);
        item.style.cssText = `
            padding: 8px 12px;
            cursor: pointer;
            border-bottom: 1px solid #eee;
        `;
        
        // Create display content
        const text = document.createElement('span');
        text.textContent = result.text;
        text.style.fontWeight = 'bold';
        
        const count = document.createElement('span');
        count.textContent = ` (${result.count})`;
        count.style.color = '#666';
        count.style.fontSize = '0.9em';
        
        item.appendChild(text);
        item.appendChild(count);
        
        // Handle mouse events
        item.addEventListener('mouseenter', function() {
            dropdown.querySelectorAll('.autocomplete-item').forEach(i => i.classList.remove('active'));
            this.classList.add('active');
        });
        
        item.addEventListener('click', function() {
            selectSuggestion(this, field);
        });
        
        dropdown.appendChild(item);
    });
    
    console.log('About to show dropdown with', dropdown.children.length, 'items');
    showDropdown();
    console.log('Dropdown visibility after show:', dropdown.style.display, dropdown.offsetHeight);
}

// Add CSS for active state
if (!document.querySelector('#userfavorite-autocomplete-styles')) {
    const style = document.createElement('style');
    style.id = 'userfavorite-autocomplete-styles';
style.textContent = `
    .autocomplete-dropdown {
        z-index: 99999 !important;
        position: fixed !important;
        background: white !important;
        border: 1px solid #ccc !important;
        border-top: none !important;
        max-height: 200px !important;
        overflow-y: auto !important;
        display: none !important;
        box-shadow: 0 4px 8px rgba(0,0,0,0.2) !important;
    }
    
    .autocomplete-dropdown.show {
        display: block !important;
    }
    
    .autocomplete-item:hover,
    .autocomplete-item.active {
        background-color: #f0f0f0;
    }
    
    .autocomplete-item.no-results:hover {
        background-color: transparent;
    }
    
    .autocomplete-item {
        padding: 8px 12px;
        cursor: pointer;
        border-bottom: 1px solid #eee;
    }
    
    .autocomplete-item:last-child {
        border-bottom: none;
    }
    
    /* Ensure form rows with autocomplete have proper stacking context */
    .form-row:has(.autocomplete-field) {
        position: relative !important;
        z-index: 1000 !important;
    }
`;
    document.head.appendChild(style);
}

// Make initAutocomplete available globally for debugging
window.initUserFavoriteAutocomplete = initAutocomplete;


