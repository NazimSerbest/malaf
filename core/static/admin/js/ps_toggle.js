// Wrap entire script in IIFE to prevent global variable conflicts
(function() {
    'use strict';

// Helper function to thoroughly clean content
function cleanContent(content) {
    return content
        .trim() // Remove leading/trailing whitespace
        .replace(/>\s+</g, '><') // Remove excessive whitespace between tags
        .replace(/>\s*\n\s*</g, '><') // Remove newlines between tags
        .replace(/^\s+|\s+$/g, ''); // Remove any remaining leading/trailing whitespace
}

// Function to clean content for inline editor while preserving line breaks
function cleanContentForEditor(content) {
    return content
        .trim() // Remove leading/trailing whitespace
        .replace(/>\s+</g, '><') // Remove excessive whitespace between tags
        // Preserve line breaks by converting them to <br> tags
        .replace(/\n/g, '<br>')
        .replace(/^\s+|\s+$/g, ''); // Remove any remaining leading/trailing whitespace
}

// Simple toggle function
function toggleContent(elementId) {
    
    const content = document.querySelector('[data-id="' + elementId + '"]');
    if (!content) {

        return;
    }
    
    const full = content.querySelector('.toggle-full');
    const button = content.querySelector('.toggle-header-btn');
    
    if (!full || !button) {
        
        return;
    }
    
    const isHidden = full.style.display === 'none' || full.style.display === '';
    
    
    if (isHidden) {
        full.style.display = 'block';
        button.classList.add('showing');
        
    } else {
        full.style.display = 'none';
        button.classList.remove('showing');
        
    }
}

// Initialize toggles
function initializeToggles() {
    
    const toggleButtons = document.querySelectorAll('.toggle-header-btn');
    
    
    toggleButtons.forEach(function(button, index) {
        
        
        // Remove any existing event listeners
        if (button.toggleHandler) {
            button.removeEventListener('click', button.toggleHandler);
        }
        if (button.previewHandler) {
            button.removeEventListener('mouseenter', button.previewHandler);
        }
        if (button.previewHideHandler) {
            button.removeEventListener('mouseleave', button.previewHideHandler);
        }
        
        // Create new event handler
        button.toggleHandler = function(e) {
            
            e.preventDefault();
            e.stopPropagation();
            
            const content = button.closest('.toggle-content');
            if (content) {
                const elementId = content.getAttribute('data-id');
                
                toggleContent(elementId);
            } else {
                
            }
        };
        
        // Create preview handler
        button.previewHandler = function(e) {
            const content = button.closest('.toggle-content');
            if (content) {
                const fullContent = content.querySelector('.toggle-full');
                if (fullContent && fullContent.style.display === 'none') {
                    // Clean the content using the helper function
                    let cleanedContent = cleanContent(fullContent.innerHTML);
                    showPreview(button, cleanedContent);
                }
            }
        };
        
        // Create preview hide handler - REMOVED to use click-outside instead
        // button.previewHideHandler = function(e) {
        //     // Use a timeout to allow moving to preview box
        //     setTimeout(() => {
        //         const previewBox = document.querySelector('.toggle-preview-box');
        //         if (previewBox && !previewBox.matches(':hover')) {
        //             hidePreview();
        //         }
        //     }, 50);
        // };
        
        // Add event listeners
        button.addEventListener('click', button.toggleHandler);
        
        // Only add hover preview for non-QU toggle headers
        const isQUHeader = button.closest('.qu-toggle-headers');
        if (!isQUHeader) {
            button.addEventListener('mouseenter', button.previewHandler);
        }
        // Remove mouseleave handler - use click-outside instead
        // button.addEventListener('mouseleave', button.previewHideHandler);
        
        
    });
}

// Show preview box
function showPreview(button, content) {
    
    // Remove existing preview box
    hidePreview();
    
    // Create preview box
    const previewBox = document.createElement('div');
    previewBox.className = 'toggle-preview-box';
    
    // Extract header text from button
    const headerText = button.textContent.trim();
    
    // Check if this is a commentaries column
    const toggleContent = button.closest('.toggle-content');
    const isCommentaries = toggleContent && (
        toggleContent.closest('.field-commentaries_toggle') || 
        toggleContent.getAttribute('data-id')?.startsWith('commentaries-')
    );
    
    if (isCommentaries) {
        // For commentaries: create editable content
        // Extract just the content part (without the header) for editing
        const headerText = button.textContent.trim();
        const contentOnly = content.replace(new RegExp(`^${headerText}:\\s*`, 'i'), '').trim();
        
        // Use the editor-specific cleaning function that preserves line breaks
        let cleanContentOnly = cleanContentForEditor(contentOnly);
        
        previewBox.innerHTML = `<div class="preview-header">${headerText}<span class="edit-indicator">(Click to edit)</span></div><div class="preview-content editable-preview-content" contenteditable="true" data-original-content="${cleanContentOnly.replace(/"/g, '&quot;')}">${cleanContentOnly}</div>`;
        
        // Add live editing functionality
        const editableContent = previewBox.querySelector('.editable-preview-content');
        let originalContent = editableContent.getAttribute('data-original-content');
        let isEditing = false;
        let saveTimeout;
        
        // Set initial line height for editable content
        editableContent.style.lineHeight = '1.8';
        editableContent.style.minHeight = '120px';
        editableContent.style.padding = '12px';
        editableContent.style.whiteSpace = 'pre-wrap';
        editableContent.style.wordWrap = 'break-word';
        
        // Handle click to start editing
        editableContent.addEventListener('click', function(e) {
            if (!isEditing) {
                isEditing = true;
                editableContent.style.backgroundColor = '#f8f9fa';
                editableContent.style.border = '1px solid #007bff';
                editableContent.style.borderRadius = '4px';
                editableContent.style.lineHeight = '1.8';
                editableContent.style.minHeight = '120px';
                editableContent.style.padding = '12px';
                editableContent.style.whiteSpace = 'pre-wrap';
                editableContent.style.wordWrap = 'break-word';
                editableContent.focus();
                
                // Place cursor at the end
                const range = document.createRange();
                const selection = window.getSelection();
                range.selectNodeContents(editableContent);
                range.collapse(false);
                selection.removeAllRanges();
                selection.addRange(range);
            }
        });
        
        // Handle content changes with debouncing
        editableContent.addEventListener('input', function(e) {
            clearTimeout(saveTimeout);
            saveTimeout = setTimeout(() => {
                const newContent = editableContent.innerHTML;
                if (newContent !== originalContent) {
                    // Save the changes
                    saveCommentaryEdit(button, newContent, originalContent);
                    originalContent = newContent;
                }
            }, 1000); // Save after 1 second of no typing
        });
        
        // Handle blur (when clicking outside)
        editableContent.addEventListener('blur', function(e) {
            setTimeout(() => {
                if (!previewBox.matches(':hover')) {
                    // Save any pending changes
                    const newContent = editableContent.innerHTML;
                    if (newContent !== originalContent) {
                        saveCommentaryEdit(button, newContent, originalContent);
                    }
                    
                    // Reset editing state
                    isEditing = false;
                    editableContent.style.backgroundColor = '';
                    editableContent.style.border = '';
                    editableContent.style.borderRadius = '';
                    editableContent.style.padding = '';
                }
            }, 100);
        });
        
        // Handle Enter key to save
        editableContent.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                const newContent = editableContent.innerHTML;
                if (newContent !== originalContent) {
                    saveCommentaryEdit(button, newContent, originalContent);
                    originalContent = newContent;
                }
                editableContent.blur();
            }
        });
        
    } else {
        // For other columns: regular preview (non-editable)
        previewBox.innerHTML = `<div class="preview-header">${headerText}</div><div class="preview-content">${content}</div>`;
    }
    
    // Position the preview box
    const buttonRect = button.getBoundingClientRect();
    const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
    const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;
    
    // Add the preview box to the DOM temporarily to get its actual dimensions
    if (document.body) {
        document.body.appendChild(previewBox);
    } else {
        console.warn('document.body not available for preview positioning');
        return;
    }
    const previewRect = previewBox.getBoundingClientRect();
    const previewWidth = previewRect.width;
    const previewHeight = previewRect.height;
    
    // Remove it temporarily for positioning calculations
    previewBox.remove();
    
    // Verify button is visible and has valid dimensions
    if (buttonRect.width === 0 || buttonRect.height === 0) {
        console.error('Button has zero dimensions, cannot position preview box');
        return;
    }
    

    
    // Ensure minimum width of 500px
    const minWidth = 500;
    const actualWidth = Math.max(previewWidth, minWidth);
    
    // Initialize position variables
    let left = 0;
    let top = 0;
    
    // Calculate viewport boundaries
    const maxLeft = window.innerWidth + scrollLeft - actualWidth - 10;
    const maxTop = window.innerHeight + scrollTop - previewHeight - 10;
    
    // Final check: ensure the button remains visible with safety margin
    const buttonBottom = buttonRect.bottom + scrollTop;
    const buttonTop = buttonRect.top + scrollTop;
    const buttonLeft = buttonRect.left + scrollLeft;
    const buttonRight = buttonRect.right + scrollLeft;
    
    // Add safety margin to ensure button is never covered
    const safetyMargin = 10;
    
    // Force positioning to always be adjacent to the button
    // This is a more aggressive approach to ensure the button is never covered
    
    // Check available space to the right and left
    const spaceToRight = window.innerWidth + scrollLeft - buttonRight - safetyMargin;
    const spaceToLeft = buttonLeft - scrollLeft - safetyMargin;
    
    // Determine preferred horizontal position based on available space
    let preferLeft = false;
    if (spaceToRight < actualWidth && spaceToLeft >= actualWidth) {
        preferLeft = true;
    }
    
    // Calculate all possible positions with smart ordering
    const positions = preferLeft ? [
        // Prefer left side when there's not enough room to the right
        { left: buttonLeft - actualWidth - safetyMargin, top: buttonBottom + safetyMargin, name: 'below-left' },
        { left: buttonLeft - actualWidth - safetyMargin, top: buttonTop - previewHeight - safetyMargin, name: 'above-left' },
        { left: buttonRight + safetyMargin, top: buttonBottom + safetyMargin, name: 'below-right' },
        { left: buttonRight + safetyMargin, top: buttonTop - previewHeight - safetyMargin, name: 'above-right' }
    ] : [
        // Default order: prefer right side
        { left: buttonRight + safetyMargin, top: buttonBottom + safetyMargin, name: 'below-right' },
        { left: buttonLeft - actualWidth - safetyMargin, top: buttonBottom + safetyMargin, name: 'below-left' },
        { left: buttonRight + safetyMargin, top: buttonTop - previewHeight - safetyMargin, name: 'above-right' },
        { left: buttonLeft - actualWidth - safetyMargin, top: buttonTop - previewHeight - safetyMargin, name: 'above-left' }
    ];
    
    // Find the first position that works
    let foundPosition = null;
    for (const pos of positions) {
        // Check if this position is within viewport
        if (pos.left >= scrollLeft + 10 && 
            pos.left + actualWidth <= window.innerWidth + scrollLeft - 10 &&
            pos.top >= scrollTop + 10 && 
            pos.top + previewHeight <= window.innerHeight + scrollTop - 10) {
            
            // Check if this position doesn't cover the button
            const coversVertically = (pos.top < buttonBottom + safetyMargin && pos.top + previewHeight > buttonTop - safetyMargin);
            const coversHorizontally = (pos.left < buttonRight + safetyMargin && pos.left + actualWidth > buttonLeft - safetyMargin);
            
            if (!coversVertically && !coversHorizontally) {
                foundPosition = pos;
                break;
            }
        }
    }
    
    // If no position works, use the first one and adjust to viewport
    if (!foundPosition) {
        foundPosition = positions[0];
    }
    
    left = foundPosition.left;
    top = foundPosition.top;
    
    // Ensure within viewport bounds
    left = Math.max(scrollLeft + 10, Math.min(left, maxLeft));
    top = Math.max(scrollTop + 10, Math.min(top, maxTop));
    

    
    // Final positioning is already calculated above
    

    
    previewBox.style.left = left + 'px';
    previewBox.style.top = top + 'px';
    previewBox.style.minWidth = minWidth + 'px';
    

    
    // Add the preview box back to the DOM
    if (document.body) {
        document.body.appendChild(previewBox);
    } else {
        console.warn('document.body not available for preview display');
        return;
    }
    
    // Add event listeners to the preview box
    previewBox.addEventListener('mouseenter', function() {
        // Keep the preview visible when hovering over it
    });
    
    // Explicitly prevent any mouseleave behavior
    previewBox.addEventListener('mouseleave', function(e) {
        e.preventDefault();
        e.stopPropagation();
        return false;
    });
    
    // Add a flag to track if this is our preview box
    previewBox.setAttribute('data-toggle-preview', 'true');
    
    // Show with a small delay for smooth appearance
    setTimeout(() => {
        previewBox.classList.add('show');
    }, 100);
}

// Hide preview box
function hidePreview() {
    const existingPreview = document.querySelector('.toggle-preview-box[data-toggle-preview="true"]');
    if (existingPreview) {
        existingPreview.remove();
    }
}

// Function to save commentary edits
function saveCommentaryEdit(button, newContent, originalContent) {
    // Find the PS record ID from the button's context
    const toggleContent = button.closest('.toggle-content');
    const dataId = toggleContent.getAttribute('data-id');
    const parts = dataId.split('-');
    const psId = parts[1]; // The PS record ID
    
    // Extract the header from the button text
    const headerText = button.textContent.trim();
    
    // Send AJAX request to save
    fetch('/admin/core/ps/save-commentary/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            ps_id: psId,
            content: newContent,
            original_content: originalContent,
            header: headerText
        })
    })
    .then(response => {
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Update the original content in the full toggle view
            const fullContent = toggleContent.querySelector('.toggle-full');
            if (fullContent) {
                fullContent.innerHTML = newContent;
            }
            
            // Show a subtle success indicator
            const previewBox = document.querySelector('.toggle-preview-box');
            if (previewBox) {
                const header = previewBox.querySelector('.preview-header');
                if (header) {
                    const savedIndicator = document.createElement('span');
                    savedIndicator.textContent = ' ✓ Saved';
                    savedIndicator.style.color = '#28a745';
                    savedIndicator.style.fontSize = '12px';
                    savedIndicator.style.marginLeft = '8px';
                    header.appendChild(savedIndicator);
                    
                    // Remove the indicator after 2 seconds
                    setTimeout(() => {
                        if (savedIndicator.parentNode) {
                            savedIndicator.remove();
                        }
                    }, 2000);
                }
            }
        } else {
            console.error('Error saving commentary:', data.error);
        }
    })
    .catch(error => {
        console.error('Error saving commentary:', error);
    });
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

// Robust initialization function
function robustInitialize() {
    
    
    // Wait for DOM to be ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function() {
    
            setTimeout(initializeToggles, 100);
        });
    } else {

        setTimeout(initializeToggles, 100);
    }
    
    // Also initialize after various delays to catch late-loading content
    setTimeout(initializeToggles, 500);
    setTimeout(initializeToggles, 1000);
    setTimeout(initializeToggles, 2000);
}

// Initialize when script loads
robustInitialize();

// Initialize after HTMX updates
document.addEventListener('htmx:afterSwap', function(event) {
    
    setTimeout(initializeToggles, 100);
});

// Use MutationObserver to handle dynamically added content
if (typeof MutationObserver !== 'undefined') {
    const observer = new MutationObserver(function(mutations) {
        let shouldInitialize = false;
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList') {
                mutation.addedNodes.forEach(function(node) {
                    if (node.nodeType === 1 && (node.classList.contains('toggle-header-btn') || node.querySelector('.toggle-header-btn'))) {
                        shouldInitialize = true;
                    }
                });
            }
        });
        
        if (shouldInitialize) {
    
            setTimeout(initializeToggles, 100);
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

// Click-outside handler for preview box
document.addEventListener('click', function(e) {
    const previewBox = document.querySelector('.toggle-preview-box[data-toggle-preview="true"]');
    if (previewBox) {
        // Check if click is outside the preview box and not on any toggle button
        const clickedButton = e.target && e.target.closest ? e.target.closest('.toggle-header-btn') : null;
        const clickedQUHeader = e.target && e.target.closest ? e.target.closest('.qu-toggle-header') : null;
        const clickedInsidePreview = previewBox.contains(e.target);
        
        if (!clickedInsidePreview && !clickedButton && !clickedQUHeader) {
            hidePreview();
        }
    }
});

// Also handle ESC key to close preview
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        const previewBox = document.querySelector('.toggle-preview-box[data-toggle-preview="true"]');
        if (previewBox) {
            hidePreview();
        }
        
        // Also close QU preview if open - use the proper close function if available, otherwise remove directly
        const quPreviewBox = document.querySelector('.qu-preview-box');
        if (quPreviewBox) {
            // Try to call the QU preview close function if it exists
            if (typeof hideQUPreview === 'function') {
                hideQUPreview();
            } else {
                // Fallback: directly remove the preview box
                quPreviewBox.remove();
            }
        }
    }
}, true); // Use capture phase to handle before other listeners

// Hyperlink hover highlighting functionality
function initializeHyperlinkHover() {
    // Handle hover on linked names below
    const linkedNames = document.querySelectorAll('.linked-name-below');

    linkedNames.forEach(function(link) {
        // Remove existing event listeners
        if (link.hoverHandler) {
            link.removeEventListener('mouseenter', link.hoverHandler);
            link.removeEventListener('mouseleave', link.hoverHandler);
        }
        
        // Create new event handlers
        link.hoverHandler = function(e) {
            const objectId = link.getAttribute('data-code');
            if (objectId) {
                applyHoverHighlight(objectId, link);
            }
        };
        
        link.leaveHandler = function(e) {
            clearHoverHighlight();
        };
        
        // Add event listeners
        link.addEventListener('mouseenter', link.hoverHandler);
        link.addEventListener('mouseleave', link.leaveHandler);
    });
    
    // Handle hover on inline hyperlinks
    const inlineHyperlinks = document.querySelectorAll('.content-hyperlink.inline-hyperlink');
    
    inlineHyperlinks.forEach(function(link) {
        // Remove existing event listeners
        if (link.hoverHandler) {
            link.removeEventListener('mouseenter', link.hoverHandler);
            link.removeEventListener('mouseleave', link.hoverHandler);
        }
        
        // Create new event handlers
        link.hoverHandler = function(e) {
            const objectId = link.getAttribute('data-code');
            if (objectId) {
                applyHoverHighlight(objectId, link);
            }
        };
        
        link.leaveHandler = function(e) {
            clearHoverHighlight();
        };
        
        // Add event listeners
        link.addEventListener('mouseenter', link.hoverHandler);
        link.addEventListener('mouseleave', link.leaveHandler);
    });
    
    // Handle hover on annotation spans (for content_text_preview)
    const annotationSpans = document.querySelectorAll('.annotation');
    
    annotationSpans.forEach(function(span) {
        // Remove existing event listeners
        if (span.hoverHandler) {
            span.removeEventListener('mouseenter', span.hoverHandler);
            span.removeEventListener('mouseleave', span.hoverHandler);
        }
        
        // Create new event handlers
        span.hoverHandler = function(e) {
            e.stopPropagation(); // Prevent event bubbling
            const tagCodes = span.getAttribute('data-tag-codes');
            if (tagCodes) {
                // Split comma-separated tag codes and highlight all of them
                const codes = tagCodes.split(',').map(code => code.trim());
                codes.forEach(code => {
                    if (code) {
                        applyHoverHighlight(code, span);
                    }
                });
            }
        };
        
        span.leaveHandler = function(e) {
            clearHoverHighlight();
        };
        
        // Add event listeners
        span.addEventListener('mouseenter', span.hoverHandler);
        span.addEventListener('mouseleave', span.leaveHandler);
    });
    
    // Handle hover on hyperlinks to highlight corresponding annotation spans in same row
    const hyperlinks = document.querySelectorAll('.content-hyperlink');

    hyperlinks.forEach(function(link) {
        // Remove existing event listeners
        if (link.hoverHandler) {
            link.removeEventListener('mouseenter', link.hoverHandler);
            link.removeEventListener('mouseleave', link.hoverHandler);
        }
        
        // Create new event handlers
        link.hoverHandler = function(e) {
            const tagCode = link.getAttribute('data-code');
            
            if (tagCode) {
                // Find the row containing this hyperlink
                const row = link.closest('tr');
                
                if (row) {
                    // Find annotation spans in the same row that have this tag code
                    const annotationSpans = row.querySelectorAll('.annotation');
                    
                    annotationSpans.forEach(function(span) {
                        const tagCodes = span.getAttribute('data-tag-codes');
                        
                        if (tagCodes) {
                            const codes = tagCodes.split(',').map(code => code.trim());
                            
                            if (codes.includes(tagCode)) {
                                span.classList.add('highlighted');
                            }
                        }
                    });
                }
            }
        };
        
        link.leaveHandler = function(e) {
            // Remove highlighting from all annotation spans in the same row
            const row = link.closest('tr');
            if (row) {
                const annotationSpans = row.querySelectorAll('.annotation.highlighted');
                annotationSpans.forEach(function(span) {
                    span.classList.remove('highlighted');
                });
            }
        };
        
        // Add event listeners
        link.addEventListener('mouseenter', link.hoverHandler);
        link.addEventListener('mouseleave', link.leaveHandler);
    });
}

// Function to highlight inline hyperlinks that match the object-id (all instances)
function highlightInlineHyperlinks(objectId, container) {
        // Look for both inline hyperlinks and linked-name-below hyperlinks
        const inlineHyperlinks = container.querySelectorAll('.content-hyperlink.inline-hyperlink[data-code="' + objectId + '"]');
        const linkedNameHyperlinks = container.querySelectorAll('.content-hyperlink.linked-name-below[data-code="' + objectId + '"]');
        
        inlineHyperlinks.forEach(function(link) {
            link.classList.add('highlighted');
        });
        
        linkedNameHyperlinks.forEach(function(link) {
            link.classList.add('highlighted');
        });
        
        // Also highlight annotation spans that contain this objectId in their data-tag-codes
        const annotationSpans = container.querySelectorAll('.annotation');
        annotationSpans.forEach(function(span) {
            const tagCodes = span.getAttribute('data-tag-codes');
            if (tagCodes) {
                const codes = tagCodes.split(',').map(code => code.trim());
                if (codes.includes(objectId)) {
                    span.classList.add('highlighted');
                }
            }
        });
}

// Function to unhighlight inline hyperlinks
function unhighlightInlineHyperlinks(objectId, container) {
        // Look for both inline hyperlinks and linked-name-below hyperlinks
        const inlineHyperlinks = container.querySelectorAll('.content-hyperlink.inline-hyperlink[data-code="' + objectId + '"]');
        const linkedNameHyperlinks = container.querySelectorAll('.content-hyperlink.linked-name-below[data-code="' + objectId + '"]');
        
        inlineHyperlinks.forEach(function(link) {
            link.classList.remove('highlighted');
        });
        
        linkedNameHyperlinks.forEach(function(link) {
            link.classList.remove('highlighted');
        });
        
        // Also unhighlight annotation spans that contain this objectId in their data-tag-codes
        const annotationSpans = container.querySelectorAll('.annotation');
        annotationSpans.forEach(function(span) {
            const tagCodes = span.getAttribute('data-tag-codes');
            if (tagCodes) {
                const codes = tagCodes.split(',').map(code => code.trim());
                if (codes.includes(objectId)) {
                    span.classList.remove('highlighted');
                }
            }
        });
}

// Function to highlight linked names that match the object-id (all instances)
function highlightLinkedNames(objectId, container) {
        const linkedNames = container.querySelectorAll('.linked-name-below[data-code="' + objectId + '"]');
        linkedNames.forEach(function(link) {
            link.classList.add('highlighting');
        });
}

// Function to unhighlight linked names
function unhighlightLinkedNames(objectId, container) {
        const linkedNames = container.querySelectorAll('.linked-name-below[data-code="' + objectId + '"]');
        linkedNames.forEach(function(link) {
            link.classList.remove('highlighting');
        });
}

// Initialize hyperlink hover functionality
function robustInitializeHyperlinkHover() {
    // Wait for DOM to be ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function() {
            setTimeout(initializeHyperlinkHover, 100);
        });
    } else {
        setTimeout(initializeHyperlinkHover, 100);
    }
    
    // Also initialize after various delays to catch late-loading content
    setTimeout(initializeHyperlinkHover, 500);
    setTimeout(initializeHyperlinkHover, 1000);
    setTimeout(initializeHyperlinkHover, 2000);
}

// Global function for re-initializing hyperlink highlighting after HTMX updates
function initializeHyperlinkHighlighting() {
    // Clear any existing hover highlights
    clearHoverHighlight();
    
    // Re-initialize hyperlink hover functionality
    initializeHyperlinkHover();
}

// Initialize hyperlink hover when script loads
robustInitializeHyperlinkHover();

// Also initialize after a longer delay to ensure all elements are loaded
setTimeout(function() {
    initializeHyperlinkHover();
}, 3000);

// HTMX event handling is now consolidated in tag_hierarchy_filter.js

// Unified hover tracking to ensure highlight is cleared correctly across HTMX swaps
let currentHoverObjectId = null;
let currentHoverRow = null;

function applyHoverHighlight(objectId, sourceElement) {
    // Determine the row and the RGB color of the hovered link
    const row = sourceElement && sourceElement.closest ? sourceElement.closest('tr') : null;
    const rgb = sourceElement ? (getComputedStyle(sourceElement).color || '') : '';
    
    if (currentHoverObjectId === objectId && currentHoverRow === row) return;
    clearHoverHighlight();
    currentHoverObjectId = objectId;
    currentHoverRow = row;

    const scope = row || document;
    // Only highlight within the same row when possible
    const cells = scope.querySelectorAll('.editable-cell, .annotated-text-cell, .field-content_text_preview');
    
    cells.forEach(function(cell) {
        const isAnnotatedCell = cell.classList.contains('annotated-text-cell');
        const isContentCell = cell.classList.contains('field-content_text_preview');
        
        if (isAnnotatedCell) {
            // For annotated-text cells, highlight within the annotated-content div
            const annotatedContent = cell.querySelector('.annotated-content');
            if (annotatedContent) {
                // Highlight ALL annotation spans with matching tag code
                // Handle both old single-annotation format and new multi-annotation format
                const annotationSpans = annotatedContent.querySelectorAll('.annotation');
                annotationSpans.forEach(function(el) {
                    const tagCodes = el.getAttribute('data-tag-codes');
                    const singleTagCode = el.getAttribute('data-tag-code');
                    
                    let shouldHighlight = false;
                    
                    if (tagCodes) {
                        // New multi-annotation format
                        const codes = tagCodes.split(',');
                        shouldHighlight = codes.some(code => code.trim() === objectId);
                    } else if (singleTagCode) {
                        // Old single-annotation format
                        shouldHighlight = singleTagCode === objectId;
                    }
                    
                    if (shouldHighlight) {
                        // Do not change text color for snippet annotations; only add highlight class
                        el.classList.add('highlighted');
                    }
                });
                // Highlight linked names within this cell (the hyperlinks below)
                highlightLinkedNames(objectId, cell);
            }
               } else if (isContentCell) {
                   // For field-content_text_preview cells, check for annotation spans
                   // First check if there's an annotated-text-cell inside
                   const annotatedTextCell = cell.querySelector('.annotated-text-cell');
                   const annotatedContent = annotatedTextCell ? annotatedTextCell.querySelector('.annotated-content') : null;
                   
                   let annotationSpans = [];
                   if (annotatedContent) {
                       annotationSpans = annotatedContent.querySelectorAll('.annotation');
                   } else {
                       // Fallback: check for annotation spans directly in the content cell
                       annotationSpans = cell.querySelectorAll('.annotation');
                   }
                   
                   annotationSpans.forEach(function(span) {
                       const tagCodes = span.getAttribute('data-tag-codes');
                       const singleTagCode = span.getAttribute('data-tag-code');
                       
                       let shouldHighlight = false;
                       
                       if (tagCodes) {
                           // Multi-annotation format
                           const codes = tagCodes.split(',');
                           shouldHighlight = codes.some(code => code.trim() === objectId);
                       } else if (singleTagCode) {
                           // Single annotation format
                           shouldHighlight = singleTagCode === objectId;
                       }
                       
                   if (shouldHighlight) {
                       // Do not change text color for snippet annotations; only add highlight class
                       span.classList.add('highlighted');
                   }
                   });
                   
                   // Also try to highlight inline links (in case they exist)
                   highlightInlineHyperlinks(objectId, cell);
                   // Highlight linked names within this cell
                   highlightLinkedNames(objectId, cell);
               } else {
            // For regular editable cells (content_text), highlight inline links
            highlightInlineHyperlinks(objectId, cell);
            // Highlight linked names within this cell
            highlightLinkedNames(objectId, cell);
        }
    });
}

function clearHoverHighlight() {
    if (!currentHoverObjectId) return;

    const scope = currentHoverRow || document;
    // Clear highlights only within the previous scope
    scope.querySelectorAll('.editable-cell, .annotated-text-cell, .field-content_text_preview').forEach(function(cell) {
        const isAnnotatedCell = cell.classList.contains('annotated-text-cell');
        const isContentCell = cell.classList.contains('field-content_text_preview');
        
        if (isAnnotatedCell) {
            // For annotated-text cells, clear from annotated-content
            const annotatedContent = cell.querySelector('.annotated-content');
            if (annotatedContent) {
                annotatedContent.querySelectorAll('.annotation.highlighted').forEach(function(el) {
                    el.classList.remove('highlighted');
                    // Restore original color if we set one
                    const prev = el.getAttribute('data-prev-color');
                    if (prev !== null) {
                        el.style.color = prev;
                        el.removeAttribute('data-prev-color');
                    }
                });
            }
               } else if (isContentCell) {
                   // For field-content_text_preview cells, clear annotation spans
                   // First check if there's an annotated-text-cell inside
                   const annotatedTextCell = cell.querySelector('.annotated-text-cell');
                   const annotatedContent = annotatedTextCell ? annotatedTextCell.querySelector('.annotated-content') : null;
                   
                   let annotationSpans = [];
                   if (annotatedContent) {
                       annotationSpans = annotatedContent.querySelectorAll('.annotation.highlighted');
                   } else {
                       // Fallback: check for annotation spans directly in the content cell
                       annotationSpans = cell.querySelectorAll('.annotation.highlighted');
                   }
                   
                   annotationSpans.forEach(function(el) {
                       el.classList.remove('highlighted');
                       // Restore original color if it was changed
                       const prevColor = el.getAttribute('data-prev-color');
                       // Use !== null so empty string restores to no inline color
                       if (prevColor !== null) {
                           el.style.color = prevColor;
                           el.removeAttribute('data-prev-color');
                       }
                   });
                   
                   // Also clear any hyperlinks (in case they exist)
                   cell.querySelectorAll('.content-hyperlink.inline-hyperlink.highlighted').forEach(function(el) {
                       el.classList.remove('highlighted');
                   });
                   cell.querySelectorAll('.content-hyperlink.linked-name-below.highlighted').forEach(function(el) {
                       el.classList.remove('highlighted');
                   });
               } else {
            // For regular editable cells, clear from the cell itself
            cell.querySelectorAll('.content-hyperlink.inline-hyperlink.highlighted').forEach(function(el) {
                el.classList.remove('highlighted');
            });
            cell.querySelectorAll('.content-hyperlink.linked-name-below.highlighted').forEach(function(el) {
                el.classList.remove('highlighted');
            });
        }
        
        // Clear linked names highlighting from both types
        cell.querySelectorAll('.linked-name-below.highlighting').forEach(function(el) {
            el.classList.remove('highlighting');
        });
    });
    
    // Global safety cleanup in case scope changed (e.g., HTMX swaps)
    // Restore any annotations that still carry a stored previous color
    document.querySelectorAll('.annotation[data-prev-color]').forEach(function(el) {
        const prevColor = el.getAttribute('data-prev-color');
        if (prevColor !== null) {
            el.style.color = prevColor;
            el.removeAttribute('data-prev-color');
        }
        el.classList.remove('highlighted');
    });
    // Clear any lingering hyperlink highlights and linked-name states globally
    document.querySelectorAll('.content-hyperlink.inline-hyperlink.highlighted, .content-hyperlink.linked-name-below.highlighted, .linked-name-below.highlighting').forEach(function(el) {
        el.classList.remove('highlighted');
        el.classList.remove('highlighting');
    });

    currentHoverObjectId = null;
    currentHoverRow = null;
}

// Drive highlighting off pointer location; this guarantees cleanup when leaving the link
document.addEventListener('mousemove', function(event) {
    // Check if event.target is a DOM element and has closest method
    if (!event.target || !event.target.closest || typeof event.target.closest !== 'function') {
        return;
    }
    const link = event.target.closest('.linked-name-below, .content-hyperlink.inline-hyperlink');
    if (link) {
        const objectId = link.getAttribute('data-code');
        if (objectId) {
            applyHoverHighlight(objectId, link);
            return;
        }
    }
    clearHoverHighlight();
});

// Debug functions for troubleshooting (commented out to reduce console clutter)
/*
function debugHyperlinkElements() {
    
    const linkedNames = document.querySelectorAll('.linked-name-below');
    linkedNames.forEach((link, index) => {
            text: link.textContent,
            code: link.getAttribute('data-code'),
            snippet: link.getAttribute('data-snippet'),
            element: link
        });
    });
    
    const inlineHyperlinks = document.querySelectorAll('.content-hyperlink.inline-hyperlink');
    inlineHyperlinks.forEach((link, index) => {
            text: link.textContent,
            code: link.getAttribute('data-code'),
            element: link
        });
    });
    
    const annotationSpans = document.querySelectorAll('.annotation');
    annotationSpans.forEach((span, index) => {
        const tagCodes = span.getAttribute('data-tag-codes');
        const singleTagCode = span.getAttribute('data-tag-code');
            text: span.textContent,
            tagCodes: tagCodes,
            singleTagCode: singleTagCode,
            element: span
        });
    });
    
    const annotatedCells = document.querySelectorAll('.annotated-text-cell');
    annotatedCells.forEach((cell, index) => {
            psId: cell.getAttribute('data-ps-id'),
            element: cell
        });
    });
}
*/

/*
function testHighlighting() {
    
    // Test highlighting for the first linked name found
    const firstLinkedName = document.querySelector('.linked-name-below');
    if (firstLinkedName) {
        const objectId = firstLinkedName.getAttribute('data-code');
        applyHoverHighlight(objectId, firstLinkedName.closest('.annotated-text-cell'));
        
        // Clear after 3 seconds
        setTimeout(() => {
            clearHoverHighlight();
        }, 3000);
    } else {
    }
}
*/

// HTMX event handling is now consolidated in tag_hierarchy_filter.js

// Initialize all functionality after DOM updates (HTMX swaps, etc.)
function initializeAllFunctionality() {
    console.log('initializeAllFunctionality: Initializing all PS functionality');
    try {
        // Initialize hyperlink hover functionality
        if (typeof initializeHyperlinkHover === 'function') {
            initializeHyperlinkHover();
        }

        // Initialize hyperlink highlighting
        if (typeof initializeHyperlinkHighlighting === 'function') {
            initializeHyperlinkHighlighting();
        }

        // Initialize toggles
        if (typeof initializeToggles === 'function') {
            initializeToggles();
        }

        console.log('initializeAllFunctionality: All functionality initialized successfully');
    } catch (error) {
        console.error('initializeAllFunctionality: Error during initialization:', error);
    }
}

// Make necessary functions global so they can be called from other scripts
window.initializeAllFunctionality = initializeAllFunctionality;
window.initializeHyperlinkHover = initializeHyperlinkHover;
window.initializeHyperlinkHighlighting = initializeHyperlinkHighlighting;
window.initializeToggles = initializeToggles;
window.toggleContent = toggleContent;
window.showPreview = showPreview;
window.hidePreview = hidePreview;

})(); // End of IIFE
