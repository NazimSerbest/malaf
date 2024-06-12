// Hyperlink Preview Functionality
(function() {
    'use strict';

    let currentPreview = null;
    let previewTimeout = null;

    // Initialize hyperlink previews
    function initHyperlinkPreviews() {
        // Remove existing event listeners to avoid duplicates
        document.removeEventListener('click', handleClickOutside);
        document.removeEventListener('mouseenter', handleHyperlinkMouseEnter);
        
        // Add event listeners
        document.addEventListener('click', handleClickOutside);
        document.addEventListener('mouseenter', handleHyperlinkMouseEnter, true);
    }

    // Handle mouse enter on hyperlinks
    function handleHyperlinkMouseEnter(event) {
        const hyperlink = event.target && event.target.closest ? event.target.closest('.content-hyperlink') : null;
        if (!hyperlink) {
            return;
        }

        // Clear any existing timeout
        if (previewTimeout) {
            clearTimeout(previewTimeout);
        }

        // Set a small delay to avoid flickering
        previewTimeout = setTimeout(() => {
            showHyperlinkPreview(hyperlink, event);
        }, 200);
    }

    // Handle clicks outside preview to close it
    function handleClickOutside(event) {
        if (currentPreview && !currentPreview.contains(event.target) && !(event.target && event.target.closest && event.target.closest('.content-hyperlink'))) {
            hideHyperlinkPreview();
        }
    }

    // Show hyperlink preview
    function showHyperlinkPreview(hyperlink, event) {
        
        // Hide any existing preview
        hideHyperlinkPreview();

        // Get hyperlink data from context
        const hyperlinkData = extractHyperlinkData(hyperlink);
        
        if (!hyperlinkData) {
            return;
        }

        // Create preview container
        const previewContainer = document.createElement('div');
        previewContainer.className = 'hyperlink-preview-container';
        previewContainer.style.position = 'fixed'; // Changed from 'absolute' to 'fixed'
        previewContainer.style.zIndex = '99999'; // Increased z-index to be above other elements

        // Create preview element
        const preview = document.createElement('div');
        preview.className = 'hyperlink-preview';
        
        // Add specific class based on table type
        if (hyperlinkData.tableName.toLowerCase() === 'tag') {
            preview.classList.add('tag-preview');
        } else if (hyperlinkData.tableName.toLowerCase() === 'ps') {
            preview.classList.add('ps-preview');
        } else if (hyperlinkData.tableName.toLowerCase() === 'qu') {
            preview.classList.add('qu-preview');
        }

        // Add loading content
        preview.innerHTML = `
            <div class="preview-header">Loading...</div>
            <div class="preview-content">Please wait...</div>
        `;

        previewContainer.appendChild(preview);
        document.body.appendChild(previewContainer);

        // Position the preview
        positionPreview(previewContainer, hyperlink, event);

        // Load preview content
        loadPreviewContent(hyperlinkData.tableName, hyperlinkData.objectId, hyperlinkData.instance, preview, hyperlinkData.snippet);

        currentPreview = previewContainer;
    }

    // Extract hyperlink data from the context
    function extractHyperlinkData(hyperlink) {
        
        // First try to get data from attributes
        const tableName = hyperlink.getAttribute('data-table');
        const objectId = hyperlink.getAttribute('data-code');
        const instance = hyperlink.getAttribute('data-instance');
        const snippet = hyperlink.getAttribute('data-snippet');
        
        if (tableName && objectId) {
            return { tableName, objectId, instance, snippet };
        }

        // If no data attributes, try to extract from URL query parameters
        const href = hyperlink.getAttribute('href');
        if (href) {
            try {
                // Handle relative URLs by using the current page URL as base
                const baseUrl = window.location.href;
                const url = new URL(href, baseUrl);
                const tableName = url.searchParams.get('table');
                const objectId = url.searchParams.get('code');
                const instance = url.searchParams.get('instance');
                
                if (tableName && objectId) {
                    return { tableName, objectId, instance };
                }
            } catch (error) {
                // URL parsing error - continue to next method
            }
        }

        // If no URL parameters, try to extract from surrounding context
        const parentElement = hyperlink.parentElement;
        if (!parentElement) {
            return null;
        }

        // Look for object references in the parent's text content
        const parentText = parentElement.textContent || '';
        const objectMatch = parentText.match(/\[object=([^\]]+)\]/);
        
        if (objectMatch) {
            const objectSpec = objectMatch[1];
            const objectParts = objectSpec.split('_');
            
            if (objectParts.length >= 3) {
                const tableName = objectParts[0];
                const objectId = objectParts[1];
                const instance = objectParts[2];
                
                return { tableName, objectId, instance };
            }
        }

        // Try to find object reference in the hyperlink's own text
        const hyperlinkText = hyperlink.textContent || '';
        const textMatch = hyperlinkText.match(/\[object=([^\]]+)\]/);
        
        if (textMatch) {
            const objectSpec = textMatch[1];
            const objectParts = objectSpec.split('_');
            
            if (objectParts.length >= 3) {
                const tableName = objectParts[0];
                const objectId = objectParts[1];
                const instance = objectParts[2];
                
                return { tableName, objectId, instance };
            }
        }

        return null;
    }

    // Position the preview relative to the hyperlink
    function positionPreview(previewContainer, hyperlink, event) {
        const rect = hyperlink.getBoundingClientRect();
        const preview = previewContainer.querySelector('.hyperlink-preview');
        
        // Calculate position relative to viewport (since container is fixed)
        // Position the preview right next to the hyperlink
        let left = rect.left;
        let top = rect.bottom + 2; // Reduced gap from 5px to 2px

        // Check if preview would go off the right edge
        const previewWidth = 400; // min-width from CSS
        if (left + previewWidth > window.innerWidth) {
            left = window.innerWidth - previewWidth - 10;
        }

        // Check if preview would go off the bottom edge
        const previewHeight = 300; // Reduced from 400 to make it less likely to go off-screen
        if (top + previewHeight > window.innerHeight) {
            // Position above the hyperlink instead, but closer to it
            top = rect.top - previewHeight - 2; // Position the bottom of preview 2px above the top of hyperlink
        }

        // Ensure preview doesn't go off the left edge
        if (left < 10) {
            left = 10;
        }

        // Ensure preview doesn't go off the top edge
        if (top < 10) {
            top = 10;
        }

        previewContainer.style.left = left + 'px';
        previewContainer.style.top = top + 'px';
        
        // Force the preview to be visible for testing
        preview.style.display = 'block';
        preview.style.opacity = '1';
        preview.style.visibility = 'visible';
        preview.style.zIndex = '99999'; // Increased z-index to match CSS
    }

    // Load preview content via AJAX
    function loadPreviewContent(tableName, objectId, instance, previewElement, snippet) {
        const url = `/admin/core/ps/get-hyperlink-preview/?table=${tableName}&code=${objectId}&instance=${instance || ''}&snippet=${encodeURIComponent(snippet || '')}`;
        
        fetch(url)
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                if (data.success) {
                    previewElement.innerHTML = `
                        <div class="preview-header">${data.title}</div>
                        <div class="preview-content">${data.content}</div>
                    `;
                    
                    // Add event listeners to hyperlinks in the preview content
                    const hyperlinks = previewElement.querySelectorAll('.content-hyperlink');
                    hyperlinks.forEach(link => {
                        // Add click event listener to each hyperlink
                        link.addEventListener('click', function(e) {
                            e.preventDefault();
                            e.stopPropagation();
                            
                            const href = this.getAttribute('href');
                            if (href) {
                                // Open the hyperlink in a new tab
                                window.open(href, '_blank');
                            }
                        });
                        
                        // Add hover effect for better UX
                        link.style.cursor = 'pointer';
                    });
                    
                    previewElement.classList.add('show');
                } else {
                    previewElement.innerHTML = `
                        <div class="preview-header">Error</div>
                        <div class="preview-content">${data.error || 'Failed to load preview'}</div>
                    `;
                }
            })
            .catch(error => {
                console.error('Error loading preview:', error);
                previewElement.innerHTML = `
                    <div class="preview-header">Error</div>
                    <div class="preview-content">Failed to load preview: ${error.message}</div>
                `;
            });
    }

    // Hide hyperlink preview
    function hideHyperlinkPreview() {
        if (currentPreview) {
            currentPreview.remove();
            currentPreview = null;
        }
        if (previewTimeout) {
            clearTimeout(previewTimeout);
            previewTimeout = null;
        }
    }

    // Initialize when DOM is ready
    function initialize() {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', initHyperlinkPreviews);
        } else {
            initHyperlinkPreviews();
        }
    }

    // Initialize immediately
    initialize();

    // Export functions for global access if needed
    window.hyperlinkPreview = {
        show: showHyperlinkPreview,
        hide: hideHyperlinkPreview,
        init: initHyperlinkPreviews
    };

})(); 