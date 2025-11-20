/**
 * JavaScript for QU name_old field with tag insertion via UnifiedAnnotation
 * Simple: plain text input with tag dropdown, creates UnifiedAnnotation records
 */

document.addEventListener('DOMContentLoaded', function() {
    // Cache for tag names
    const tagCache = {};
    
    // Fetch tag names for a given ID
    function getTagName(tagId) {
        if (tagCache[tagId]) {
            return tagCache[tagId];
        }
        const option = document.querySelector(`option[value="${tagId}"]`);
        if (option) {
            tagCache[tagId] = option.textContent.trim();
            return tagCache[tagId];
        }
        return '';
    }
    
    // Toggle between preview and edit mode
    function toggleEditMode(quId, showEdit) {
        const editor = document.querySelector(`.qu-name-editor[data-qu-id="${quId}"]`);
        if (!editor) return;
        
        const previewMode = editor.querySelector('.qu-name-preview-mode');
        const editMode = editor.querySelector('.qu-name-edit-mode');
        
        if (showEdit) {
            previewMode.style.display = 'none';
            editMode.style.display = 'block';
            
            // Re-attach handlers to Save and Cancel buttons when showing edit mode
            // (they might not have been attached if edit mode was hidden during initialization)
            const saveBtn = editMode.querySelector('.qu-save-btn');
            const cancelBtn = editMode.querySelector('.qu-cancel-btn');
            
            if (saveBtn) {
                console.log('Re-attaching Save button handlers for QU', quId, 'saveBtn:', saveBtn);  // Debug
                // Force pointer-events
                saveBtn.style.setProperty('pointer-events', 'auto', 'important');
                saveBtn.style.setProperty('position', 'relative', 'important');
                saveBtn.style.setProperty('z-index', '1000', 'important');
                
                // Remove ALL existing handlers first
                const newSaveBtn = saveBtn.cloneNode(true);
                saveBtn.parentNode.replaceChild(newSaveBtn, saveBtn);
                const freshSaveBtn = editMode.querySelector('.qu-save-btn');
                
                // Add handlers to fresh button
                freshSaveBtn.onclick = function(e) {
                    console.log('Save button onclick fired!', quId, e);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    console.log('Calling saveNameAndUpdatePreview for QU', quId);  // Debug
                    saveNameAndUpdatePreview(quId);
                    return false;
                };
                
                freshSaveBtn.addEventListener('click', function(e) {
                    console.log('Save button addEventListener (capture) fired!', quId, e);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    console.log('Calling saveNameAndUpdatePreview from capture handler for QU', quId);  // Debug
                    saveNameAndUpdatePreview(quId);
                    return false;
                }, true);
                
                freshSaveBtn.addEventListener('mousedown', function(e) {
                    console.log('Save button mousedown fired!', quId);  // Debug
                    e.stopPropagation();
                    // Don't prevent default - we want click to fire
                }, true);
            }
            
            if (cancelBtn) {
                console.log('Re-attaching Cancel button handlers for QU', quId);  // Debug
                // Force pointer-events
                cancelBtn.style.setProperty('pointer-events', 'auto', 'important');
                cancelBtn.style.setProperty('position', 'relative', 'important');
                cancelBtn.style.setProperty('z-index', '1000', 'important');
                
                // Remove existing handlers
                cancelBtn.onclick = null;
                cancelBtn.removeAttribute('onclick');
                
                // Add handlers
                cancelBtn.onclick = function(e) {
                    console.log('Cancel button onclick fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, false);
                    return false;
                };
                
                cancelBtn.addEventListener('click', function(e) {
                    console.log('Cancel button addEventListener (capture) fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, false);
                    return false;
                }, true);
            }
            
            // Focus the input
            const nameInput = editMode.querySelector('.qu-name-input');
            if (nameInput) {
                setTimeout(() => nameInput.focus(), 100);
            }
        } else {
            editMode.style.display = 'none';
            previewMode.style.display = 'flex';
        }
    }
    
    // Insert tag name into text input at cursor position
    function insertTagName(quId, tagId) {
        const editor = document.querySelector(`.qu-name-editor[data-qu-id="${quId}"]`);
        if (!editor) return;
        
        const nameInput = editor.querySelector('.qu-name-input');
        if (!nameInput) return;
        
        const tagName = getTagName(tagId);
        if (!tagName) return;
        
        // Get cursor position
        const cursorPos = nameInput.selectionStart || nameInput.value.length;
        const textBefore = nameInput.value.substring(0, cursorPos);
        const textAfter = nameInput.value.substring(nameInput.selectionEnd || cursorPos);
        
        // Insert tag name (plain text, no markers)
        nameInput.value = textBefore + tagName + textAfter;
        
        // Set cursor position after inserted tag
        const newCursorPos = cursorPos + tagName.length;
        nameInput.setSelectionRange(newCursorPos, newCursorPos);
        nameInput.focus();
        
        // Create UnifiedAnnotation for this tag (in name field)
        createAnnotation(quId, tagId, cursorPos, cursorPos + tagName.length, tagName, 'name');
    }
    
    // Create UnifiedAnnotation record via AJAX
    function createAnnotation(quId, tagId, startOffset, endOffset, snippet, field) {
        field = field || 'name';  // Default to name
        
        // Get the base URL from the current page location
        const baseUrl = window.location.origin + window.location.pathname;
        const saveUrl = baseUrl.replace(/\/$/, '') + '/add_qu_annotation/';
        
        console.log('Creating annotation:', { quId, tagId, startOffset, endOffset, snippet, field, saveUrl });  // Debug
        
        fetch(saveUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                qu_id: quId,
                annotation_type: 'tag',
                target_id: tagId,
                start_offset: startOffset,
                end_offset: endOffset,
                snippet: snippet,
                field: field  // Specify we're annotating name field
            })
        })
        .then(response => {
            console.log('Annotation response received:', response);  // Debug
            return response.json();
        })
        .then(data => {
            console.log('Annotation response data:', data);  // Debug
            if (!data.success) {
                console.error('Annotation error:', data.error);
                alert('Error creating annotation: ' + (data.error || 'Unknown error'));
            } else {
                console.log('Annotation created successfully');  // Debug
            }
            // Don't update preview automatically - let user save manually
        })
        .catch(error => {
            console.error('Annotation error:', error);
            alert('Error creating annotation: ' + error.message);
        });
    }
    
    // Save name and update preview, then switch back to preview mode
    function saveNameAndUpdatePreview(quId) {
        console.log('saveNameAndUpdatePreview called for QU', quId);  // Debug
        const editor = document.querySelector(`.qu-name-editor[data-qu-id="${quId}"]`);
        if (!editor) {
            console.error('Editor not found for QU', quId);
            return;
        }
        
        const nameInput = editor.querySelector('.qu-name-input');
        if (!nameInput) {
            console.error('Name input not found for QU', quId);
            return;
        }
        
        const name = nameInput.value.trim();
        console.log('Saving name:', name, 'for QU', quId);  // Debug
        
        // Get the base URL from the current page location
        const baseUrl = window.location.origin + window.location.pathname;
        const saveUrl = baseUrl.replace(/\/$/, '') + '/save_qu_name/';
        console.log('Save URL:', saveUrl);  // Debug
        
        fetch(saveUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                qu_id: quId,
                name: name
            })
        })
        .then(response => {
            console.log('Save response received:', response);  // Debug
            return response.json();
        })
        .then(data => {
            console.log('Save response data:', data);  // Debug
            if (data.success) {
                // Update preview with rendered HTML from server
                const previewContent = editor.querySelector('.qu-name-preview-content');
                if (previewContent && data.preview_html) {
                    previewContent.innerHTML = data.preview_html;
                }
                // Switch back to preview mode
                toggleEditMode(quId, false);
            } else {
                console.error('Save error:', data.error);
                alert('Error saving: ' + (data.error || 'Unknown error'));
            }
        })
        .catch(error => {
            console.error('Save error:', error);
            alert('Error saving: ' + error.message);
        });
    }
    
    // Update preview (fetch rendered HTML from server) - used during editing
    function updatePreview(quId) {
        const editor = document.querySelector(`.qu-name-editor[data-qu-id="${quId}"]`);
        if (!editor) return;
        
        const nameInput = editor.querySelector('.qu-name-input');
        if (!nameInput) return;
        
        const name = nameInput.value.trim();
        
        const saveUrl = document.querySelector('form#changelist-form')?.action.replace(/\/$/, '') + 'save_qu_name/';
        
        fetch(saveUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                qu_id: quId,
                name: name
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // Update preview content (but stay in edit mode)
                const previewContent = editor.querySelector('.qu-name-preview-content');
                if (previewContent && data.preview_html) {
                    previewContent.innerHTML = data.preview_html;
                }
            }
        })
        .catch(error => {
            console.error('Preview update error:', error);
        });
    }
    
    // Initialize all name editors
    function initializeNameEditors() {
        const editors = document.querySelectorAll('.qu-name-editor');
        
        editors.forEach(function(editor) {
            const quId = editor.getAttribute('data-qu-id');
            
            // Find the table row and cell containing this editor
            const tableRow = editor.closest('tr');
            const tableCell = editor.closest('td');
            
            // Find and disable any anchor tag wrapping the editor (Django admin wraps first column)
            const wrappingAnchor = editor.closest('a[href*="/change/"]');
            if (wrappingAnchor && wrappingAnchor.contains(editor)) {
                // CRITICAL: Store original href but prevent navigation via click handler
                wrappingAnchor.dataset.originalHref = wrappingAnchor.href;
                wrappingAnchor.removeAttribute('href');  // Remove href entirely
                wrappingAnchor.removeAttribute('onclick');  // Remove any onclick handlers
                wrappingAnchor.onclick = null;  // Clear onclick property
                wrappingAnchor.style.cursor = 'default';
                
                // CRITICAL: Ensure pointer-events allows clicks (remove any none)
                wrappingAnchor.style.setProperty('pointer-events', 'auto', 'important');
                
                // Add click handler to anchor to prevent navigation when clicking editor elements
                wrappingAnchor.addEventListener('click', function(e) {
                    console.log('Anchor click handler fired for QU', quId, 'target:', e.target);  // Debug
                    // Allow clicks on buttons and inputs to proceed (they'll stop propagation)
                    const isButton = e.target.closest('.qu-edit-btn, .qu-save-btn, .qu-cancel-btn');
                    const isInput = e.target.closest('.qu-name-input, .qu-tag-select');
                    const isEditor = e.target.closest('.qu-name-editor');
                    
                    if (isButton) {
                        console.log('Anchor detected button click, allowing it', quId);  // Debug
                        // Let the button handlers handle it (they'll stop propagation)
                        // Don't prevent default here - let the specific handlers do it
                        return;
                    }
                    
                    if (isInput || isEditor) {
                        // Let input handlers handle it
                        return;
                    }
                    
                    // For other clicks on the anchor, prevent navigation
                    console.log('Anchor preventing navigation for QU', quId);  // Debug
                    e.preventDefault();
                    e.stopPropagation();
                }, false);  // Use bubbling phase so button handlers run first
                
                // Also add mousedown handler to anchor
                wrappingAnchor.addEventListener('mousedown', function(e) {
                    const isButton = e.target.closest('.qu-edit-btn, .qu-save-btn, .qu-cancel-btn');
                    if (isButton) {
                        console.log('Anchor mousedown detected button, allowing it', quId);  // Debug
                        // Don't prevent - let button receive mousedown
                        return;
                    }
                }, false);
            }
            
            if (tableRow) {
                // Store original onclick if it exists, then remove it
                if (tableRow.onclick) {
                    tableRow._originalOnclick = tableRow.onclick;
                    tableRow.onclick = null;
                }
                
                // Intercept clicks on the row - but allow button clicks to proceed
                tableRow.addEventListener('click', function(e) {
                    // If clicking on buttons/inputs, don't prevent - let them handle it
                    if (e.target.closest('.qu-edit-btn') ||
                        e.target.closest('.qu-save-btn') ||
                        e.target.closest('.qu-cancel-btn') ||
                        e.target.closest('.qu-name-input') ||
                        e.target.closest('.qu-tag-select')) {
                        // Stop propagation to prevent row navigation, but don't prevent default
                        e.stopPropagation();
                        return true;  // Let the button handle it
                    }
                    // For other editor elements, prevent row navigation
                    if (e.target.closest('.qu-name-editor') || 
                        e.target.closest('.qu-name-preview-content')) {
                        e.stopPropagation();
                        e.stopImmediatePropagation();
                        e.preventDefault();
                        return false;
                    }
                }, false);  // Bubbling phase - runs AFTER button handlers
                
                // Intercept mousedown - but allow button mousedown
                tableRow.addEventListener('mousedown', function(e) {
                    // If clicking on buttons/inputs, just stop propagation
                    if (e.target.closest('.qu-edit-btn') ||
                        e.target.closest('.qu-save-btn') ||
                        e.target.closest('.qu-cancel-btn') ||
                        e.target.closest('.qu-name-input') ||
                        e.target.closest('.qu-tag-select')) {
                        e.stopPropagation();
                        // Don't prevent default - let button receive mousedown
                        return true;
                    }
                    // For other editor elements, prevent
                    if (e.target.closest('.qu-name-editor')) {
                        e.stopPropagation();
                        e.stopImmediatePropagation();
                    }
                }, false);  // Bubbling phase
            }
            
            // Edit button - switch to edit mode
            const editBtn = editor.querySelector('.qu-edit-btn');
            if (editBtn) {
                // Force pointer-events on button itself
                editBtn.style.setProperty('pointer-events', 'auto', 'important');
                editBtn.style.setProperty('position', 'relative', 'important');
                editBtn.style.setProperty('z-index', '1000', 'important');
                
                // Remove any existing handlers
                editBtn.onclick = null;
                editBtn.removeAttribute('onclick');
                
                // Add mousedown handler FIRST (runs before click)
                editBtn.addEventListener('mousedown', function(e) {
                    console.log('Edit button mousedown fired!', quId, e);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    // Don't prevent default on mousedown - we want click to fire
                }, true);  // Capture phase
                
                // Add click handler directly to button
                editBtn.onclick = function(e) {
                    console.log('Edit button onclick fired!', quId, e);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, true);
                    return false;
                };
                
                // Also addEventListener as backup (capture phase)
                editBtn.addEventListener('click', function(e) {
                    console.log('Edit button addEventListener (capture) fired!', quId, e);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, true);
                    return false;
                }, true);  // Capture phase - runs before anchor handler
                
                // Also addEventListener in bubbling phase as another backup
                editBtn.addEventListener('click', function(e) {
                    console.log('Edit button addEventListener (bubble) fired!', quId, e);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, true);
                    return false;
                }, false);  // Bubbling phase
            }
            
            // Cancel button - switch back to preview mode
            const cancelBtn = editor.querySelector('.qu-cancel-btn');
            if (cancelBtn) {
                // Force pointer-events on button itself
                cancelBtn.style.setProperty('pointer-events', 'auto', 'important');
                cancelBtn.style.setProperty('position', 'relative', 'important');
                cancelBtn.style.setProperty('z-index', '1000', 'important');
                
                // Remove any existing handlers
                cancelBtn.onclick = null;
                cancelBtn.removeAttribute('onclick');
                
                // Add click handler directly to button
                cancelBtn.onclick = function(e) {
                    console.log('Cancel button onclick fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, false);
                    return false;
                };
                
                // Also addEventListener as backup (capture phase)
                cancelBtn.addEventListener('click', function(e) {
                    console.log('Cancel button addEventListener (capture) fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, false);
                    return false;
                }, true);  // Capture phase
                
                // Also addEventListener in bubbling phase as another backup
                cancelBtn.addEventListener('click', function(e) {
                    console.log('Cancel button addEventListener (bubble) fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    toggleEditMode(quId, false);
                    return false;
                }, false);  // Bubbling phase
            }
            
            // Save button
            const saveBtn = editor.querySelector('.qu-save-btn');
            if (saveBtn) {
                // Force pointer-events on button itself
                saveBtn.style.setProperty('pointer-events', 'auto', 'important');
                saveBtn.style.setProperty('position', 'relative', 'important');
                saveBtn.style.setProperty('z-index', '1000', 'important');
                
                // Remove any existing handlers
                saveBtn.onclick = null;
                saveBtn.removeAttribute('onclick');
                
                // Add click handler directly to button
                saveBtn.onclick = function(e) {
                    console.log('Save button onclick fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    saveNameAndUpdatePreview(quId);
                    return false;
                };
                
                // Also addEventListener as backup (capture phase)
                saveBtn.addEventListener('click', function(e) {
                    console.log('Save button addEventListener (capture) fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    saveNameAndUpdatePreview(quId);
                    return false;
                }, true);  // Capture phase
                
                // Also addEventListener in bubbling phase as another backup
                saveBtn.addEventListener('click', function(e) {
                    console.log('Save button addEventListener (bubble) fired!', quId);  // Debug
                    e.stopPropagation();
                    e.stopImmediatePropagation();
                    e.preventDefault();
                    saveNameAndUpdatePreview(quId);
                    return false;
                }, false);  // Bubbling phase
            }
            
            // Tag insertion handler
            const tagSelect = editor.querySelector('.qu-tag-select');
            if (tagSelect) {
                tagSelect.addEventListener('change', function(e) {
                    e.stopPropagation();
                    if (this.value) {
                        insertTagName(quId, this.value);
                        this.value = ''; // Reset dropdown
                    }
                });
            }
            
            // Name input - prevent row click navigation
            const nameInput = editor.querySelector('.qu-name-input');
            if (nameInput) {
                // Prevent row click navigation - use capture phase
                ['click', 'mousedown', 'mouseup', 'focus'].forEach(function(eventType) {
                    nameInput.addEventListener(eventType, function(e) {
                        e.stopPropagation();
                        e.stopImmediatePropagation();
                    }, true);
                });
            }
            
            // Prevent tag select from triggering row click
            if (tagSelect) {
                ['click', 'mousedown', 'mouseup'].forEach(function(eventType) {
                    tagSelect.addEventListener(eventType, function(e) {
                        e.stopPropagation();
                        e.stopImmediatePropagation();
                    }, true);
                });
            }
        });
    }
    
    // Initialize on page load
    initializeNameEditors();
    
    // Re-initialize when list is updated
    const observer = new MutationObserver(function(mutations) {
        let shouldInit = false;
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList' && mutation.addedNodes.length > 0) {
                mutation.addedNodes.forEach(function(node) {
                    if (node.nodeType === 1 && (node.classList.contains('qu-name-editor') || node.querySelector('.qu-name-editor'))) {
                        shouldInit = true;
                    }
                });
            }
        });
        if (shouldInit) {
            setTimeout(function() {
                initializeNameEditors();
            }, 100);
        }
    });
    
    // CRITICAL: Intercept clicks at document level in CAPTURE phase BEFORE Django admin handlers
    document.addEventListener('click', function(e) {
        // Check if clicking on any QU editor button
        const editBtn = e.target.closest('.qu-edit-btn');
        const saveBtn = e.target.closest('.qu-save-btn');
        const cancelBtn = e.target.closest('.qu-cancel-btn');
        
        // Also check if target itself is a button
        const isEditBtn = e.target.classList && e.target.classList.contains('qu-edit-btn');
        const isSaveBtn = e.target.classList && e.target.classList.contains('qu-save-btn');
        const isCancelBtn = e.target.classList && e.target.classList.contains('qu-cancel-btn');
        
        if (editBtn || isEditBtn) {
            const quId = (editBtn || e.target).getAttribute('data-qu-id');
            console.log('Document-level handler: Edit button clicked!', quId);  // Debug
            e.stopPropagation();
            e.stopImmediatePropagation();
            e.preventDefault();
            toggleEditMode(quId, true);
            return false;
        }
        
        if (saveBtn || isSaveBtn) {
            const quId = (saveBtn || e.target).getAttribute('data-qu-id');
            console.log('Document-level handler: Save button clicked!', quId, 'target:', e.target, 'saveBtn:', saveBtn, 'isSaveBtn:', isSaveBtn);  // Debug
            e.stopPropagation();
            e.stopImmediatePropagation();
            e.preventDefault();
            console.log('About to call saveNameAndUpdatePreview for QU', quId);  // Debug
            try {
                saveNameAndUpdatePreview(quId);
            } catch (error) {
                console.error('Error calling saveNameAndUpdatePreview:', error);  // Debug
            }
            return false;
        }
        
        if (cancelBtn || isCancelBtn) {
            const quId = (cancelBtn || e.target).getAttribute('data-qu-id');
            console.log('Document-level handler: Cancel button clicked!', quId);  // Debug
            e.stopPropagation();
            e.stopImmediatePropagation();
            e.preventDefault();
            toggleEditMode(quId, false);
            return false;
        }
    }, true);  // CAPTURE PHASE - runs BEFORE all other handlers
    
    const resultList = document.getElementById('result_list');
    if (resultList) {
        observer.observe(resultList, { childList: true, subtree: true });
        
        // Use event delegation to handle Edit button clicks (since anchor blocks pointer events)
        resultList.addEventListener('click', function(e) {
            // When anchor has pointer-events: none, e.target will be the anchor, not the button
            // So we need to check if the click happened within a button's bounds
            let clickedButton = null;
            let buttonType = null;
            
            // First try direct match (in case pointer-events works)
            if (e.target.classList.contains('qu-edit-btn')) {
                clickedButton = e.target;
                buttonType = 'edit';
            } else if (e.target.classList.contains('qu-save-btn')) {
                clickedButton = e.target;
                buttonType = 'save';
            } else if (e.target.classList.contains('qu-cancel-btn')) {
                clickedButton = e.target;
                buttonType = 'cancel';
            } else {
                // Check if click is inside an anchor that contains a button
                const anchor = e.target.closest('a[href*="/change/"]');
                if (anchor) {
                    // Find buttons within this anchor
                    const editBtn = anchor.querySelector('.qu-edit-btn');
                    const saveBtn = anchor.querySelector('.qu-save-btn');
                    const cancelBtn = anchor.querySelector('.qu-cancel-btn');
                    
                    // Get click coordinates relative to anchor
                    const rect = anchor.getBoundingClientRect();
                    const x = e.clientX - rect.left;
                    const y = e.clientY - rect.top;
                    
                    // Check which button contains these coordinates
                    if (editBtn) {
                        const btnRect = editBtn.getBoundingClientRect();
                        const btnX = btnRect.left - rect.left;
                        const btnY = btnRect.top - rect.top;
                        if (x >= btnX && x <= btnX + btnRect.width && y >= btnY && y <= btnY + btnRect.height) {
                            clickedButton = editBtn;
                            buttonType = 'edit';
                        }
                    }
                    if (!clickedButton && saveBtn) {
                        const btnRect = saveBtn.getBoundingClientRect();
                        const btnX = btnRect.left - rect.left;
                        const btnY = btnRect.top - rect.top;
                        if (x >= btnX && x <= btnX + btnRect.width && y >= btnY && y <= btnY + btnRect.height) {
                            clickedButton = saveBtn;
                            buttonType = 'save';
                        }
                    }
                    if (!clickedButton && cancelBtn) {
                        const btnRect = cancelBtn.getBoundingClientRect();
                        const btnX = btnRect.left - rect.left;
                        const btnY = btnRect.top - rect.top;
                        if (x >= btnX && x <= btnX + btnRect.width && y >= btnY && y <= btnY + btnRect.height) {
                            clickedButton = cancelBtn;
                            buttonType = 'cancel';
                        }
                    }
                }
            }
            
            // Handle the button click
            if (clickedButton) {
                const quId = clickedButton.getAttribute('data-qu-id');
                console.log('Button clicked via delegation!', buttonType, quId);  // Debug
                e.stopPropagation();
                e.stopImmediatePropagation();
                e.preventDefault();
                
                if (buttonType === 'edit') {
                    toggleEditMode(quId, true);
                } else if (buttonType === 'save') {
                    saveNameAndUpdatePreview(quId);
                } else if (buttonType === 'cancel') {
                    toggleEditMode(quId, false);
                }
                return false;
            }
            
            // Check if clicking on other editor elements
            const nameEditor = e.target.closest('.qu-name-editor');
            const nameInput = e.target.closest('.qu-name-input');
            const tagSelect = e.target.closest('.qu-tag-select');
            
            // Prevent row navigation for all editor elements
            if (nameEditor || nameInput || tagSelect) {
                e.stopPropagation();
                e.stopImmediatePropagation();
                e.preventDefault();
                return false;
            }
        }, true);  // Capture phase - runs BEFORE bubbling phase
        
        // Also intercept mousedown (Django admin often uses mousedown)
        resultList.addEventListener('mousedown', function(e) {
            const nameEditor = e.target.closest('.qu-name-editor');
            const nameInput = e.target.closest('.qu-name-input');
            const tagSelect = e.target.closest('.qu-tag-select');
            
            if (nameEditor || nameInput || tagSelect) {
                e.stopPropagation();
                e.stopImmediatePropagation();
                e.preventDefault();
                return false;
            }
        }, true);
        
        // Prevent row navigation by intercepting clicks on table cells containing name editor
        resultList.addEventListener('click', function(e) {
            const td = e.target.closest('td.field-name_with_tags');
            if (td && td.querySelector('.qu-name-editor')) {
                // Only prevent if clicking outside the actual input/select elements
                if (!e.target.closest('.qu-name-input') && 
                    !e.target.closest('.qu-tag-select') && 
                    !e.target.closest('a')) {
                    // Allow clicks on the Edit button, but prevent row navigation
                    if (!e.target.closest('a[href*="/change/"]')) {
                        e.stopPropagation();
                        e.stopImmediatePropagation();
                        e.preventDefault();
                        return false;
                    }
                }
            }
        }, true);
    }
    
    // Also prevent at document level as a last resort
    document.addEventListener('click', function(e) {
        if (e.target.closest('.qu-name-editor') || 
            e.target.closest('.qu-name-input') || 
            e.target.closest('.qu-tag-select')) {
            e.stopPropagation();
            e.stopImmediatePropagation();
        }
    }, true);
    
    document.addEventListener('mousedown', function(e) {
        if (e.target.closest('.qu-name-editor') || 
            e.target.closest('.qu-name-input') || 
            e.target.closest('.qu-tag-select')) {
            e.stopPropagation();
            e.stopImmediatePropagation();
        }
    }, true);
    
    // Helper to get CSRF token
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
    
    // Style the name editor
    const style = document.createElement('style');
    style.textContent = `
        .qu-name-editor {
            padding: 5px;
            position: relative;
            z-index: 10;
        }
        .qu-name-editor input[type="text"],
        .qu-name-editor select {
            position: relative;
            z-index: 11;
        }
        .qu-name-editor input[type="text"] {
            font-size: 12px;
            padding: 4px;
        }
        .qu-name-preview {
            word-wrap: break-word;
        }
        /* Prevent row highlighting when hovering over name editor */
        #result_list tr:hover .qu-name-editor {
            background: transparent;
        }
        /* Make sure name editor doesn't trigger row click */
        #result_list tr .qu-name-editor {
            pointer-events: auto;
        }
        /* Disable row click for rows with name editor */
        #result_list tr:has(.qu-name-editor) {
            cursor: default;
        }
        #result_list tr:has(.qu-name-editor) td.field-name_with_tags {
            cursor: default;
        }
        /* Ensure buttons and links in editor are clickable and have high z-index */
        .qu-name-editor button,
        .qu-name-editor a {
            position: relative;
            z-index: 1000;
            pointer-events: auto !important;
        }
        /* Prevent row highlighting when hovering over name editor */
        #result_list tr:has(.qu-name-editor):hover {
            background-color: inherit !important;
        }
    `;
    document.head.appendChild(style);
});
