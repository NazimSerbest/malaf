// Annotation editing functionality for malaf_0.2
// console.log('Annotation editing script loaded!');

(function() {
    'use strict';

    // console.log('Annotation editing IIFE started');

    // Global variables
    let selectedText = '';
    let selectedRange = null;
    let tagPopup = null;
    let annotationTimer = null;
    let annotationCount = 0;

    // Initialize annotation editing when DOM is ready
    document.addEventListener('DOMContentLoaded', function() {
        // console.log('DOM Content Loaded - initializing annotation editing');
        initializeAnnotationEditing();
    });

    // Also try to initialize if DOM is already loaded
    if (document.readyState === 'loading') {
        // console.log('Document still loading, waiting for DOMContentLoaded');
    } else {
        // console.log('Document already loaded, initializing immediately');
        initializeAnnotationEditing();
    }

    // Handle HTMX content swaps
    document.addEventListener('htmx:afterSwap', function(event) {
        // console.log('HTMX swap detected, re-initializing annotation editing');
        setTimeout(initializeAnnotationEditing, 100); // Small delay to ensure DOM is ready
    });

    // Also handle any dynamic content loading
    document.addEventListener('htmx:load', function(event) {
        // console.log('HTMX load detected, re-initializing annotation editing');
        setTimeout(initializeAnnotationEditing, 100);
    });

    // Global click handler as a fallback for annotation add buttons (old system only)
    document.addEventListener('click', function(event) {
        if (event.target.classList.contains('annotation-add-btn')) {
            // console.log('Global click handler caught annotation add button click');
            // If this button is in an annotated-text-cell, it's the new system
            if (event.target.closest('.annotated-text-cell')) {
                // console.log('New button system detected in global handler, skipping');
                return;
            }
            event.preventDefault();
            event.stopPropagation();
            startAnnotationEdit(event.target);
            return false;
        }
    });

    function initializeAnnotationEditing() {
        // console.log('Initializing annotation editing...');
        
        // Add event listeners to annotated text cells
        const annotatedCells = document.querySelectorAll('.annotated-text-cell');
        // console.log('Found annotated cells:', annotatedCells.length);
        
        annotatedCells.forEach(cell => {
            const content = cell.querySelector('.annotated-content');
            if (content) {
                content.addEventListener('mouseup', handleTextSelection);
                content.addEventListener('keyup', handleTextSelection);
                content.addEventListener('click', handleTextSelection);
                // console.log('Added event listeners to content');
            }
        });

        // Add event listeners to annotation add buttons
        const addButtons = document.querySelectorAll('.annotation-add-btn');
        // console.log('Found add buttons:', addButtons.length);
        
        addButtons.forEach(btn => {
            // console.log('Adding click listener to button:', btn.textContent, 'Button element:', btn);
            
            // Remove any existing listeners to prevent conflicts
            if (btn.annotationClickHandler) {
                btn.removeEventListener('click', btn.annotationClickHandler);
            }
            
            // Create a simple, reliable handler function
            btn.annotationClickHandler = function(e) {
                // console.log('Edit button clicked! Button:', this, 'Event:', e);
                
                // Check if this is the new button system - if so, don't handle it here
                if (this.classList.contains('annotation-add-btn') || 
                    this.classList.contains('annotation-remove-btn') ||
                    this.classList.contains('annotation-save-btn') ||
                    this.classList.contains('annotation-cancel-btn')) {
                    // console.log('New button system detected, letting button_fix.js handle this');
                    // Don't prevent default or stop propagation - let button_fix.js handle it
                    return;
                }
                
                e.preventDefault(); 
                e.stopPropagation();
                e.stopImmediatePropagation();
                startAnnotationEdit(this);
                return false;
            };
            
            // Add the listener with capture to ensure it runs first
            btn.addEventListener('click', btn.annotationClickHandler, true);
            
            // Also set the onclick property as a backup
            btn.onclick = btn.annotationClickHandler;
            
            // Test if the button is clickable
            // console.log('Button clickable test - onclick:', btn.onclick, 'has click handler:', !!btn.annotationClickHandler);
        });

        // Start chronometer for annotation tracking
        startAnnotationChronometer();
    }

    function handleTextSelection(event) {
        // console.log('Text selection event triggered');
        const selection = window.getSelection();
        if (!selection.rangeCount) {
            // console.log('No selection range found');
            return;
        }

        selectedRange = selection.getRangeAt(0);
        selectedText = selection.toString().trim();
        
        // console.log('Selected text:', selectedText);
        // console.log('Selected text length:', selectedText.length);

        // Check if we're in edit mode (either old or new system)
        const editModeElements = document.querySelectorAll('.annotated-content.edit-mode');
        const isInEditMode = editModeElements.length > 0;
        
        // console.log('Edit mode elements found:', editModeElements.length);
        // console.log('Is in edit mode:', isInEditMode);
        
        if (selectedText.length > 0 && isInEditMode) {
            // console.log('Text selected in edit mode:', selectedText);
            // Highlight selected text
            highlightSelectedText(selectedRange);
            
            // Show tag selection popup
            showTagSelectionPopup(event);
        } else if (selectedText.length > 0) {
            // console.log('Text selected but not in edit mode, ignoring');
            // Don't process selection if not in edit mode
        } else {
            // console.log('No text selected, removing highlights');
            // Remove any existing highlights
            removeHighlights();
        }
    }

    function highlightSelectedText(range) {
        // Remove existing highlights
        removeHighlights();

        // Create highlight span
        const highlightSpan = document.createElement('span');
        highlightSpan.className = 'text-selection-highlight';
        highlightSpan.style.backgroundColor = '#ffff00';
        highlightSpan.style.color = '#000000';

        try {
            range.surroundContents(highlightSpan);
        } catch (e) {
            console.log('Could not surround contents, trying alternative method');
            // Alternative method for complex selections
            const fragment = range.extractContents();
            highlightSpan.appendChild(fragment);
            range.insertNode(highlightSpan);
        }
    }

    function removeHighlights() {
        const highlights = document.querySelectorAll('.text-selection-highlight');
        highlights.forEach(highlight => {
            const parent = highlight.parentNode;
            parent.replaceChild(document.createTextNode(highlight.textContent), highlight);
            parent.normalize();
        });
    }

    function showTagSelectionPopup(event) {
        console.log('Showing tag selection popup');
        // Remove existing popup
        if (tagPopup) {
            tagPopup.remove();
        }

        // Create popup
        tagPopup = document.createElement('div');
        tagPopup.className = 'tag-selection-popup';
        tagPopup.style.cssText = `
            position: absolute;
            background: white;
            border: 1px solid #ccc;
            border-radius: 4px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.2);
            z-index: 1000;
            max-width: 300px;
            max-height: 200px;
            overflow-y: auto;
            padding: 8px;
        `;

        // Position popup near mouse
        tagPopup.style.left = (event.pageX + 10) + 'px';
        tagPopup.style.top = (event.pageY + 10) + 'px';

        // Add loading message
        tagPopup.innerHTML = '<div>Loading tags...</div>';

        // Add to document
        document.body.appendChild(tagPopup);

        // Load tags
        loadTags();
    }

    function loadTags() {
        console.log('Loading tags...');
        fetch('/admin/core/ps/get-tag-hierarchy/')
            .then(response => response.json())
            .then(data => {
                console.log('Tag hierarchy response:', data);
                if (data.hierarchy) {
                    // Flatten the hierarchy into a flat list of tags
                    const flatTags = flattenTagHierarchy(data.hierarchy);
                    console.log('Flattened tags:', flatTags.length);
                    displayTags(flatTags);
                } else {
                    console.error('No hierarchy found in response');
                    tagPopup.innerHTML = '<div>No tags available</div>';
                }
            })
            .catch(error => {
                console.error('Error loading tags:', error);
                tagPopup.innerHTML = '<div>Error loading tags</div>';
            });
    }

    function flattenTagHierarchy(hierarchy) {
        const flatTags = [];
        
        function traverse(node) {
            // Add current node
            flatTags.push({
                code: node.id || node.code,
                name: node.name,
                rgb: node.rgb
            });
            
            // Traverse children
            if (node.children && node.children.length > 0) {
                node.children.forEach(child => traverse(child));
            }
        }
        
        hierarchy.forEach(root => traverse(root));
        return flatTags;
    }

    function displayTags(tags) {
        const tagList = document.createElement('div');
        tagList.className = 'tag-list';

        // Add search input
        const searchInput = document.createElement('input');
        searchInput.type = 'text';
        searchInput.placeholder = 'Search tags...';
        searchInput.className = 'tag-search-input';
        searchInput.style.cssText = `
            width: 100%;
            padding: 4px;
            margin-bottom: 8px;
            border: 1px solid #ddd;
            border-radius: 2px;
        `;
        searchInput.addEventListener('input', function() {
            filterTags(this.value, tagList);
        });

        tagList.appendChild(searchInput);

        // Add tag buttons
        tags.forEach(tag => {
            const tagButton = document.createElement('button');
            tagButton.textContent = tag.name;
            tagButton.className = 'tag-button';
            tagButton.style.cssText = `
                display: block;
                width: 100%;
                text-align: left;
                padding: 4px 8px;
                margin: 2px 0;
                border: none;
                background: #f5f5f5;
                cursor: pointer;
                border-radius: 2px;
            `;
            tagButton.addEventListener('click', function() {
                selectTag(tag.code, tag.name);
            });
            tagList.appendChild(tagButton);
        });

        tagPopup.innerHTML = '';
        tagPopup.appendChild(tagList);
    }

    function filterTags(searchTerm, tagList) {
        const buttons = tagList.querySelectorAll('.tag-button');
        buttons.forEach(button => {
            const tagName = button.textContent.toLowerCase();
            if (tagName.includes(searchTerm.toLowerCase())) {
                button.style.display = 'block';
            } else {
                button.style.display = 'none';
            }
        });
    }

    function selectTag(tagCode, tagName) {
        console.log('Tag selected:', tagCode, tagName);
        // Get the PS ID from the current cell
        const cell = document.querySelector('.annotated-text-cell');
        const psId = cell.dataset.psId;

        // Calculate text offsets
        const textContent = cell.dataset.originalText;
        const startOffset = textContent.indexOf(selectedText);
        const endOffset = startOffset + selectedText.length;

        if (startOffset === -1) {
            console.error('Selected text not found in original text');
            return;
        }

        // Create annotation via AJAX
        createAnnotation(psId, startOffset, endOffset, tagCode, tagName);
    }

    function createAnnotation(psId, startOffset, endOffset, tagCode, tagName) {
        console.log('Creating annotation:', {psId, startOffset, endOffset, tagCode, tagName});
        const csrfToken = getCSRFToken();

        fetch('/admin/core/ps/create-annotation/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken,
            },
            body: JSON.stringify({
                ps_id: psId,
                start_offset: startOffset,
                end_offset: endOffset,
                tag_code: tagCode
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // Update the display
                updateAnnotationDisplay(psId);
                
                // Increment annotation count
                annotationCount++;
                updateAnnotationCounter();
                
                // Show success message
                showMessage('Annotation created successfully', 'success');
                
                // Keep the Save and Cancel buttons visible for continued editing
                // The user can continue adding more annotations or save/cancel
                console.log('Annotation created, keeping edit mode active for continued editing');
            } else {
                showMessage('Error creating annotation: ' + data.error, 'error');
            }
        })
        .catch(error => {
            console.error('Error creating annotation:', error);
            showMessage('Error creating annotation', 'error');
        })
        .finally(() => {
            // Clean up selection UI but keep edit mode active
            removeHighlights();
            if (tagPopup) {
                tagPopup.remove();
                tagPopup = null;
            }
            
            // Ensure Save and Cancel buttons are visible
            const cell = document.querySelector(`[data-ps-id="${psId}"]`);
            console.log('Looking for cell with psId:', psId);
            console.log('Found cell:', cell);
            
            if (cell) {
                const saveBtn = cell.querySelector('.annotation-save-btn');
                const cancelBtn = cell.querySelector('.annotation-cancel-btn');
                console.log('Found save button:', saveBtn);
                console.log('Found cancel button:', cancelBtn);
                console.log('Save button current display:', saveBtn ? saveBtn.style.display : 'not found');
                console.log('Cancel button current display:', cancelBtn ? cancelBtn.style.display : 'not found');
                
                if (saveBtn && cancelBtn) {
                    saveBtn.style.display = 'inline-block';
                    cancelBtn.style.display = 'inline-block';
                    console.log('Save and Cancel buttons made visible after annotation creation');
                    console.log('Save button new display:', saveBtn.style.display);
                    console.log('Cancel button new display:', cancelBtn.style.display);
                } else {
                    console.log('Save or Cancel button not found in cell');
                }
            } else {
                console.log('Cell not found for psId:', psId);
            }
        });
    }

    function updateAnnotationDisplay(psId) {
        fetch(`/admin/core/ps/get-annotated_text/?ps_id=${psId}`)
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    const cell = document.querySelector(`[data-ps-id="${psId}"]`);
                    if (cell) {
                        const content = cell.querySelector('.annotated-content');
                        if (content) {
                            console.log('Updating annotation display, preserving buttons');
                            
                            // Store all buttons before update
                            const saveBtn = content.querySelector('.annotation-save-btn');
                            const cancelBtn = content.querySelector('.annotation-cancel-btn');
                            const addBtn = content.querySelector('.annotation-add-btn');
                            const removeBtn = content.querySelector('.annotation-remove-btn');
                            
                            // Create a container for the new text content
                            const textContainer = document.createElement('div');
                            textContainer.innerHTML = data.html;
                            
                            // Remove all existing text nodes and annotation spans, but keep buttons
                            const elementsToRemove = [];
                            for (const child of content.childNodes) {
                                if (child.nodeType === Node.TEXT_NODE || 
                                    (child.nodeType === Node.ELEMENT_NODE && 
                                     child.classList && 
                                     child.classList.contains('annotation'))) {
                                    elementsToRemove.push(child);
                                }
                            }
                            elementsToRemove.forEach(element => element.remove());
                            
                            // Insert the new text content before the first button
                            const firstButton = content.querySelector('button');
                            if (firstButton) {
                                content.insertBefore(textContainer, firstButton);
                            } else {
                                content.appendChild(textContainer);
                            }
                            
                            // Move the text content directly into the content div
                            while (textContainer.firstChild) {
                                content.insertBefore(textContainer.firstChild, textContainer);
                            }
                            textContainer.remove();
                            
                            console.log('Text content updated, buttons preserved');
                            console.log('Save button after update:', content.querySelector('.annotation-save-btn') ? 'found' : 'not found');
                            console.log('Cancel button after update:', content.querySelector('.annotation-cancel-btn') ? 'found' : 'not found');
                        }
                    }
                }
            })
            .catch(error => {
                console.error('Error updating annotation display:', error);
            });
    }

    function startAnnotationEdit(button) {
        console.log('Starting annotation edit...');
        const cell = button.closest('.annotated-text-cell');
        const psId = cell.dataset.psId;
        
        // Check if this is the new button system (Add/Remove/Save/Cancel)
        if (button.classList.contains('annotation-add-btn') || 
            button.classList.contains('annotation-remove-btn') ||
            button.classList.contains('annotation-save-btn') ||
            button.classList.contains('annotation-cancel-btn')) {
            console.log('New button system detected, letting button_fix.js handle button logic');
            // Don't return early - let the text selection logic still work
            // The button_fix.js will handle the button state changes
        }
        
        // Toggle edit mode (old system) - only if not using new button system
        if (!button.classList.contains('annotation-add-btn') && 
            !button.classList.contains('annotation-remove-btn') &&
            !button.classList.contains('annotation-save-btn') &&
            !button.classList.contains('annotation-cancel-btn')) {
            
            const content = cell.querySelector('.annotated-content');
            content.classList.toggle('edit-mode');
            
            if (content.classList.contains('edit-mode')) {
                button.textContent = 'Save';
                // Enable text selection
                content.style.userSelect = 'text';
                content.style.webkitUserSelect = 'text';
                console.log('Edit mode enabled (old system)');
            } else {
                button.textContent = 'Edit Annotations';
                // Disable text selection
                content.style.userSelect = 'none';
                content.style.webkitUserSelect = 'none';
                console.log('Edit mode disabled (old system)');
            }
        }
    }

    function startAnnotationChronometer() {
        const startTime = Date.now();
        
        annotationTimer = setInterval(() => {
            const elapsed = Math.floor((Date.now() - startTime) / 1000);
            const minutes = Math.floor(elapsed / 60);
            const seconds = elapsed % 60;
            
            // Update chronometer display if it exists
            const chronometer = document.querySelector('.annotation-chronometer');
            if (chronometer) {
                chronometer.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
            }
        }, 1000);
    }

    function updateAnnotationCounter() {
        const counter = document.querySelector('.annotation-counter');
        if (counter) {
            counter.textContent = annotationCount;
        }
    }

    function showMessage(message, type) {
        // Create message element
        const messageDiv = document.createElement('div');
        messageDiv.className = `annotation-message ${type}`;
        messageDiv.textContent = message;
        messageDiv.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 10px 15px;
            border-radius: 4px;
            color: white;
            z-index: 1001;
            ${type === 'success' ? 'background: #4caf50;' : 'background: #f44336;'}
        `;

        document.body.appendChild(messageDiv);

        // Remove after 3 seconds
        setTimeout(() => {
            if (messageDiv.parentNode) {
                messageDiv.parentNode.removeChild(messageDiv);
            }
        }, 3000);
    }

    function getCSRFToken() {
        const token = document.querySelector('[name=csrfmiddlewaretoken]');
        return token ? token.value : '';
    }

    // Add annotation tooltip functionality
    document.addEventListener('mouseover', function(event) {
        if (event.target.classList.contains('annotation')) {
            const annotationId = event.target.dataset.annotationId;
            const tagName = event.target.dataset.tagName;
            
            // Create tooltip
            const tooltip = document.createElement('div');
            tooltip.className = 'annotation-tooltip';
            tooltip.textContent = `Tag: ${tagName}`;
            tooltip.style.cssText = `
                position: absolute;
                background: #333;
                color: white;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 12px;
                z-index: 1002;
                pointer-events: none;
            `;
            
            tooltip.style.left = (event.pageX + 10) + 'px';
            tooltip.style.top = (event.pageY - 30) + 'px';
            
            document.body.appendChild(tooltip);
            
            // Store reference for removal
            event.target.tooltip = tooltip;
        }
    });

    document.addEventListener('mouseout', function(event) {
        if (event.target.classList.contains('annotation') && event.target.tooltip) {
            event.target.tooltip.remove();
            event.target.tooltip = null;
        }
    });

    // Clean up on page unload
    window.addEventListener('beforeunload', function() {
        if (annotationTimer) {
            clearInterval(annotationTimer);
        }
    });

    // Make functions globally available for debugging
    window.startAnnotationEdit = startAnnotationEdit;
    window.annotationEditing = {
        initialize: initializeAnnotationEditing,
        startEdit: startAnnotationEdit,
        createAnnotation: createAnnotation,
        updateDisplay: updateAnnotationDisplay
    };

    console.log('Annotation editing script fully loaded and initialized');

})();
