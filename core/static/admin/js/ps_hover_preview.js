/**
 * PS Hover Preview JavaScript
 * Handles hover preview functionality for PS name cells
 */



document.addEventListener('DOMContentLoaded', function() {

    
    // Global variables for preview management
    let currentPreviewBox = null;
    let currentPreviewName = null;
    let isPreviewVisible = false;
    
    // Add event listeners to PS name cells
    function initializeHoverPreviews() {
        const nameCells = document.querySelectorAll('.ps-name-hover');

        
        // If no cells found, try again later
        if (nameCells.length === 0) {

            return;
        }
        
                        nameCells.forEach(cell => {
                    // Remove existing event listeners to prevent duplicates
                    cell.removeEventListener('click', handleClick);

                    // Add new event listeners
                    cell.addEventListener('click', handleClick);
                });
                
                // Initialize translations toggle headers
                initializeTranslationsToggleHeaders();
    }
    
                function handleClick(e) {
                e.preventDefault();
                e.stopPropagation();
                
    
                const psName = this.getAttribute('data-ps-name');
                if (!psName) {

                    return;
                }

                showPS2Preview(psName, this, e);
            }
    
    // Show PS2 preview
    function showPS2Preview(psName, element, event) {

        
        // If same preview is already shown, don't recreate
        if (currentPreviewBox && currentPreviewName === psName) {
            return;
        }
        
        // Remove existing preview
        hidePS2Preview();
        
        // Create loading preview
        const loadingPreview = createLoadingPreview(element);
        document.body.appendChild(loadingPreview);
        currentPreviewBox = loadingPreview;
        currentPreviewName = psName;
        isPreviewVisible = true;
        
        // Fetch PS2 data
        fetch(`/admin/core/ps2/get-ps2-details/?name=${encodeURIComponent(psName)}`)
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    // Replace loading preview with actual content
                    const contentPreview = createContentPreview(data, element);
                    if (currentPreviewBox && currentPreviewBox.parentNode) {
                        currentPreviewBox.parentNode.replaceChild(contentPreview, currentPreviewBox);
                    } else {
                        document.body.appendChild(contentPreview);
                    }
                    currentPreviewBox = contentPreview;
                    
                    // Add event listeners to preview
                    addPreviewEventListeners(contentPreview);
                    
                    // Show with animation
                    setTimeout(() => {
                        contentPreview.classList.add('show');
                    }, 10);
                } else {
                    // Show error or no data message
                    const errorPreview = createErrorPreview(data.error || 'No data available', element);
                    if (currentPreviewBox && currentPreviewBox.parentNode) {
                        currentPreviewBox.parentNode.replaceChild(errorPreview, currentPreviewBox);
                    } else {
                        document.body.appendChild(errorPreview);
                    }
                    currentPreviewBox = errorPreview;
                    
                    setTimeout(() => {
                        errorPreview.classList.add('show');
                    }, 10);
                }
            })
            .catch(error => {
                console.error('Error fetching PS2 data:', error);
                const errorPreview = createErrorPreview('Error loading data', element);
                if (currentPreviewBox && currentPreviewBox.parentNode) {
                    currentPreviewBox.parentNode.replaceChild(errorPreview, currentPreviewBox);
                } else {
                    document.body.appendChild(errorPreview);
                }
                currentPreviewBox = errorPreview;
                
                setTimeout(() => {
                    errorPreview.classList.add('show');
                }, 10);
            });
    }
    
    // Create loading preview
    function createLoadingPreview(element) {
        const preview = document.createElement('div');
        preview.className = 'ps2-preview-box';
        preview.innerHTML = `
            <div class="ps2-preview-header">Loading...</div>
            <div class="ps2-preview-content">
                <div style="text-align: center; padding: 20px;">
                    <div style="display: inline-block; width: 20px; height: 20px; border: 2px solid #f3f3f3; border-top: 2px solid #007cba; border-radius: 50%; animation: spin 1s linear infinite;"></div>
                </div>
            </div>
        `;
        
        positionPreview(preview, element);
        return preview;
    }
    
    // Create content preview with horizontal layout
    function createContentPreview(data, element) {
        const preview = document.createElement('div');
        preview.className = 'ps2-preview-box';
        
        let html = '';

        // Translations section FIRST with horizontal layout - only show toggle headers, not content
        html += '<div class="ps2-preview-section">';
        html += '<div class="ps2-preview-section-row">';
        html += '<div class="ps2-preview-section-title">Translations</div>';
        if (data.translations && data.translations.headers && data.translations.headers.length > 0) {
            html += '<div class="ps2-preview-toggle-headers">';
            data.translations.headers.forEach((header, index) => {
                const isFirst = index === 0;
                html += `<div class="ps2-preview-toggle-header${isFirst ? ' active' : ''}" data-section="translations" data-index="${index}" data-ps-name="${data.name}">${header}</div>`;
            });
            html += '</div>';
        }
        html += '</div>';
        html += '</div>';

        // Editions section with horizontal layout - only show toggle headers, not content
        html += '<div class="ps2-preview-section">';
        html += '<div class="ps2-preview-section-row">';
        html += '<div class="ps2-preview-section-title">Editions</div>';
        
        if (data.editions.headers && data.editions.headers.length > 0) {
            html += '<div class="ps2-preview-toggle-headers">';
            data.editions.headers.forEach((header, index) => {
                html += `<div class="ps2-preview-toggle-header" data-section="editions" data-index="${index}" data-ps-name="${data.name}">${header}</div>`;
            });
            html += '</div>';
        }
        html += '</div>';
        html += '</div>';
        
        // Commentaries section with horizontal layout - only show toggle headers, not content
        html += '<div class="ps2-preview-section">';
        html += '<div class="ps2-preview-section-row">';
        html += '<div class="ps2-preview-section-title">Commentaries</div>';
        
        if (data.commentaries.headers && data.commentaries.headers.length > 0) {
            html += '<div class="ps2-preview-toggle-headers">';
            data.commentaries.headers.forEach((header, index) => {
                html += `<div class="ps2-preview-toggle-header" data-section="commentaries" data-index="${index}" data-ps-name="${data.name}">${header}</div>`;
            });
            html += '</div>';
        }
        html += '</div>';
        html += '</div>';

        // If translations have headers, auto-open (show) the first toggle content below the preview
        if (data.translations && data.translations.headers && data.translations.headers.length > 0) {
            // Defer fetching the first translations content slightly after render
            setTimeout(() => {
                showTogglePreview(data.name, 'translations', 0, preview.querySelector('.ps2-preview-toggle-header[data-section="translations"][data-index="0"]'));
            }, 50);
        }
        
        preview.innerHTML = html;
        positionPreview(preview, element);
        return preview;
    }
    
    // Create error preview
    function createErrorPreview(message, element) {
        const preview = document.createElement('div');
        preview.className = 'ps2-preview-box';
        preview.innerHTML = `
            <div class="ps2-preview-header">PS Details</div>
            <div class="ps2-preview-content">
                <div class="ps2-preview-no-content">${message}</div>
            </div>
        `;
        
        positionPreview(preview, element);
        return preview;
    }
    
    // Position preview relative to element
    function positionPreview(preview, element) {
        const rect = element.getBoundingClientRect();
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;
        
        // Find the current row and the next row
        const currentRow = element.closest('tr');
        
        // Find the next row (sibling)
        const nextRow = currentRow.nextElementSibling;
        
        let taggedTextCell = null;
        
        if (nextRow && nextRow.tagName === 'TR') {
            // Try to find the content_text cell in the next row
            taggedTextCell = nextRow.querySelector('td:nth-child(2)');
            if (!taggedTextCell) {
                // Try looking for cells with specific content or attributes
                const cells = nextRow.querySelectorAll('td');
                
                // Look for the cell that contains the content_text content (usually longer text)
                for (let i = 0; i < cells.length; i++) {
                    const cell = cells[i];
                    if (cell.textContent.length > 100) { // Tagged text is usually long
                        taggedTextCell = cell;
                        break;
                    }
                }
            }
        }
        
        if (taggedTextCell) {
            const taggedTextRect = taggedTextCell.getBoundingClientRect();
            preview.style.position = 'absolute';
            preview.style.top = (taggedTextRect.top + scrollTop) + 'px';
            preview.style.left = (taggedTextRect.left + scrollLeft) + 'px';
        } else {
            // Fallback to original positioning if next row or content_text cell not found
            preview.style.position = 'absolute';
            preview.style.top = (rect.bottom + scrollTop + 5) + 'px';
            preview.style.left = (rect.left + scrollLeft) + 'px';
        }
        
        // Adjust if preview goes off screen
        const previewRect = preview.getBoundingClientRect();
        const viewportWidth = window.innerWidth;
        
        if (previewRect.right > viewportWidth - 20) {
            preview.style.left = (viewportWidth - previewRect.width - 20) + 'px';
        }
    }
    
                // Add event listeners to preview
            function addPreviewEventListeners(preview) {
                // Handle toggle header clicks - these should NOT hide the preview
                const toggleHeaders = preview.querySelectorAll('.ps2-preview-toggle-header');
                toggleHeaders.forEach(header => {
                    header.addEventListener('click', function(e) {
                        e.preventDefault();
                        e.stopPropagation();

                        const section = this.getAttribute('data-section');
                        const index = this.getAttribute('data-index');
                        const psName = this.getAttribute('data-ps-name');



                        // Remove active class from all toggle headers
                        document.querySelectorAll('.ps2-preview-toggle-header').forEach(h => {
                            h.classList.remove('active');
                        });

                        // Add active class to clicked header
                        this.classList.add('active');

                        // Create a new preview box for this specific toggle
                        showTogglePreview(psName, section, index, this);
                    });
                });
            }
    
    // Show toggle-specific preview
    function showTogglePreview(psName, section, index, element) {
        
        // Remove any existing toggle preview boxes first
        const existingTogglePreviews = document.querySelectorAll('.ps2-toggle-preview-box');
        existingTogglePreviews.forEach(preview => preview.remove());
        
        // Create a new preview box for the toggle content
        const togglePreview = document.createElement('div');
        togglePreview.className = 'ps2-toggle-preview-box';
        
        // Position it below the current preview box (find the main preview box)
        const currentPreviewBox = element.closest('.ps2-preview-box') || element.closest('.ps-hover-preview');
        const currentRect = currentPreviewBox.getBoundingClientRect();
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;
        
        togglePreview.style.position = 'absolute';
        togglePreview.style.top = (currentRect.bottom + scrollTop + 5) + 'px';
        togglePreview.style.left = (currentRect.left + scrollLeft) + 'px';
        togglePreview.style.zIndex = '1001'; // Above the main preview
        
        togglePreview.innerHTML = `
            <div class="ps2-toggle-preview-content">
                <div class="ps2-toggle-preview-loading">Loading toggle content...</div>
            </div>
        `;
        
        document.body.appendChild(togglePreview);

        // Make the toggle preview visible
        setTimeout(() => {
            togglePreview.classList.add('show');
        }, 10);

        // Add click outside listener to hide toggle preview
            setTimeout(() => {
                // Track if user is selecting text
                let isSelectingText = false;
                let selectionStartTime = 0;
                
                // Listen for mousedown to start text selection
                document.addEventListener('mousedown', function(e) {
                    if (togglePreview && togglePreview.contains(e.target)) {
                        isSelectingText = true;
                        selectionStartTime = Date.now();
                    }
                });
                
                // Listen for mouseup to end text selection
                document.addEventListener('mouseup', function(e) {
                    if (isSelectingText && togglePreview && togglePreview.contains(e.target)) {
                        // Check if text was actually selected
                        const selection = window.getSelection();
                        if (selection.toString().length > 0) {
                            // Text was selected, don't close the preview
                            isSelectingText = false;
                            return;
                        }
                    }
                    isSelectingText = false;
                });
                
                // Listen for clicks outside the preview
                document.addEventListener('click', function(e) {
                    if (togglePreview && !togglePreview.contains(e.target)) {
                        // Only close if not in the middle of text selection
                        if (!isSelectingText) {
                            hideTogglePreview(e);
                        }
                    }
                });
                
                // Prevent text selection events from bubbling
                const contentElement = togglePreview.querySelector('.ps2-toggle-preview-full-content');
                if (contentElement) {
                    contentElement.addEventListener('mousedown', function(e) {
                        e.stopPropagation();
                    });
                    contentElement.addEventListener('mouseup', function(e) {
                        e.stopPropagation();
                    });
                    contentElement.addEventListener('click', function(e) {
                        e.stopPropagation();
                    });
                }
            }, 100);
        
        // Fetch the specific toggle content from PS2
        fetch(`/admin/core/ps2/get-toggle-content/?name=${encodeURIComponent(psName)}&section=${encodeURIComponent(section)}&index=${encodeURIComponent(index)}`)
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    let content = data.content;
                    if (!content || content.trim() === '') {
                        content = `<div class="ps2-toggle-preview-no-content">No content available for ${section} index ${index}</div>`;
                    } else {
                        // Format the content nicely
                        content = `<div class="ps2-toggle-preview-full-content">${content.replace(/\n/g, '<br>')}</div>`;
                    }
                    
                    togglePreview.querySelector('.ps2-toggle-preview-content').innerHTML = content;
                } else {
                    togglePreview.querySelector('.ps2-toggle-preview-content').innerHTML = 
                        `<div class="ps2-toggle-preview-error">Error loading content: ${data.error || 'Unknown error'}</div>`;
                }
            })
            .catch(error => {
                console.error('Error fetching toggle content:', error);
                togglePreview.querySelector('.ps2-toggle-preview-content').innerHTML = 
                    `<div class="ps2-toggle-preview-error">Error loading content: ${error.message}</div>`;
            });
    }
    
                // Hide toggle preview
            function hideTogglePreview(e) {
                const togglePreview = document.querySelector('.ps2-toggle-preview-box');
                if (togglePreview) {
                    togglePreview.remove();
                    
                    // Remove active class from all toggle headers
                    document.querySelectorAll('.ps2-preview-toggle-header').forEach(h => {
                        h.classList.remove('active');
                    });
                }
            }
    
                // Hide main preview
            function hidePS2Preview() {
                if (currentPreviewBox) {
                    currentPreviewBox.remove();
                    currentPreviewBox = null;
                    currentPreviewName = null;
                    isPreviewVisible = false;
                }

                // Also hide any toggle previews
                const togglePreviews = document.querySelectorAll('.ps2-toggle-preview-box');
                togglePreviews.forEach(preview => preview.remove());

                // Remove active class from all toggle headers
                document.querySelectorAll('.ps2-preview-toggle-header').forEach(h => {
                    h.classList.remove('active');
                });
            }
    
    // Add click outside listener to hide main preview
    document.addEventListener('click', function(e) {
        if (isPreviewVisible && currentPreviewBox) {
            // Check if click is outside both the name cell and the preview box
            const nameCell = document.querySelector(`[data-ps-name="${currentPreviewName}"]`);
            if (nameCell && !nameCell.contains(e.target) && !currentPreviewBox.contains(e.target)) {
                hidePS2Preview();
            }
        }
    });
    
    // Initialize on page load
    initializeHoverPreviews();
    
    // Retry mechanism for late-loading content
    let retryCount = 0;
    const maxRetries = 10;
    
    function retryInitialization() {
        const nameCells = document.querySelectorAll('.ps-name-hover');
        if (nameCells.length === 0 && retryCount < maxRetries) {
            retryCount++;
            
            setTimeout(retryInitialization, 500);
        } else if (nameCells.length > 0) {
            
            initializeHoverPreviews();
        }
    }
    
    // Start retry mechanism
    setTimeout(retryInitialization, 500);
    
    // Re-initialize when content changes (for dynamic content)
    const observer = new MutationObserver(function(mutations) {
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList') {
                // Check if new PS name cells were added
                const newNameCells = document.querySelectorAll('.ps-name-hover:not([data-hover-initialized])');
                if (newNameCells.length > 0) {
                    
                    initializeHoverPreviews();
                    newNameCells.forEach(cell => cell.setAttribute('data-hover-initialized', 'true'));
                }
            }
        });
    });
    
    observer.observe(document.body, {
        childList: true,
        subtree: true
    });
    
    // Also listen for window load event
    window.addEventListener('load', function() {
        
        setTimeout(initializeHoverPreviews, 500);
    });
    
    // Initialize translations toggle headers
    function initializeTranslationsToggleHeaders() {
        const toggleHeaders = document.querySelectorAll('.translations-toggle-header');
        
        toggleHeaders.forEach(header => {
            header.removeEventListener('click', handleTranslationsToggleClick);
            header.addEventListener('click', handleTranslationsToggleClick);
        });
    }
    
    // Handle translations toggle header clicks
    function handleTranslationsToggleClick(e) {
        e.preventDefault();
        e.stopPropagation();
        
        const psName = this.getAttribute('data-ps-name');
        const section = this.getAttribute('data-section');
        const index = this.getAttribute('data-index');
        const content = this.getAttribute('data-content');
        
        // Remove active class from all translations toggle headers
        document.querySelectorAll('.translations-toggle-header').forEach(h => {
            h.classList.remove('active');
        });
        
        // Add active class to clicked header
        this.classList.add('active');
        
        // Show translations preview box
        showTranslationsPreview(psName, section, index, content, this);
    }
    
    // Show translations preview box
    function showTranslationsPreview(psName, section, index, content, element) {
        // Remove any existing translations preview boxes
        const existingPreviews = document.querySelectorAll('.translations-preview-box');
        existingPreviews.forEach(preview => preview.remove());
        
        const preview = document.createElement('div');
        preview.className = 'translations-preview-box';
        
        // Position the preview box
        const rect = element.getBoundingClientRect();
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;
        
        preview.style.position = 'absolute';
        preview.style.top = (rect.bottom + scrollTop + 5) + 'px';
        preview.style.left = (rect.left + scrollLeft) + 'px';
        
        preview.innerHTML = `
            <div class="translations-preview-content">
                <div class="translations-preview-full-content">${content}</div>
            </div>
        `;
        
        document.body.appendChild(preview);
        
        // Add click outside listener to hide preview
        setTimeout(() => {
            document.addEventListener('click', hideTranslationsPreview);
        }, 100);
    }
    
    // Hide translations preview box
    function hideTranslationsPreview(e) {
        const preview = document.querySelector('.translations-preview-box');
        if (preview && !preview.contains(e.target)) {
            preview.remove();
            document.removeEventListener('click', hideTranslationsPreview);
            
            // Remove active class from all translations toggle headers
            document.querySelectorAll('.translations-toggle-header').forEach(h => {
                h.classList.remove('active');
            });
        }
    }
    
    // Initialize translations toggle headers on page load
    setTimeout(initializeTranslationsToggleHeaders, 1000);
    
    // Also initialize when content changes
    const translationsObserver = new MutationObserver(function(mutations) {
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList') {
                const newToggleHeaders = document.querySelectorAll('.translations-toggle-header:not([data-translations-initialized])');
                if (newToggleHeaders.length > 0) {
                    initializeTranslationsToggleHeaders();
                    newToggleHeaders.forEach(header => header.setAttribute('data-translations-initialized', 'true'));
                }
            }
        });
    });
    
    translationsObserver.observe(document.body, {
        childList: true,
        subtree: true
    });
});

// Add CSS animation for loading spinner
const style = document.createElement('style');
style.textContent = `
    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }
`;
document.head.appendChild(style);
