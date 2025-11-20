/**
 * JavaScript for Notion-like tag filter input box for QU name field
 * Provides autocomplete dropdown with client-side filtering from cached tag list
 */

// Store handlers to allow cleanup
let filterInputHandler = null;
let filterKeydownHandler = null;
let filterBlurHandler = null;
let filterClickHandler = null;
let searchTimeout = null;
let selectedIndex = -1;
let selectedTagIds = new Set();
let quFilterAllTags = []; // Cache all tags for client-side filtering (QU name filter)

function initializeNameFilter() {
    const filterInput = document.getElementById('qu-name-filter-input');
    const dropdown = document.getElementById('qu-name-filter-dropdown');
    
    console.log('initializeNameFilter called, input:', filterInput, 'dropdown:', dropdown);
    
    if (!filterInput || !dropdown) {
        console.log('Filter input or dropdown not found');
        return false; // Filter UI not present
    }
    
    // Load all tags once if not already loaded
    if (quFilterAllTags.length === 0) {
        console.log('Loading tags...');
        loadAllTags().then(function() {
            console.log('Tags loaded, setting up filter input');
            // After tags are loaded, set up the input handler
            setupFilterInput(filterInput, dropdown);
        });
        return true;
    } else {
        console.log('Tags already loaded, setting up filter input');
        setupFilterInput(filterInput, dropdown);
        return true;
    }
}

function loadAllTags() {
    return fetch('/admin/core/qu/get_tag_list/')
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            if (data.success && data.tags) {
                quFilterAllTags = data.tags;
                console.log(`Loaded ${quFilterAllTags.length} tags for filtering`);
            } else {
                console.error('Failed to load tags:', data.error || 'Unknown error');
                quFilterAllTags = [];
            }
        })
        .catch(error => {
            console.error('Error loading tags:', error);
            quFilterAllTags = [];
        });
}

function setupFilterInput(filterInput, dropdown) {
    console.log('setupFilterInput called, tags loaded:', quFilterAllTags.length);
    
    // Remove old event listeners if they exist
    if (filterInputHandler) {
        filterInput.removeEventListener('input', filterInputHandler);
    }
    if (filterKeydownHandler) {
        filterInput.removeEventListener('keydown', filterKeydownHandler);
    }
    if (filterBlurHandler) {
        filterInput.removeEventListener('blur', filterBlurHandler);
    }
    if (filterClickHandler) {
        document.removeEventListener('click', filterClickHandler);
    }
    
    // Make sure dropdown container is properly positioned relative to input
    const inputContainer = filterInput.closest('.search-input-wrapper');
    if (inputContainer) {
        inputContainer.style.position = 'relative';
    }
    
    // Reset state
    selectedTagIds = new Set();
    selectedIndex = -1;
    
    // Load initially selected tags from chips
    const chips = document.querySelectorAll('.qu-filter-chip');
    chips.forEach(function(chip) {
        const tagId = chip.getAttribute('data-tag-id');
        if (tagId) {
            selectedTagIds.add(parseInt(tagId));
        }
    });
    
    // Setup remove buttons for existing chips
    document.querySelectorAll('.qu-filter-remove').forEach(function(btn) {
        // Remove old listeners
        const newBtn = btn.cloneNode(true);
        btn.parentNode.replaceChild(newBtn, btn);
        
        newBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            e.preventDefault();
            const tagId = parseInt(newBtn.getAttribute('data-tag-id'));
            removeTagFilter(tagId);
        });
    });
    
    // Input event for client-side filtering
    filterInputHandler = function(e) {
        // Get fresh references to elements in case they were replaced
        const currentInput = document.getElementById('qu-name-filter-input');
        const currentDropdown = document.getElementById('qu-name-filter-dropdown');
        
        if (!currentInput || !currentDropdown) {
            console.error('Input or dropdown not found in handler!');
            return;
        }
        
        const query = (e.target.value || currentInput.value || '').trim().toLowerCase();
        
        console.log('Input event triggered, query:', query, 'tags loaded:', quFilterAllTags.length, 'input value:', currentInput.value);
        
        clearTimeout(searchTimeout);
        
        if (query.length < 1) {
            hideDropdown(currentDropdown);
            return;
        }
        
        // Check if tags are loaded
        if (quFilterAllTags.length === 0) {
            console.warn('Tags not loaded yet, loading now...');
            loadAllTags().then(function() {
                filterTagsClientSide(query, currentDropdown, currentInput);
            });
            return;
        }
        
        // Filter tags client-side
        searchTimeout = setTimeout(function() {
            console.log('Calling filterTagsClientSide with query:', query);
            filterTagsClientSide(query, currentDropdown, currentInput);
        }, 100); // Faster since it's client-side
    };
    
    console.log('Attaching input event handler to filter input');
    
    // Use both capture and bubble phases, and multiple event types
    filterInput.addEventListener('input', filterInputHandler, false);
    filterInput.addEventListener('input', filterInputHandler, true);
    filterInput.addEventListener('keyup', function(e) {
        console.log('Keyup event fired on filter input, key:', e.key, 'value:', e.target.value);
        // Trigger input handler manually
        filterInputHandler(e);
    }, false);
    filterInput.addEventListener('keydown', function(e) {
        console.log('Keydown event fired on filter input, key:', e.key);
    }, false);
    filterInput.addEventListener('keypress', function(e) {
        console.log('Keypress event fired on filter input, key:', e.key);
    }, false);
    
    // Also use event delegation on the document to catch events that might be stopped
    const delegatedHandler = function(e) {
        if (e.target && e.target.id === 'qu-name-filter-input') {
            console.log('Delegated event caught for filter input, type:', e.type, 'value:', e.target.value);
            if (e.type === 'input' || e.type === 'keyup') {
                filterInputHandler(e);
            }
        }
    };
    document.addEventListener('input', delegatedHandler, true);
    document.addEventListener('keyup', delegatedHandler, true);
    
    // Test if event handler is attached
    console.log('Event listeners attached. Testing input...');
    const testEvent = new Event('input', { bubbles: true, cancelable: true });
    filterInput.dispatchEvent(testEvent);
    
    // Also try typing a test character programmatically
    console.log('Input element:', filterInput, 'Value:', filterInput.value);
    
    // Store reference to check if element changes
    const originalInput = filterInput;
    setTimeout(function() {
        const currentInput = document.getElementById('qu-name-filter-input');
        if (currentInput !== originalInput) {
            console.warn('Input element was replaced! Re-initializing...');
            initializeNameFilter();
        }
    }, 1000);
    
    // Also trigger on focus if there's already text
    filterInput.addEventListener('focus', function() {
        const query = filterInput.value.trim().toLowerCase();
        console.log('Focus event, query:', query, 'tags loaded:', quFilterAllTags.length);
        if (query.length >= 1 && quFilterAllTags.length > 0) {
            filterTagsClientSide(query, dropdown, filterInput);
        } else if (quFilterAllTags.length === 0) {
            // Load tags if not loaded yet
            loadAllTags().then(function() {
                if (query.length >= 1) {
                    filterTagsClientSide(query, dropdown, filterInput);
                }
            });
        }
    });
    
    // Keyboard navigation
    filterKeydownHandler = function(e) {
        const items = dropdown.querySelectorAll('.search-dropdown-item, .qu-filter-item');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            selectedIndex = Math.min(selectedIndex + 1, items.length - 1);
            updateSelection(items, selectedIndex);
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            selectedIndex = Math.max(selectedIndex - 1, -1);
            updateSelection(items, selectedIndex);
        } else if (e.key === 'Enter') {
            e.preventDefault(); // Always prevent form submission
            if (selectedIndex >= 0 && items[selectedIndex]) {
                selectTag(items[selectedIndex], filterInput, dropdown);
            }
            // If no item is selected, just prevent form submission
        } else if (e.key === 'Escape') {
            hideDropdown(dropdown);
            selectedIndex = -1;
        }
    };
    filterInput.addEventListener('keydown', filterKeydownHandler);
    
    // Close dropdown when clicking outside (with delay to allow clicks on dropdown items)
    filterBlurHandler = function(e) {
        // Check if the blur is because we're clicking on the dropdown
        const relatedTarget = e.relatedTarget || document.activeElement;
        const currentDropdown = document.getElementById('qu-name-filter-dropdown');
        
        setTimeout(function() {
            const currentDropdown = document.getElementById('qu-name-filter-dropdown');
            const currentInput = document.getElementById('qu-name-filter-input');
            
            if (!currentDropdown || !currentInput) return;
            
            const relatedTarget = e.relatedTarget;
            const activeEl = document.activeElement;
            
            // Don't hide if:
            // 1. Input is still focused
            // 2. Dropdown or its children are focused/clicked
            // 3. Related target (where focus went) is in the dropdown
            // 4. Dropdown has items (is populated with results)
            if (activeEl === currentInput || 
                currentDropdown.contains(activeEl) ||
                (relatedTarget && currentDropdown.contains(relatedTarget)) ||
                currentDropdown.children.length > 0) {
                console.log('Keeping dropdown visible on blur, activeElement:', activeEl, 'relatedTarget:', relatedTarget, 'children:', currentDropdown.children.length);
                return;
            }
            
            console.log('Hiding dropdown on blur, activeElement:', activeEl);
            hideDropdown(currentDropdown);
        }, 200); // Delay to allow clicks on dropdown items
    };
    filterInput.addEventListener('blur', filterBlurHandler);
    
    // Also close on outside click
    filterClickHandler = function(e) {
        const currentDropdown = document.getElementById('qu-name-filter-dropdown');
        const currentInput = document.getElementById('qu-name-filter-input');
        
        if (!currentDropdown || !currentInput) return;
        
        // Don't hide if clicking on input or dropdown or their children
        if (currentInput.contains(e.target) || currentDropdown.contains(e.target)) {
            console.log('Click on input/dropdown, keeping dropdown visible');
            return;
        }
        
        // Don't hide if dropdown has items (is populated)
        if (currentDropdown.children.length > 0) {
            console.log('Dropdown has items, not hiding on outside click');
            return;
        }
        
        // Only hide if clicking outside and dropdown is empty
        console.log('Click outside, hiding dropdown');
        hideDropdown(currentDropdown);
    };
    // Use capture phase and delay to avoid immediate hiding
    document.addEventListener('click', filterClickHandler, true);
    
    // Helper function to hide dropdown and restore to original parent if moved to body
    function hideDropdown(dropdown) {
        if (!dropdown) return;
        
        dropdown.style.display = 'none';
        dropdown.classList.remove('qu-dropdown-visible');
        
        // Remove scroll/resize listeners if they exist
        if (dropdown._positionUpdateHandler) {
            window.removeEventListener('scroll', dropdown._positionUpdateHandler, true);
            window.removeEventListener('resize', dropdown._positionUpdateHandler);
            dropdown._positionUpdateHandler = null;
        }
        
        // If dropdown was moved to body, restore it to original parent
        if (dropdown._originalParent && dropdown.parentElement === document.body) {
            dropdown._originalParent.appendChild(dropdown);
            // Reset positioning styles
            dropdown.style.position = '';
            dropdown.style.top = '';
            dropdown.style.left = '';
            dropdown.style.width = '';
            dropdown.style.minWidth = '';
            dropdown.style.maxWidth = '';
            console.log('Restored dropdown to original parent');
        }
    }
    
    // Helper function for filtering tags (defined BEFORE event handlers so it's accessible)
    function filterTagsClientSide(query, dropdown, input) {
        console.log('filterTagsClientSide called with query:', query, 'tags available:', quFilterAllTags.length, 'dropdown:', dropdown);
        
        // Ensure we have valid references
        if (!dropdown) {
            dropdown = document.getElementById('qu-name-filter-dropdown');
            console.log('Re-fetched dropdown:', dropdown);
        }
        if (!dropdown) {
            console.error('Dropdown element not found!');
            return;
        }
        
        // Filter quFilterAllTags client-side
        const filteredTags = quFilterAllTags.filter(function(tag) {
            // Skip if already selected
            if (selectedTagIds.has(tag.id)) {
                return false;
            }
            
            // Match by name or ID
            const tagName = tag.name.toLowerCase();
            const tagId = String(tag.id);
            return tagName.includes(query) || tagId.includes(query);
        }).slice(0, 20); // Limit to 20 results for performance
        
        console.log('Filtered tags count:', filteredTags.length);
        
        // Clear dropdown
        dropdown.innerHTML = '';

        // Prevent events on dropdown container from bubbling to parent elements
        // But allow item click events to work
        ['mousedown', 'mouseup', 'click'].forEach(function(eventType) {
            dropdown.addEventListener(eventType, function(e) {
                // Only stop propagation if the target is the dropdown itself, not its children
                if (e.target === dropdown) {
                    e.stopPropagation();
                }
            });
        });

        if (filteredTags.length === 0) {
            console.log('No matching tags, hiding dropdown');
            hideDropdown(dropdown);
            return;
        }
        
        // Render filtered tags
        filteredTags.forEach(function(tag) {
            const item = document.createElement('div');
            item.className = 'search-dropdown-item qu-filter-item';
            item.style.cssText = 'padding: 6px 8px; cursor: pointer; font-size: 12px; border-bottom: 1px solid #f0f0f0;';
            item.dataset.tagId = tag.id;
            item.dataset.tagName = tag.name;
            item.dataset.tagRgb = tag.rgb || '#666666';
            item.textContent = `${tag.name} (${tag.id})`;

            // Attach click handler with event prevention
            item.addEventListener('click', function(e) {
                console.log('Dropdown item clicked:', item.dataset.tagId, item.dataset.tagName);
                // Prevent default and bubbling to avoid form submission
                e.preventDefault();
                e.stopPropagation();
                selectTag(item, input, dropdown);
            });

            // Prevent other mouse events from bubbling
            ['mousedown', 'mouseup'].forEach(function(eventType) {
                item.addEventListener(eventType, function(e) {
                    e.preventDefault();
                    e.stopPropagation();
                });
            });

            item.addEventListener('mouseenter', function() {
                item.style.backgroundColor = '#f8f9fa';
            });
            
            item.addEventListener('mouseleave', function() {
                item.style.backgroundColor = 'white';
            });
            
            dropdown.appendChild(item);
        });
        
        console.log('Showing dropdown with', filteredTags.length, 'items. Dropdown display before:', dropdown.style.display);
        console.log('Dropdown HTML before showing:', dropdown.innerHTML.substring(0, 200) + '...');
        
        // Add a class to help with CSS specificity
        dropdown.classList.add('qu-dropdown-visible');
        
        // CRITICAL FIX: Always use fixed positioning for qu-name-filter-dropdown
        // This dropdown is always in a table context, so we always move it to body
        const originalParent = dropdown.parentElement;
        let inputElement = input;
        if (!inputElement) {
            inputElement = document.getElementById('qu-name-filter-input');
        }
        
        // ALWAYS use fixed positioning - this dropdown is always in a table
        if (inputElement) {
            // Store original parent for restoration later
            if (!dropdown.dataset.originalParent) {
                dropdown.dataset.originalParent = 'true';
                dropdown._originalParent = originalParent;
            }
            
            // Store reference to input element on dropdown for later use
            dropdown._inputElement = inputElement;
            
            // Function to update dropdown position
            // For position: fixed, use viewport coordinates (no scroll offset needed)
            const updateDropdownPosition = function() {
                // Use stored input element reference
                const currentInput = dropdown._inputElement || document.getElementById('qu-name-filter-input');
                if (!currentInput) {
                    console.error('Input element not found for positioning!');
                    return;
                }
                
                // Try multiple fallback strategies
                let targetRect = null;
                let targetElement = null;
                
                // Strategy 1: Try input element itself
                const inputRect = currentInput.getBoundingClientRect();
                if (inputRect.width > 0 && inputRect.height > 0) {
                    targetRect = inputRect;
                    targetElement = currentInput;
                    console.log('Using input rect for positioning:', inputRect);
                } else {
                    // Strategy 2: Try search-input-wrapper
                    const wrapper = currentInput.closest('.search-input-wrapper');
                    if (wrapper) {
                        const wrapperRect = wrapper.getBoundingClientRect();
                        if (wrapperRect.width > 0) {
                            targetRect = wrapperRect;
                            targetElement = wrapper;
                            console.log('Using wrapper rect for positioning:', wrapperRect);
                        }
                    }
                    
                    // Strategy 3: Try filter container
                    if (!targetRect) {
                        const filterContainer = currentInput.closest('.qu-name-filter-container, .tag-selector-container');
                        if (filterContainer) {
                            const containerRect = filterContainer.getBoundingClientRect();
                            if (containerRect.width > 0) {
                                targetRect = containerRect;
                                targetElement = filterContainer;
                                console.log('Using filter container rect for positioning:', containerRect);
                            }
                        }
                    }
                    
                    // Strategy 4: Try table header cell
                    if (!targetRect) {
                        const headerCell = currentInput.closest('th');
                        if (headerCell) {
                            const headerRect = headerCell.getBoundingClientRect();
                            if (headerRect.width > 0) {
                                targetRect = headerRect;
                                targetElement = headerCell;
                                console.log('Using header cell rect for positioning:', headerRect);
                            }
                        }
                    }
                    
                    // Strategy 5: Try Name column header specifically
                    if (!targetRect) {
                        const nameHeader = document.querySelector('#result_list th.column-name_with_tags, #result_list th.column-name');
                        if (nameHeader) {
                            const headerRect = nameHeader.getBoundingClientRect();
                            if (headerRect.width > 0) {
                                targetRect = headerRect;
                                targetElement = nameHeader;
                                console.log('Using Name column header rect for positioning:', headerRect);
                            }
                        }
                    }
                }
                
                // If we found a valid target, position the dropdown
                if (targetRect && targetElement) {
                    dropdown.style.top = targetRect.bottom + 'px';
                    dropdown.style.left = targetRect.left + 'px';
                    dropdown.style.width = Math.max(targetRect.width, 200) + 'px';
                    console.log('Positioned dropdown. Top:', targetRect.bottom, 'Left:', targetRect.left, 'Width:', Math.max(targetRect.width, 200), 'Target:', targetElement);
                } else {
                    console.error('Could not find valid positioning target. Input:', currentInput, 'Input rect:', inputRect);
                    // Last resort: position at a reasonable default location
                    const viewportWidth = window.innerWidth;
                    dropdown.style.top = '100px';
                    dropdown.style.left = Math.max(50, (viewportWidth - 300) / 2) + 'px';
                    dropdown.style.width = '300px';
                    console.warn('Using fallback positioning');
                }
            };
            
            // Move dropdown to body first (before positioning)
            document.body.appendChild(dropdown);
            
            // Set fixed positioning
            dropdown.style.position = 'fixed';
            dropdown.style.minWidth = '200px';
            dropdown.style.maxWidth = '400px';
            dropdown.style.zIndex = '999999';
            dropdown.style.display = 'block';
            dropdown.style.visibility = 'visible';
            dropdown.style.opacity = '1';
            
            // Use requestAnimationFrame and setTimeout to ensure input is fully rendered before positioning
            requestAnimationFrame(function() {
                updateDropdownPosition();
                setTimeout(function() {
                    updateDropdownPosition();
                    // One more check after a longer delay
                    setTimeout(updateDropdownPosition, 100);
                }, 50);
            });
            
            // Update position on scroll/resize
            if (!dropdown._positionUpdateHandler) {
                dropdown._positionUpdateHandler = updateDropdownPosition;
                window.addEventListener('scroll', updateDropdownPosition, true);
                window.addEventListener('resize', updateDropdownPosition);
            }
            
            console.log('Moved dropdown to body with fixed positioning. Input element:', inputElement);
        console.log('Dropdown position set to:', {
            top: dropdown.style.top,
            left: dropdown.style.left,
            width: dropdown.style.width,
            zIndex: dropdown.style.zIndex,
            position: dropdown.style.position
        });

        // Check if dropdown is actually visible
        setTimeout(function() {
            const rect = dropdown.getBoundingClientRect();
            console.log('Dropdown bounding rect after positioning:', {
                top: rect.top,
                left: rect.left,
                width: rect.width,
                height: rect.height,
                visible: rect.width > 0 && rect.height > 0
            });
            console.log('Dropdown computed style:', {
                display: window.getComputedStyle(dropdown).display,
                visibility: window.getComputedStyle(dropdown).visibility,
                opacity: window.getComputedStyle(dropdown).opacity,
                zIndex: window.getComputedStyle(dropdown).zIndex
            });
        }, 100);
        } else {
            // Normal absolute positioning (if not in table cell)
            dropdown.style.setProperty('display', 'block', 'important');
            dropdown.style.display = 'block';
            dropdown.style.visibility = 'visible';
            dropdown.style.opacity = '1';
            
            // Set width based on input
            let inputWidth = 0;
            if (inputElement) {
                inputWidth = inputElement.offsetWidth || inputElement.getBoundingClientRect().width || inputElement.clientWidth;
                if (inputWidth === 0) {
                    const computedWidth = window.getComputedStyle(inputElement).width;
                    if (computedWidth && computedWidth !== '0px' && computedWidth !== 'auto') {
                        inputWidth = parseFloat(computedWidth);
                    }
                }
                if (inputWidth === 0) {
                    inputWidth = 300;
                }
            } else {
                inputWidth = 300;
            }
            
            dropdown.style.setProperty('width', inputWidth + 'px', 'important');
            dropdown.style.setProperty('min-width', '200px', 'important');
        }
        
        // Ensure height is auto so content determines height
        dropdown.style.setProperty('height', 'auto', 'important');
        dropdown.style.setProperty('min-height', 'auto', 'important');
        
        // Force a reflow
        dropdown.offsetHeight;
        
        console.log('After setting display=block, inline style:', dropdown.style.display, 'computed style:', window.getComputedStyle(dropdown).display);
        console.log('Dropdown width after setting:', dropdown.style.width, 'computed width:', window.getComputedStyle(dropdown).width);
        
        // Debug: Check dropdown position and visibility
        const rect = dropdown.getBoundingClientRect();
        const computedStyle = window.getComputedStyle(dropdown);
        console.log('Dropdown position:', {
            top: rect.top,
            left: rect.left,
            width: rect.width,
            height: rect.height,
            display: computedStyle.display,
            visibility: computedStyle.visibility,
            opacity: computedStyle.opacity,
            zIndex: computedStyle.zIndex,
            overflow: computedStyle.overflow,
            position: computedStyle.position
        });
        
        // Check if parent elements are clipping
        let currentParent = dropdown.parentElement;
        let level = 0;
        while (currentParent && level < 5) {
            const parentStyle = window.getComputedStyle(currentParent);
            if (parentStyle.overflow === 'hidden' || parentStyle.overflow === 'auto') {
                console.warn(`Parent element at level ${level} has overflow: ${parentStyle.overflow}`, currentParent);
            }
            currentParent = currentParent.parentElement;
            level++;
        }
        
        // Use MutationObserver to watch for style changes and prevent hiding when dropdown has items
        if (!dropdown._styleObserver) {
            dropdown._styleObserver = new MutationObserver(function(mutations) {
                mutations.forEach(function(mutation) {
                    if (mutation.type === 'attributes' && mutation.attributeName === 'style') {
                        const currentDisplay = dropdown.style.display || window.getComputedStyle(dropdown).display;
                        // Only prevent hiding if dropdown has children (is populated)
                        if (currentDisplay === 'none' && dropdown.children.length > 0) {
                            console.log('Style changed to none, preventing it! Children:', dropdown.children.length);
                            dropdown.style.setProperty('display', 'block', 'important');
                            dropdown.classList.add('qu-dropdown-visible');
                        }
                    }
                });
            });
            dropdown._styleObserver.observe(dropdown, {
                attributes: true,
                attributeFilter: ['style']
            });
        }
        
        // Also watch for when children are removed - if empty, allow hiding
        if (!dropdown._childrenObserver) {
            dropdown._childrenObserver = new MutationObserver(function(mutations) {
                mutations.forEach(function(mutation) {
                    if (mutation.type === 'childList' && dropdown.children.length === 0) {
                        // Dropdown is empty, allow hiding
                        hideDropdown(dropdown);
                    }
                });
            });
            dropdown._childrenObserver.observe(dropdown, {
                childList: true
            });
        }
        
        selectedIndex = -1;
    }
    
    function updateSelection(items, index) {
        items.forEach(function(item, i) {
            if (i === index) {
                item.style.backgroundColor = '#f8f9fa';
                item.classList.add('selected');
            } else {
                item.style.backgroundColor = 'white';
                item.classList.remove('selected');
            }
        });
    }
    
    function selectTag(item, input, dropdown) {
        const tagId = parseInt(item.dataset.tagId);
        const tagName = item.dataset.tagName;
        const tagRgb = item.dataset.tagRgb || '#666666';

        console.log('selectTag called for tag:', tagId, tagName);

        if (selectedTagIds.has(tagId)) {
            return; // Already selected
        }
        
        selectedTagIds.add(tagId);
        input.value = '';
        hideDropdown(dropdown);
        selectedIndex = -1;
        
        // Add chip to filter container
        addFilterChip(tagId, tagName, tagRgb);
        
        // Apply filter
        applyFilters();
    }
    
    function addFilterChip(tagId, tagName, tagRgb) {
        const selectedTagsContainer = document.querySelector('.selected-tags[data-type="qu-tags"]');
        if (!selectedTagsContainer) return;
        
        const chip = document.createElement('span');
        chip.className = 'selected-tag qu-filter-chip';
        chip.setAttribute('data-tag-id', tagId);
        chip.style.cssText = `display: inline-flex; align-items: center; background: ${tagRgb}33; color: ${tagRgb}; 
                              padding: 2px 6px; border-radius: 12px; font-size: 11px; border: 1px solid ${tagRgb};`;
        chip.innerHTML = `
            ${escapeHtml(tagName)}
            <span class="selected-tag-remove qu-filter-remove" data-tag-id="${tagId}" 
                  style="margin-left: 4px; cursor: pointer; font-weight: bold; color: ${tagRgb};">×</span>
        `;
        
        selectedTagsContainer.appendChild(chip);
        
        // Add remove handler
        chip.querySelector('.qu-filter-remove').addEventListener('click', function(e) {
            e.stopPropagation();
            removeTagFilter(tagId);
        });
    }
    
    function removeTagFilter(tagId) {
        selectedTagIds.delete(tagId);
        
        // Remove chip
        const chip = document.querySelector(`.qu-filter-chip[data-tag-id="${tagId}"]`);
        if (chip) {
            chip.remove();
        }
        
        // Update selected tags display
        updateSelectedTagsDisplay();
        
        // Apply filter
        applyFilters();
    }
    
    function updateSelectedTagsDisplay() {
        const container = document.querySelector('.selected-tags[data-type="qu-tags"]');
        if (!container) return;
        
        // Remove all chips
        container.innerHTML = '';
        
        // Re-add chips for currently selected tags
        selectedTagIds.forEach(function(tagId) {
            // Find tag info from quFilterAllTags cache
            const tag = quFilterAllTags.find(t => t.id === tagId);
            if (tag) {
                addFilterChip(tagId, tag.name, tag.rgb || '#666666');
            }
        });
    }
    
    function applyFilters() {
        console.log('applyFilters called, selectedTagIds:', Array.from(selectedTagIds));
        // Build URL with tag filters using a different parameter name to avoid Django redirect
        const url = new URL(window.location);
        url.searchParams.delete('tf'); // Use 'tf' instead of 'tag_filter' to avoid redirect
        url.searchParams.delete('e'); // Clear any error parameter

        selectedTagIds.forEach(function(tagId) {
            url.searchParams.append('tf', tagId); // Use 'tf' instead of 'tag_filter'
        });

        const finalUrl = url.toString();
        console.log('Navigating to:', finalUrl);

        // Reload page with filters
        window.location.href = finalUrl;
    }
    
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
    
    console.log('Filter initialized successfully');
    return true;
}

// Debug: Catch any form submissions (keep for troubleshooting)
document.addEventListener('submit', function(e) {
    console.log('FORM SUBMISSION DETECTED:', e.target, e);
    e.preventDefault();
    e.stopPropagation();
    return false;
}, true);

// Initialize on DOMContentLoaded
document.addEventListener('DOMContentLoaded', function() {
    // Wait a bit for the header to be rendered
    setTimeout(function() {
        initializeNameFilter();
    }, 100);
    
    // Also re-initialize if the result list is updated
    const observer = new MutationObserver(function(mutations) {
        let shouldInit = false;
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList' && mutation.addedNodes.length > 0) {
                mutation.addedNodes.forEach(function(node) {
                    if (node.nodeType === 1 && node.id === 'result_list') {
                        shouldInit = true;
                    }
                });
            }
        });
        if (shouldInit) {
            setTimeout(initializeNameFilter, 100);
        }
    });
    
    const resultList = document.getElementById('result_list');
    if (resultList) {
        observer.observe(resultList, { childList: true, subtree: true });
    }
});

