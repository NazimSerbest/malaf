(function($) {
    'use strict';
    
    $(document).ready(function() {
        initWikidataSuggestions();
    });
    
    function initWikidataSuggestions() {
        // Add suggestions widget to the URL field
        const urlField = $('input[name="url"]');
        if (urlField.length === 0) return;
        
        // Create suggestions container
        const suggestionsContainer = $('<div class="wikidata-suggestions" style="display: none; position: absolute; background: white; border: 1px solid #ccc; border-radius: 4px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); z-index: 1000; max-width: 500px;"></div>');
        urlField.after(suggestionsContainer);
        
        // Add suggestions button
        const suggestionsButton = $('<button type="button" class="wikidata-suggestions-btn" style="margin-left: 10px; padding: 5px 10px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer;">Get Wikidata Suggestions</button>');
        urlField.after(suggestionsButton);
        
        // Handle suggestions button click
        suggestionsButton.on('click', function() {
            const tagName = $('input[name="name"]').val();
            if (!tagName) {
                alert('Please enter a tag name first');
                return;
            }
            
            showSuggestions(tagName, suggestionsContainer);
        });
        
        // Handle form submission - do NOT block submission if URL is empty
        // Optionally show suggestions non-blocking
        $('form').on('submit', function() {
            const urlValue = urlField.val();
            const tagName = $('input[name="name"]').val();
            
            if (!urlValue && tagName) {
                // Non-blocking suggestions: do not prevent form submission
                if (suggestionsContainer.is(':hidden')) {
                    showSuggestions(tagName, suggestionsContainer, false);
                }
            }
        });
    }
    
    function showSuggestions(tagName, container, isFormSubmit = false) {
        container.html('<div style="padding: 10px;">Loading Wikidata suggestions...</div>');
        container.show();
        
        $.ajax({
            url: '/admin/core/tag/wikidata_suggestions/',
            method: 'GET',
            data: { name: tagName },
            success: function(data) {
                if (data.suggestions && data.suggestions.length > 0) {
                    displaySuggestions(data.suggestions, container, isFormSubmit);
                } else {
                    container.html('<div style="padding: 10px;">No Wikidata suggestions found for "' + tagName + '"</div>');
                }
            },
            error: function() {
                container.html('<div style="padding: 10px; color: red;">Error loading suggestions</div>');
            }
        });
    }
    
    function displaySuggestions(suggestions, container, isFormSubmit = false) {
        let html = '<div style="padding: 10px; border-bottom: 1px solid #eee;"><strong>Wikidata Suggestions:</strong></div>';
        
        suggestions.forEach(function(suggestion, index) {
            html += `
                <div class="suggestion-item" style="padding: 10px; border-bottom: 1px solid #eee; cursor: pointer;" data-url="${suggestion.url}">
                    <div style="font-weight: bold; color: #007cba;">${suggestion.label}</div>
                    <div style="font-size: 12px; color: #666; margin: 2px 0;">${suggestion.description}</div>
                    <div style="font-size: 11px; color: #999;">Q-ID: ${suggestion.q_id} | <a href="${suggestion.url}" target="_blank">View on Wikidata</a></div>
                </div>
            `;
        });
        
        if (!isFormSubmit) {
            html += '<div style="padding: 10px; text-align: center;"><button type="button" class="close-suggestions" style="background: #dc3545; color: white; border: none; padding: 5px 10px; border-radius: 3px; cursor: pointer;">Close</button></div>';
        }
        
        container.html(html);
        
        // Handle suggestion clicks
        container.find('.suggestion-item').on('click', function() {
            const url = $(this).data('url');
            $('input[name="url"]').val(url);
            container.hide();
            
            if (isFormSubmit) {
                $('form').off('submit').submit();
            }
        });
        
        // Handle close button
        container.find('.close-suggestions').on('click', function() {
            container.hide();
        });
        
        // Click outside to close
        $(document).on('click', function(e) {
            if (!container.is(e.target) && container.has(e.target).length === 0) {
                container.hide();
            }
        });
    }
    
})(django.jQuery);
