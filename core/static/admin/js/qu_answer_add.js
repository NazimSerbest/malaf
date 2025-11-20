/**
 * JavaScript for adding citation sections to QU answer field
 * Provides popup with citation key autocomplete and content textarea
 */

document.addEventListener('DOMContentLoaded', function() {
    // Create popup modal
    function createPopup(quId) {
        // Remove existing popup if any
        const existingPopup = document.getElementById('qu-add-citation-popup');
        if (existingPopup) {
            existingPopup.remove();
        }
        
        // Create popup overlay
        const overlay = document.createElement('div');
        overlay.id = 'qu-add-citation-popup';
        overlay.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
        
        // Create popup content
        const popup = document.createElement('div');
        popup.style.cssText = 'background: white; padding: 20px; border-radius: 8px; width: 90%; max-width: 600px; max-height: 80vh; overflow-y: auto; box-shadow: 0 4px 6px rgba(0,0,0,0.1);';
        
        popup.innerHTML = `
            <h3 style="margin-top: 0; margin-bottom: 20px; color: #333;">Add Citation Section</h3>
            <div style="margin-bottom: 15px;">
                <label style="display: block; margin-bottom: 5px; font-weight: bold; color: #555;">Citation Key or Author-Year:</label>
                <input type="text" id="qu-citation-input" class="qu-citation-input" 
                       placeholder="Type to search (e.g., Smith2023 or Smith 2023)" 
                       style="width: 100%; padding: 8px; font-size: 14px; border: 1px solid #ddd; border-radius: 4px; box-sizing: border-box;" 
                       autocomplete="off" />
                <div id="qu-citation-dropdown" class="qu-citation-dropdown" 
                     style="display: none; position: absolute; background: white; border: 1px solid #ddd; border-radius: 4px; max-height: 200px; overflow-y: auto; z-index: 10001; width: 100%; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-top: 2px;"></div>
            </div>
            <div style="margin-bottom: 15px;">
                <label style="display: block; margin-bottom: 5px; font-weight: bold; color: #555;">Content:</label>
                <textarea id="qu-citation-content" class="qu-citation-content" 
                          placeholder="Enter citation content..." 
                          rows="6" 
                          style="width: 100%; padding: 8px; font-size: 14px; border: 1px solid #ddd; border-radius: 4px; box-sizing: border-box; resize: vertical;"></textarea>
            </div>
            <div style="display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px;">
                <button type="button" class="qu-citation-cancel" 
                        style="padding: 8px 16px; font-size: 14px; background: #6c757d; color: white; border: none; border-radius: 4px; cursor: pointer;">Cancel</button>
                <button type="button" class="qu-citation-save" data-qu-id="${quId}" 
                        style="padding: 8px 16px; font-size: 14px; background: #28a745; color: white; border: none; border-radius: 4px; cursor: pointer;">Save</button>
            </div>
        `;
        
        overlay.appendChild(popup);
        document.body.appendChild(overlay);
        
        // Position dropdown relative to input
        const inputContainer = popup.querySelector('div:first-of-type');
        inputContainer.style.position = 'relative';
        
        // Setup autocomplete
        const citationInput = popup.querySelector('#qu-citation-input');
        const dropdown = popup.querySelector('#qu-citation-dropdown');
        let searchTimeout = null;
        let selectedIndex = -1;
        
        citationInput.addEventListener('input', function(e) {
            const query = e.target.value.trim();
            
            clearTimeout(searchTimeout);
            
            if (query.length < 2) {
                dropdown.style.display = 'none';
                return;
            }
            
            searchTimeout = setTimeout(function() {
                searchCitations(query, dropdown, citationInput);
            }, 300);
        });
        
        citationInput.addEventListener('keydown', function(e) {
            const items = dropdown.querySelectorAll('.qu-citation-item');
            
            if (e.key === 'ArrowDown') {
                e.preventDefault();
                selectedIndex = Math.min(selectedIndex + 1, items.length - 1);
                updateSelection(items, selectedIndex);
            } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                selectedIndex = Math.max(selectedIndex - 1, -1);
                updateSelection(items, selectedIndex);
            } else if (e.key === 'Enter' && selectedIndex >= 0 && items[selectedIndex]) {
                e.preventDefault();
                selectCitation(items[selectedIndex], citationInput, dropdown);
            } else if (e.key === 'Escape') {
                dropdown.style.display = 'none';
                selectedIndex = -1;
            }
        });
        
        // Close dropdown when clicking outside
        document.addEventListener('click', function(e) {
            if (!popup.contains(e.target) && !dropdown.contains(e.target)) {
                dropdown.style.display = 'none';
            }
        });
        
        // Cancel button
        popup.querySelector('.qu-citation-cancel').addEventListener('click', function() {
            overlay.remove();
        });
        
        // Save button
        popup.querySelector('.qu-citation-save').addEventListener('click', function() {
            const citationKey = citationInput.value.trim();
            const content = popup.querySelector('#qu-citation-content').value.trim();
            
            if (!citationKey) {
                alert('Please enter a citation key');
                return;
            }
            
            if (!content) {
                alert('Please enter content');
                return;
            }
            
            saveCitationSection(quId, citationKey, content, overlay);
        });
        
        // Focus input
        setTimeout(() => citationInput.focus(), 100);
    }
    
    function searchCitations(query, dropdown, input) {
        const baseUrl = window.location.origin + window.location.pathname;
        const searchUrl = baseUrl.replace(/\/$/, '') + '/search_ss_citations/';
        
        fetch(`${searchUrl}?q=${encodeURIComponent(query)}`, {
            method: 'GET',
            headers: {
                'X-CSRFToken': getCookie('csrftoken')
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success && data.results.length > 0) {
                dropdown.innerHTML = '';
                data.results.forEach(function(result, index) {
                    const item = document.createElement('div');
                    item.className = 'qu-citation-item';
                    item.style.cssText = 'padding: 8px 12px; cursor: pointer; border-bottom: 1px solid #eee;';
                    item.dataset.citationKey = result.citation_key || result.citation_string;
                    item.innerHTML = `
                        <div style="font-weight: bold; color: #333;">${escapeHtml(result.citation_string)}</div>
                        ${result.authors ? `<div style="font-size: 12px; color: #666;">${escapeHtml(result.authors)}${result.year ? ' (' + result.year + ')' : ''}</div>` : ''}
                    `;
                    
                    item.addEventListener('click', function() {
                        selectCitation(item, input, dropdown);
                    });
                    
                    item.addEventListener('mouseenter', function() {
                        item.style.backgroundColor = '#f0f0f0';
                    });
                    
                    item.addEventListener('mouseleave', function() {
                        item.style.backgroundColor = 'white';
                    });
                    
                    dropdown.appendChild(item);
                });
                dropdown.style.display = 'block';
                selectedIndex = -1;
            } else {
                dropdown.style.display = 'none';
            }
        })
        .catch(error => {
            console.error('Search error:', error);
            dropdown.style.display = 'none';
        });
    }
    
    function updateSelection(items, index) {
        items.forEach(function(item, i) {
            if (i === index) {
                item.style.backgroundColor = '#e3f2fd';
            } else {
                item.style.backgroundColor = 'white';
            }
        });
    }
    
    function selectCitation(item, input, dropdown) {
        const citationKey = item.dataset.citationKey;
        input.value = citationKey;
        dropdown.style.display = 'none';
        selectedIndex = -1;
        // Focus content textarea
        const contentTextarea = document.querySelector('#qu-citation-content');
        if (contentTextarea) {
            contentTextarea.focus();
        }
    }
    
    function saveCitationSection(quId, citationKey, content, overlay) {
        const baseUrl = window.location.origin + window.location.pathname;
        const saveUrl = baseUrl.replace(/\/$/, '') + '/add_citation_section/';
        
        fetch(saveUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                qu_id: quId,
                citation_key: citationKey,
                content: content
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // Update the answer toggle display
                const answerCell = document.querySelector(`.field-answer_toggle[data-qu-id="${quId}"]`) || 
                                  document.querySelector(`[data-qu-id="${quId}"]`)?.closest('.field-answer_toggle')?.parentElement;
                
                if (answerCell) {
                    // Find the toggle-group and replace it
                    const toggleGroup = answerCell.querySelector('.toggle-group');
                    if (toggleGroup && data.preview_html) {
                        // Extract the toggle-group from preview_html
                        const tempDiv = document.createElement('div');
                        tempDiv.innerHTML = data.preview_html;
                        const newToggleGroup = tempDiv.querySelector('.toggle-group');
                        if (newToggleGroup) {
                            toggleGroup.outerHTML = newToggleGroup.outerHTML;
                        }
                    }
                }
                
                overlay.remove();
                // Re-initialize toggle functionality
                if (typeof initializeQuToggles === 'function') {
                    initializeQuToggles();
                }
            } else {
                alert('Error: ' + (data.error || 'Unknown error'));
            }
        })
        .catch(error => {
            console.error('Save error:', error);
            alert('Error saving citation: ' + error.message);
        });
    }
    
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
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
    
    // Initialize Add Citation buttons
    function initializeAddButtons() {
        const addButtons = document.querySelectorAll('.qu-add-citation-btn');
        addButtons.forEach(function(btn) {
            // Remove existing listeners
            const newBtn = btn.cloneNode(true);
            btn.parentNode.replaceChild(newBtn, btn);
            
            newBtn.addEventListener('click', function(e) {
                e.stopPropagation();
                e.preventDefault();
                const quId = newBtn.getAttribute('data-qu-id');
                createPopup(quId);
            });
        });
    }
    
    // Initialize on page load
    initializeAddButtons();
    
    // Re-initialize when list is updated
    const observer = new MutationObserver(function(mutations) {
        let shouldInit = false;
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList' && mutation.addedNodes.length > 0) {
                mutation.addedNodes.forEach(function(node) {
                    if (node.nodeType === 1 && (node.classList && node.classList.contains('qu-add-citation-btn') || node.querySelector && node.querySelector('.qu-add-citation-btn'))) {
                        shouldInit = true;
                    }
                });
            }
        });
        if (shouldInit) {
            setTimeout(initializeAddButtons, 100);
        }
    });
    
    const resultList = document.getElementById('result_list');
    if (resultList) {
        observer.observe(resultList, { childList: true, subtree: true });
    }
});



