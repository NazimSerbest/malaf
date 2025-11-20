(function($) {
    'use strict';
    
    $(document).ready(function() {
        // Initialize fileable-under functionality
        initFileableUnderWidgets();
        
        // Handle clicks outside dropdowns to close them
        $(document).on('click', function(e) {
            if (!$(e.target).closest('.fileable-dropdown, .fileable-link-btn').length) {
                $('.fileable-dropdown').hide();
            }
        });
        
        // Handle ESC key to close dropdown
        $(document).on('keydown', function(e) {
            if (e.key === 'Escape') {
                $('.fileable-dropdown').hide();
            }
        });
    });
    
    function initFileableUnderWidgets() {
        $('.fileable-link-btn.add-tag-btn').on('click', function(e) {
            e.preventDefault();
            const fieldName = $(this).data('field');
            const dropdown = $(`#fileable-dropdown-${fieldName}`);
            const input = getFieldInput(fieldName);
            
            // Move dropdown to body and position it
            $('.fileable-dropdown').hide();
            if (!dropdown.data('appended-to-body')) {
                $('body').append(dropdown);
                dropdown.data('appended-to-body', true);
            }
            const btnOffset = $(this).offset();
            const btnHeight = $(this).outerHeight();
            dropdown.css({
                position: 'absolute',
                top: btnOffset.top + btnHeight + 2,
                left: btnOffset.left,
                zIndex: 99999,
                display: 'block',
                minWidth: '300px'
            });
            loadTagOptions(fieldName);
        });
        
        // Handle remove button click
        $('.fileable-link-btn.remove-tag-btn').on('click', function(e) {
            e.preventDefault();
            const fieldName = $(this).data('field');
            const input = getFieldInput(fieldName);
            const currentValue = (input.val() || '').trim();
            
            if (!currentValue) {
                alert('No tags to remove.');
                return;
            }
            
            // Parse current comma-separated values
            const currentTags = currentValue.split(',').map(tag => tag.trim()).filter(Boolean);
            
            if (currentTags.length === 0) {
                alert('No tags to remove.');
                return;
            }
            
            // Create a dropdown similar to the add button
            const dropdown = $(`#fileable-dropdown-${fieldName}`);
            
            // Move dropdown to body and position it
            $('.fileable-dropdown').hide();
            if (!dropdown.data('appended-to-body')) {
                $('body').append(dropdown);
                dropdown.data('appended-to-body', true);
            }
            const btnOffset = $(this).offset();
            const btnHeight = $(this).outerHeight();
            dropdown.css({
                position: 'absolute',
                top: btnOffset.top + btnHeight + 2,
                left: btnOffset.left,
                zIndex: 99999,
                display: 'block',
                minWidth: '300px'
            });
            
            // Load existing tags for removal
            loadExistingTagsForRemoval(fieldName, currentTags);
        });
        
        // Handle search input
        $(document).on('input', '.fileable-search-input', function() {
            const searchTerm = $(this).val().toLowerCase();
            const options = $(this).closest('.fileable-dropdown').find('.fileable-option');
            
            options.each(function() {
                const text = $(this).find('.tag-name').text().toLowerCase();
                if (text.includes(searchTerm)) {
                    $(this).show();
                } else {
                    $(this).hide();
                }
            });
        });
        
        // Handle option selection: populate fileable_under with comma-separated tag names
        $(document).on('click', '.fileable-option', function() {
            const dropdown = $(this).closest('.fileable-dropdown');
            const fieldName = dropdown.attr('id').replace('fileable-dropdown-', '');
            const input = getFieldInput(fieldName);
            const targetName = ($(this).data('name') || '').trim();
            const isRemoveMode = dropdown.data('remove-mode') || false;
            
            if (!targetName) {
                dropdown.hide();
                return;
            }
            
            const current = (input.val() || '').trim();
            const parts = current ? current.split(',').map(s => s.trim()).filter(Boolean) : [];
            
            if (isRemoveMode) {
                // Remove mode: remove the selected tag
                const updatedParts = parts.filter(tag => tag !== targetName);
                input.val(updatedParts.join(', '));
            } else {
                // Add mode: add the selected tag if not already present
                if (!parts.includes(targetName)) {
                    parts.push(targetName);
                }
                input.val(parts.join(', '));
            }
            
            dropdown.hide();
            input.trigger('change');
        });
        
        // Handle create new tag button
        $(document).on('click', '.create-tag-btn', function() {
            const dropdown = $(this).closest('.fileable-dropdown');
            const fieldName = dropdown.attr('id').replace('fileable-dropdown-', '');
            openCreateTagDialog(fieldName);
        });
    }
    
    function loadTagOptions(fieldName) {
        const dropdown = $(`#fileable-dropdown-${fieldName}`);
        const optionsContainer = dropdown.find('.fileable-options');
        
        // Reset remove mode flag for add mode
        dropdown.data('remove-mode', false);
        
        // Show loading
        optionsContainer.html('<div class="fileable-option">Loading tags...</div>');
        
        // Fetch tags from server
        $.ajax({
            url: '/admin/core/tag/get_tag_list/',
            method: 'GET',
            success: function(data) {
                optionsContainer.empty();
                
                if (data.tags && data.tags.length > 0) {
                    data.tags.forEach(function(tag) {
                        const optionHtml = `
                            <div class="fileable-option" 
                                 data-code="${tag.code}" 
                                 data-name="${tag.name}"
                                 data-rgb="${tag.rgb || ''}">
                                <span class="tag-name">${tag.name}</span>
                                ${tag.rgb ? `<div class="tag-rgb" style="background-color: ${tag.rgb};"></div>` : ''}
                            </div>
                        `;
                        optionsContainer.append(optionHtml);
                    });
                } else {
                    optionsContainer.html('<div class="fileable-option">No tags found</div>');
                }
            },
            error: function() {
                optionsContainer.html('<div class="fileable-option">Error loading tags</div>');
            }
        });
    }
    
    function loadExistingTagsForRemoval(fieldName, currentTags) {
        const dropdown = $(`#fileable-dropdown-${fieldName}`);
        const optionsContainer = dropdown.find('.fileable-options');
        
        // Set remove mode flag
        dropdown.data('remove-mode', true);
        
        // Show existing tags for removal
        optionsContainer.empty();
        
        if (currentTags && currentTags.length > 0) {
            currentTags.forEach(function(tagName) {
                const optionHtml = `
                    <div class="fileable-option" 
                         data-name="${tagName}"
                         data-remove-mode="true">
                        <span class="tag-name">${tagName}</span>
                        <span style="color: #dc3545; font-size: 11px; margin-left: 8px;">Remove</span>
                    </div>
                `;
                optionsContainer.append(optionHtml);
            });
        } else {
            optionsContainer.html('<div class="fileable-option">No tags to remove</div>');
        }
    }

    function getFieldInput(fieldName) {
        // Try several robust selectors to find the input
        const candidates = [
            `[name="${fieldName}"]`,
            `#${fieldName}`,
            `#id_${fieldName}`,
            '#fileable-under',
            '#id_fileable-under'
        ];
        for (let i = 0; i < candidates.length; i++) {
            const el = $(candidates[i]);
            if (el && el.length) return el.first();
        }
        // Fallback: any input within the same container hierarchy
        const container = $(`#fileable-dropdown-${fieldName}`).data('appended-to-body')
            ? $(`.fileable-under-container`)
            : $(`#fileable-dropdown-${fieldName}`).closest('.fileable-under-container');
        if (container && container.length) {
            const el2 = container.find('input[type="text"], input');
            if (el2 && el2.length) return el2.first();
        }
        return $();
    }
    
    function openCreateTagDialog(fieldName) {
        // Create a modal for creating new tags
        const modalHtml = `
            <div id="create-tag-modal" style="
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0,0,0,0.5);
                z-index: 10000;
                display: flex;
                align-items: center;
                justify-content: center;
            ">
                <div style="
                    background: white;
                    padding: 20px;
                    border-radius: 5px;
                    min-width: 400px;
                ">
                    <h3>Create New Tag</h3>
                    <form id="create-tag-form">
                        <div style="margin-bottom: 10px;">
                            <label>Name (Required):</label>
                            <input type="text" name="name" required style="width: 100%; padding: 5px;">
                        </div>
                        <div style="margin-bottom: 10px;">
                            <label>RGB Color:</label>
                            <input type="text" name="rgb" placeholder="#ff0000" style="width: 100%; padding: 5px;">
                        </div>
                        <div style="margin-bottom: 10px;">
                            <label>URL:</label>
                            <input type="url" name="url" style="width: 100%; padding: 5px;">
                        </div>
                        <div style="text-align: right;">
                            <button type="button" onclick="closeCreateTagModal()" style="margin-right: 10px;">Cancel</button>
                            <button type="submit">Create</button>
                        </div>
                    </form>
                </div>
            </div>
        `;
        
        $('body').append(modalHtml);
        
        // Handle form submission
        $('#create-tag-form').on('submit', function(e) {
            e.preventDefault();
            createNewTag(fieldName);
        });
    }
    

    
    function closeCreateTagModal() {
        $('#create-tag-modal').remove();
    }
    
    function createNewTag(fieldName) {
        // Be more specific to get the name from the modal form
        const name = $('#create-tag-modal input[name="name"]').val().trim();
        const rgb = $('#create-tag-modal input[name="rgb"]').val() || '#666666';
        
        if (!name) {
            alert('Please enter a tag name.');
            return;
        }
        
        // Get CSRF token
        let csrfToken = $('[name=csrfmiddlewaretoken]').val();
        if (!csrfToken) {
            csrfToken = document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
        }
        
        const requestData = {
            name: name,
            rgb: rgb
        };

        
        $.ajax({
            url: '/admin/core/tag/create_tag/',
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            data: JSON.stringify(requestData),
            success: function(data) {

                if (data.success) {
                    // Insert created tag name into the comma-separated list
                    const input = $(`[name="${fieldName}"]`);
                    const name = (data.tag && data.tag.name) || '';
                    const current = (input.val() || '').trim();
                    const parts = current ? current.split(',').map(s => s.trim()).filter(Boolean) : [];
                    if (name && !parts.includes(name)) {
                        parts.push(name);
                    }
                    input.val(parts.join(', '));
                    // Close modal and dropdown
                    closeCreateTagModal();
                    $(`#fileable-dropdown-${fieldName}`).hide();
                    input.trigger('change');
                } else {
    
                    const errorMessage = data.error || data.message || 'Unknown error occurred';
                    alert('Error creating tag: ' + errorMessage);
                }
            },
            error: function() {
                alert('Error creating tag. Please try again.');
            }
        });
    }
    
    // Make functions globally available
    window.closeCreateTagModal = closeCreateTagModal;
    
})(django.jQuery); 