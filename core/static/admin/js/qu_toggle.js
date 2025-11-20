/**
 * QU Toggle JavaScript
 * Handles click-only preview functionality for QU answer cells
 */

document.addEventListener('DOMContentLoaded', function() {
    // Global variables for preview management
    let currentQUPreviewBox = null;
    let currentQUPreviewHeader = null;
    let isQUPreviewVisible = false;
    let isCreatingPreview = false;
    
    // Simple global click handler for closing previews
    document.addEventListener('click', function(e) {
        if (!currentQUPreviewBox || !isQUPreviewVisible) {
            return;
        }
        
        const clickedQUHeader = e.target.closest('.qu-toggle-header');
        const clickedInsidePreview = currentQUPreviewBox.contains(e.target);
        
        if (!clickedQUHeader && !clickedInsidePreview) {
            hideQUPreview();
        }
    });
    
    // Initialize QU toggle headers
    function initializeQUToggleHeaders() {
        const toggleHeaders = document.querySelectorAll('.qu-toggle-header');

        console.log('QU Toggle: Found', toggleHeaders.length, 'toggle headers');

        // If no headers found, try again later
        if (toggleHeaders.length === 0) {
            setTimeout(initializeQUToggleHeaders, 100);
            return;
        }

        toggleHeaders.forEach(header => {
            // Remove existing event listeners to prevent duplicates
            header.removeEventListener('click', handleQUHeaderClick);

            // Add new event listeners
            header.addEventListener('click', handleQUHeaderClick);
            console.log('QU Toggle: Attached click handler to header:', header.textContent.substring(0, 50));
        });
    }
    
    function handleQUHeaderClick(e) {
        e.preventDefault();
        e.stopPropagation();

        console.log('QU Toggle: Click handler called');

        const quId = this.getAttribute('data-qu-id');
        const section = this.getAttribute('data-section');
        const index = this.getAttribute('data-index');
        const content = this.getAttribute('data-content');

        console.log('QU Toggle: Attributes - quId:', quId, 'section:', section, 'index:', index, 'content length:', content.length);

        if (!quId || !section || !index || !content) {
            console.warn('Missing required attributes for QU toggle header');
            return;
        }
        
        // If same preview is already shown for this header, hide it
        if (currentQUPreviewHeader === this && isQUPreviewVisible) {
            hideQUPreview();
            return;
        }
        
        // Remove active class from all toggle headers
        document.querySelectorAll('.qu-toggle-header').forEach(h => {
            h.classList.remove('active');
        });
        
        // Add active class to clicked header
        this.classList.add('active');
        
        // Show preview
        showQUPreview(quId, section, index, content, this);
    }
    
    // Show QU preview
    function showQUPreview(quId, section, index, content, element) {
        
        // Prevent multiple previews from being created simultaneously
        if (isCreatingPreview) {
            return;
        }
        
        isCreatingPreview = true;
        
        // Hide any existing preview
        hideQUPreview();
        
        // Also remove any orphaned preview boxes that might exist
        const orphanedPreviews = document.querySelectorAll('.qu-preview-box');
        orphanedPreviews.forEach(preview => {
            if (preview.parentNode) {
                preview.parentNode.removeChild(preview);
            }
        });
        
        // Create preview box
        const preview = document.createElement('div');
        preview.className = 'qu-preview-box';
        preview.style.cssText = `
            position: absolute;
            background: white;
            border: 2px solid #417690;
            border-radius: 6px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
            min-width: 400px;
            max-width: 800px;
            z-index: 1000;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            font-size: 14px;
            line-height: 1.4;
            opacity: 0;
            transform: translateY(-10px);
            transition: opacity 0.2s ease, transform 0.2s ease;
        `;
        
        // Clean the content
        const cleanedContent = cleanContent(content);
        
        // Check if this header has an SS link
        const ssId = element.getAttribute('data-ss-id');
        
        preview.innerHTML = `<div class="qu-preview-header" style="font-weight: bold; color: #417690; margin: 0; padding: 8px; border-bottom: 1px solid #ddd; background: #f8f9fa;">${element.textContent}</div><div class="qu-preview-content" style="color: #333; margin: 0; padding: 8px; line-height: 1.5; white-space: pre-wrap; word-wrap: break-word;">${cleanedContent}</div>`;
        
        // Position preview relative to element
        positionQUPreview(preview, element);
        
        // Add to DOM
        document.body.appendChild(preview);
        
        // Show with animation
        setTimeout(() => {
            preview.style.opacity = '1';
            preview.style.transform = 'translateY(0)';
        }, 10);
        
        // Fetch SS details if available
        if (ssId) {
            fetchSSDetails(ssId, preview);
        }
        
        // Store references
        currentQUPreviewBox = preview;
        currentQUPreviewHeader = element;
        isQUPreviewVisible = true;
        
        // Reset the creation flag
        isCreatingPreview = false;
        
        // Add event listeners to preview
        addQUPreviewEventListeners(preview);
        
        // Add click handler to preview to prevent it from closing when clicked inside
        preview.addEventListener('click', function(e) {
            e.stopPropagation();
        });
    }
    
    // Position preview relative to element
    function positionQUPreview(preview, element) {
        const rect = element.getBoundingClientRect();
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;
        
        let top = rect.bottom + scrollTop + 5;
        let left = rect.left + scrollLeft;
        
        // Adjust if preview goes off screen
        const previewRect = preview.getBoundingClientRect();
        const viewportWidth = window.innerWidth;
        const viewportHeight = window.innerHeight;
        
        if (left + previewRect.width > viewportWidth - 20) {
            left = viewportWidth - previewRect.width - 20;
        }
        
        if (top + previewRect.height > viewportHeight - 20) {
            // Show above the element instead
            top = rect.top + scrollTop - previewRect.height - 5;
        }
        
        preview.style.left = left + 'px';
        preview.style.top = top + 'px';
    }
    
    // Add event listeners to preview
    function addQUPreviewEventListeners(preview) {
        // Handle ESC key to close
        document.removeEventListener('keydown', handleQUPreviewKeyDown);
        document.addEventListener('keydown', handleQUPreviewKeyDown);
    }
    

    
    // Handle key down events
    function handleQUPreviewKeyDown(e) {
        if (e.key === 'Escape' && isQUPreviewVisible) {
            hideQUPreview();
        }
    }
    
    // Hide QU preview
    // Make hideQUPreview globally accessible
    window.hideQUPreview = function hideQUPreview() {
        if (currentQUPreviewBox) {
            // Store reference to current preview box for removal
            const previewToRemove = currentQUPreviewBox;
            
            // Reset state immediately to prevent multiple boxes
            currentQUPreviewBox = null;
            currentQUPreviewHeader = null;
            isQUPreviewVisible = false;
            isCreatingPreview = false;
            
            // Remove active class from all toggle headers
            document.querySelectorAll('.qu-toggle-header').forEach(h => {
                h.classList.remove('active');
            });
            
            // Remove event listeners
            document.removeEventListener('keydown', handleQUPreviewKeyDown);
            
            // Animate out and remove
            previewToRemove.style.opacity = '0';
            previewToRemove.style.transform = 'translateY(-10px)';
            
            setTimeout(() => {
                if (previewToRemove && previewToRemove.parentNode) {
                    previewToRemove.parentNode.removeChild(previewToRemove);
                }
            }, 200);
        } else {
            // Even if no preview box, make sure state is clean
            currentQUPreviewBox = null;
            currentQUPreviewHeader = null;
            isQUPreviewVisible = false;
            isCreatingPreview = false;
            
            // Remove active class from all toggle headers
            document.querySelectorAll('.qu-toggle-header').forEach(h => {
                h.classList.remove('active');
            });
        }
    }
    
    // Fetch SS details and add to preview
    function fetchSSDetails(ssId, preview) {
        const previewContent = preview.querySelector('.qu-preview-content');
        if (!previewContent) return;
        
        // Show loading indicator
        const loadingDiv = document.createElement('div');
        loadingDiv.className = 'ss-loading';
        loadingDiv.style.cssText = 'border-top: 1px solid #ddd; padding-top: 8px; margin-top: 8px; color: #666; font-style: italic;';
        loadingDiv.textContent = 'Loading citation details...';
        previewContent.appendChild(loadingDiv);
        
        // Fetch SS details
        fetch(`/admin/core/ss/preview/${ssId}/`)
            .then(response => response.json())
            .then(data => {
                // Remove loading indicator
                const loading = previewContent.querySelector('.ss-loading');
                if (loading) {
                    loading.remove();
                }
                
                if (data.success) {
                    // Create SS citation info section
                    const ssInfo = document.createElement('div');
                    ssInfo.className = 'ss-citation-info';
                    ssInfo.style.cssText = 'border-top: 1px solid #ddd; padding-top: 8px; margin-top: 8px; font-size: 12px;';
                    
                    let ssHtml = '<strong>Full Citation:</strong><br>';
                    ssHtml += '<div style="margin: 4px 0; padding: 4px; background: #f8f9fa; border-radius: 3px;">';
                    ssHtml += data.full_citation || 'N/A';
                    ssHtml += '</div>';
                    
                    if (data.doi) {
                        ssHtml += `<br><strong>DOI:</strong> <a href="https://doi.org/${data.doi}" target="_blank" style="color: #007cba;">${data.doi}</a>`;
                    }
                    
                    if (data.url) {
                        ssHtml += `<br><strong>URL:</strong> <a href="${data.url}" target="_blank" style="color: #007cba;">View Source</a>`;
                    }
                    
                    if (data.abstract) {
                        ssHtml += '<br><br><strong>Abstract:</strong><br>';
                        ssHtml += `<div style="margin: 4px 0; padding: 4px; background: #f8f9fa; border-radius: 3px; max-height: 150px; overflow-y: auto;">${data.abstract}</div>`;
                    }
                    
                    ssInfo.innerHTML = ssHtml;
                    previewContent.appendChild(ssInfo);
                }
            })
            .catch(error => {
                // Remove loading indicator on error
                const loading = previewContent.querySelector('.ss-loading');
                if (loading) {
                    loading.remove();
                }
                console.warn('Failed to fetch SS details:', error);
            });
    }
    
    // Clean content helper function
    function cleanContent(content) {
        if (!content) return '';
        
        // Remove any script tags
        content = content.replace(/<script[^>]*>.*?<\/script>/gi, '');
        
        // Remove any style tags
        content = content.replace(/<style[^>]*>.*?<\/style>/gi, '');
        
        // Decode HTML entities
        const textarea = document.createElement('textarea');
        textarea.innerHTML = content;
        content = textarea.value;
        
        // Convert <br> tags (and variants) to newlines to preserve line breaks
        // This handles cases where HTML <br> tags were stored in the data-content attribute
        content = content.replace(/<br\s*\/?>/gi, '\n');
        
        // Also handle HTML entities that might represent line breaks
        content = content.replace(/&nbsp;/gi, ' ');
        
        // Trim leading and trailing whitespace while preserving internal line breaks
        content = content.replace(/^\s+|\s+$/g, '');
        
        return content;
    }
    
    // Initialize on page load
    initializeQUToggleHeaders();
    
    // Use MutationObserver to handle dynamically added content
    if (typeof MutationObserver !== 'undefined') {
        const observer = new MutationObserver(function(mutations) {
            let shouldInitialize = false;
            mutations.forEach(function(mutation) {
                if (mutation.type === 'childList') {
                    mutation.addedNodes.forEach(function(node) {
                        if (node.nodeType === 1 && (node.classList.contains('qu-toggle-header') || node.querySelector('.qu-toggle-header'))) {
                            shouldInitialize = true;
                        }
                    });
                }
            });
            
            if (shouldInitialize) {
                setTimeout(initializeQUToggleHeaders, 100);
            }
        });
        
        function startObserving() {
            if (document.body) {
                try {
                    observer.observe(document.body, {
                        childList: true,
                        subtree: true
                    });
                } catch (error) {
                    console.warn('Could not set up MutationObserver:', error);
                }
            } else {
                // If document.body is not available yet, try again later
                setTimeout(startObserving, 100);
            }
        }
        
        startObserving();
    }
});
