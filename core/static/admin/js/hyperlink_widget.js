(function($) {
    // Check if jQuery is available
    if (!$ || !$.fn) {
        console.warn('jQuery is not available for hyperlink_widget.js - widget will be disabled');
        return;
    }
    
    $(document).ready(function() {
        initHyperlinkWidgets();
        // Handle clicks outside dropdowns to close them
        $(document).on('click', function(e) {
            if (!$(e.target).closest('.hyperlink-dropdown, .hyperlink-btn').length) {
                $('.hyperlink-dropdown').hide();
            }
        });
        // Handle ESC key to close dropdown
        $(document).on('keydown', function(e) {
            if (e.key === 'Escape') {
                $('.hyperlink-dropdown').hide();
            }
        });
    });

    // For Django admin inlines (if ever used)
    if (window.django && window.django.jQuery) {
        window.django.jQuery(document).on('formset:added', function() {
            setTimeout(initHyperlinkWidgets, 100);
        });
    }

    function initHyperlinkWidgets() {
        // Remove previous handlers to avoid duplicates
        $('.hyperlink-btn').off('click.hyperlink');
        $('.hyperlink-btn').on('click.hyperlink', function(e) {
            e.preventDefault();
            const fieldName = $(this).data('field');
            const dropdown = $('#dropdown-' + fieldName);
            const textarea = $('[name="' + fieldName + '"]');
            // Get selected text
            const selectedText = getSelectedText(textarea[0]);
            if (!selectedText) {
                alert('Please select some text first to add a hyperlink.');
                return;
            }
            // Move dropdown to body and position it
            $('.hyperlink-dropdown').hide();
            if (!dropdown.data('appended-to-body')) {
                $('body').append(dropdown);
                dropdown.data('appended-to-body', true);
            }
            const btnOffset = $(this).offset();
            const btnHeight = $(this).outerHeight();
            const dropdownPosition = {
                position: 'absolute',
                top: btnOffset.top + btnHeight + 2,
                left: btnOffset.left,
                zIndex: 99999,
                display: 'block',
                minWidth: '300px',
                backgroundColor: 'white',
                border: '1px solid #ccc',
                boxShadow: '0 2px 10px rgba(0,0,0,0.1)'
            };
            dropdown.css(dropdownPosition);
            const tableFilter = dropdown.find('.table-filter-select').val();
            loadHyperlinkOptions(fieldName, selectedText, tableFilter);
        });

        // Handle search input
        $(document).off('input.hyperlink').on('input.hyperlink', '.hyperlink-search-input', function() {
            const searchTerm = $(this).val().toLowerCase();
            const dropdown = $(this).closest('.hyperlink-dropdown');
            const tableFilter = dropdown.find('.table-filter-select').val();
            const options = dropdown.find('.hyperlink-option');
            
            options.each(function() {
                const text = $(this).text().toLowerCase();
                const tableName = $(this).data('table-name');
                
                let showOption = text.includes(searchTerm);
                
                // Apply table filter if selected
                if (tableFilter && tableName !== tableFilter) {
                    showOption = false;
                }
                
                if (showOption) {
                    $(this).show();
                } else {
                    $(this).hide();
                }
            });
        });

        // Handle table filter change
        $(document).off('change.hyperlink').on('change.hyperlink', '.table-filter-select', function() {
            const dropdown = $(this).closest('.hyperlink-dropdown');
            const fieldName = dropdown.attr('id').replace('dropdown-', '');
            const textarea = $('[name="' + fieldName + '"]');
            const selectedText = getSelectedText(textarea[0]);
            
            if (selectedText) {
                loadHyperlinkOptions(fieldName, selectedText, $(this).val());
            }
        });

        // Handle option selection
        $(document).off('click.hyperlinkoption').on('click.hyperlinkoption', '.hyperlink-option', function() {
            const dropdown = $(this).closest('.hyperlink-dropdown');
            const fieldName = dropdown.attr('id').replace('dropdown-', '');
            const textarea = $('[name="' + fieldName + '"]');
            const selectedText = getSelectedText(textarea[0]);
            const objectId = $(this).data('code');
            const tableName = $(this).data('table-name');
            const instance = $(this).data('instance');
            if (selectedText && objectId) {
                insertHyperlink(textarea[0], selectedText, tableName, objectId, instance);
                dropdown.hide();
            }
        });

        // Handle create new button
        $(document).off('click.hyperlinknew').on('click.hyperlinknew', '.create-new-btn', function() {
            const dropdown = $(this).closest('.hyperlink-dropdown');
            const fieldName = dropdown.attr('id').replace('dropdown-', '');
            const textarea = $('[name="' + fieldName + '"]');
            const selectedText = getSelectedText(textarea[0]);
            if (selectedText) {
                openCreateNewDialog(fieldName, selectedText);
            }
        });

        // Handle remove hyperlink button
        $(document).off('click.removehyperlink').on('click.removehyperlink', '.remove-hyperlink-btn', function(e) {
            e.preventDefault();
            const fieldName = $(this).data('field');
            const textarea = $('[name="' + fieldName + '"]');
            
            // Get selected text
            const selectedText = getSelectedText(textarea[0]);
            
            if (!selectedText) {
                alert('Please select some text first to remove hyperlinks.');
                return;
            }
            
            // Remove hyperlink tags from selected text
            removeHyperlinkTags(textarea[0], selectedText);
        });
    }

    function getSelectedText(textarea) {
        if (!textarea) return '';
        const start = textarea.selectionStart;
        const end = textarea.selectionEnd;
        return textarea.value.substring(start, end);
    }

    function loadHyperlinkOptions(fieldName, selectedText, tableFilter) {
        const dropdown = $('#dropdown-' + fieldName);
        const optionsContainer = dropdown.find('.hyperlink-options');
        const newOptionContainer = dropdown.find('.hyperlink-new-option');
        // Show loading
        optionsContainer.html('<div class="hyperlink-option">Loading...</div>');
        // Fetch options from server
        $.ajax({
            url: '/admin/hyperlink-options/',
            method: 'GET',
            data: {
                field_name: fieldName,
                selected_text: selectedText,
                table_filter: tableFilter || ''
            },
            success: function(data) {
                optionsContainer.empty();
                if (data.options && data.options.length > 0) {
                    data.options.forEach(function(option) {
                        const optionHtml = 
                            '<div class="hyperlink-option" ' +
                                 'data-code="' + option.id + '" ' +
                                 'data-table-name="' + option.table_name + '" ' +
                                 'data-instance="' + option.instance + '">' +
                                '<strong>' + option.name + '</strong> (' + option.table_name + ')' +
                                (option.rgb ? '<span style="color: ' + option.rgb + ';">●</span>' : '') +
                            '</div>';
                        optionsContainer.append(optionHtml);
                    });
                    // Show create new option if allowed
                    if (data.allow_new_creation) {
                        newOptionContainer.show();
                    } else {
                        newOptionContainer.hide();
                    }
                } else {
                    optionsContainer.html('<div class="hyperlink-option">No options found</div>');
                    newOptionContainer.show();
                }
            },
            error: function() {
                optionsContainer.html('<div class="hyperlink-option">Error loading options</div>');
            }
        });
    }

    function insertHyperlink(textarea, selectedText, tableName, objectId, instance) {
        const start = textarea.selectionStart;
        const end = textarea.selectionEnd;
        const before = textarea.value.substring(0, start);
        const after = textarea.value.substring(end);
        
        // Get the full text content
        const fullText = textarea.value;
        
        // Pattern to match existing hyperlink tags: [object=...]text[/object]
        const hyperlinkPattern = /\[object=([^\]]+)\](.*?)\[\/object\]/g;
        
        // Check if the selected text is already within a hyperlink
        let existingHyperlink = null;
        let match;
        
        while ((match = hyperlinkPattern.exec(fullText)) !== null) {
            const fullMatch = match[0];
            const objectContent = match[1];
            const innerText = match[2];
            
            // Check if our selected text is within this hyperlink's inner text
            if (innerText.includes(selectedText)) {
                existingHyperlink = {
                    fullMatch: fullMatch,
                    objectContent: objectContent,
                    innerText: innerText
                };
                break;
            }
        }
        
        // Create the new hyperlink entry
        const newHyperlinkEntry = `${tableName}_${objectId}_${instance || '1'}`;
        
        if (existingHyperlink) {
            // Text already has hyperlinks - add to existing pipe-separated list
            const existingEntries = existingHyperlink.objectContent.split('|');
            
            // Check if this hyperlink already exists
            if (existingEntries.includes(newHyperlinkEntry)) {
                alert('This text already has a hyperlink to this object.');
                return;
            }
            
            // Add new entry to existing list
            const updatedObjectContent = existingHyperlink.objectContent + '|' + newHyperlinkEntry;
            const updatedHyperlink = `[object=${updatedObjectContent}]${existingHyperlink.innerText}[/object]`;
            
            // Replace the existing hyperlink with the updated one
            const newValue = fullText.replace(existingHyperlink.fullMatch, updatedHyperlink);
            textarea.value = newValue;
        } else {
            // No existing hyperlink - create a new one
            const newHyperlink = `[object=${newHyperlinkEntry}]${selectedText}[/object]`;
            
            // Replace the selected text with the new hyperlink
            textarea.value = before + newHyperlink + after;
        }
        
        // Update cursor position to end of the text
        const newCursorPos = start + selectedText.length;
        textarea.setSelectionRange(newCursorPos, newCursorPos);
        
        // Trigger change event
        $(textarea).trigger('change');
    }

    function removeHyperlinkTags(textarea, selectedText) {
        const start = textarea.selectionStart;
        const end = textarea.selectionEnd;
        const before = textarea.value.substring(0, start);
        const after = textarea.value.substring(end);
        
        // Get the full text content
        const fullText = textarea.value;
        
        // Pattern to match hyperlink tags: [object=...]text[/object]
        const hyperlinkPattern = /\[object=([^\]]+)\](.*?)\[\/object\]/g;
        
        // Find all hyperlink matches in the full text
        let match;
        let foundHyperlink = false;
        let cleanedText = selectedText;
        let newValue = fullText;
        
        while ((match = hyperlinkPattern.exec(fullText)) !== null) {
            const fullMatch = match[0];
            const objectContent = match[1];
            const innerText = match[2];
            
            // Check if our selected text is within this hyperlink's inner text
            if (innerText.includes(selectedText)) {
                foundHyperlink = true;
                // Replace the entire hyperlink with just the inner text
                newValue = newValue.replace(fullMatch, innerText);
                break;
            }
        }
        
        if (!foundHyperlink) {
            // Try a different approach - look for hyperlinks that contain the selected text
            // This handles cases where the user selects part of the hyperlink
            const selectionPattern = new RegExp(`\\[object=[^\\]]+\\]([^\\[]*${selectedText.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}[^\\[]*)\\[/object\\]`, 'g');
            
            while ((match = selectionPattern.exec(fullText)) !== null) {
                const fullMatch = match[0];
                const innerText = match[1];
                
                foundHyperlink = true;
                newValue = newValue.replace(fullMatch, innerText);
                break;
            }
        }
        
        if (!foundHyperlink) {
            alert('No hyperlink found in the selected text. Please select text that is within a hyperlink tag.');
            return;
        }
        
        // Update the textarea value
        textarea.value = newValue;
        
        // Update cursor position to end of cleaned text
        const newCursorPos = start + selectedText.length;
        textarea.setSelectionRange(newCursorPos, newCursorPos);
        
        // Trigger change event
        $(textarea).trigger('change');
    }

    function openCreateNewDialog(fieldName, selectedText) {
        // Create a proper modal for creating new PS records
        const modalHtml = 
            '<div id="create-record-modal" style="' +
                'position: fixed;' +
                'top: 0;' +
                'left: 0;' +
                'width: 100%;' +
                'height: 100%;' +
                'background: rgba(0,0,0,0.5);' +
                'z-index: 10000;' +
                'display: flex;' +
                'align-items: center;' +
                'justify-content: center;' +
            '">' +
                '<div style="' +
                    'background: white;' +
                    'padding: 20px;' +
                    'border-radius: 5px;' +
                    'min-width: 500px;' +
                    'max-height: 80vh;' +
                    'overflow-y: auto;' +
                '">' +
                    '<h3>Create New Record</h3>' +
                    '<form id="create-record-form">' +
                        '<div style="margin-bottom: 10px;">' +
                            '<label>Table Type:</label>' +
                            '<select name="table_name" required style="width: 100%; padding: 5px;">' +
                                '<option value="PS">PS</option>' +
                                '<option value="Tag">Tag</option>' +
                                '<option value="QU">QU</option>' +
                            '</select>' +
                        '</div>' +
                        '<div style="margin-bottom: 10px;">' +
                            '<label>Name (Required):</label>' +
                            '<input type="text" name="name" required style="width: 100%; padding: 5px;">' +
                        '</div>' +
                        '<div id="ps-fields" style="display: none;">' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>Clean Text:</label>' +
                                '<textarea name="content_text" rows="3" style="width: 100%; padding: 5px;"></textarea>' +
                            '</div>' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>Editions:</label>' +
                                '<textarea name="editions" rows="2" style="width: 100%; padding: 5px;"></textarea>' +
                            '</div>' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>Translations:</label>' +
                                '<textarea name="translations" rows="2" style="width: 100%; padding: 5px;"></textarea>' +
                            '</div>' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>Commentaries:</label>' +
                                '<textarea name="commentaries" rows="2" style="width: 100%; padding: 5px;"></textarea>' +
                            '</div>' +
                        '</div>' +
                        '<div id="tag-fields" style="display: none;">' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>Object ID (Auto-generated):</label>' +
                                '<input type="text" name="code" readonly style="width: 100%; padding: 5px; background-color: #f5f5f5;">' +
                            '</div>' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>RGB Color:</label>' +
                                '<input type="text" name="rgb" placeholder="#ff0000" style="width: 100%; padding: 5px;">' +
                            '</div>' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>URL:</label>' +
                                '<input type="url" name="url" style="width: 100%; padding: 5px;">' +
                            '</div>' +
                        '</div>' +
                        '<div id="qu-fields" style="display: none;">' +
                            '<div style="margin-bottom: 10px;">' +
                                '<label>Answer:</label>' +
                                '<textarea name="answer" rows="3" style="width: 100%; padding: 5px;"></textarea>' +
                            '</div>' +
                        '</div>' +
                        '<div style="text-align: right; margin-top: 20px;">' +
                            '<button type="button" onclick="closeCreateRecordModal()" style="margin-right: 10px;">Cancel</button>' +
                            '<button type="submit">Create</button>' +
                        '</div>' +
                    '</form>' +
                '</div>' +
            '</div>';
        
        $('body').append(modalHtml);
        
        // Handle table type change
        $('select[name="table_name"]').on('change', function() {
            const tableType = $(this).val();
            $('.field-group').hide();
            $('#' + tableType.toLowerCase() + '-fields').show();
            
            // Auto-generate code for Tag
            if (tableType === 'Tag') {
                generateTagObjectId();
            }
        });
        
        // Handle form submission
        $('#create-record-form').on('submit', function(e) {
            e.preventDefault();
            createNewRecordFromForm(fieldName, selectedText);
        });
        
        // Show PS fields by default
        $('#ps-fields').show();
    }
    
    function generateTagObjectId() {
        // Generate a unique object ID for Tag
        const timestamp = Date.now();
        const random = Math.floor(Math.random() * 1000);
        const objectId = ('PH' + timestamp + random).slice(-8);
        $('input[name="code"]').val(objectId);
    }
    
    function closeCreateRecordModal() {
        $('#create-record-modal').remove();
    }
    
    function createNewRecordFromForm(fieldName, selectedText) {
        const formData = new FormData($('#create-record-form')[0]);
        const tableName = formData.get('table_name');
        
        // Prepare data based on table type
        const data = {
            table_name: tableName,
            name: formData.get('name'),
            field_name: fieldName,
            selected_text: selectedText,
            csrfmiddlewaretoken: $('[name=csrfmiddlewaretoken]').val()
        };
        
        // Add table-specific fields
        if (tableName === 'PS') {
            data.content_text = formData.get('content_text') || '';
            data.editions = formData.get('editions') || '';
            data.translations = formData.get('translations') || '';
            data.commentaries = formData.get('commentaries') || '';
        } else if (tableName === 'Tag') {
            data.code = formData.get('code');
            data.rgb = formData.get('rgb') || '#000000';
            data.url = formData.get('url') || '';
        } else if (tableName === 'QU') {
            data.answer = formData.get('answer') || '';
        }
        
        $.ajax({
            url: '/admin/create-record/',
            method: 'POST',
            data: data,
            success: function(response) {
                if (response.success) {
                    // Insert the new hyperlink
                    const textarea = $('[name="' + fieldName + '"]');
                    insertHyperlink(textarea[0], selectedText, tableName, response.code, response.instance);
                    
                    // Close modal and dropdown
                    closeCreateRecordModal();
                    $('#dropdown-' + fieldName).hide();
                } else {
                    alert('Error creating record: ' + response.error);
                }
            },
            error: function() {
                alert('Error creating record. Please try again.');
            }
        });
    }
    
    // Make functions globally available
    window.closeCreateRecordModal = closeCreateRecordModal;
    window.generateTagObjectId = generateTagObjectId;
    
})(window.django && window.django.jQuery ? window.django.jQuery : window.jQuery); 