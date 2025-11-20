// Tag Hierarchy Filter JavaScript v2.8
(function() {
    'use strict';


    let tagHierarchy = [];
    let activeTagFilters = new Set();
    let activeNameFilters = new Set();
    let activeTitleFilters = new Set();
    let activeAuthorTitlePairs = new Set();
    let currentDateFrom = '';
    let currentDateTo = '';
    let sliderOpen = true; // Permanently open
    let initialized = false;
    
    // Initialize the tag hierarchy filter
    function initTagHierarchyFilter() {
        // Set initialization flag to prevent HTMX requests during setup
        window.htmxInitializing = true;

        if (initialized) {
            return;
        }
        
        // Create sliding panel
        createSlidingPanel();
        
        // Initialize the hierarchy
        loadTagHierarchy();
        
        // Move existing filter buttons into the slider
        moveFilterButtonsToSlider();
        
        // Ensure selected filters section exists (with delay to ensure slider is ready)
        setTimeout(() => {
            ensureSelectedFiltersSection();
            
            // Restore button states from URL parameters AFTER section is created
            restoreButtonStatesFromURL();
            // Reflect restored state in UI immediately
            applyRestoredTagFilterStates();
            applyRestoredTextsFilterStates();
            updateSelectedFiltersDisplay();

            // Note: Server-side filtering already renders correct content for URL parameters
            // Automatic filtering is only needed for dynamic client-side interactions
            // Do not auto-trigger filtering on page load as it conflicts with server-rendered content
        }, 100);

        initialized = true;

        // Clear initialization flag after setup is complete
        setTimeout(() => {
            window.htmxInitializing = false;
        }, 500);
    }
    
    // Restore button states from URL parameters
    function restoreButtonStatesFromURL() {
        const urlParams = new URLSearchParams(window.location.search);
        
        // Restore texts filter buttons
        const nameFilters = urlParams.getAll('name_filter');
        nameFilters.forEach(filterValue => {
            activeNameFilters.add(filterValue);
            // The button will be updated when the hierarchy is rendered
        });
        
        // Restore standalone title filters
        const titleFilters = urlParams.getAll('title_filter');
        titleFilters.forEach(filterValue => {
            activeTitleFilters.add(filterValue);
        });
        
        // Restore author-title pairs (format: Author|||Title)
        const authorTitlePairs = urlParams.getAll('author_title_pair');
        authorTitlePairs.forEach(pairKey => {
            if (pairKey && typeof pairKey === 'string') {
                activeAuthorTitlePairs.add(pairKey);
            }
        });
        
        // Restore tag filter buttons
        const tagFilters = urlParams.getAll('tag_filter');
        tagFilters.forEach(tagName => {
            activeTagFilters.add(tagName);
            // The button will be updated when the hierarchy is rendered
        });

        // Restore date filters
        currentDateFrom = urlParams.get('date_from') || '';
        currentDateTo = urlParams.get('date_to') || '';

        // Expose date filters to global scope for template access
        window.currentDateFrom = currentDateFrom;
        window.currentDateTo = currentDateTo;

    }
    
    // Apply restored states to texts filter buttons
    function applyRestoredTextsFilterStates() {
        const textsFilterButtons = document.querySelectorAll('.texts-filter-btn');
        
        textsFilterButtons.forEach(button => {
            const filterValue = button.getAttribute('data-filter');
            const author = button.getAttribute('data-author');
            const hasPair = author ? activeAuthorTitlePairs.has(`${author}|||${filterValue}`) : false;
            if (activeNameFilters.has(filterValue) || activeTitleFilters.has(filterValue) || hasPair) {
                button.classList.add('active');
            } else {
                button.classList.remove('active');
            }
        });
        
    }
    
    // Apply restored states to tag hierarchy buttons
    function applyRestoredTagFilterStates() {
        const tagToggles = document.querySelectorAll('.tag-hierarchy-toggle');
        
        tagToggles.forEach(toggle => {
            const tagName = toggle.getAttribute('data-tag-name');
            if (activeTagFilters.has(tagName)) {
                toggle.classList.add('selected');
                toggle.classList.remove('unselected');
            } else {
                toggle.classList.remove('selected');
                toggle.classList.add('unselected');
            }
        });
        
    }

    // Keep selected-filters in sync with URL (back/forward or manual URL edits)
    function syncFiltersFromURL() {
        try {
            // Clear current selections
            activeTagFilters.clear();
            activeNameFilters.clear();
            activeTitleFilters.clear();
            activeAuthorTitlePairs.clear();
            
            // Re-restore from URL
            restoreButtonStatesFromURL();
            
            // Apply visual states
            applyRestoredTagFilterStates();
            applyRestoredTextsFilterStates();
            updateSelectedFiltersDisplay();
        } catch (e) {
            // no-op
        }
    }

    // Sync on browser navigation
    window.addEventListener('popstate', syncFiltersFromURL);
    // Also sync after HTMX swaps (URL may have changed via pushState)
    document.addEventListener('htmx:afterSwap', function(event) {
        if (event.target && event.target.id === 'htmx-results-container') {
            const statusData = document.getElementById('filter-status-data');
            if (statusData) {
                // Filter status data found
            } else {
                // Filter status data NOT found in response
            }

            // Check if there are any result rows
            const resultRows = event.target.querySelectorAll('tr');

            if (resultRows.length === 0) {
                // No result rows found - content may be empty or malformed
            } else {
                // Results appear to be loaded correctly
            }

            // Check if container is visible
            const containerStyle = window.getComputedStyle(event.target);

            // Always sync filters from URL now that HTMX updates the browser URL
            syncFiltersFromURL();
            
            // Re-initialize hyperlink highlighting after content is loaded
            setTimeout(() => {
                // console.log('Re-initializing hyperlink highlighting after HTMX swap');
                if (typeof initializeHyperlinkHighlighting === 'function') {
                    initializeHyperlinkHighlighting();
                } else if (typeof initializeHyperlinkHover === 'function') {
                    // Fallback to direct function call
                    initializeHyperlinkHover();
                }
            }, 100);
        }
    });
    
    // Selected Filters UI
    function ensureSelectedFiltersSection() {
        const container = document.getElementById('tag-hierarchy-container');
        if (!container) {
            console.error('tag-hierarchy-container not found');
            return;
        }
        let section = document.getElementById('selected-filters-section');
        if (!section) {
            section = document.createElement('div');
            section.className = 'selected-filters-section';
            section.id = 'selected-filters-section';
            section.innerHTML = `
                <div class="filter-section-header">
                    <h3>Selected Filters</h3>
                </div>
                <div class="selected-filters-container" id="selected-filters-container">
                    <div class="selected-filters-empty">No filters selected yet</div>
                </div>
            `;
            container.insertBefore(section, container.firstChild);
        }
    }

    function updateSelectedFiltersDisplay() {
        const container = document.getElementById('selected-filters-container');
        if (!container) {
            // Silently return if container doesn't exist yet - it will be created by ensureSelectedFiltersSection
            return;
        }

        // Update pagination links whenever filters change
        setTimeout(() => {
            if (window.setupPaginationLinksFromJS) {
                // console.log('Updating pagination links after filter change');
                window.setupPaginationLinksFromJS();
            }
        }, 100);
        const items = [];

        // Text filters (language filters)
        activeNameFilters.forEach(filterValue => {
            const btn = document.querySelector(`.texts-filter-btn[data-filter="${CSS.escape(filterValue)}"]`);
            const display = btn ? btn.textContent.trim() : filterValue;
            items.push({ type: 'name', value: filterValue, display, color: '#6c757d' });
        });
        
        // Author-Title pairs
        activeAuthorTitlePairs.forEach(pairKey => {
            const parts = pairKey.split('|||');
            const author = parts[0] || '';
            const title = parts[1] || '';
            const display = `${author} — ${title}`;
            items.push({ type: 'author_title', value: pairKey, display, color: '#17a2b8' });
        });
        
        // Title filters
        activeTitleFilters.forEach(filterValue => {
            const btn = document.querySelector(`.texts-filter-btn[data-filter="${CSS.escape(filterValue)}"]`);
            const display = btn ? btn.textContent.trim() : filterValue;
            items.push({ type: 'title', value: filterValue, display, color: '#28a745' });
        });

        // Tag filters
        activeTagFilters.forEach(tagName => {
            const toggle = document.querySelector(`.tag-hierarchy-toggle[data-tag-name="${CSS.escape(tagName)}"]`);
            const color = toggle ? (toggle.getAttribute('data-tag-rgb') || '#666666') : '#666666';
            items.push({ type: 'tag', value: tagName, display: tagName, color });
        });

        if (items.length === 0) {
            container.innerHTML = '<div class="selected-filters-empty">No filters selected yet</div>';
            return;
        }

        const list = document.createElement('div');
        list.className = 'selected-filters-list';
        items.forEach(item => {
            const el = document.createElement('div');
            el.className = 'selected-filter-item';
            el.innerHTML = `
                <span class="selected-filter-color" style="background:${item.color}"></span>
                <span class="selected-filter-name">${item.display}</span>
                <button class="selected-filter-remove" title="Remove" aria-label="Remove">×</button>
            `;
            el.querySelector('.selected-filter-remove').addEventListener('click', () => removeSelectedFilter(item.type, item.value));
            list.appendChild(el);
        });
        container.innerHTML = '';
        container.appendChild(list);
    }

    function removeSelectedFilter(kind, value) {
        if (kind === 'name') {
            if (activeNameFilters.has(value)) {
                activeNameFilters.delete(value);
                const btn = document.querySelector(`.texts-filter-btn[data-filter="${CSS.escape(value)}"]`);
                if (btn) btn.classList.remove('active');
            }
        } else if (kind === 'title') {
            if (activeTitleFilters.has(value)) {
                activeTitleFilters.delete(value);
                const btn = document.querySelector(`.texts-filter-btn[data-filter="${CSS.escape(value)}"]`);
                if (btn) btn.classList.remove('active');
            }
        } else if (kind === 'author_title') {
            if (activeAuthorTitlePairs.has(value)) {
                activeAuthorTitlePairs.delete(value);
                const parts = value.split('|||');
                const author = parts[0] || '';
                const title = parts[1] || '';
                const titleBtn = document.querySelector(`.texts-filter-btn[data-filter="${CSS.escape(title)}"][data-author="${CSS.escape(author)}"]`);
                if (titleBtn) titleBtn.classList.remove('active');
            }
        } else if (kind === 'tag') {
            if (activeTagFilters.has(value)) {
                activeTagFilters.delete(value);
                const toggle = document.querySelector(`.tag-hierarchy-toggle[data-tag-name="${CSS.escape(value)}"]`);
                if (toggle) {
                    toggle.classList.remove('selected');
                    toggle.classList.add('unselected');
                }
            }
        }
        updateSelectedFiltersDisplay();
        if (!hasActiveFilters()) {
            handleAllFiltersCleared();
        } else {
            updatePSListWithCombinedFilters();
        }
    }

    // expose for inline handlers if needed
    window.removeSelectedFilter = removeSelectedFilter;

    // Create the sliding panel
    function createSlidingPanel() {
        // Remove existing slider if it exists
        const existingSlider = document.getElementById('tag-hierarchy-slider');
        if (existingSlider) {
            existingSlider.remove();
        }

        // Create slider container (permanently open)
        const slider = document.createElement('div');
        slider.className = 'tag-hierarchy-slider open';
        slider.id = 'tag-hierarchy-slider';

        // Create panel inside slider
        const panel = document.createElement('div');
        panel.className = 'tag-hierarchy-panel';
        panel.id = 'tag-hierarchy-container';

        slider.appendChild(panel);
        document.body.appendChild(slider);

        // Adjust main content for permanently open slider
        adjustMainContent();
    }
    
    
    // Adjust main content layout
    function adjustMainContent() {
        const contentMain = document.getElementById('content-main');
        const content = document.getElementById('content');
        
        // Use content-main if available, otherwise use content
        const mainElement = contentMain || content;
        if (mainElement) {
            mainElement.classList.add('content-main-with-slider');
            mainElement.classList.remove('content-main-without-slider');
        }
    }
    
    // Load tag hierarchy from server
    function loadTagHierarchy() {
        const container = document.getElementById('tag-hierarchy-container');
        if (!container) return;
        
        // Show loading state
        container.innerHTML = '<div class="tag-hierarchy-loading">Loading tag hierarchy...</div>';
        
        // Load tag hierarchy from server with cache-busting
        fetch('/admin/core/ps/get-tag-hierarchy/?t=' + Date.now())
            .then(response => {
                // Check if response is a redirect (authentication issue)
                if (response.redirected || response.status === 302) {
                    throw new Error('Authentication required. Please log in.');
                }

                // Check if response is OK
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }

                // Check if response is JSON
                const contentType = response.headers.get('content-type');
                if (!contentType || !contentType.includes('application/json')) {
                    throw new Error('Response is not JSON. Authentication may be required.');
                }

                return response.json();
            })
            .then(data => {
                if (data.hierarchy && data.hierarchy.length > 0) {
                    renderTagHierarchy(data.hierarchy);
                    bindTagHierarchyEvents();
                } else {
                    // Even if no tag hierarchy, we still need to create the texts filter section
                    renderTagHierarchy([]);
                    container.innerHTML = '<div class="tag-hierarchy-loading">No tags found in hierarchy</div>';
                }
            })
            .catch(error => {
                if (error.message.includes('Authentication') || error.message.includes('302')) {
                    container.innerHTML = '<div class="tag-hierarchy-loading">Please log in to load tag hierarchy</div>';
                } else {
                    container.innerHTML = '<div class="tag-hierarchy-loading">Error loading tag hierarchy</div>';
                }
            });
    }
    
    // Move existing filter buttons into the slider
    function moveFilterButtonsToSlider() {
        const container = document.getElementById('tag-hierarchy-container');
        if (!container) return;
        
        // Ensure selected filters section exists
        ensureSelectedFiltersSection();

        // Create Favorites section first
        const favoritesSection = document.createElement('div');
        favoritesSection.className = 'texts-filter-section';
        favoritesSection.innerHTML = `
            <div class="filter-section-header">
                <h3>Favorites</h3>
                <span class="toggle-icon">▶</span>
            </div>
            <div class="favorites-content" style="display: none;">
                <!-- Custom buttons will be added here later -->
            </div>
        `;
        // Make entire Favorites header clickable
        try {
            const favHeader = favoritesSection.querySelector('.filter-section-header');
            if (favHeader) {
                favHeader.addEventListener('click', function(e) {
                    e.preventDefault();
                    e.stopPropagation();
                    toggleFavoritesContent();
                });
            }
        } catch (e) {}

        // Create legacy hierarchical Texts section ONLY if enabled
        if (window.textsHierarchyEnabled !== false) {
            const textsFilterSection = document.createElement('div');
            textsFilterSection.className = 'texts-filter-section';
            textsFilterSection.innerHTML = `
                <div class="filter-section-header">
                    <h3>Texts</h3>
                    <div style="display: flex; align-items: center; gap: 5px; margin-top: 8px;">
                        <input type="text" id="texts-search-input" placeholder="Search texts..." style="padding: 4px 8px; border: 1px solid #ccc; border-radius: 3px; font-size: 12px; width: 150px;">
                        <button id="clear-texts-search-btn" style="display: none; background: #6c757d; border: 1px solid #5a6268; color: white; padding: 4px 8px; border-radius: 3px; font-size: 12px; cursor: pointer;">Clear</button>
                    </div>
                </div>
                <div class="texts-filter-hierarchy">
                    <div class="texts-hierarchy-item">
                        <button class="texts-hierarchy-toggle" data-group="greek">
                            <div class="texts-hierarchy-left-half" style="background-color: #8B4513;"></div>
                            <div class="texts-hierarchy-right-half">
                                <span class="toggle-icon">▶</span>
                                <span class="texts-group-name">Greek</span>
                            </div>
                        </button>
                        <div class="texts-hierarchy-children">
                            <!-- Dynamic content will be loaded here -->
                        </div>
                    </div>
                    <div class="texts-hierarchy-item">
                        <button class="texts-hierarchy-toggle" data-group="latin">
                            <div class="texts-hierarchy-left-half" style="background-color: #4169E1;"></div>
                            <div class="texts-hierarchy-right-half">
                                <span class="toggle-icon">▶</span>
                                <span class="texts-group-name">Latin</span>
                            </div>
                        </button>
                        <div class="texts-hierarchy-children">
                            <!-- Dynamic content will be loaded here -->
                        </div>
                    </div>
                    <div class="texts-hierarchy-item">
                        <button class="texts-hierarchy-toggle" data-group="arabic">
                            <div class="texts-hierarchy-left-half" style="background-color: #228B22;"></div>
                            <div class="texts-hierarchy-right-half">
                                <span class="toggle-icon">▶</span>
                                <span class="texts-group-name">Arabic</span>
                            </div>
                        </button>
                        <div class="texts-hierarchy-children">
                            <!-- Dynamic content will be loaded here -->
                        </div>
                    </div>
                    <div class="texts-hierarchy-item">
                        <button class="texts-hierarchy-toggle" data-group="chinese">
                            <div class="texts-hierarchy-left-half" style="background-color: #DC143C;"></div>
                            <div class="texts-hierarchy-right-half">
                                <span class="toggle-icon">▶</span>
                                <span class="texts-group-name">Chinese</span>
                            </div>
                        </button>
                        <div class="texts-hierarchy-children">
                            <!-- Dynamic content will be loaded here -->
                        </div>
                    </div>
                    <div class="texts-hierarchy-item">
                        <button class="texts-hierarchy-toggle" data-group="persian">
                            <div class="texts-hierarchy-left-half" style="background-color: #FF8C00;"></div>
                            <div class="texts-hierarchy-right-half">
                                <span class="toggle-icon">▶</span>
                                <span class="texts-group-name">Persian</span>
                            </div>
                        </button>
                        <div class="texts-hierarchy-children">
                            <!-- Dynamic content will be loaded here -->
                        </div>
                    </div>
                    <div class="texts-hierarchy-item">
                        <button class="texts-hierarchy-toggle" data-group="sanskrit">
                            <div class="texts-hierarchy-left-half" style="background-color: #9932CC;"></div>
                            <div class="texts-hierarchy-right-half">
                                <span class="toggle-icon">▶</span>
                                <span class="texts-group-name">Sanskrit</span>
                            </div>
                        </button>
                        <div class="texts-hierarchy-children">
                            <!-- Dynamic content will be loaded here -->
                        </div>
                    </div>
                </div>
            `;
            
            // Insert texts filter section after the selected filters section
            const selectedFiltersSection = document.getElementById('selected-filters-section');
            if (selectedFiltersSection) {
                container.insertBefore(textsFilterSection, selectedFiltersSection.nextSibling);
            } else {
                container.insertBefore(textsFilterSection, container.firstChild);
            }
            
            // Bind texts filter button events
            bindTextsFilterEvents();
            
            // Bind texts hierarchy toggle events
            bindTextsHierarchyEvents();
        }
        
        // Remove the original filter panel from the page
        const originalFilterPanel = document.querySelector('.custom-filter-panel');
        if (originalFilterPanel) {
            originalFilterPanel.remove();
        }
        
        // Adjust content margin since we removed the fixed filter panel
        const contentMain = document.getElementById('content-main');
        if (contentMain) {
            // Check if we're on QU or Tag admin pages and set appropriate margin
            const body = document.body;
            if (body.classList.contains('app-core') && 
                (body.classList.contains('model-qu') || body.classList.contains('model-tag'))) {
                contentMain.style.marginTop = '40px';
            } else {
                contentMain.style.marginTop = '20px';
            }
        }
    }
    
    // Bind texts filter button events
    function bindTextsFilterEvents() {
        const textsFilterButtons = document.querySelectorAll('.texts-filter-btn');
        
        textsFilterButtons.forEach(button => {
            button.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();
                
                const filterValue = this.getAttribute('data-filter');
                const authorValue = this.getAttribute('data-author');
                
                // If this is a title under an author, toggle as an author-title pair
                if (authorValue) {
                    const pairKey = `${authorValue}|||${filterValue}`;
                    if (activeAuthorTitlePairs.has(pairKey)) {
                        activeAuthorTitlePairs.delete(pairKey);
                        this.classList.remove('active');
                    } else {
                        activeAuthorTitlePairs.add(pairKey);
                        this.classList.add('active');
                    }
                } else {
                    // Otherwise, treat as a standalone title filter
                    if (activeTitleFilters.has(filterValue)) {
                        activeTitleFilters.delete(filterValue);
                        this.classList.remove('active');
                    } else {
                        activeTitleFilters.add(filterValue);
                        this.classList.add('active');
                    }
                }

                // Keep Selected Filters UI in sync with button toggles
                updateSelectedFiltersDisplay();
                
                // Check if all filters are cleared first
                if (!hasActiveFilters()) {
                    handleAllFiltersCleared();
                } else {
                    // Update the PS list with combined filters
                    updatePSListWithCombinedFilters();
                }
                updateSelectedFiltersDisplay();
            });
        });
    }
    
    // Bind texts hierarchy toggle events
    function bindTextsHierarchyEvents() {
        const textsToggles = document.querySelectorAll('.texts-hierarchy-toggle');
        
        textsToggles.forEach(toggle => {
            toggle.addEventListener('click', function(e) {
                e.preventDefault();
                e.stopPropagation();
                
                const groupName = this.getAttribute('data-group');
                const children = this.parentElement.querySelector('.texts-hierarchy-children');
                const toggleIcon = this.querySelector('.toggle-icon');
                
                // Check if this is a language button (top level)
                const isLanguageButton = ['greek', 'latin', 'arabic', 'chinese', 'persian', 'sanskrit'].includes(groupName);
                
                if (isLanguageButton) {
                    // Language button click - only expand/collapse, do NOT select as a filter
                    if (children && toggleIcon) {
                        const isExpanded = children.classList.contains('expanded');
                        if (isExpanded) {
                            children.classList.remove('expanded');
                            this.classList.remove('expanded');
                        } else {
                            children.classList.add('expanded');
                            this.classList.add('expanded');
                        }
                    }
                } else if (children && toggleIcon) {
                    // Author button click - just expand/collapse
                    const isExpanded = children.classList.contains('expanded');
                    
                    if (isExpanded) {
                        children.classList.remove('expanded');
                        this.classList.remove('expanded');
                    } else {
                        children.classList.add('expanded');
                        this.classList.add('expanded');
                    }
                }
            });
        });
    }
    
    // Load texts hierarchy from backend
    function loadTextsHierarchy() {
        // Check if texts hierarchy is disabled
        if (window.textsHierarchyEnabled === false) {
            return; // feature disabled
        }
        // If server preloaded hierarchy, use it immediately
        try {
            if (window.preloadedTextsHierarchy && Array.isArray(window.preloadedTextsHierarchy) && window.preloadedTextsHierarchy.length > 0) {
                renderTextsHierarchy(window.preloadedTextsHierarchy);
                return;
            }
        } catch (e) {}
        // For now, skip the slow fetch and use empty structure to avoid NetworkError
        // The server should preload this data, but if not available, show empty language buttons
        if (window.textsHierarchyEnabled !== false) {
            // Using fallback empty texts hierarchy to avoid slow fetch
        }
        const fallbackHierarchy = [
            {'name': 'Greek', 'count': 0, 'authors': []},
            {'name': 'Latin', 'count': 0, 'authors': []},
            {'name': 'Arabic', 'count': 0, 'authors': []},
            {'name': 'Chinese', 'count': 0, 'authors': []},
            {'name': 'Persian', 'count': 0, 'authors': []},
            {'name': 'Sanskrit', 'count': 0, 'authors': []}
        ];
        renderTextsHierarchy(fallbackHierarchy);
    }

    // Render the texts hierarchy
    function renderTextsHierarchy(hierarchy) {
        const textsFilterSection = document.querySelector('.texts-filter-section');
        if (!textsFilterSection) {
            console.error('Texts filter section not found');
            return;
        }

        const hierarchyContainer = textsFilterSection.querySelector('.texts-filter-hierarchy');
        if (!hierarchyContainer) {
            if (window.textsHierarchyEnabled !== false) {
                console.error('Texts hierarchy container not found');
            }
            return;
        }

        // Update existing language buttons with counts and populate their children
        const languageButtons = hierarchyContainer.querySelectorAll('.texts-hierarchy-toggle');
        languageButtons.forEach(button => {
            const groupName = button.getAttribute('data-group');
            const groupNameSpan = button.querySelector('.texts-group-name');
            const childrenContainer = button.parentElement.querySelector('.texts-hierarchy-children');
            
            if (!groupNameSpan || !childrenContainer) {
                return;
            }
            
            // Find matching language data
            const langData = hierarchy.find(lang => lang.name.toLowerCase() === groupName);
            
            if (langData) {
                
                // Clear existing children
                childrenContainer.innerHTML = '';
                
                // Add authors and titles
                langData.authors.forEach(authorData => {
                    const authorToggle = document.createElement('button');
                    authorToggle.className = 'texts-hierarchy-toggle';
                    authorToggle.setAttribute('data-group', `${langData.name.toLowerCase()}-${authorData.name.toLowerCase()}`);
                    
                    // Get color for this language
                    const colors = {
                        'greek': '#8B4513',
                        'latin': '#4169E1',
                        'arabic': '#228B22',
                        'chinese': '#DC143C',
                        'persian': '#FF8C00',
                        'sanskrit': '#9932CC'
                    };
                    const color = colors[groupName] || '#666666';
                    
                    authorToggle.innerHTML = `
                        <div class="texts-hierarchy-left-half" style="background-color: ${color}; opacity: 0.7;"></div>
                        <div class="texts-hierarchy-right-half">
                            <span class="toggle-icon">▶</span>
                            <span class="texts-group-name">${authorData.name}</span>
                        </div>
                    `;
                    
                    const authorChildrenContainer = document.createElement('div');
                    authorChildrenContainer.className = 'texts-hierarchy-children';
                    
                    // Add titles as filter buttons with author pairing
                    authorData.titles.forEach(titleData => {
                        const titleButton = document.createElement('button');
                        titleButton.className = 'texts-filter-btn';
                        titleButton.setAttribute('data-filter', titleData.name);
                        titleButton.setAttribute('data-author', authorData.name);
                        titleButton.textContent = titleData.name;
                        authorChildrenContainer.appendChild(titleButton);
                    });
                    
                    const authorItem = document.createElement('div');
                    authorItem.className = 'texts-hierarchy-item';
                    authorItem.appendChild(authorToggle);
                    authorItem.appendChild(authorChildrenContainer);
                    childrenContainer.appendChild(authorItem);
                });
            }
        });

        // Bind events for the new hierarchy
        bindTextsFilterEvents();
        bindTextsHierarchyEvents();
        
        // Initialize text search functionality after a short delay to ensure DOM is ready
        setTimeout(() => {
            initializeTextSearch();
        }, 100);
    }

    // Render the tag hierarchy
    function renderTagHierarchy(hierarchy) {
        // Always create the texts filter section, regardless of tag hierarchy
        ensureSelectedFiltersSection();

        // Create Favorites section first
        const favoritesSection = document.createElement('div');
        favoritesSection.className = 'favorites-filter-section';
        favoritesSection.innerHTML = `
            <div class="filter-section-header">
                <h3>Favorites</h3>
                <span class="toggle-icon" onclick="toggleFavoritesContent()">▶</span>
            </div>
            <div class="favorites-content" style="display: none;">
                <!-- Custom buttons will be added here later -->
            </div>
        `;

        // Create Date Range Filter section
        const sortSection = document.createElement('div');
        sortSection.className = 'sort-filter-section';
        sortSection.innerHTML = `
            <div class="filter-section-header" onclick="toggleDateRangeSection()">
                <h3>Date Range</h3>
                <span class="toggle-icon" id="date-range-toggle">▼</span>
            </div>
            <div class="date-range-content" id="date-range-content" style="display: none;">
                <div class="date-range-inputs">
                    <div class="date-input-group">
                        <label for="date-from">From:</label>
                        <select id="date-from" class="date-select">
                            <option value="">Any</option>
                            <option value="8 B.C.">8 B.C.</option>
                            <option value="7 B.C.">7 B.C.</option>
                            <option value="6 B.C.">6 B.C.</option>
                            <option value="5 B.C.">5 B.C.</option>
                            <option value="4 B.C.">4 B.C.</option>
                            <option value="3 B.C.">3 B.C.</option>
                            <option value="2 B.C.">2 B.C.</option>
                            <option value="1 B.C.">1 B.C.</option>
                            <option value="A.D. 1">A.D. 1</option>
                            <option value="A.D. 2">A.D. 2</option>
                            <option value="A.D. 3">A.D. 3</option>
                            <option value="A.D. 4">A.D. 4</option>
                            <option value="A.D. 5">A.D. 5</option>
                            <option value="A.D. 6">A.D. 6</option>
                            <option value="A.D. 7">A.D. 7</option>
                            <option value="A.D. 8">A.D. 8</option>
                            <option value="A.D. 9">A.D. 9</option>
                            <option value="A.D. 10">A.D. 10</option>
                        </select>
                    </div>
                    <div class="date-input-group">
                        <label for="date-to">To:</label>
                        <select id="date-to" class="date-select">
                            <option value="">Any</option>
                            <option value="8 B.C.">8 B.C.</option>
                            <option value="7 B.C.">7 B.C.</option>
                            <option value="6 B.C.">6 B.C.</option>
                            <option value="5 B.C.">5 B.C.</option>
                            <option value="4 B.C.">4 B.C.</option>
                            <option value="3 B.C.">3 B.C.</option>
                            <option value="2 B.C.">2 B.C.</option>
                            <option value="1 B.C.">1 B.C.</option>
                            <option value="A.D. 1">A.D. 1</option>
                            <option value="A.D. 2">A.D. 2</option>
                            <option value="A.D. 3">A.D. 3</option>
                            <option value="A.D. 4">A.D. 4</option>
                            <option value="A.D. 5">A.D. 5</option>
                            <option value="A.D. 6">A.D. 6</option>
                            <option value="A.D. 7">A.D. 7</option>
                            <option value="A.D. 8">A.D. 8</option>
                            <option value="A.D. 9">A.D. 9</option>
                            <option value="A.D. 10">A.D. 10</option>
                        </select>
                    </div>
                </div>
                <div class="date-range-actions">
                    <button id="apply-date-range" class="date-range-btn">Apply</button>
                    <button id="clear-date-range" class="date-range-btn secondary">Clear</button>
                </div>
            </div>
        `;

        // Create texts filter section with search interface
        const textsFilterSection = document.createElement('div');
        textsFilterSection.className = 'texts-filter-section';
        textsFilterSection.innerHTML = `
            <div class="filter-section-header">
                <h3>Text Search</h3>
                <span class="toggle-icon">▶</span>
            </div>
            <div class="search-controls" style="display: none;">
                <div class="search-inputs">
                    <input type="text" id="author-search" placeholder="Search authors..." class="search-input" />
                    <input type="text" id="title-search" placeholder="Search titles..." class="search-input" />
                    <button id="search-btn" class="search-button">Search</button>
                </div>
            </div>
            <div id="search-results" class="search-results" style="display: none;"></div>
        `;
        // Make entire Text Search header clickable
        try {
            const textHeader = textsFilterSection.querySelector('.filter-section-header');
            if (textHeader) {
                textHeader.addEventListener('click', function(e) {
                    e.preventDefault();
                    e.stopPropagation();
                    toggleTextSearchContent();
                });
            }
        } catch (e) {}

        // Add both sections to the container
        const container = document.getElementById('tag-hierarchy-container');
        if (container) {
            // Clear loading indicator first
            const loadingIndicator = container.querySelector('.tag-hierarchy-loading');
            if (loadingIndicator) {
                loadingIndicator.remove();
            }
            
            // Don't clear existing content - preserve the Selected Filters section
            // Only clear if we need to rebuild everything
            const existingSelectedFilters = document.getElementById('selected-filters-section');
            if (!existingSelectedFilters) {
                container.innerHTML = ''; // Only clear if no selected filters section exists
            } else {
                // Remove only the favorites and texts sections, keep selected filters
                const existingFavorites = container.querySelector('.favorites-filter-section');
                const existingTexts = container.querySelector('.texts-filter-section');
                if (existingFavorites) existingFavorites.remove();
                if (existingTexts) existingTexts.remove();
            }
            
            // Insert sections in correct order: Selected Filters (already exists), then Favorites, then Sort, then Texts
            const selectedFiltersSection = document.getElementById('selected-filters-section');
            if (selectedFiltersSection) {
                // Insert Favorites after Selected Filters
                container.insertBefore(favoritesSection, selectedFiltersSection.nextSibling);
                // Insert Sort after Favorites
                container.insertBefore(sortSection, favoritesSection.nextSibling);
                // Insert Texts after Sort
                container.insertBefore(textsFilterSection, sortSection.nextSibling);
            } else {
                // Fallback if no selected filters section
                container.appendChild(favoritesSection);
                container.appendChild(sortSection);
                container.appendChild(textsFilterSection);
            }
        }

        // Bind events for the new sections
        bindTextsFilterEvents();
        bindTextsHierarchyEvents();
        bindDateRangeEvents();
        bindTextsSearchEvents();

        // Initialize date range states from URL parameters after elements are created
        if (typeof initializeDateRangeStates === 'function') {
            initializeDateRangeStates();
        }

        // Load texts hierarchy dynamically with a small delay to ensure DOM is ready
        if (window.textsHierarchyEnabled !== false) {
            setTimeout(() => {
                loadTextsHierarchy();
            }, 500);
        }

        // If no tag hierarchy, just return
        if (!hierarchy || hierarchy.length === 0) {
            return;
        }

        // Create tag hierarchy content
        const header = document.createElement('div');
        header.className = 'tag-hierarchy-header';
        header.innerHTML = `
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px; width: 100%;">
                <div class="header-left" style="display:flex; align-items:center; gap:8px;">
                    <h3>Tags</h3>
                </div>
                <div class="header-right" style="display:flex; align-items:center; gap:8px;">
                    <div class="toggle-hit-area" role="button" tabindex="0" title="Toggle tags" aria-label="Toggle tags">
                        <span class="toggle-icon">▶</span>
                    </div>
                </div>
            </div>
        `;
        // Bind robust click/keyboard handlers to the toggle hit area AND entire header (excluding inputs/buttons)
        setTimeout(() => {
            try {
                const hitEl = header.querySelector('.toggle-hit-area');
                if (hitEl) {
                    const handler = (e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        toggleTagHierarchyContent();
                    };
                    hitEl.addEventListener('click', handler);
                    // Delegate clicks on the inner icon up to the hit area
                    const icon = hitEl.querySelector('.toggle-icon');
                    if (icon) {
                        icon.addEventListener('click', handler);
                    }
                    hitEl.addEventListener('keydown', (e) => {
                        if (e.key === 'Enter' || e.key === ' ') handler(e);
                    });
                }
                // Make entire tag header clickable
                const headerRow = header.querySelector('div');
                if (headerRow) {
                    headerRow.addEventListener('click', function(e) {
                        e.preventDefault();
                        e.stopPropagation();
                        toggleTagHierarchyContent();
                    });
                }
            } catch (e) {
                // no-op
            }
        }, 0);

        const content = document.createElement('div');
        content.className = 'tag-hierarchy-content';
        content.style.display = 'none'; // Start collapsed
        
        // Add search input at the top of the content
        const searchContainer = document.createElement('div');
        searchContainer.className = 'tag-search-container';
        searchContainer.style.cssText = 'padding: 10px; border-bottom: 1px solid #e0e0e0; background: #f8f9fa;';
        searchContainer.innerHTML = `
            <div style="display: flex; align-items: center; gap: 8px;">
                <input type="text" id="tag-search-input" placeholder="Search tags..." style="flex: 1; padding: 6px 8px; border: 1px solid #ccc; border-radius: 4px;">
                <button id="clear-tag-search-btn" style="padding: 6px 12px; background: #6c757d; color: white; border: none; border-radius: 4px; cursor: pointer; display: none;">Clear</button>
            </div>
        `;
        content.appendChild(searchContainer);
        
        try {
            let createdCount = 0;
            
            hierarchy.forEach((item, index) => {
                const hierarchyItem = createHierarchyItem(item, '');
                content.appendChild(hierarchyItem);
                createdCount++;
            });
        } catch (error) {
            console.error('Error creating hierarchy items:', error);
        }
        
        if (container) {
            try {
                container.appendChild(header);
                container.appendChild(content);
                
                // Apply restored states to texts filter buttons
                applyRestoredTextsFilterStates();
                
                // Bind texts filter button events after rendering
                bindTextsFilterEvents();
                
                // Bind texts hierarchy toggle events
                bindTextsHierarchyEvents();
                
                // Bind texts search functionality
                bindTextsSearchEvents();
                
                // Bind tag search functionality
                bindTagSearchEvents();
                
                // Apply restored states to tag hierarchy buttons
                applyRestoredTagFilterStates();
                // Update selected filters box
                updateSelectedFiltersDisplay();
                
            } catch (error) {
                console.error('Error appending to container:', error);
            }
        }
    }
    function createHierarchyItem(item, parentPath = '') {
        
        const div = document.createElement('div');
        div.className = 'tag-hierarchy-item';
        
        const toggle = document.createElement('button');
        // Check if this tag should be selected based on restored state
        const isSelected = activeTagFilters.has(item.name);
        toggle.className = isSelected ? 'tag-hierarchy-toggle selected' : 'tag-hierarchy-toggle unselected';
        toggle.setAttribute('data-tag-name', item.name);
        toggle.setAttribute('data-tag-id', item.id);
        toggle.setAttribute('data-tag-rgb', item.rgb || '#666666');
        
        // Create left half (tag color)
        const leftHalf = document.createElement('div');
        leftHalf.className = 'tag-hierarchy-left-half';
        const rgbColor = item.rgb || '#666666';
        leftHalf.style.backgroundColor = rgbColor;
        
        // Create right half (dynamic state)
        const rightHalf = document.createElement('div');
        rightHalf.className = 'tag-hierarchy-right-half';
        
        const toggleIcon = document.createElement('span');
        toggleIcon.className = 'toggle-icon';
        toggleIcon.textContent = item.children && item.children.length > 0 ? '▶' : '';
        
        // Toggle icon click handler will be set up in bindTagHierarchyEvents
        
        // Create middle section for tag name (clickable area)
        const middleSection = document.createElement('div');
        middleSection.className = 'tag-hierarchy-middle-section';
        
        const tagName = document.createElement('span');
        tagName.className = 'tag-name';
        tagName.textContent = item.name;
        
        middleSection.appendChild(tagName);
        
        // Middle section click handler will be set up in bindTagHierarchyEvents
        
        // Create add to favorites button
        const addToFavoritesBtn = document.createElement('button');
        addToFavoritesBtn.className = 'tag-hierarchy-add-favorite';
        addToFavoritesBtn.innerHTML = '+';
        addToFavoritesBtn.title = 'Add to favorites';
        // Build hierarchy path
        const currentPath = parentPath ? `${parentPath} > ${item.name}` : item.name;
        
        addToFavoritesBtn.onclick = (e) => {
            e.stopPropagation(); // Prevent triggering the toggle
            addTagToFavorites(item.name, item.code, currentPath);
        };
        
        rightHalf.appendChild(toggleIcon);
        rightHalf.appendChild(middleSection);
        rightHalf.appendChild(addToFavoritesBtn);
        
        toggle.appendChild(leftHalf);
        toggle.appendChild(rightHalf);
        
        div.appendChild(toggle);
        
        // Add children if they exist
        if (item.children && item.children.length > 0) {
            const childrenContainer = document.createElement('div');
            childrenContainer.className = 'tag-hierarchy-children';
            // Remove inline style - let CSS handle the display
            
            item.children.forEach(child => {
                const childItem = createHierarchyItem(child, currentPath);
                childrenContainer.appendChild(childItem);
            });
            
            div.appendChild(childrenContainer);
        }
        
        return div;
    }
    
    // Bind texts search functionality
    function bindTextsSearchEvents() {
        const searchInput = document.getElementById('texts-search-input');
        const clearBtn = document.getElementById('clear-texts-search-btn');
        
        if (!searchInput || !clearBtn) {
            return;
        }
        
        searchInput.addEventListener('input', function() {
            const query = this.value.toLowerCase().trim();
            const clearBtn = document.getElementById('clear-texts-search-btn');
            
            if (query) {
                clearBtn.style.display = 'inline-block';
                filterTextsHierarchy(query);
            } else {
                clearBtn.style.display = 'none';
                clearTextsSearch();
            }
        });
        
        clearBtn.addEventListener('click', function() {
            searchInput.value = '';
            this.style.display = 'none';
            clearTextsSearch();
        });
    }
    
    // Filter texts hierarchy based on search query (matches languages, authors, and titles)
    function filterTextsHierarchy(query) {
        const rootContainer = document.querySelector('.texts-filter-hierarchy');
        if (!rootContainer) return;

        const rootItems = rootContainer.querySelectorAll(':scope > .texts-hierarchy-item');

        const filterItem = (item) => {
            const nameEl = item.querySelector(':scope > .texts-hierarchy-toggle .texts-group-name');
            const childrenContainer = item.querySelector(':scope > .texts-hierarchy-children');

            const selfMatch = !!(nameEl && nameEl.textContent.toLowerCase().includes(query));
            let childMatch = false;

            if (childrenContainer) {
                const childItems = childrenContainer.querySelectorAll(':scope > .texts-hierarchy-item');
                childItems.forEach(child => {
                    const visible = filterItem(child);
                    if (visible) childMatch = true;
                });

                // Also check title buttons under this author
                const titleButtons = childrenContainer.querySelectorAll(':scope > .texts-filter-btn');
                titleButtons.forEach(btn => {
                    const titleText = (btn.textContent || '').toLowerCase();
                    const matches = titleText.includes(query);
                    btn.style.display = matches || !query ? 'inline-block' : 'none';
                    if (matches) childMatch = true;
                });

                const toggle = item.querySelector(':scope > .texts-hierarchy-toggle');
                if (childMatch) {
                    childrenContainer.classList.add('expanded');
                    if (toggle) toggle.classList.add('expanded');
                } else {
                    if (!selfMatch) {
                        childrenContainer.classList.remove('expanded');
                        if (toggle) toggle.classList.remove('expanded');
                    }
                }
            }

            const visible = selfMatch || childMatch;
            item.style.display = visible ? 'block' : 'none';
            return visible;
        };

        rootItems.forEach(item => filterItem(item));
    }
    
    // Clear texts search
    function clearTextsSearch() {
        const hierarchyItems = document.querySelectorAll('.texts-hierarchy-item');
        hierarchyItems.forEach(item => {
            item.style.display = 'block';
        });
        // Keep expansion state as-is; do not force collapse/expand here
    }

    // Bind tag search functionality
    function bindTagSearchEvents() {
        const searchInput = document.getElementById('tag-search-input');
        const clearButton = document.getElementById('clear-tag-search-btn');
        if (!searchInput) return;
        
        let searchTimeout;
        
        searchInput.addEventListener('input', function(e) {
            clearTimeout(searchTimeout);
            const searchTerm = e.target.value.toLowerCase().trim();
            
            // Show/hide clear button
            if (clearButton) {
                clearButton.style.display = searchTerm ? 'block' : 'none';
            }
            
            // Debounce the search to avoid too many DOM operations
            searchTimeout = setTimeout(() => {
                filterTagHierarchy(searchTerm);
            }, 300);
        });
        
        // Clear search on escape key
        searchInput.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') {
                clearSearch();
            }
        });
        
        // Clear button functionality
        if (clearButton) {
            clearButton.addEventListener('click', clearSearch);
        }
    }
    
    // Clear search function
    function clearSearch() {
        const searchInput = document.getElementById('tag-search-input');
        const clearButton = document.getElementById('clear-tag-search-btn');
        
        if (searchInput) {
            searchInput.value = '';
            searchInput.focus();
        }
        
        if (clearButton) {
            clearButton.style.display = 'none';
        }
        
        filterTagHierarchy('');
    }
    
    // Filter tag hierarchy based on search term
    function filterTagHierarchy(searchTerm) {
        const tagItems = document.querySelectorAll('.tag-hierarchy-item');
        
        tagItems.forEach(item => {
            const toggle = item.querySelector('.tag-hierarchy-toggle');
            const tagName = toggle.getAttribute('data-tag-name').toLowerCase();
            const children = item.querySelector('.tag-hierarchy-children');
            
            let shouldShow = false;
            
            if (searchTerm === '') {
                // Show all items when search is empty
                shouldShow = true;
            } else if (tagName.includes(searchTerm)) {
                // Show item if tag name matches search
                shouldShow = true;
            } else if (children) {
                // Check if any children match the search
                const childItems = children.querySelectorAll('.tag-hierarchy-item');
                let hasMatchingChild = false;
                
                childItems.forEach(childItem => {
                    const childToggle = childItem.querySelector('.tag-hierarchy-toggle');
                    const childTagName = childToggle.getAttribute('data-tag-name').toLowerCase();
                    
                    if (childTagName.includes(searchTerm)) {
                        hasMatchingChild = true;
                        // Show child item
                        childItem.style.display = 'block';
                        // Expand parent to show matching child
                        children.classList.add('expanded');
                        const parentToggle = item.querySelector('.tag-hierarchy-toggle');
                        parentToggle.classList.add('expanded');
                    } else {
                        childItem.style.display = 'none';
                    }
                });
                
                if (hasMatchingChild) {
                    shouldShow = true;
                }
            }
            
            // Show/hide the item
            item.style.display = shouldShow ? 'block' : 'none';
            
            // Highlight matching text if search term is not empty
            if (searchTerm !== '' && shouldShow) {
                highlightSearchTerm(toggle, searchTerm);
            } else {
                removeHighlight(toggle);
            }
        });
        
        // Update search results count
        updateSearchResultsCount(searchTerm);
    }
    
    // Highlight search term in tag names
    function highlightSearchTerm(toggle, searchTerm) {
        const tagNameElement = toggle.querySelector('.tag-name');
        if (!tagNameElement) return;
        
        const originalText = tagNameElement.getAttribute('data-original-text') || tagNameElement.textContent;
        tagNameElement.setAttribute('data-original-text', originalText);
        
        const regex = new RegExp(`(${searchTerm})`, 'gi');
        const highlightedText = originalText.replace(regex, '<mark style="background-color: #ffeb3b; padding: 1px 2px; border-radius: 2px;">$1</mark>');
        tagNameElement.innerHTML = highlightedText;
    }
    
    // Remove highlight from tag names
    function removeHighlight(toggle) {
        const tagNameElement = toggle.querySelector('.tag-name');
        if (!tagNameElement) return;
        
        const originalText = tagNameElement.getAttribute('data-original-text');
        if (originalText) {
            tagNameElement.textContent = originalText;
            tagNameElement.removeAttribute('data-original-text');
        }
    }
    
    // Update search results count
    function updateSearchResultsCount(searchTerm) {
        const visibleItems = document.querySelectorAll('.tag-hierarchy-item[style*="display: block"]').length;
        const totalItems = document.querySelectorAll('.tag-hierarchy-item').length;
        
        const searchInput = document.getElementById('tag-search-input');
        if (!searchInput) return;
        
        if (searchTerm !== '') {
            // Add results count to placeholder
            searchInput.placeholder = `Search tags... (${visibleItems} of ${totalItems})`;
        } else {
            // Reset placeholder
            searchInput.placeholder = 'Search tags...';
        }
    }
    
    // Bind events to the tag hierarchy
    function bindTagHierarchyEvents() {
        const toggles = document.querySelectorAll('.tag-hierarchy-toggle');
        
        toggles.forEach(toggle => {
            // Don't clone and replace - just bind events to existing elements
            const tagName = toggle.getAttribute('data-tag-name');
            const children = toggle.parentElement.querySelector('.tag-hierarchy-children');
            
            // Bind toggle icon click for expand/collapse
            const toggleIcon = toggle.querySelector('.toggle-icon');
            if (toggleIcon && children) {
                // Remove any existing event listeners
                toggleIcon.onclick = null;
                toggleIcon.onclick = (e) => {
                    e.stopPropagation();
                    const isExpanded = toggle.classList.contains('expanded');
                    
                    if (isExpanded) {
                        children.style.display = 'none';
                        toggle.classList.remove('expanded');
                    } else {
                        children.style.display = 'block';
                        toggle.classList.add('expanded');
                    }
                };
            }
            
            // Bind middle section click for tag selection
            const middleSection = toggle.querySelector('.tag-hierarchy-middle-section');
            if (middleSection) {
                // Remove any existing event listeners
                middleSection.onclick = null;
                middleSection.onclick = (e) => {
                    e.stopPropagation();
                    // console.log('Middle section clicked for:', tagName);
                    toggleTagFilter(tagName);
                };
            }
            
            // The + button already has its own onclick handler set in createHierarchyItem
        });
    }
    
    // Toggle tag filter
    function toggleTagFilter(tagName) {
        // console.log('🔄 toggleTagFilter called for:', tagName);
        const toggle = document.querySelector(`[data-tag-name="${tagName}"]`);

        if (!toggle) {
            console.error('Toggle element not found for tag:', tagName);
            return;
        }
        
        if (activeTagFilters.has(tagName)) {
            // Remove from active filters
            activeTagFilters.delete(tagName);
            toggle.classList.remove('selected');
            toggle.classList.add('unselected');
        } else {
            // Check if we're approaching the limit (max 20 filters to prevent timeouts)
            if (activeTagFilters.size >= 20) {
                alert('Too many filters selected. Please deselect some filters before adding new ones.');
                return;
            }
            
            // Add to active filters
            activeTagFilters.add(tagName);
            toggle.classList.add('selected');
            toggle.classList.remove('unselected');
        }
        
        // Check if all filters are cleared first
        if (!hasActiveFilters()) {
            handleAllFiltersCleared();
        } else {
            // Update the PS list when tag filters change
            updatePSListWithCombinedFilters();
        }
        updateSelectedFiltersDisplay();
    }
    
    // Update PS list with combined filters (texts + tags)
    function updatePSListWithCombinedFilters() {
        // console.log('🎯 updatePSListWithCombinedFilters called!');
        // Prevent duplicate requests during pagination
        if (window.paginationInProgress) {
            return;
        }
        
        // Declare timeoutId at the beginning
        let timeoutId;
        
        // Show loading indicator in the HTMX container only
        const htmxContainer = document.getElementById('htmx-results-container');
        if (htmxContainer) {
            htmxContainer.innerHTML = '<div style="text-align: center; padding: 20px;"><p>Loading...</p></div>';
            htmxContainer.style.display = 'block';
        } else {
            console.error('Target element #htmx-results-container not found');
            return;
        }
        
        // Hide main results when filtering
        const mainResults = document.getElementById('main-results-container');
        if (mainResults) {
            mainResults.style.display = 'none';
        }
        
        // Removed timeout warning - user doesn't want to see these messages
        
        
        // Get filter data first
        const activeTextsButtons = Array.from(document.querySelectorAll('.texts-filter-btn.active'));
        const tagFiltersArray = Array.from(activeTagFilters);
        
        
        // Choose endpoint based on filter types
        const hasTagFilters = tagFiltersArray.length > 0;
        const hasTextFilters = activeNameFilters.size > 0 || activeTitleFilters.size > 0;
        
        let baseUrl;
        // Use unified tag-aware endpoint for both texts and tags
        // Fix URL construction to avoid double hxfilter-with-tags
        if (window.hxfilterWithTagsUrl) {
            baseUrl = window.hxfilterWithTagsUrl;
        } else if (window.hxfilterUrl) {
            baseUrl = window.hxfilterUrl;
        } else {
            const currentPath = window.location.pathname;
            if (currentPath.includes('/hxfilter-with-tags')) {
                // Already on hxfilter-with-tags page, use current path
                baseUrl = currentPath.replace(/\/$/, '');
            } else {
                // Not on hxfilter-with-tags page, add the endpoint
                baseUrl = currentPath.replace(/\/$/, '') + '/hxfilter-with-tags/';
            }
        }
        const params = new URLSearchParams();
        
        // Add page size parameter
        const pageSizeSelect = document.querySelector('.page-size-select, .htmx-page-size-select');
        if (pageSizeSelect) {
            params.append('_list_per_page', pageSizeSelect.value);
        }
        
        // Add name filters (language filters) - limit to prevent timeouts
        const maxNameFilters = 10;
        Array.from(activeNameFilters).slice(0, maxNameFilters).forEach(filterValue => {
            params.append('name_filter', filterValue);
        });
        
        // Add author-title pairs first (if any)
        const authorTitlePairsArray = (typeof activeAuthorTitlePairs !== 'undefined') ? Array.from(activeAuthorTitlePairs) : [];
        authorTitlePairsArray.forEach(pairKey => {
            params.append('author_title_pair', pairKey);
            // Don't add individual filters to avoid duplication issues
            // The backend will handle the filtering using the pair information
        });
        
        // Add standalone title filters only if no pairs exist - limit to prevent timeouts
        if (authorTitlePairsArray.length === 0) {
            const maxTitleFilters = 10;
            Array.from(activeTitleFilters).slice(0, maxTitleFilters).forEach(filterValue => {
                params.append('title_filter', filterValue);
            });
        }
        
        // Removed filter limit warnings - user doesn't want to see these messages
        
        // Add tag filters (limit to prevent timeouts)
        tagFiltersArray.slice(0, 15).forEach(tagName => {
            params.append('tag_filter', tagName);
        });
        
        // Add page parameter - reset to first page when filters change
        params.append('p', '1');

        // Add date filter parameters from stored state
        if (currentDateFrom) {
            params.append('date_from', currentDateFrom);
        }
        if (currentDateTo) {
            params.append('date_to', currentDateTo);
        }
        
        const url = baseUrl + '?' + params.toString();
        
        // Ensure HTMX container exists
        ensureHTMXContainer();
        
        // Get the HTMX container
        const finalHtmxContainer = document.getElementById('htmx-results-container');
        
        if (finalHtmxContainer) {
            finalHtmxContainer.style.display = 'block';
            document.body.classList.add('filters-active');
        }
        
        // Use HTMX to update the result list
        if (typeof htmx !== 'undefined' && htmx.ajax) {
                // Double-check that target element exists before making request
            const targetElement = document.getElementById('htmx-results-container');
            if (!targetElement) {
                console.error('❌ Target element #htmx-results-container not found before HTMX request');
                clearTimeout(timeoutId);
                return;
            }
            const startTime = Date.now();
            try {
                // Update the browser URL to reflect the new parameters and preserve history
                const urlObj = new URL(url, window.location.origin);
                window.history.pushState({}, '', urlObj.toString());
                
                // Show loading popup before starting request
                if (typeof showLoadingPopup === 'function') {
                    showLoadingPopup();
                }

                // Use HTMX ajax to update results
                htmx.ajax('GET', url, {
                    target: '#htmx-results-container',
                    swap: 'innerHTML'
                });

                // Note: HTMX events are handled globally

                // Fallback timeout clearer - force hide loading popup if HTMX events don't fire
                setTimeout(function() {
                    clearTimeout(timeoutId);
                    // Also hide popup as fallback
                    if (typeof hideLoadingPopup === 'function') {
                        hideLoadingPopup();
                    } else {
                        console.warn('hideLoadingPopup function not found');
                    }
                }, 10000); // Clear after 10 seconds as fallback (reduced from 15)
            } catch (error) {
                console.error('HTMX request failed:', error);
                const htmxContainer = document.getElementById('htmx-results-container');
                if (htmxContainer) {
                    htmxContainer.innerHTML = '<div style="text-align: center; padding: 20px; color: red;"><p>Error: ' + error.message + '</p><p>Please try again.</p></div>';
                }
                clearTimeout(timeoutId);
        }
        
        // Note: handleAllFiltersCleared is now called before this function when filters are cleared
    }
}
    
    // Update PS list with timeout protection (deprecated - use updatePSListWithCombinedFilters instead)
    function updatePSListWithTimeout() {
        console.warn('updatePSListWithTimeout is deprecated - using updatePSListWithCombinedFilters instead');
        updatePSListWithCombinedFilters();
    }
    
    // Helper function to get CSRF token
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
    
    // Update the PS list with current filters
    function updatePSList() {
        // Set flag to prevent conflicts with main filter button handler
        window.filterButtonChangeInProgress = true;
        
        // Ensure HTMX container exists before making requests
        ensureHTMXContainer();
        
        // Get filter data first
        const activeNameButtons = Array.from(document.querySelectorAll('.texts-filter-btn.active'));
        const tagFiltersArray = Array.from(activeTagFilters);
        
        // Choose endpoint based on filter types
        const hasTagFilters = tagFiltersArray.length > 0;
        const hasTextFilters = activeNameButtons.length > 0;
        
        let baseUrl;
        // Use unified tag-aware endpoint for both texts and tags
        // Fix URL construction to avoid double hxfilter-with-tags
        if (window.hxfilterWithTagsUrl) {
            baseUrl = window.hxfilterWithTagsUrl;
        } else if (window.hxfilterUrl) {
            baseUrl = window.hxfilterUrl;
        } else {
            const currentPath = window.location.pathname;
            if (currentPath.includes('/hxfilter-with-tags')) {
                // Already on hxfilter-with-tags page, use current path
                baseUrl = currentPath.replace(/\/$/, '');
            } else {
                // Not on hxfilter-with-tags page, add the endpoint
                baseUrl = currentPath.replace(/\/$/, '') + '/hxfilter-with-tags/';
            }
        }
        const params = new URLSearchParams();
        
        // Add page size parameter - check both main and filter paginators
        const pageSizeSelect = document.querySelector('.page-size-select, .htmx-page-size-select');
        if (pageSizeSelect) {
            params.append('_list_per_page', pageSizeSelect.value);
            
            // Sync all page size selectors to maintain consistency
            const allPageSizeSelects = document.querySelectorAll('.page-size-select');
            allPageSizeSelects.forEach(select => {
                if (select !== pageSizeSelect) {
                    select.value = pageSizeSelect.value;
                }
            });
        }
        
        // Add name filters from existing filter buttons (limit to prevent timeouts)
        const maxNameFilters = 10;
        activeNameButtons.slice(0, maxNameFilters).forEach(button => {
            params.append('name_filter', button.getAttribute('data-filter'));
        });
        
        // Removed filter limit warnings - user doesn't want to see these messages
        
        // Add tag filters (limit to prevent timeouts)
        tagFiltersArray.slice(0, 15).forEach(tagName => { // Limit to 15 filters
            params.append('tag_filter', tagName);
        });
        
        // Add page parameter - reset to first page when filters change
        params.append('p', '1');
        
        const url = baseUrl + '?' + params.toString();
        
        // Get the HTMX container
        const htmxContainer = document.getElementById('htmx-results-container');
        if (!htmxContainer) {
            // Try to create the container if it doesn't exist
            const resultListParent = document.getElementById('result-list');
            if (resultListParent) {
                const newContainer = document.createElement('div');
                newContainer.id = 'htmx-results-container';
                newContainer.className = 'changelist-form-container';
                newContainer.style.display = 'block';
                resultListParent.insertBefore(newContainer, resultListParent.firstChild);
            } else {
                window.location.href = url;
                return;
            }
        }
        
        // Get the container again in case it was just created
        const finalHtmxContainer = document.getElementById('htmx-results-container');
        
        // Hide the main results when filtering
        const mainResults = document.getElementById('main-results-container');
        if (mainResults) {
            mainResults.style.display = 'none';
        }
        
        // Ensure the HTMX container is visible and exists
        if (finalHtmxContainer) {
            finalHtmxContainer.style.display = 'block';
            
            // Ensure filter-paginator is visible when filters are active
            document.body.classList.add('filters-active');
        } else {
            alert('Error: Could not create results container. Please refresh the page.');
            return;
        }
        
        // Use HTMX to update the result list with better error handling
        if (window.htmx) {
            try {
                // Ensure target element exists before making request
                const targetElement = document.getElementById('htmx-results-container');
                if (!targetElement) {
                    console.error('Target element #htmx-results-container not found, falling back to page redirect');
                    window.location.href = url;
                    return;
                }
                
                // Update the browser URL to reflect the new parameters and preserve history
                const urlObj = new URL(url, window.location.origin);
                window.history.pushState({}, '', urlObj.toString());
                
                htmx.ajax('GET', url, {
                    target: '#htmx-results-container',
                    swap: 'innerHTML',
                    timeout: 10000, // 10 second timeout
                    headers: {
                        'HX-Request': 'true',
                        'HX-Target': 'htmx-results-container',
                        'X-CSRFToken': getCookie('csrftoken'),
                        'Accept': 'text/html, application/xhtml+xml, application/xml;q=0.9, */*;q=0.8'
                    },
                    timeout: 10000, // 10 second timeout
                    withCredentials: true,
                    beforeRequest: function(xhr) {
                        // Ensure cookies are sent with the request
                        xhr.withCredentials = true;
                    },
                    afterRequest: function(xhr) {
                        if (xhr.status === 302) {
                            console.error('Authentication required, redirecting to login');
                            window.location.href = '/admin/login/?next=' + encodeURIComponent(window.location.pathname + window.location.search);
                        } else if (xhr.status >= 400) {
                            console.error('HTMX request failed with status:', xhr.status);
                            // Show error in the container
                            const htmxContainer = document.getElementById('htmx-results-container');
                            if (htmxContainer) {
                                htmxContainer.innerHTML = `<div style=\"text-align: center; padding: 20px; color: red;\">\n                                    <p>Error: Request failed with status ${xhr.status}</p>\n                                    <p>Please try again with fewer filters.</p>\n                                </div>`;
                            }
                        }
                        
                        // Clear flag to allow other handlers to work
                        window.filterButtonChangeInProgress = false;
                    }
                });
            } catch (error) {
                console.error('HTMX request failed:', error);
                // Show error in the container
                const htmxContainer = document.getElementById('htmx-results-container');
                if (htmxContainer) {
                    htmxContainer.innerHTML = `<div style=\"text-align: center; padding: 20px; color: red;\">\n                        <p>Error: ${error.message}</p>\n                        <p>Please try again.</p>\n                    </div>`;
                }
                
                // Clear flag to allow other handlers to work
                window.filterButtonChangeInProgress = false;
            }
        } else {
            window.location.href = url;
        }
        
        // Note: Error handling is now done globally in the event listeners at the bottom of the file
    }
    
    // Update the PS list when existing filter buttons change
    function updateFromExistingFilters() {
        // Always update when source filters change, regardless of tag filter state
        updatePSList();
    }
    
    // Function to restore main results when no filters are active
    function restoreMainResults() {
        const htmxContainer = document.getElementById('htmx-results-container');
        const mainResults = document.getElementById('main-results-container');
        
        if (htmxContainer && mainResults) {
            htmxContainer.style.display = 'none';
            mainResults.style.display = 'block';
        }
        
        // Also remove the filters-active class from body
        document.body.classList.remove('filters-active');
        
        // Re-initialize toggles for main results
        setTimeout(() => {
            if (window.initializeToggles) {
                window.initializeToggles();
            }
        }, 100);
    }
    
    // Function to check if any filters are active
    function hasActiveFilters() {
        const activeNameFilters = window.activeNameFilters && window.activeNameFilters.size > 0;
        const activeTitleFilters = window.activeTitleFilters && window.activeTitleFilters.size > 0;
        const activeTagFilters = window.activeTagFilters && window.activeTagFilters.size > 0;
        const activePairs = window.activeAuthorTitlePairs && window.activeAuthorTitlePairs.size > 0;
        return activeNameFilters || activeTitleFilters || activeTagFilters || activePairs;
    }
    
    // Function to handle when all filters are cleared
    function handleAllFiltersCleared() {
        if (!hasActiveFilters()) {
            // Check if we're currently on a filtered page
            const currentUrl = new URL(window.location.href);
            const hasFilterParams = currentUrl.searchParams.has('name_filter') || 
                                   currentUrl.searchParams.has('tag_filter') ||
                                   currentUrl.pathname.includes('/hxfilter');
            
            if (hasFilterParams) {
                // Instead of redirecting to main PS admin page, stay on hxfilter-with-tags page
                // but clear the filter parameters and show all results
                const hxfilterUrl = new URL('/admin/core/ps/hxfilter-with-tags/', window.location.origin);
                
                // Preserve page size if set, default to 25 if not set
                const currentPageSize = currentUrl.searchParams.get('_list_per_page') || '25';
                hxfilterUrl.searchParams.set('_list_per_page', currentPageSize);
                
                // Update browser URL without redirecting and preserve history
                window.history.pushState({}, '', hxfilterUrl.toString());
                
                // Trigger HTMX request to show all results
                if (typeof htmx !== 'undefined' && htmx.ajax) {
                    const targetElement = document.getElementById('htmx-results-container');
                    if (targetElement) {
                        htmx.ajax('GET', hxfilterUrl.toString(), {
                            target: '#htmx-results-container',
                            swap: 'innerHTML',
                            headers: {
                                'HX-Request': 'true',
                                'HX-Target': 'htmx-results-container'
                            }
                        });
                    }
                }
            } else {
                // Just restore main results if we're already on the main page
                restoreMainResults();
                // Remove filters-active class from body
                document.body.classList.remove('filters-active');
            }
        }
    }
    
    // Initialize when DOM is ready
    document.addEventListener('DOMContentLoaded', function() {
        initializeTagHierarchyFilterOnPage();
    });
    
    // Also initialize immediately if DOM is already loaded
    if (document.readyState === 'loading') {
        // Document is still loading, wait for DOMContentLoaded
    } else {
        // Document is already loaded, initialize immediately
        initializeTagHierarchyFilterOnPage();
    }
    
    // Function to initialize tag hierarchy filter on page load
    window.initializeTagHierarchyFilterOnPage = function() {
        // Prevent double initialization
        if (window.tagHierarchyInitialized) {
            return;
        }
        window.tagHierarchyInitialized = true;
        
        // Check if page is in Quirks Mode
        if (document.compatMode === 'BackCompat') {
            console.warn('Page is in Quirks Mode. This may cause layout issues.');
            // Add a class to body for CSS fallbacks
            document.body.classList.add('quirks-mode');
        }
        
        // Ensure HTMX container exists
        ensureHTMXContainer();
        
        // Reset initialization state for fresh start
        initialized = false;
        
        // Initialize the tag hierarchy filter
        initTagHierarchyFilter();
        
        // Monitor existing filter button changes
        monitorExistingFilters();

        // Bind delegated header clicks once
        bindDelegatedHeaderClicks();
        
        // Initialize date range states
        setTimeout(() => {
            initializeDateRangeStates();
        }, 100);
    }
    
    // Also check for Quirks Mode immediately when script loads
    if (document.readyState === 'loading') {
        // Document is still loading, wait for DOMContentLoaded
    } else {
        // Document is already loaded, check immediately
        if (document.compatMode === 'BackCompat') {
            console.warn('Page is in Quirks Mode (immediate check). This may cause layout issues.');
            document.body.classList.add('quirks-mode');
        }
    }
    
    // Check for DOCTYPE and warn if missing
    function checkDoctype() {
        const doctype = document.doctype;
        if (!doctype) {
            console.warn('No DOCTYPE found. This may cause Quirks Mode.');
        }
    }
    
    // Check DOCTYPE when script loads
    checkDoctype();
    
    // Function to ensure HTMX container exists
    function ensureHTMXContainer() {
        const htmxContainer = document.getElementById('htmx-results-container');
        const resultListParent = document.getElementById('result-list');
        
        if (!htmxContainer) {
            if (resultListParent) {
                const newContainer = document.createElement('div');
                newContainer.id = 'htmx-results-container';
                newContainer.className = 'changelist-form-container';
                newContainer.style.display = 'none';
                resultListParent.insertBefore(newContainer, resultListParent.firstChild);
            } else {
                console.warn('result-list parent not found, cannot create htmx-results-container');
            }
        }
    }
    
    // Monitor existing filter button changes (now handled by unified filtering)
    function monitorExistingFilters() {
        // This function is no longer needed as we have unified filtering
        // The filter buttons are now inside the slider and handled directly
    }

    // Delegated click handling so entire headers toggle their sections
    function bindDelegatedHeaderClicks() {
        const container = document.getElementById('tag-hierarchy-container') || document.body;
        if (!container || container._delegatedHeaderClicksBound) return;
        container._delegatedHeaderClicksBound = true;

        container.addEventListener('click', function(e) {
            try {
                // Safety check: ensure e.target is a valid DOM element with closest method
                if (!e.target || typeof e.target.closest !== 'function') {
                    console.warn('Event target is not a valid DOM element:', e.target);
                    return;
                }

                // Check if click is inside tag hierarchy content (where search input is now located)
                const inTagHierarchyContent = e.target.closest('.tag-hierarchy-content');
                if (inTagHierarchyContent) {
                    const inSearchControl = e.target.closest('input, textarea, select, button, .search-input, #tag-search-input, #clear-tag-search-btn');
                    if (inSearchControl) {
                        return;
                    }
                }

                const favoritesHeader = e.target.closest('.favorites-filter-section .filter-section-header');
                if (favoritesHeader) {
                    e.preventDefault();
                    e.stopPropagation();
                    toggleFavoritesContent();
                    return;
                }

                const textHeader = e.target.closest('.texts-filter-section .filter-section-header');
                if (textHeader) {
                    e.preventDefault();
                    e.stopPropagation();
                    toggleTextSearchContent();
                    return;
                }

                const tagHeader = e.target.closest('.tag-hierarchy-header');
                if (tagHeader) {
                    e.preventDefault();
                    e.stopPropagation();
                    toggleTagHierarchyContent();
                    return;
                }
            } catch (err) {
                // no-op
            }
        });
    }
    
    // Note: goToFilterPage is defined in change_list.html and should be used for pagination
    
    // Re-initialize after HTMX updates
    document.addEventListener('htmx:afterSwap', function(event) {
        if (event.target && event.target.id === 'htmx-results-container') {
            setTimeout(() => {
                try {
                    bindTagHierarchyEvents();
                    
                                         // Re-initialize paginator functionality
                     if (window.bindHTMXPageSizeSelectors) {
                         window.bindHTMXPageSizeSelectors();
                     }
                     if (window.initializePageSizeSync) {
                         window.initializePageSizeSync();
                     }
                     
                     // Set up paginator links with current URL parameters
                     if (window.setupPaginatorLinks) {
                         window.setupPaginatorLinks();
                     }
                     
                     // Set up page size selector with correct endpoint
                     if (window.setupPageSizeSelector) {
                         window.setupPageSizeSelector();
                     }
                     
                     // Manually bind page size selector events for filter paginator
                     const filterPageSizeSelects = document.querySelectorAll('.filter-paginator .page-size-select');
                     filterPageSizeSelects.forEach(select => {
                         select.addEventListener('change', function() {
                             // The HTMX attributes should handle this automatically
                         });
                     });
                    
                    // Ensure filter-paginator is visible
                    if (hasActiveFilters()) {
                        document.body.classList.add('filters-active');
                    }
                } catch (error) {
                    console.error('Error re-binding tag hierarchy events:', error);
                }
            }, 100);
        }
    });
    
    // HTMX event listeners (quiet operation)

    // Handle HTMX errors gracefully
    document.addEventListener('htmx:responseError', function(event) {
        console.error('HTMX response error:', event.detail);
        if (event.detail.xhr && event.detail.xhr.status === 302) {
            console.error('Authentication required, redirecting to login');
            window.location.href = '/admin/login/?next=' + encodeURIComponent(window.location.pathname + window.location.search);
        } else {
            console.error('HTMX response error occurred');
            // Show error in container if possible
            const htmxContainer = document.getElementById('htmx-results-container');
            if (htmxContainer) {
                htmxContainer.innerHTML = `<div style="text-align: center; padding: 20px; color: red;">
                    <p>Request failed. Please try again with fewer filters.</p>
                    <button onclick="window.location.reload()">Reload Page</button>
                </div>`;
            } else {
                alert('Request failed. Please try again with fewer filters.');
                window.location.reload();
            }
        }
    });
    
    document.addEventListener('htmx:sendError', function(event) {
        console.error('HTMX send error:', event.detail);
        // Show error in container if possible
        const htmxContainer = document.getElementById('htmx-results-container');
        if (htmxContainer) {
            htmxContainer.innerHTML = `<div style="text-align: center; padding: 20px; color: red;">
                <p>Network error. Please check your connection and try again.</p>
                <button onclick="window.location.reload()">Reload Page</button>
            </div>`;
        } else {
            alert('Network error. Please check your connection and try again.');
        }
    });
    
    // Global HTMX error handler to catch any other HTMX-related errors
    document.addEventListener('htmx:swapError', function(event) {
        console.error('HTMX swap error:', event.detail);
        // Show error in container if possible
        const htmxContainer = document.getElementById('htmx-results-container');
        if (htmxContainer) {
            htmxContainer.innerHTML = `<div style="text-align: center; padding: 20px; color: red;">
                <p>Content update failed. Please try again.</p>
                <button onclick="window.location.reload()">Reload Page</button>
            </div>`;
        }
    });
    
    // Make functions and variables globally available
    window.initTagHierarchyFilter = initTagHierarchyFilter;
    window.toggleTagFilter = toggleTagFilter;
    window.updatePSList = updatePSList;
    window.activeTagFilters = activeTagFilters;
    window.activeNameFilters = activeNameFilters;
    window.activeTitleFilters = activeTitleFilters;
    window.activeAuthorTitlePairs = activeAuthorTitlePairs;
    window.monitorExistingFilters = monitorExistingFilters;
    
    // Function to manually setup pagination links with current filter state
    function setupPaginationLinksFromJS() {
        // Silent operation - removed debug logging

        // Check what HTML is in the container
        const resultsContainer = document.querySelector('#htmx-results-container');
        if (resultsContainer) {
            const html = resultsContainer.innerHTML;
            // Removed debug logging
        }

        // First try to find pagination links within filter-paginator
        let links = [];
        const paginator = document.querySelector('.filter-paginator');
        if (paginator) {
            links = paginator.querySelectorAll('.paginator-link');
        } else {
            // Fallback: look for pagination links anywhere in the results container
            if (resultsContainer) {
                links = resultsContainer.querySelectorAll('.paginator-link');
            } else {
                links = document.querySelectorAll('.paginator-link');
            }
        }

        if (links.length === 0) {
            // Try again with a delay in case content is still loading (silent retry)
            setTimeout(() => {
                setupPaginationLinksFromJS();
            }, 500);
            return;
        }

        links.forEach((link, index) => {
            const pageNum = link.getAttribute('data-page');
            if (!pageNum) {
                return;
            }

            // Build URL with current active filters
            const baseUrl = window.location.pathname.replace(/\/$/, '');
            const url = new URL(baseUrl, window.location.origin);

            // Set page number
            url.searchParams.set('p', pageNum);

            // Add current active filters
            if (window.activeTagFilters && window.activeTagFilters.size > 0) {
                Array.from(window.activeTagFilters).forEach(tag => {
                    url.searchParams.append('tag_filter', tag);
                });
            }

            if (window.activeNameFilters && window.activeNameFilters.size > 0) {
                Array.from(window.activeNameFilters).forEach(name => {
                    url.searchParams.append('name_filter', name);
                });
            }

            if (window.activeTitleFilters && window.activeTitleFilters.size > 0) {
                Array.from(window.activeTitleFilters).forEach(title => {
                    url.searchParams.append('title_filter', title);
                });
            }

            if (window.activeAuthorTitlePairs && window.activeAuthorTitlePairs.size > 0) {
                Array.from(window.activeAuthorTitlePairs).forEach(pair => {
                    url.searchParams.append('author_title_pair', pair);
                });
            }

            link.href = url.toString();
            link.setAttribute('hx-get', url.toString());
            link.setAttribute('hx-target', '#htmx-results-container');
            link.setAttribute('hx-swap', 'innerHTML');
            link.setAttribute('hx-push-url', 'true');
        });
    }

    // Make it globally available
    window.setupPaginationLinksFromJS = setupPaginationLinksFromJS;

    // Filter pagination function - globally available for both change_list.html and hxfilter_page.html
    window.goToFilterPage = function(pageNum) {
        // This function is used by filter pagination

        // Set flag to prevent duplicate requests
        window.paginationInProgress = true;

        // Build URL reliably using active filter variables (same as pagination link setup)
        const baseUrl = window.location.pathname.replace(/\/$/, '');
        const currentUrl = new URL(baseUrl, window.location.origin);

        // Set page number
        currentUrl.searchParams.set('p', pageNum);

        // Add current active filters (same logic as setupPaginationLinksFromJS)
        if (window.activeTagFilters && window.activeTagFilters.size > 0) {
            Array.from(window.activeTagFilters).forEach(tag => {
                currentUrl.searchParams.append('tag_filter', tag);
            });
        }

        if (window.activeNameFilters && window.activeNameFilters.size > 0) {
            Array.from(window.activeNameFilters).forEach(name => {
                currentUrl.searchParams.append('name_filter', name);
            });
        }

        if (window.activeTitleFilters && window.activeTitleFilters.size > 0) {
            Array.from(window.activeTitleFilters).forEach(title => {
                currentUrl.searchParams.append('title_filter', title);
            });
        }

        if (window.activeAuthorTitlePairs && window.activeAuthorTitlePairs.size > 0) {
            Array.from(window.activeAuthorTitlePairs).forEach(pair => {
                currentUrl.searchParams.append('author_title_pair', pair);
            });
        }

        // console.log(`goToFilterPage building URL for page ${pageNum}: ${currentUrl.toString()}`);
        // console.log('goToFilterPage active filters:', {
        //     tags: window.activeTagFilters ? Array.from(window.activeTagFilters) : [],
        //     pairs: window.activeAuthorTitlePairs ? Array.from(window.activeAuthorTitlePairs) : []
        // });

        // Update the browser URL and preserve history
        window.history.pushState({}, '', currentUrl.toString());
        
        // Show loading popup for pagination
        if (typeof showLoadingPopup === 'function') {
            showLoadingPopup();
        }

        // Trigger request to update results
        const container = document.getElementById('htmx-results-container');
        if (container) {
            fetch(currentUrl.toString(), {
                method: 'GET',
                headers: {
                    'HX-Request': 'true',
                    'HX-Target': 'htmx-results-container',
                    'X-CSRFToken': getCookie('csrftoken'),
                    'Accept': 'text/html, application/xhtml+xml, application/xml;q=0.9, */*;q=0.8'
                },
                credentials: 'same-origin'
            }).then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }
                return response.text();
            }).then(html => {
                container.innerHTML = html;
                // Re-initialize functionality after content swap
                if (typeof initializeAllFunctionality === 'function') {
                    setTimeout(initializeAllFunctionality, 10);
                }

                // Also directly initialize hyperlink hover for pagination
                setTimeout(() => {
                    if (typeof initializeHyperlinkHover === 'function') {
                        initializeHyperlinkHover();
                    }
                }, 20);
                // Hide loading popup
                if (typeof hideLoadingPopup === 'function') {
                    setTimeout(() => hideLoadingPopup(), 500);
                }
                window.paginationInProgress = false;
            }).catch((error) => {
                console.error('Error during pagination:', error);
                // Hide loading popup on error
                if (typeof hideLoadingPopup === 'function') {
                    setTimeout(() => hideLoadingPopup(), 2000);
                }
                window.paginationInProgress = false;
            });
        } else {
            // Fallback to regular page navigation if container not found
            window.location.href = currentUrl.toString();
        }
        
        // Fallback to clear pagination flag after 5 seconds
        setTimeout(() => {
            if (window.paginationInProgress) {
                window.paginationInProgress = false;
            }
        }, 5000);
    };
    
    // Page size change function - handles HTMX page size selector changes
    window.goToPageSizeChange = function(newPageSize) {
        // Validate page size against known good values
        const validSizes = [5, 10, 25, 50, 100, 250, 500];
        const validatedPageSize = validSizes.includes(parseInt(newPageSize)) ? newPageSize : '25';

        if (validatedPageSize !== newPageSize) {
            console.warn(`Page size ${newPageSize} normalized to ${validatedPageSize}`);
        }

        // Start with the current URL to preserve all existing parameters
        const currentUrl = new URL(window.location.href);

        // Update the page size with validated value
        currentUrl.searchParams.set('_list_per_page', validatedPageSize);

        // Reset to page 1 when changing page size
        currentUrl.searchParams.set('p', '1');

        // Update the browser URL and preserve history
        window.history.pushState({}, '', currentUrl.toString());

        // Add retry logic with exponential backoff
        const attemptRequest = (attempt = 1) => {
            const container = document.getElementById('htmx-results-container');
            if (container && typeof htmx !== 'undefined') {
                htmx.ajax('GET', currentUrl.toString(), {
                    target: '#htmx-results-container',
                    swap: 'innerHTML',
                    timeout: 15000, // 15 second timeout
                    error: function(err, xhr) {
                        console.error(`Page size change failed (attempt ${attempt}):`, err);
                        if (xhr) {
                            console.error(`HTTP status: ${xhr.status}, response:`, xhr.responseText);
                        }
                        if (attempt <= 3) {
                            setTimeout(() => attemptRequest(attempt + 1), 1000 * attempt);
                        } else {
                            console.error('Page size change failed after 3 attempts, falling back to full reload');
                            // Show user-friendly error message
                            const container = document.getElementById('htmx-results-container');
                            if (container) {
                                container.innerHTML = '<div style="color: red; padding: 20px;">Error loading results. <a href="' + currentUrl.toString() + '">Click here to reload the page</a>.</div>';
                            }
                            // Fallback to full page reload after a delay
                            setTimeout(() => {
                                window.location.href = currentUrl.toString();
                            }, 2000);
                        }
                    }
                });
            } else {
                // Fallback to regular page navigation if HTMX is not available
                window.location.href = currentUrl.toString();
            }
        };

        attemptRequest();
    };
    
    // Bind page size selector change events using event delegation
    function bindPageSizeSelectors() {
        // Remove any existing delegation to avoid duplicates
        document.removeEventListener('change', handlePageSizeChange);

        // Add event delegation for page size selectors
        document.addEventListener('change', handlePageSizeChange);
    }

    // Event handler for page size changes
    function handlePageSizeChange(e) {
        const target = e.target;
        if (target.name === '_list_per_page' && target.tagName === 'SELECT') {
            e.preventDefault();
            const newPageSize = target.value;
            window.goToPageSizeChange(newPageSize);
        }
    }
    
    // Make bindPageSizeSelectors globally available
    window.bindPageSizeSelectors = bindPageSizeSelectors;
    
    // Bind page size selectors on page load
    document.addEventListener('DOMContentLoaded', bindPageSizeSelectors);
    
    // Re-bind after HTMX updates
    document.addEventListener('htmx:afterSwap', function(event) {
        if (event.target && event.target.id === 'htmx-results-container') {
            // Re-bind page size selectors after content update
            setTimeout(bindPageSizeSelectors, 100);
            // Re-setup paginator links to preserve filter parameters using JavaScript
            setTimeout(() => {
                // console.log('HTMX afterSwap: Setting up pagination links from JavaScript');
                if (window.setupPaginationLinksFromJS) {
                    window.setupPaginationLinksFromJS();
                } else {
                    console.error('setupPaginationLinksFromJS function not available');
                }

                // Also try the template function as fallback
                setTimeout(() => {
                    if (window.setupPaginatorLinks) {
                        // console.log('Also running template setupPaginatorLinks as fallback');
                        window.setupPaginatorLinks();
                    }
                }, 50);
            }, 150);
        }
    });
    
    // Initialize text search functionality
    function initializeTextSearch() {
        const authorSearch = document.getElementById('author-search');
        const titleSearch = document.getElementById('title-search');
        const searchBtn = document.getElementById('search-btn');
        const searchResults = document.getElementById('search-results');
        const favoritesContent = document.querySelector('.favorites-content');

        if (!authorSearch || !titleSearch || !searchBtn || !searchResults || !favoritesContent) {
            return; // Elements not found, skip initialization
        }

        // Load favorites from localStorage
        function loadFavorites() {
            const favoritesContent = document.querySelector('.favorites-content');
            if (!favoritesContent) {
                return;
            }
            
            // Show loading state
            favoritesContent.innerHTML = '<div class="search-loading">Loading favorites...</div>';
            
            // Load favorites from server
            fetch('/admin/favorites/', {
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            })
                .then(response => {
                    if (!response.ok) {
                        throw new Error(`HTTP error! status: ${response.status}`);
                    }
                    return response.json();
                })
                .then(data => {
                    if (data.success) {
                        const textFavorites = data.text_favorites || [];
                        const tagFavorites = data.tag_favorites || [];
                        
                        if (textFavorites.length === 0 && tagFavorites.length === 0) {
                            favoritesContent.innerHTML = '<div class="help-text">No favorites yet. Search and add author-title pairs or tags to favorites.</div>';
                            return;
                        }
                        
                        favoritesContent.innerHTML = '';
                        
                        // Add Texts section
                        if (textFavorites.length > 0) {
                            const textsSection = document.createElement('div');
                            textsSection.className = 'favorites-subsection';
                            textsSection.innerHTML = `
                                <div class="subsection-content">
                                    <!-- Text favorites will be added here -->
                                </div>
                            `;
                            favoritesContent.appendChild(textsSection);
                            
                            const textsContent = textsSection.querySelector('.subsection-content');
                            textFavorites.forEach(favorite => {
                                // Clean up display text to remove any count numbers
                                let cleanDisplay = favorite.display;
                                if (cleanDisplay.includes('(') && cleanDisplay.includes(')')) {
                                    cleanDisplay = cleanDisplay.replace(/\s*\(\d+\)\s*$/, '');
                                }
                                
                                // Use the display name from the database instead of constructing it
                                const displayName = favorite.display || favorite.author;
                                
                                const button = document.createElement('button');
                                button.className = 'favorite-button text-favorite';
                                // Handle empty/null/None titles properly
                                const cleanTitle = (favorite.title && !['null', 'None', ''].includes(favorite.title) && favorite.title.trim()) ? favorite.title : '';
                                
                                button.innerHTML = `
                                    <span class="favorite-text">
                                        <span class="favorite-display">${displayName}</span>
                                    </span>
                                    <span class="favorite-remove" onclick="event.stopPropagation(); removeFavorite('${favorite.author}', '${cleanTitle}')">×</span>
                                `;
                                button.onclick = () => applyFavoriteFilter(favorite.author, cleanTitle);
                                textsContent.appendChild(button);
                            });
                        }
                        
                        // Add Tags section
                        if (tagFavorites.length > 0) {
                            const tagsSection = document.createElement('div');
                            tagsSection.className = 'favorites-subsection';
                            tagsSection.innerHTML = `
                                <div class="subsection-content">
                                    <!-- Tag favorites will be added here -->
                                </div>
                            `;
                            favoritesContent.appendChild(tagsSection);
                            
                            const tagsContent = tagsSection.querySelector('.subsection-content');
                            tagFavorites.forEach(favorite => {
                                const button = document.createElement('button');
                                button.className = 'favorite-button tag-favorite';
                                button.innerHTML = `
                                    <span class="favorite-text">${favorite.display}</span>
                                    <span class="favorite-remove" onclick="event.stopPropagation(); removeTagFavorite('${favorite.tag_code}')">×</span>
                                `;
                                button.onclick = () => applyTagFavoriteFilter(favorite.tag_name, favorite.tag_hierarchy_path);
                                tagsContent.appendChild(button);
                            });
                        }
                    } else {
                        favoritesContent.innerHTML = '<div class="error-text">Error loading favorites.</div>';
                    }
                })
                .catch(error => {
                    console.error('Error loading favorites:', error);
                    favoritesContent.innerHTML = '<div class="error-text">Error loading favorites.</div>';
                });
        }

        // Save favorites to localStorage
        function saveFavorites(favorites) {
            localStorage.setItem('text_favorites', JSON.stringify(favorites));
        }

        // Add to favorites
        window.addToFavorites = function(author, title, count) {
            fetch('/admin/favorites/add/', {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken'),
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({ author, title })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    loadFavorites(); // Reload favorites
                } else {
                    console.error('Error adding favorite:', data.error);
                    alert('Error adding favorite: ' + data.error);
                }
            })
            .catch(error => {
                console.error('Error adding favorite:', error);
                alert('Error adding favorite');
            });
        };

        // Remove from favorites
        window.removeFavorite = function(author, title) {
            fetch('/admin/favorites/remove/', {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken'),
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({ author, title })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    loadFavorites(); // Reload favorites
                } else {
                    console.error('Error removing favorite:', data.error);
                    alert('Error removing favorite: ' + data.error);
                }
            })
            .catch(error => {
                console.error('Error removing favorite:', error);
                alert('Error removing favorite');
            });
        };

        // Apply favorite filter
        function applyFavoriteFilter(author, title) {
            // Add to active author-title pairs
            // Handle empty/null/None titles properly
            const cleanTitle = (title && !['null', 'None', ''].includes(title) && title.trim()) ? title : '';
            const pairKey = `${author}|||${cleanTitle}`;
            activeAuthorTitlePairs.add(pairKey);
            
            // Update URL with the pair
            const url = new URL(window.location);
            url.searchParams.delete('author_filter');
            url.searchParams.delete('title_filter');
            url.searchParams.append('author_title_pair', pairKey);
            url.searchParams.delete('p'); // Reset to first page

            // Preserve date parameters
            const currentDateFrom = url.searchParams.get('date_from');
            const currentDateTo = url.searchParams.get('date_to');
            if (currentDateFrom) url.searchParams.set('date_from', currentDateFrom);
            if (currentDateTo) url.searchParams.set('date_to', currentDateTo);
            
            // Update the selected filters display
            updateSelectedFiltersDisplay();
            
            // Use HTMX to update only the results table (no full page reload)
            if (typeof htmx !== 'undefined' && htmx.ajax) {
                const targetElement = document.getElementById('htmx-results-container');
                if (targetElement) {
                    // Update browser URL without reload
                    window.history.pushState({}, '', url.toString());
                    
                    // Show loading indicator
                    targetElement.innerHTML = '<div style="text-align: center; padding: 20px;"><p>Loading...</p></div>';
                    
                    // Make HTMX request for partial update
                    htmx.ajax('GET', url.toString(), {
                        target: '#htmx-results-container',
                        swap: 'innerHTML',
                        timeout: 10000,
                        headers: {
                            'HX-Request': 'true',
                            'HX-Target': 'htmx-results-container',
                            'X-CSRFToken': getCookie('csrftoken'),
                            'Accept': 'text/html, application/xhtml+xml, application/xml;q=0.9, */*;q=0.8'
                        },
                        withCredentials: true
                    });
                } else {
                    // Fallback to full page reload if HTMX container not found
                    window.location.href = url.toString();
                }
            } else {
                // Fallback to full page reload if HTMX not available
                window.location.href = url.toString();
            }
        }

        // Apply tag favorite filter
        function applyTagFavoriteFilter(tagName, tagHierarchyPath) {
            // This function applies the tag filter using the tag name

            // Add to active tag filters
            activeTagFilters.add(tagName);
            
            // Update the tag hierarchy visual state
            const toggle = document.querySelector(`[data-tag-name="${tagName}"]`);
            if (toggle) {
                toggle.classList.add('selected');
                toggle.classList.remove('unselected');
            }
            
            // Update URL with tag filter - APPEND instead of SET to combine with existing filters
            const url = new URL(window.location);
            url.searchParams.append('tag_filter', tagName);
            url.searchParams.delete('p'); // Reset to first page

            // Preserve date parameters
            const currentDateFrom = url.searchParams.get('date_from');
            const currentDateTo = url.searchParams.get('date_to');
            if (currentDateFrom) url.searchParams.set('date_from', currentDateFrom);
            if (currentDateTo) url.searchParams.set('date_to', currentDateTo);
            
            // Update the selected filters display
            updateSelectedFiltersDisplay();
            
            // Update the PS list with the new filter
            updatePSList();
            
            // Use HTMX to update only the results table (no full page reload)
            if (typeof htmx !== 'undefined' && htmx.ajax) {
                const targetElement = document.getElementById('htmx-results-container');
                if (targetElement) {
                    // Update browser URL without reload
                    window.history.pushState({}, '', url.toString());
                    
                    // Show loading indicator
                    targetElement.innerHTML = '<div style="text-align: center; padding: 20px;"><p>Loading...</p></div>';
                    
                    // Make HTMX request for partial update
                    htmx.ajax('GET', url.toString(), {
                        target: '#htmx-results-container',
                        swap: 'innerHTML',
                        timeout: 10000,
                        headers: {
                            'HX-Request': 'true',
                            'HX-Target': 'htmx-results-container',
                            'X-CSRFToken': getCookie('csrftoken'),
                            'Accept': 'text/html, application/xhtml+xml, application/xml;q=0.9, */*;q=0.8'
                        },
                        withCredentials: true
                    });
                } else {
                    // Fallback to full page reload if HTMX container not found
                    window.location.href = url.toString();
                }
            } else {
                // Fallback to full page reload if HTMX not available
                window.location.href = url.toString();
            }
        }

        // Remove tag favorite
        window.removeTagFavorite = function(tagCode) {
            fetch('/admin/favorites/tag/remove/', {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken'),
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({ tag_code: tagCode })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    loadFavorites(); // Reload favorites
                } else {
                    console.error('Error removing tag favorite:', data.error);
                    alert('Error removing tag favorite: ' + data.error);
                }
            })
            .catch(error => {
                console.error('Error removing tag favorite:', error);
                alert('Error removing tag favorite');
            });
        };

        // Add tag to favorites
        window.addTagToFavorites = function(tagName, tagCode, tagHierarchyPath) {
            fetch('/admin/favorites/tag/add/', {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken'),
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({ 
                    tag_name: tagName,
                    tag_code: tagCode,
                    tag_hierarchy_path: tagHierarchyPath
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    loadFavorites(); // Reload favorites
                } else {
                    console.error('Error adding tag favorite:', data.error);
                    alert('Error adding tag favorite: ' + data.error);
                }
            })
            .catch(error => {
                console.error('Error adding tag favorite:', error);
                alert('Error adding tag favorite');
            });
        };

        // Perform search
        function performSearch() {
            const authorQuery = authorSearch.value.trim();
            const titleQuery = titleSearch.value.trim();
            
            if (!authorQuery && !titleQuery) {
                searchResults.innerHTML = '<div class="help-text">Enter author or title to search</div>';
                return;
            }

            searchResults.innerHTML = '<div class="search-loading">Searching...</div>';

            const searchUrl = new URL('/admin/core/ps/search-texts/', window.location.origin);
            if (authorQuery) searchUrl.searchParams.set('author', authorQuery);
            if (titleQuery) searchUrl.searchParams.set('title', titleQuery);
            searchUrl.searchParams.set('limit', '50');

            fetch(searchUrl.toString(), {
                credentials: 'same-origin',
                headers: {
                    'Accept': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.results && data.results.length > 0) {
                    searchResults.innerHTML = '';
                    data.results.forEach(result => {
                        const resultDiv = document.createElement('div');
                        resultDiv.className = 'search-result-item';
                        resultDiv.innerHTML = `
                            <span class="result-text">${result.display}</span>
                            <button class="add-favorite-btn" onclick="addToFavorites('${result.author}', '${result.title}', ${result.count})">
                                Add to Favorites
                            </button>
                        `;
                        searchResults.appendChild(resultDiv);
                    });
                } else {
                    searchResults.innerHTML = '<div class="help-text">No results found</div>';
                }
            })
            .catch(error => {
                console.error('Search error:', error);
                searchResults.innerHTML = '<div class="error-text">Search failed. Please try again.</div>';
            });
        }

        // Bind events
        searchBtn.addEventListener('click', performSearch);
        authorSearch.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') performSearch();
        });
        titleSearch.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') performSearch();
        });

        // Initialize favorites
        loadFavorites();
    }

    window.initializeTextSearch = initializeTextSearch;
    
    // Also try to initialize text search when DOM is ready
    document.addEventListener('DOMContentLoaded', function() {
        setTimeout(() => {
            initializeTextSearch();
        }, 500);
    });
    
    // Try to initialize immediately if DOM is already loaded
    if (document.readyState !== 'loading') {
        setTimeout(() => {
            initializeTextSearch();
        }, 1000);
    }
    
})();

// Global function for toggling favorites content
function toggleFavoritesContent() {
    const favoritesContent = document.querySelector('.favorites-content');
    const toggleIcon = document.querySelector('.filter-section-header .toggle-icon');
    
    if (favoritesContent && toggleIcon) {
        if (favoritesContent.style.display === 'none') {
            favoritesContent.style.display = 'block';
            toggleIcon.textContent = '▼';
        } else {
            favoritesContent.style.display = 'none';
            toggleIcon.textContent = '▶';
        }
    }
}

// Global function for toggling text search content
function toggleTextSearchContent() {
    const searchControls = document.querySelector('.search-controls');
    const searchResults = document.getElementById('search-results');
    const toggleIcon = document.querySelector('.filter-section-header .toggle-icon');
    
    if (searchControls && searchResults && toggleIcon) {
        const isVisible = searchControls.style.display !== 'none';
        if (isVisible) {
            searchControls.style.display = 'none';
            searchResults.style.display = 'none';
            toggleIcon.textContent = '▶';
        } else {
            searchControls.style.display = 'block';
            searchResults.style.display = 'block';
            toggleIcon.textContent = '▼';
        }
    }
}

// Global function for toggling tag hierarchy content
function toggleTagHierarchyContent() {
    const tagHierarchyContent = document.querySelector('.tag-hierarchy-content');
    const toggleIcon = document.querySelector('.tag-hierarchy-header .toggle-icon');
    
    if (tagHierarchyContent && toggleIcon) {
        if (tagHierarchyContent.style.display === 'none') {
            tagHierarchyContent.style.display = 'block';
            toggleIcon.textContent = '▼';
        } else {
            tagHierarchyContent.style.display = 'none';
            toggleIcon.textContent = '▶';
        }
    }
}

// Bind date range events
function bindDateRangeEvents() {
    const applyBtn = document.getElementById('apply-date-range');
    const clearBtn = document.getElementById('clear-date-range');
    const dateFromSelect = document.getElementById('date-from');
    const dateToSelect = document.getElementById('date-to');
    
    if (applyBtn) {
        applyBtn.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();
            handleDateRangeApply();
        });
    }
    
    if (clearBtn) {
        clearBtn.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();
            handleDateRangeClear();
        });
    }
    
    // Do not auto-apply on change; only apply via buttons
    // If needed, we can add lightweight UI feedback here without changing the URL
}

// Handle date range apply
function handleDateRangeApply() {
    // Skip if we're still initializing to prevent unwanted HTMX requests
    if (window.htmxInitializing) {
        return;
    }

    // Prevent concurrent requests
    if (window.htmxRequestInProgress) {
        return;
    }

    const dateFrom = document.getElementById('date-from')?.value || '';
    const dateTo = document.getElementById('date-to')?.value || '';

    // Update global date filter state
    currentDateFrom = dateFrom;
    currentDateTo = dateTo;
    window.currentDateFrom = dateFrom;
    window.currentDateTo = dateTo;

    const urlParams = new URLSearchParams(window.location.search);
    
    // Update URL parameters
    if (dateFrom) {
        urlParams.set('date_from', dateFrom);
    } else {
        urlParams.delete('date_from');
    }
    
    if (dateTo) {
        urlParams.set('date_to', dateTo);
    } else {
        urlParams.delete('date_to');
    }
    
    urlParams.set('p', '1'); // Reset to first page
    
    // Update browser URL
    const newUrl = window.hxfilterWithTagsUrl + '?' + urlParams.toString();
    window.history.pushState({}, '', newUrl);
    
    // Make HTMX request
    if (typeof htmx !== 'undefined' && htmx.ajax) {
        const targetElement = document.getElementById('htmx-results-container');
        if (targetElement) {
            htmx.ajax('GET', newUrl, {
                target: '#htmx-results-container',
                swap: 'innerHTML',
                headers: {
                    'HX-Request': 'true',
                    'HX-Target': 'htmx-results-container',
                    'X-CSRFToken': getCookie('csrftoken')
                },
                withCredentials: true
            });
        } else {
            window.location.href = newUrl;
        }
    } else {
        window.location.href = newUrl;
    }
}

// Handle date range clear
function handleDateRangeClear() {
    const dateFromSelect = document.getElementById('date-from');
    const dateToSelect = document.getElementById('date-to');
    
    if (dateFromSelect) dateFromSelect.value = '';
    if (dateToSelect) dateToSelect.value = '';
    
    // Do not auto-apply on init; preserve current URL until user clicks Apply/Clear
}

// Initialize date range states from URL
function initializeDateRangeStates() {
    const urlParams = new URLSearchParams(window.location.search);
    const dateFrom = urlParams.get('date_from') || '';
    const dateTo = urlParams.get('date_to') || '';
    
    const dateFromSelect = document.getElementById('date-from');
    const dateToSelect = document.getElementById('date-to');
    
    if (dateFromSelect && dateFrom) {
        dateFromSelect.value = dateFrom;
    }
    
    if (dateToSelect && dateTo) {
        dateToSelect.value = dateTo;
    }
}

// Toggle date range section
function toggleDateRangeSection() {
    const content = document.getElementById('date-range-content');
    const toggle = document.getElementById('date-range-toggle');
    
    if (content && toggle) {
        if (content.style.display === 'none') {
            content.style.display = 'block';
            toggle.textContent = '▼';
        } else {
            content.style.display = 'none';
            toggle.textContent = '▶';
        }
    }
} 








