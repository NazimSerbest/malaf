/**
 * Button Fix JavaScript
 * Handles button functionality and fixes issues with annotation buttons
 */


// Initialize immediately if DOM is already loaded
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
        initializeButtonFix();
    });
} else {
    initializeButtonFix();
}

// Also initialize when HTMX updates content
document.addEventListener('htmx:afterSwap', function() {
    initializeButtonFix();
});

// Also try to initialize after a short delay to catch any late-rendered content
setTimeout(function() {
    initializeButtonFix();
}, 1000);

// Try multiple times to catch dynamically loaded content
setTimeout(function() {
    initializeButtonFix();
}, 2000);

setTimeout(function() {
    initializeButtonFix();
}, 3000);

function initializeButtonFix() {
    // Find all buttons and name cells
    const allButtons = document.querySelectorAll('button');
    const nameCells = document.querySelectorAll('.name-cell-with-controls');
    
    // Handle annotation add buttons
    const addButtons = document.querySelectorAll('.annotation-add-btn');
    addButtons.forEach(function(button, index) {
        // Remove existing listeners to prevent duplicates
        button.removeEventListener('click', handleAddButtonClick);
        button.addEventListener('click', handleAddButtonClick);
    });
    
    // Handle annotation remove buttons
    const removeButtons = document.querySelectorAll('.annotation-remove-btn');
    removeButtons.forEach(function(button, index) {
        button.removeEventListener('click', handleRemoveButtonClick);
        button.addEventListener('click', handleRemoveButtonClick);
    });
    
    // If no buttons found, check name cells for buttons
    if (addButtons.length === 0 && removeButtons.length === 0) {
        nameCells.forEach(function(cell, index) {
            const buttons = cell.querySelectorAll('button');
            buttons.forEach((btn, btnIndex) => {
                if (btn.textContent.includes('Add') || btn.textContent.includes('Remove')) {
                    if (btn.textContent.includes('Add')) {
                        btn.addEventListener('click', function(event) {
                            handleAddButtonClick(event, btn);
                        });
                    } else if (btn.textContent.includes('Remove')) {
                        btn.addEventListener('click', function(event) {
                            handleRemoveButtonClick(event, btn);
                        });
                    }
                }
            });
        });
    }
    
    // Fallback: search all buttons on the page for Add/Remove text
    if (addButtons.length === 0 && removeButtons.length === 0) {
        const allButtons = document.querySelectorAll('button');
        allButtons.forEach((btn, index) => {
            if (btn.textContent.trim() === 'Add' || btn.textContent.trim() === 'Remove') {
                if (btn.textContent.trim() === 'Add') {
                    btn.addEventListener('click', function(event) {
                        handleAddButtonClick(event, btn);
                    });
                } else if (btn.textContent.trim() === 'Remove') {
                    btn.addEventListener('click', function(event) {
                        handleRemoveButtonClick(event, btn);
                    });
                }
            }
        });
    }
}

function handleAddButtonClick(event) {
    event.preventDefault();
    event.stopPropagation();
    
    const button = event.target;
    
    const row = button.closest('tr');
    
    // Find the name cell with controls (where the buttons are now located)
    const nameCell = button.closest('.name-cell-with-controls');
    if (nameCell) {
        
        // Also try to find the content_text editable-cell in the same row for debugging
        const row = button.closest('tr');
        if (row) {
            const allCells = row.querySelectorAll('td, th');
            allCells.forEach((cell, index) => {
            });
            
            const annotatedTextCell = row.querySelector('.annotated-text-cell[data-field="content_text"]');
            
            // Also search for any div with annotated-text-cell class
            const allAnnotatedCells = document.querySelectorAll('.annotated-text-cell[data-field="content_text"]');
        }
        
        handleAnnotationAdd(button, nameCell);
    } else {
        
        // Debug: Let's see what's actually in the row
        const row = button.closest('tr');
        if (row) {
            const allCells = row.querySelectorAll('td, th');
            allCells.forEach((cell, index) => {
            });
            
            // Check for any div with name-cell-with-controls class
            const nameCellsInRow = row.querySelectorAll('.name-cell-with-controls');
            
            // Check for any div with content_text annotated-text-cell class
            const annotatedCellsInRow = row.querySelectorAll('.annotated-text-cell[data-field="content_text"]');
        }
        
        // Fallback: try to find the content_text cell in the same row
        const contentTextCell = row ? row.querySelector('.field-content_text_preview') : null;
        
        if (contentTextCell) {
            handleAnnotationAdd(button, contentTextCell);
        } else {
            alert('Add annotation functionality will be implemented.');
        }
    }
}

function handleRemoveButtonClick(event) {
    event.preventDefault();
    event.stopPropagation();
    
    const button = event.target;
    
    // Find the name cell with controls (where the buttons are now located)
    const nameCell = button.closest('.name-cell-with-controls');
    if (nameCell) {
        handleAnnotationRemove(button, nameCell);
    } else {
        // Fallback: try to find the content_text cell in the same row
        const row = button.closest('tr');
        const contentTextCell = row ? row.querySelector('.field-content_text_preview') : null;
        
        if (contentTextCell) {
            handleAnnotationRemove(button, contentTextCell);
        } else {
            alert('Remove annotation functionality will be implemented.');
        }
    }
}

function handleAnnotationAdd(button, cell) {
    // Get psId from the row, not the cell
    const row = button.closest('tr');
    const psId = row ? row.getAttribute('data-ps-id') : null;
    let annotatedTextCell = row ? row.querySelector('.field-content_text_preview') : null;
    
    
    // If not found with the specific selector, try to find any cell with content text
    if (!annotatedTextCell) {
        annotatedTextCell = row ? row.querySelector('td[class*="content_text"]') : null;
    }
    
    // If still not found, try to find any cell with data-ps-id matching our psId
    if (!annotatedTextCell) {
        annotatedTextCell = document.querySelector(`[data-ps-id="${psId}"].field-content_text_preview`);
    }
    
    // If still not found, try to find the content text cell by looking for the actual content
    if (!annotatedTextCell && row) {
        const cells = row.querySelectorAll('td');
        for (let cell of cells) {
            // Skip the name cell (first cell usually)
            if (cell.querySelector('.name-cell-with-controls')) continue;
            
            // Look for a cell that has the content text structure
            if (cell.innerHTML.includes('annotated-text-cell') || 
                cell.innerHTML.includes('data-field="content_text"') ||
                cell.innerHTML.includes('annotated-content') ||
                cell.classList.contains('field-content_text_preview')) {
                annotatedTextCell = cell;
                break;
            }
        }
    }
    
    if (!annotatedTextCell) {
        console.error('Could not find text cell for annotation. PS ID:', psId);
        console.error('Row:', row);
        console.error('Available cells in row:', row ? row.querySelectorAll('td') : 'No row found');
        alert('Could not find text cell for annotation');
        return;
    }
    
    // Enable text selection mode
    enableTextSelectionMode(annotatedTextCell, psId);
}

function handleAnnotationRemove(button, cell) {
    // Get psId from the row, not the cell
    const row = button.closest('tr');
    const psId = row ? row.getAttribute('data-ps-id') : null;
    let annotatedTextCell = row ? row.querySelector('.field-content_text_preview') : null;
    
    // If not found with the specific selector, try to find any cell with content text
    if (!annotatedTextCell) {
        annotatedTextCell = row ? row.querySelector('td[class*="content_text"]') : null;
    }
    
    // If still not found, try to find any cell with data-ps-id matching our psId
    if (!annotatedTextCell) {
        annotatedTextCell = document.querySelector(`[data-ps-id="${psId}"].field-content_text_preview`);
    }
    
    // If still not found, try to find the content text cell by looking for the actual content
    if (!annotatedTextCell && row) {
        const cells = row.querySelectorAll('td');
        for (let cell of cells) {
            // Skip the name cell (first cell usually)
            if (cell.querySelector('.name-cell-with-controls')) continue;
            
            // Look for a cell that has the content text structure
            if (cell.innerHTML.includes('annotated-text-cell') || 
                cell.innerHTML.includes('data-field="content_text"') ||
                cell.innerHTML.includes('annotated-content') ||
                cell.classList.contains('field-content_text_preview')) {
                annotatedTextCell = cell;
                break;
            }
        }
    }
    
    if (!annotatedTextCell) {
        console.error('Could not find text cell for annotation removal. PS ID:', psId);
        console.error('Row:', row);
        console.error('Available cells in row:', row ? row.querySelectorAll('td') : 'No row found');
        alert('Could not find text cell for annotation removal');
        return;
    }
    
    // Show existing annotations and allow removal
    showAnnotationRemovalMode(annotatedTextCell, psId);
}

function enableTextSelectionMode(textCell, psId) {
    console.log('Enabling text selection mode for PS ID:', psId);
    console.log('Text cell:', textCell);
    
    // Check if selection mode is already active to prevent duplicate interfaces
    if (textCell.getAttribute('data-selection-mode') === 'true') {
        console.log('Text selection mode already active, skipping');
        return;
    }
    
    // Also check if there are already instruction elements
    if (textCell.querySelector('.selection-instruction')) {
        console.log('Selection interface already exists, skipping');
        return;
    }
    
    // Add visual indicator that text selection is active
    textCell.style.border = '2px solid #007cba';
    textCell.style.backgroundColor = '#f0f8ff';
    textCell.setAttribute('data-selection-mode', 'true');
    
    // Make text selectable
    textCell.style.userSelect = 'text';
    textCell.style.webkitUserSelect = 'text';
    textCell.style.mozUserSelect = 'text';
    textCell.style.msUserSelect = 'text';
    
    // Add multiple event handlers for text selection
    const selectionHandler = function(event) {
        console.log('Selection event triggered:', event);
        handleTextSelection(event);
    };
    
    // Store the handler so we can remove it later
    textCell._selectionHandler = selectionHandler;
    
    // Add event listener to the annotated content div or fallback to textCell
    const annotatedContent = textCell.querySelector('.annotated-content');
    console.log('Looking for .annotated-content in textCell:', textCell);
    console.log('Found annotated content:', annotatedContent);
    console.log('TextCell children:', textCell.children);
    console.log('TextCell innerHTML:', textCell.innerHTML.substring(0, 200) + '...');
    
    if (annotatedContent) {
        console.log('Found annotated content:', annotatedContent);
        annotatedContent.style.userSelect = 'text';
        annotatedContent.style.webkitUserSelect = 'text';
        annotatedContent.style.mozUserSelect = 'text';
        annotatedContent.style.msUserSelect = 'text';
        
        // Only add the selection handler to the content div
        annotatedContent.addEventListener('mouseup', selectionHandler);
        annotatedContent.addEventListener('mouseup', function(event) {
            console.log('Mouseup event on annotated content:', event);
        });
    } else {
        console.log('No annotated content found, adding to textCell directly');
        textCell.addEventListener('mouseup', selectionHandler);
    }
    
    // Show instruction - add it to the content text cell, not the name cell
    
    // Load existing tags from the database
    loadExistingTags(textCell, psId);
}

function loadExistingTags(textCell, psId) {
    // Get existing tags from the database
    fetch('/admin/core/tag/get_tag_list/', {
        method: 'GET'
    })
    .then(response => response.json())
    .then(data => {
        if (data.tags && data.tags.length > 0) {
            createTagSelectionInterface(textCell, psId, data.tags);
        } else {
            // Fallback to common tags if database is empty
            const fallbackTags = [
                {code: 'PERSON', name: 'Person'},
                {code: 'PLACE', name: 'Place'},
                {code: 'OBJECT', name: 'Object'},
                {code: 'CONCEPT', name: 'Concept'},
                {code: 'ACTION', name: 'Action'}
            ];
            createTagSelectionInterface(textCell, psId, fallbackTags);
        }
    })
    .catch(error => {
        console.error('Error loading tags:', error);
        // Fallback to common tags
        const fallbackTags = [
            {code: 'PERSON', name: 'Person'},
            {code: 'PLACE', name: 'Place'},
            {code: 'OBJECT', name: 'Object'},
            {code: 'CONCEPT', name: 'Concept'},
            {code: 'ACTION', name: 'Action'}
        ];
        createTagSelectionInterface(textCell, psId, fallbackTags);
    });
}

function createTagSelectionInterface(textCell, psId, tags) {
    // Create tag selection container
    const tagContainer = document.createElement('div');
    tagContainer.className = 'tag-selection-container';
    tagContainer.style.cssText = 'margin: 5px 0; padding: 5px; border: 1px solid #ddd; border-radius: 3px; background: #f9f9f9;';
    
    // Add tag selection dropdown
    const tagSelect = document.createElement('select');
    tagSelect.className = 'tag-selection';
    tagSelect.style.cssText = 'margin: 5px 0; padding: 3px; border: 1px solid #ccc; border-radius: 3px; width: 100%;';
    
    // Add default option
    const defaultOption = document.createElement('option');
    defaultOption.value = '';
    defaultOption.textContent = 'Select a tag...';
    tagSelect.appendChild(defaultOption);
    
    // Add existing tags
    tags.forEach(tag => {
        const option = document.createElement('option');
        option.value = tag.id;
        option.textContent = `${tag.name} (ID: ${tag.id})`;
        tagSelect.appendChild(option);
    });
    
    tagContainer.appendChild(tagSelect);
    
    // Add "Create New Tag" option
    const newTagOption = document.createElement('option');
    newTagOption.value = '__CREATE_NEW__';
    newTagOption.textContent = 'Create New Tag...';
    tagSelect.appendChild(newTagOption);
    
    // Add new tag creation interface (initially hidden)
    const newTagContainer = document.createElement('div');
    newTagContainer.className = 'new-tag-container';
    newTagContainer.style.cssText = 'margin: 5px 0; padding: 5px; border: 1px solid #007cba; border-radius: 3px; background: #f0f8ff; display: none;';
    
    const newTagLabel = document.createElement('label');
    newTagLabel.textContent = 'New Tag:';
    newTagLabel.style.cssText = 'display: block; font-weight: bold; margin-bottom: 3px;';
    newTagContainer.appendChild(newTagLabel);
    
    const newTagCodeInput = document.createElement('input');
    newTagCodeInput.type = 'text';
    newTagCodeInput.placeholder = 'Tag Code (e.g., PERSON)';
    newTagCodeInput.style.cssText = 'width: 48%; margin-right: 2%; padding: 3px; border: 1px solid #ccc; border-radius: 3px;';
    newTagContainer.appendChild(newTagCodeInput);
    
    const newTagNameInput = document.createElement('input');
    newTagNameInput.type = 'text';
    newTagNameInput.placeholder = 'Tag Name (e.g., Person)';
    newTagNameInput.style.cssText = 'width: 48%; padding: 3px; border: 1px solid #ccc; border-radius: 3px;';
    newTagContainer.appendChild(newTagNameInput);
    
    const createNewTagBtn = document.createElement('button');
    createNewTagBtn.textContent = 'Create Tag';
    createNewTagBtn.style.cssText = 'margin: 5px 0; padding: 3px 8px; background: #17a2b8; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px;';
    createNewTagBtn.addEventListener('click', () => createNewTag(newTagCodeInput.value, newTagNameInput.value, tagSelect, newTagContainer));
    newTagContainer.appendChild(createNewTagBtn);
    
    tagContainer.appendChild(newTagContainer);
    
    // Show/hide new tag interface based on selection
    tagSelect.addEventListener('change', function() {
        if (this.value === '__CREATE_NEW__') {
            newTagContainer.style.display = 'block';
        } else {
            newTagContainer.style.display = 'none';
        }
    });
    
    textCell.appendChild(tagContainer);
    
    // Add create annotation button
    const createBtn = document.createElement('button');
    createBtn.type = 'button';  // Prevent form submission
    createBtn.textContent = 'Create Annotation';
    createBtn.style.cssText = 'margin: 5px; padding: 5px 10px; background: #28a745; color: white; border: none; border-radius: 3px; cursor: pointer;';
    createBtn.addEventListener('click', function(event) {
        event.preventDefault();
        event.stopPropagation();
        createAnnotationFromSelection(textCell, psId, tagSelect.value);
    });
    textCell.appendChild(createBtn);
    
    // Add cancel button
    const cancelBtn = document.createElement('button');
    cancelBtn.type = 'button';  // Prevent form submission
    cancelBtn.textContent = 'Cancel';
    cancelBtn.style.cssText = 'margin: 5px; padding: 5px 10px; background: #6c757d; color: white; border: none; border-radius: 3px; cursor: pointer;';
    cancelBtn.addEventListener('click', function(event) {
        event.preventDefault();
        event.stopPropagation();
        cancelTextSelection(textCell);
    });
    textCell.appendChild(cancelBtn);
}

function createNewTag(tagCode, tagName, tagSelect, newTagContainer) {
    if (!tagCode || !tagName) {
        alert('Please enter both tag code and tag name');
        return;
    }
    
    // Create new tag via AJAX
    fetch('/admin/core/tag/create_tag/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken') // This one might need CSRF token
        },
        body: JSON.stringify({
            code: tagCode,
            name: tagName
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Add the new tag to the dropdown
            const newOption = document.createElement('option');
            newOption.value = tagCode;
            newOption.textContent = `${tagName} (${tagCode})`;
            newOption.selected = true;
            
            // Insert before the "Create New Tag" option
            const createNewOption = tagSelect.querySelector('option[value="__CREATE_NEW__"]');
            tagSelect.insertBefore(newOption, createNewOption);
            
            // Hide the new tag container
            newTagContainer.style.display = 'none';
            
            // Clear the inputs
            newTagContainer.querySelector('input[placeholder*="Tag Code"]').value = '';
            newTagContainer.querySelector('input[placeholder*="Tag Name"]').value = '';
            
            alert('New tag created successfully!');
        } else {
            alert('Error creating tag: ' + (data.error || 'Unknown error'));
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error creating tag: ' + error.message);
    });
}

function handleTextSelection(event) {
    console.log('handleTextSelection called with event:', event);
    
    // Only handle text selection on the annotated content, not on form elements
    if (event.target.tagName === 'SELECT' || event.target.tagName === 'OPTION' || 
        event.target.tagName === 'BUTTON' || event.target.tagName === 'INPUT') {
        console.log('Ignoring selection on form element:', event.target.tagName);
        return;
    }
    
    const selection = window.getSelection();
    const selectedText = selection.toString().trim();
    
    console.log('Selection text:', selectedText);
    console.log('Selection range count:', selection.rangeCount);
    
    // Only proceed if there's actually a text selection
    if (selectedText.length === 0) {
        console.log('No text selected, ignoring selection event');
        return;
    }
    
    if (selectedText.length > 0) {
        console.log('Text selected:', selectedText);
        
        // Find the text cell that contains this selection - try multiple approaches
        let textCell = event.target && event.target.closest ? event.target.closest('.field-content_text_preview') : null;
        
        // If not found with specific selector, try any cell with content text
        if (!textCell) {
            textCell = event.target && event.target.closest ? event.target.closest('td[class*="content_text"]') : null;
        }
        
        // If still not found, try to find by looking up the DOM tree
        if (!textCell) {
            let element = event.target;
            while (element && element !== document.body) {
                if (element.classList && (element.classList.contains('field-content_text_preview') || 
                    element.classList.contains('annotated-text-cell'))) {
                    textCell = element;
                    break;
                }
                element = element.parentElement;
            }
        }
        
        if (textCell) {
            console.log('Found text cell:', textCell);
            
            // Get the original text to calculate offsets - look for the annotated-text-cell div inside the cell
            const annotatedTextCell = textCell.querySelector('.annotated-text-cell');
            const originalText = annotatedTextCell ? annotatedTextCell.getAttribute('data-original-text') : textCell.getAttribute('data-original-text');
            const annotatedContent = annotatedTextCell ? annotatedTextCell.querySelector('.annotated-content') : textCell.querySelector('.annotated-content');
            
            console.log('Annotated text cell:', annotatedTextCell);
            console.log('Original text:', originalText);
            console.log('Annotated content:', annotatedContent);
            
            // If we still don't have the original text, try to get it from the cell's text content
            if (!originalText && textCell) {
                const cellText = textCell.textContent || textCell.innerText;
                console.log('Fallback: Using cell text content:', cellText);
                if (cellText && cellText.trim()) {
                    // Use the cell's text content as original text
                    const targetCell = annotatedTextCell || textCell;
                    targetCell.setAttribute('data-original-text', cellText.trim());
                    console.log('Set data-original-text to:', cellText.trim());
                }
            }
            
            // Don't create fallback annotated content - it's unnecessary
            
            // Get the final values - work with text cell directly if no annotated content
            const finalOriginalText = annotatedTextCell ? annotatedTextCell.getAttribute('data-original-text') : textCell.getAttribute('data-original-text');
            const finalAnnotatedContent = annotatedTextCell ? annotatedTextCell.querySelector('.annotated-content') : textCell.querySelector('.annotated-content');
            
            console.log('Final original text:', finalOriginalText);
            console.log('Final annotated content:', finalAnnotatedContent);
            
            // Use text cell directly if no annotated content found
            const targetElement = finalAnnotatedContent || textCell;
            
            if (finalOriginalText && targetElement) {
                // Calculate the start and end positions in the original text using DOM Ranges
                const range = selection.getRangeAt(0);
                const startContainer = range.startContainer;
                const endContainer = range.endContainer;
                
                let startOffset = 0;
                let endOffset = 0;
                
                try {
                    // Get the full text content for accurate offset calculation
                    let fullText = targetElement.textContent || targetElement.innerText;
                    const selectedText = range.toString();
                    
                    // Normalize HTML entities to match backend text
                    fullText = fullText.replace(/&amp;/g, '&')
                                     .replace(/&lt;/g, '<')
                                     .replace(/&gt;/g, '>')
                                     .replace(/&quot;/g, '"')
                                     .replace(/&#39;/g, "'")
                                     .replace(/&nbsp;/g, ' ');
                    
                    // Use range-based calculation as primary method for accurate positioning
                    const startRange = document.createRange();
                    startRange.setStart(targetElement, 0);
                    startRange.setEnd(range.startContainer, range.startOffset);
                    startOffset = startRange.toString().length;
                    
                    const endRange = document.createRange();
                    endRange.setStart(targetElement, 0);
                    endRange.setEnd(range.endContainer, range.endOffset);
                    endOffset = endRange.toString().length;
                    
                    // Validate that the calculated offsets make sense
                    if (startOffset < 0 || endOffset <= startOffset || endOffset > fullText.length) {
                        console.warn('Range-based calculation produced invalid offsets, falling back to indexOf');
                        // Fallback to indexOf only if range calculation fails
                        const textIndex = fullText.indexOf(selectedText);
                        if (textIndex !== -1) {
                            startOffset = textIndex;
                            endOffset = textIndex + selectedText.length;
                        } else {
                            throw new Error('Could not find selected text in full text');
                        }
                    }
                    
                    // Debug: Log the calculated offsets
                    console.log('Selected text:', selectedText);
                    console.log('Original full text:', targetElement.textContent || targetElement.innerText);
                    console.log('Normalized full text:', fullText);
                    console.log('Calculated start offset:', startOffset);
                    console.log('Calculated end offset:', endOffset);
                    console.log('Full text length:', fullText.length);
                    console.log('Selected text length:', selectedText.length);
                    console.log('Range start container:', range.startContainer);
                    console.log('Range start offset:', range.startOffset);
                    console.log('Range end container:', range.endContainer);
                    console.log('Range end offset:', range.endOffset);
                    
                    // Additional debugging: Check for HTML entities
                    const originalText = targetElement.textContent || targetElement.innerText;
                    const hasHtmlEntities = /&[a-zA-Z0-9#]+;/.test(originalText);
                    console.log('Has HTML entities:', hasHtmlEntities);
                    if (hasHtmlEntities) {
                        console.log('HTML entities found in text - normalized for offset calculation');
                    }
                    
                    // Store selection info for later use - use the annotated text cell if available
                    const targetCell = annotatedTextCell || textCell;
                    targetCell.setAttribute('data-selected-text', range.toString());
                    targetCell.setAttribute('data-selection-start', startOffset);
                    targetCell.setAttribute('data-selection-end', endOffset);
                    
                    // Visual feedback for selected text
                    highlightSelectedText(targetCell, startOffset, endOffset);
                    
                    console.log('Selection stored successfully');
                } catch (error) {
                    console.error('Error calculating offsets with DOM Range, falling back to indexOf:', error);
                    try {
                        const selectedText = selection.toString();
                        const originalText = finalOriginalText;
                        const textIndex = originalText.indexOf(selectedText);
                        if (textIndex !== -1) {
                            startOffset = textIndex;
                            endOffset = textIndex + selectedText.length;
                            const targetCell = annotatedTextCell || textCell;
                            targetCell.setAttribute('data-selected-text', selectedText);
                            targetCell.setAttribute('data-selection-start', startOffset);
                            targetCell.setAttribute('data-selection-end', endOffset);
                            highlightSelectedText(targetCell, startOffset, endOffset);
                        }
                    } catch (e2) {
                        console.error('Fallback offset calculation also failed:', e2);
                    }
                }
            } else {
                console.log('Missing original text or annotated content');
                console.log('Original text available:', !!originalText);
                console.log('Annotated content available:', !!annotatedContent);
            }
        } else {
            console.log('Could not find text cell for selection');
            console.log('Event target:', event.target);
            console.log('Event target parent:', event.target.parentElement);
        }
    } else {
        console.log('No text selected or selection is empty');
    }
}

function highlightSelectedText(textCell, startOffset, endOffset) {
    // Remove any existing highlights
    const existingHighlights = textCell.querySelectorAll('.text-selection-highlight');
    existingHighlights.forEach(highlight => {
        const parent = highlight.parentNode;
        parent.replaceChild(document.createTextNode(highlight.textContent), highlight);
        parent.normalize();
    });
    
    // Add highlight to selected text using the exact offsets
    const annotatedContent = textCell.querySelector('.annotated-content');
    if (annotatedContent) {
        const fullText = annotatedContent.textContent || annotatedContent.innerText;
        
        if (startOffset >= 0 && endOffset <= fullText.length && startOffset < endOffset) {
            const beforeText = fullText.substring(0, startOffset);
            const selectedText = fullText.substring(startOffset, endOffset);
            const afterText = fullText.substring(endOffset);
            
            // Create new content with highlight
            const newContent = document.createElement('div');
            newContent.innerHTML = beforeText + 
                `<span class="text-selection-highlight" style="background-color: yellow; padding: 1px 2px; border-radius: 2px;">${selectedText}</span>` + 
                afterText;
            
            annotatedContent.innerHTML = newContent.innerHTML;
        }
    }
}

function createAnnotationFromSelection(textCell, psId, tagCode) {
    
    // Look for selection data in both textCell and any annotated-text-cell within it
    let selectedText = textCell.getAttribute('data-selected-text');
    let startOffset = parseInt(textCell.getAttribute('data-selection-start'));
    let endOffset = parseInt(textCell.getAttribute('data-selection-end'));
    
    // If not found in textCell, look in the annotated-text-cell within it
    if (!selectedText) {
        const annotatedTextCell = textCell.querySelector('.annotated-text-cell');
        if (annotatedTextCell) {
            selectedText = annotatedTextCell.getAttribute('data-selected-text');
            startOffset = parseInt(annotatedTextCell.getAttribute('data-selection-start'));
            endOffset = parseInt(annotatedTextCell.getAttribute('data-selection-end'));
        }
    }
    
    console.log('DEBUG createAnnotationFromSelection:');
    console.log('  selectedText:', selectedText);
    console.log('  tagCode:', tagCode);
    console.log('  startOffset:', startOffset);
    console.log('  endOffset:', endOffset);
    console.log('  textCell:', textCell);
    console.log('  textCell attributes:', {
        'data-selected-text': textCell.getAttribute('data-selected-text'),
        'data-selection-start': textCell.getAttribute('data-selection-start'),
        'data-selection-end': textCell.getAttribute('data-selection-end')
    });
    
    if (!selectedText || !tagCode || tagCode === '' || isNaN(startOffset) || isNaN(endOffset) || startOffset < 0 || endOffset <= startOffset) {
        console.log('Validation failed:');
        console.log('  selectedText exists:', !!selectedText);
        console.log('  tagCode exists:', !!tagCode);
        console.log('  tagCode is not empty:', tagCode !== '');
        console.log('  startOffset valid:', !isNaN(startOffset) && startOffset >= 0);
        console.log('  endOffset valid:', !isNaN(endOffset) && endOffset > startOffset);
        alert('Please select text and choose a tag. Make sure to actually select text by dragging your mouse over it.');
        return;
    }
    
    // Check if we're already in the process of creating an annotation
    if (textCell.getAttribute('data-creating-annotation') === 'true') {
        console.log('Annotation creation already in progress, ignoring duplicate request');
        return;
    }
    
    // Mark that we're creating an annotation
    textCell.setAttribute('data-creating-annotation', 'true');
    console.log('Starting annotation creation...');
    
    // Set a fallback refresh timeout in case the response is not processed correctly
    const fallbackRefreshTimeout = setTimeout(() => {
        console.log('Fallback refresh triggered - annotation may have been created');
        textCell.removeAttribute('data-creating-annotation');
        window.location.reload();
    }, 20000); // 20 second fallback
    
    
    // Try multiple methods to get CSRF token
    let csrfToken = null;
    
    // Method 1: Try hidden form first (most reliable)
    const hiddenForm = document.getElementById('csrf-form');
    if (hiddenForm) {
        const csrfInput = hiddenForm.querySelector('[name=csrfmiddlewaretoken]');
        if (csrfInput) {
            csrfToken = csrfInput.value;
        }
    }
    
    // Method 2: Try meta tag
    if (!csrfToken) {
        const metaToken = document.querySelector('meta[name="csrf-token"]');
        if (metaToken) {
            csrfToken = metaToken.getAttribute('content');
        }
    }
    
    // Method 3: Try cookie
    if (!csrfToken) {
        csrfToken = getCookie('csrftoken');
    }
    
    // Method 4: Try any csrfmiddlewaretoken input
    if (!csrfToken) {
        const djangoToken = document.querySelector('[name=csrfmiddlewaretoken]');
        if (djangoToken) {
            csrfToken = djangoToken.value;
        }
    }
    
    // Method 5: Try window variable
    if (!csrfToken && window.csrfToken) {
        csrfToken = window.csrfToken;
    }
    
    // Method 6: Try Django admin's built-in method
    if (!csrfToken && typeof django !== 'undefined' && django.jQuery && django.jQuery.getCookie) {
        csrfToken = django.jQuery.getCookie('csrftoken');
    }
    
    if (!csrfToken) {
        alert('CSRF token not found. Please refresh the page and try again.');
        return;
    }
    
    const requestBody = {
        ps_id: psId,
        start_offset: startOffset,
        end_offset: endOffset,
        tag_id: tagCode
    };
    
    console.log('Sending to server:', requestBody);
    console.log('Selected text being annotated:', selectedText);
    
    
    
    // Make AJAX request to create annotation
    // Note: The endpoint is @csrf_exempt, so we don't need CSRF token
    // But we need to include credentials for authentication
    fetch('/admin/core/ps/create-annotation/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        credentials: 'same-origin',
        body: JSON.stringify(requestBody)
    });
    
    // Now that the endpoint has @csrf_exempt, let's try the simple approach
    
    // Prevent any default behavior that might cause page refresh
    event.preventDefault();
    event.stopPropagation();
    
    const controller = new AbortController();
    const signal = controller.signal;
    
    // Set a timeout to abort the request if it takes too long
    const timeoutId = setTimeout(() => {
        controller.abort();
    }, 15000); // 15 second timeout to allow for retry logic
    
    fetch('/admin/core/ps/create-annotation/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        },
        credentials: 'include',
        body: JSON.stringify(requestBody),
        signal: signal
    })
    .then(response => {
        clearTimeout(timeoutId); // Clear the timeout since we got a response
        
        if (response.status === 200) {
            return response.text();
        } else {
            throw new Error('POST request failed with status: ' + response.status);
        }
    })
    .then(text => {
        try {
            const data = JSON.parse(text);
            console.log('Server response:', data);
            console.log('Success status:', data.success);
            console.log('Response keys:', Object.keys(data));
            
            if (data.success) {
                // Clean up UI elements first
                cancelTextSelection(textCell);
                
                // Show success message briefly, then refresh
                const successMsg = document.createElement('div');
                successMsg.style.cssText = 'color: green; font-weight: bold; margin: 10px 0; padding: 10px; background: #d4edda; border: 1px solid #c3e6cb; border-radius: 4px; position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); z-index: 9999;';
                successMsg.textContent = '✓ Annotation created successfully! Refreshing...';
                
                // Add the success message to the body
                document.body.appendChild(successMsg);
                
                // Refresh the page after a short delay
                setTimeout(() => {
                    console.log('Refreshing page after successful annotation creation');
                    window.location.reload();
                }, 1500);
                
                // Clear the creating flag and fallback timeout
                textCell.removeAttribute('data-creating-annotation');
                clearTimeout(fallbackRefreshTimeout);
            } else {
                console.log('Annotation creation failed:', data);
                alert('Error creating annotation: ' + (data.error || 'Unknown error'));
                textCell.removeAttribute('data-creating-annotation');
                clearTimeout(fallbackRefreshTimeout);
            }
        } catch (e) {
            console.error('CREATE - JSON parse error:', e);
            alert('Error parsing response: ' + e.message);
            textCell.removeAttribute('data-creating-annotation');
            clearTimeout(fallbackRefreshTimeout);
        }
    })
    .catch(error => {
        clearTimeout(timeoutId); // Clear the timeout in case of error
        
        if (error.name === 'AbortError') {
            alert('Request was cancelled or timed out');
            clearTimeout(fallbackRefreshTimeout);
        } else {
            // Check if it's a database lock error
            if (error.message.includes('database is locked')) {
                // Show a more helpful message and offer retry
                const retry = confirm('Database is temporarily locked. Would you like to retry in a moment?');
                if (retry) {
                    // Clear the creating flag first
                    textCell.removeAttribute('data-creating-annotation');
                    clearTimeout(fallbackRefreshTimeout);
                    // Retry after a short delay
                    setTimeout(() => {
                        createAnnotationFromSelection(textCell, psId, tagCode);
                    }, 2000);
                } else {
                    // Clear the creating flag if user doesn't want to retry
                    textCell.removeAttribute('data-creating-annotation');
                    clearTimeout(fallbackRefreshTimeout);
                }
            } else {
                alert('Error creating annotation: ' + error.message);
                textCell.removeAttribute('data-creating-annotation');
                clearTimeout(fallbackRefreshTimeout);
            }
        }
    });
    
    return; // Exit early since we're using the simplified approach
}

function cancelTextSelection(textCell) {
    
    // Remove selection mode styling
    textCell.style.border = '';
    textCell.style.backgroundColor = '';
    textCell.style.userSelect = '';
    textCell.style.webkitUserSelect = '';
    textCell.style.mozUserSelect = '';
    textCell.style.msUserSelect = '';
    textCell.removeAttribute('data-selection-mode');
    textCell.removeAttribute('data-selected-text');
    textCell.removeAttribute('data-selection-start');
    textCell.removeAttribute('data-selection-end');
    
    // Remove event listeners
    const annotatedContent = textCell.querySelector('.annotated-content');
    if (annotatedContent && textCell._selectionHandler) {
        annotatedContent.removeEventListener('mouseup', textCell._selectionHandler);
        annotatedContent.style.userSelect = '';
        annotatedContent.style.webkitUserSelect = '';
        annotatedContent.style.mozUserSelect = '';
        annotatedContent.style.msUserSelect = '';
        delete textCell._selectionHandler;
    }
    
    // Remove text selection highlights
    const existingHighlights = textCell.querySelectorAll('.text-selection-highlight');
    existingHighlights.forEach(highlight => {
        const parent = highlight.parentNode;
        parent.replaceChild(document.createTextNode(highlight.textContent), highlight);
        parent.normalize();
    });
    
    // Remove added elements - be more specific about button selection
    const instruction = textCell.querySelector('.selection-instruction');
    const tagContainer = textCell.querySelector('.tag-selection-container');
    const testBtn = textCell.querySelector('button[style*="background: #ffc107"]');
    const createBtn = textCell.querySelector('button[style*="background: #28a745"]');
    const cancelBtn = textCell.querySelector('button[style*="background: #6c757d"]');
    
    // Also look for buttons by their text content as a fallback
    const allButtons = textCell.querySelectorAll('button');
    allButtons.forEach(button => {
        const buttonText = button.textContent.trim();
        if (buttonText === 'Create Annotation' || buttonText === 'Cancel') {
            button.remove();
        }
    });
    
    if (instruction) instruction.remove();
    if (tagContainer) tagContainer.remove();
    if (testBtn) testBtn.remove();
    if (createBtn) createBtn.remove();
    if (cancelBtn) cancelBtn.remove();
    
    // Clear any window selection
    if (window.getSelection) {
        window.getSelection().removeAllRanges();
    }
    
    // Restore the original annotated content with background colors
    restoreAnnotatedContent(textCell);
}

// Function to restore the original annotated content with background colors
function restoreAnnotatedContent(textCell) {
    // Find the annotated content div
    const annotatedContent = textCell.querySelector('.annotated-content');
    if (annotatedContent) {
        // Restore the background color for annotation spans
        const annotationSpans = annotatedContent.querySelectorAll('span[data-tag-id]');
        annotationSpans.forEach(span => {
            span.style.backgroundColor = '#f5f5f5';
        });
    }
    
    // Remove any selection styling from the text cell
    textCell.style.backgroundColor = '';
    textCell.style.border = '';
    textCell.style.userSelect = '';
    textCell.style.webkitUserSelect = '';
    textCell.style.mozUserSelect = '';
    textCell.style.msUserSelect = '';
}

// Helper function to extract clean text from annotation elements
function extractCleanText(element) {
    // First try to get textContent
    let text = element.textContent || '';
    
    // If textContent is empty or contains only whitespace, try innerText
    if (!text.trim()) {
        text = element.innerText || '';
    }
    
    // If still empty, try to find text nodes directly
    if (!text.trim()) {
        const textNodes = [];
        const walker = document.createTreeWalker(
            element,
            NodeFilter.SHOW_TEXT,
            null,
            false
        );
        
        let node;
        while (node = walker.nextNode()) {
            if (node.textContent.trim()) {
                textNodes.push(node.textContent.trim());
            }
        }
        
        text = textNodes.join(' ');
    }
    
    return text.trim();
}

function showAnnotationRemovalMode(textCell, psId) {
    
    // Get existing annotations using the correct endpoint
    fetch(`/admin/core/ps/get-annotated_text/?ps_id=${psId}`, {
        method: 'GET',
        credentials: 'same-origin' // Include cookies for authentication
    })
    .then(response => {
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        return response.text(); // Get as text first to debug
    })
    .then(text => {
        
        if (!text.trim()) {
            throw new Error('Empty response from server');
        }
        
        try {
            const data = JSON.parse(text);
            
            if (data.success && data.html) {
                // Parse the HTML to extract annotation information
                const parser = new DOMParser();
                const doc = parser.parseFromString(data.html, 'text/html');
                const annotations = doc.querySelectorAll('.annotation');
                
                
                if (annotations.length > 0) {
                    const annotationData = Array.from(annotations).map(annotation => {
                        // Handle both old single-annotation format and new multi-annotation format
                        const annotationIds = annotation.getAttribute('data-annotation-ids');
                        const tagIds = annotation.getAttribute('data-tag-ids');
                        const tagNames = annotation.getAttribute('data-tag-names');
                        
                        if (annotationIds && tagIds && tagNames) {
                            // New multi-annotation format
                            const ids = annotationIds.split(',');
                            const tagIdList = tagIds.split(',');
                            const names = tagNames.split(',');
                            
                            // Create separate entries for each annotation
                            const cleanText = extractCleanText(annotation);
                            
                            return ids.map((id, index) => ({
                                id: id.trim(),
                                text: cleanText,
                                tag_id: tagIdList[index] ? tagIdList[index].trim() : '',
                                tag_name: names[index] ? names[index].trim() : ''
                            }));
                        } else {
                            // Old single-annotation format (backward compatibility)
                            const cleanText = extractCleanText(annotation);
                            
                            return [{
                                id: annotation.getAttribute('data-annotation-id'),
                                text: cleanText,
                                tag_id: annotation.getAttribute('data-tag-id'),
                                tag_name: annotation.getAttribute('data-tag-name')
                            }];
                        }
                    }).flat(); // Flatten the array of arrays
                    
                    showAnnotationList(textCell, annotationData, psId);
                } else {
                    alert('No annotations found for this text');
                }
            } else {
                alert('No annotations found for this text');
            }
        } catch (e) {
            console.error('JSON parse error:', e);
            console.error('Response that failed to parse:', text);
            alert('Error parsing response: ' + e.message + '\n\nResponse: ' + text.substring(0, 200));
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error loading annotations: ' + error.message);
    });
}

function showAnnotationList(textCell, annotations, psId) {
    const container = document.createElement('div');
    container.className = 'annotation-removal-container';
    container.style.cssText = 'background: #f8f9fa; border: 1px solid #dee2e6; padding: 10px; margin: 5px 0; border-radius: 5px; font-family: "Times New Roman", "DejaVu Serif", "Liberation Serif", serif;';
    
    const title = document.createElement('h4');
    title.textContent = 'Existing Annotations:';
    title.style.cssText = 'margin: 0 0 10px 0; font-size: 14px; font-family: inherit;';
    container.appendChild(title);
    
    // Add bulk selection controls
    const bulkControls = document.createElement('div');
    bulkControls.style.cssText = 'display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; padding: 8px; background: #e9ecef; border-radius: 3px;';
    
    const selectAllBtn = document.createElement('button');
    selectAllBtn.textContent = 'Select All';
    selectAllBtn.style.cssText = 'background: #007cba; color: white; border: none; padding: 4px 8px; border-radius: 3px; cursor: pointer; font-size: 12px; margin-right: 5px;';
    selectAllBtn.addEventListener('click', () => selectAllAnnotations(container, true));
    
    const selectNoneBtn = document.createElement('button');
    selectNoneBtn.textContent = 'Select None';
    selectNoneBtn.style.cssText = 'background: #6c757d; color: white; border: none; padding: 4px 8px; border-radius: 3px; cursor: pointer; font-size: 12px; margin-right: 5px;';
    selectNoneBtn.addEventListener('click', () => selectAllAnnotations(container, false));
    
    const removeSelectedBtn = document.createElement('button');
    removeSelectedBtn.textContent = 'Remove Selected (0)';
    removeSelectedBtn.style.cssText = 'background: #dc3545; color: white; border: none; padding: 4px 8px; border-radius: 3px; cursor: pointer; font-size: 12px;';
        removeSelectedBtn.addEventListener('click', (event) => {
            event.preventDefault();
            event.stopPropagation();
            event.stopImmediatePropagation();
            removeSelectedAnnotations(container, psId);
        });
    
    // Add event listeners to update the counter when checkboxes change
    const updateCounter = () => {
        const checkedCount = container.querySelectorAll('.annotation-checkbox:checked').length;
        removeSelectedBtn.textContent = `Remove Selected (${checkedCount})`;
        removeSelectedBtn.disabled = checkedCount === 0;
        removeSelectedBtn.style.opacity = checkedCount === 0 ? '0.5' : '1';
    };
    
    // Add change listeners to all checkboxes
    container.addEventListener('change', (e) => {
        if (e.target.classList.contains('annotation-checkbox')) {
            updateCounter();
        }
    });
    
    bulkControls.appendChild(selectAllBtn);
    bulkControls.appendChild(selectNoneBtn);
    bulkControls.appendChild(removeSelectedBtn);
    container.appendChild(bulkControls);
    
    annotations.forEach(annotation => {
        const annotationDiv = document.createElement('div');
        annotationDiv.style.cssText = 'display: flex; justify-content: space-between; align-items: center; padding: 5px; margin: 3px 0; background: white; border: 1px solid #ccc; border-radius: 3px; font-family: inherit;';
        
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.className = 'annotation-checkbox';
        checkbox.value = annotation.id;
        checkbox.style.cssText = 'margin-right: 8px;';
        
        const info = document.createElement('span');
        info.textContent = `"${annotation.text}" (${annotation.tag_name})`;
        info.style.cssText = 'font-family: inherit; font-size: 14px; line-height: 1.4; flex-grow: 1;';
        
        const removeBtn = document.createElement('button');
        removeBtn.textContent = 'Select';
        removeBtn.style.cssText = 'background: #007cba; color: white; border: none; padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 12px;';
        removeBtn.addEventListener('click', (event) => {
            event.preventDefault();
            event.stopPropagation();
            event.stopImmediatePropagation();
            toggleAnnotationSelection(checkbox, removeBtn);
        });
        
        annotationDiv.appendChild(checkbox);
        annotationDiv.appendChild(info);
        annotationDiv.appendChild(removeBtn);
        
        container.appendChild(annotationDiv);
    });
    
    const cancelBtn = document.createElement('button');
    cancelBtn.textContent = 'Close';
    cancelBtn.style.cssText = 'margin-top: 10px; padding: 5px 10px; background: #6c757d; color: white; border: none; border-radius: 3px; cursor: pointer;';
    cancelBtn.addEventListener('click', () => container.remove());
    container.appendChild(cancelBtn);
    
    textCell.appendChild(container);
}

function selectAllAnnotations(container, selectAll) {
    const checkboxes = container.querySelectorAll('.annotation-checkbox');
    checkboxes.forEach(checkbox => {
        checkbox.checked = selectAll;
        // Update the corresponding button text and style
        const button = checkbox.parentNode.querySelector('button');
        if (button) {
            if (selectAll) {
                button.textContent = 'Selected';
                button.style.cssText = 'background: #28a745; color: white; border: none; padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 12px;';
            } else {
                button.textContent = 'Select';
                button.style.cssText = 'background: #007cba; color: white; border: none; padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 12px;';
            }
        }
    });
}

function toggleAnnotationSelection(checkbox, button) {
    checkbox.checked = !checkbox.checked;
    
    if (checkbox.checked) {
        button.textContent = 'Selected';
        button.style.cssText = 'background: #28a745; color: white; border: none; padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 12px;';
    } else {
        button.textContent = 'Select';
        button.style.cssText = 'background: #007cba; color: white; border: none; padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 12px;';
    }
    
    // Manually trigger the counter update
    const container = checkbox.closest('.annotation-removal-container');
    if (container) {
        const removeSelectedBtn = container.querySelector('button[style*="background: #dc3545"]');
        if (removeSelectedBtn) {
            const checkedCount = container.querySelectorAll('.annotation-checkbox:checked').length;
            removeSelectedBtn.textContent = `Remove Selected (${checkedCount})`;
            removeSelectedBtn.disabled = checkedCount === 0;
            removeSelectedBtn.style.opacity = checkedCount === 0 ? '0.5' : '1';
        }
    }
}

function removeSelectedAnnotations(container, psId) {
    const checkboxes = container.querySelectorAll('.annotation-checkbox:checked');
    const selectedIds = Array.from(checkboxes).map(cb => cb.value);
    
    if (selectedIds.length === 0) {
        alert('Please select at least one annotation to remove.');
        return;
    }
    
    const confirmMessage = `Are you sure you want to remove ${selectedIds.length} annotation(s)?`;
    if (!confirm(confirmMessage)) {
        return;
    }
    
    // Set a fallback refresh timeout
    const fallbackRefreshTimeout = setTimeout(() => {
        window.location.reload();
    }, 20000); // 20 second fallback
    
    // Try multiple methods to get CSRF token
    let csrfToken = null;
    
    // Method 1: Try hidden form first (most reliable)
    const hiddenForm = document.getElementById('csrf-form');
    if (hiddenForm) {
        const csrfInput = hiddenForm.querySelector('[name=csrfmiddlewaretoken]');
        if (csrfInput) {
            csrfToken = csrfInput.value;
        }
    }
    
    // Method 2: Try meta tag
    if (!csrfToken) {
        const metaToken = document.querySelector('meta[name="csrf-token"]');
        if (metaToken) {
            csrfToken = metaToken.getAttribute('content');
        }
    }
    
    // Method 3: Try cookie
    if (!csrfToken) {
        csrfToken = getCookie('csrftoken');
    }
    
    // Method 4: Try any csrfmiddlewaretoken input
    if (!csrfToken) {
        const djangoToken = document.querySelector('[name=csrfmiddlewaretoken]');
        if (djangoToken) {
            csrfToken = djangoToken.value;
        }
    }
    
    // Method 5: Try window variable
    if (!csrfToken && window.csrfToken) {
        csrfToken = window.csrfToken;
    }
    
    // Method 6: Try Django admin's built-in method
    if (!csrfToken && typeof django !== 'undefined' && django.jQuery && django.jQuery.getCookie) {
        csrfToken = django.jQuery.getCookie('csrftoken');
    }
    
    if (!csrfToken) {
        alert('CSRF token not found. Please refresh the page and try again.');
        return;
    }
    
    const requestBody = {
        annotation_ids: selectedIds
    };
    
    const controller = new AbortController();
    const signal = controller.signal;
    
    // Set a timeout to abort the request if it takes too long
    const timeoutId = setTimeout(() => {
        controller.abort();
    }, 15000); // 15 second timeout
    
    // Try to construct the absolute URL
    const baseUrl = window.location.origin;
    const url = baseUrl + '/admin/core/ps/remove-annotations/';
    
    fetch(url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': csrfToken
        },
        credentials: 'include',
        body: JSON.stringify(requestBody),
        signal: signal
    })
    .then(response => {
        clearTimeout(timeoutId);
        
        if (response.status === 302 || response.url.includes('/admin/login/')) {
            throw new Error('Authentication required. Please log in to remove annotations.');
        }
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        return response.text();
    })
    .then(text => {
        if (!text.trim()) {
            throw new Error('Empty response from server');
        }
        
        try {
            const data = JSON.parse(text);
            
            if (data.success) {
                // Show success message briefly, then refresh
                const successMsg = document.createElement('div');
                successMsg.style.cssText = 'color: green; font-weight: bold; margin: 10px 0; padding: 10px; background: #d4edda; border: 1px solid #c3e6cb; border-radius: 4px; position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); z-index: 9999;';
                successMsg.textContent = `✓ ${selectedIds.length} annotation(s) removed successfully! Refreshing...`;
                
                document.body.appendChild(successMsg);
                
                // Refresh the page after a short delay
                setTimeout(() => {
                    window.location.reload();
                }, 1500);
                
                clearTimeout(fallbackRefreshTimeout);
            } else {
                alert('Error removing annotations: ' + (data.error || 'Unknown error'));
                clearTimeout(fallbackRefreshTimeout);
            }
        } catch (e) {
            alert('Error parsing response: ' + e.message);
            clearTimeout(fallbackRefreshTimeout);
        }
    })
    .catch(error => {
        clearTimeout(timeoutId);
        
        if (error.name === 'AbortError') {
            alert('Request was cancelled or timed out');
            clearTimeout(fallbackRefreshTimeout);
        } else {
            alert('Error removing annotations: ' + error.message);
            clearTimeout(fallbackRefreshTimeout);
        }
    });
}

function removeAnnotation(annotationId, container) {
    if (!confirm('Are you sure you want to remove this annotation?')) {
        return;
    }
    
    // Set a fallback refresh timeout in case the response is not processed correctly
    const fallbackRefreshTimeout = setTimeout(() => {
        window.location.reload();
    }, 20000); // 20 second fallback
    
    // Try multiple methods to get CSRF token
    let csrfToken = null;
    
    // Method 1: Try hidden form first (most reliable)
    const hiddenForm = document.getElementById('csrf-form');
    if (hiddenForm) {
        const csrfInput = hiddenForm.querySelector('[name=csrfmiddlewaretoken]');
        if (csrfInput) {
            csrfToken = csrfInput.value;
        }
    }
    
    // Method 2: Try meta tag
    if (!csrfToken) {
        const metaToken = document.querySelector('meta[name="csrf-token"]');
        if (metaToken) {
            csrfToken = metaToken.getAttribute('content');
        }
    }
    
    // Method 3: Try cookie
    if (!csrfToken) {
        csrfToken = getCookie('csrftoken');
    }
    
    // Method 4: Try any csrfmiddlewaretoken input
    if (!csrfToken) {
        const djangoToken = document.querySelector('[name=csrfmiddlewaretoken]');
        if (djangoToken) {
            csrfToken = djangoToken.value;
        }
    }
    
    // Method 5: Try window variable
    if (!csrfToken && window.csrfToken) {
        csrfToken = window.csrfToken;
    }
    
    // Method 6: Try Django admin's built-in method
    if (!csrfToken && typeof django !== 'undefined' && django.jQuery && django.jQuery.getCookie) {
        csrfToken = django.jQuery.getCookie('csrftoken');
    }
    
    if (!csrfToken) {
        alert('CSRF token not found. Please refresh the page and try again.');
        return;
    }
    
    const requestBody = {
        annotation_id: annotationId
    };
    
    // Prevent any default behavior that might cause page refresh
    event.preventDefault();
    event.stopPropagation();
    
    const controller = new AbortController();
    const signal = controller.signal;
    
    // Set a timeout to abort the request if it takes too long
    const timeoutId = setTimeout(() => {
        controller.abort();
    }, 15000); // 15 second timeout to allow for retry logic
    
    fetch('/admin/core/ps/remove-annotation/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        },
        credentials: 'include', // Include cookies for authentication
        body: JSON.stringify(requestBody),
        signal: signal
    })
    .then(response => {
        clearTimeout(timeoutId); // Clear the timeout since we got a response
        
        // Check for authentication redirect
        if (response.status === 302 || response.url.includes('/admin/login/')) {
            throw new Error('Authentication required. Please log in to remove annotations.');
        }
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        return response.text(); // Get as text first to debug
    })
    .then(text => {
        
        if (!text.trim()) {
            throw new Error('Empty response from server');
        }
        
        try {
            const data = JSON.parse(text);
            
            if (data.success) {
                // Show success message briefly, then refresh
                const successMsg = document.createElement('div');
                successMsg.style.cssText = 'color: green; font-weight: bold; margin: 10px 0; padding: 10px; background: #d4edda; border: 1px solid #c3e6cb; border-radius: 4px; position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); z-index: 9999;';
                successMsg.textContent = '✓ Annotation removed successfully! Refreshing...';
                
                // Add the success message to the body
                document.body.appendChild(successMsg);
                
                // Refresh the page after a short delay
                setTimeout(() => {
                    window.location.reload();
                }, 1500);
                
                // Clear the fallback timeout since we're handling the refresh
                clearTimeout(fallbackRefreshTimeout);
            } else {
                alert('Error removing annotation: ' + (data.error || 'Unknown error'));
                clearTimeout(fallbackRefreshTimeout);
            }
        } catch (e) {
            alert('Error parsing response: ' + e.message + '\n\nResponse: ' + text.substring(0, 200));
            clearTimeout(fallbackRefreshTimeout);
        }
    })
    .catch(error => {
        clearTimeout(timeoutId); // Clear the timeout in case of error
        
        if (error.name === 'AbortError') {
            alert('Request was cancelled or timed out');
            clearTimeout(fallbackRefreshTimeout);
        } else {
            alert('Error removing annotation: ' + error.message);
            clearTimeout(fallbackRefreshTimeout);
        }
    });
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

// Make functions globally available
window.initializeButtonFix = initializeButtonFix;
window.handleAddButtonClick = handleAddButtonClick;
window.handleRemoveButtonClick = handleRemoveButtonClick;
