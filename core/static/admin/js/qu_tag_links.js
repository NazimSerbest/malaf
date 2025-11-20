// Wrapper to avoid collisions with legacy remove handlers
function quUnifiedRemoveOptions(quId) {
    showRemoveOptions(quId);
}
function addTagToAnswer(quId) {
    // Ensure quId is treated as a string
    quId = String(quId);
    
    // Reset selectedTags array when opening new modal
    selectedTags = [];
    
    // Get all Tag records for the dropdown
    fetch('/admin/core/qu/get_tag_list/')
        .then(response => {
            // Check if response is a redirect (authentication issue)
            if (response.redirected || response.status === 302) {
                throw new Error('Authentication required. Please log in.');
            }
            
            // Check if response is OK
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            // Check if response is JSON
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                throw new Error('Response is not JSON. Authentication may be required.');
            }
            
            return response.json();
        })
        .then(data => {
            // Create dropdown with all Tag records
            let options = '<option value="">Select a Tag...</option>';
            options += '<option value="__create_new__">+ Create New Tag</option>';
            data.tags.forEach(function(tag) {
                const tagId = tag.id != null ? tag.id : tag.code;
                options += '<option value="' + tagId + '">' + tag.name + '</option>';
            });
            
            // Show modal or popup with single interface like Batch Tag page
            let modal = document.createElement('div');
            modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
            modal.innerHTML = `
                <div style="background: white; padding: 20px; border-radius: 8px; min-width: 600px; max-height: 80vh; overflow-y: auto;">
                    <h3>Add Tags to Answer</h3>
                    <p>Click on tags to select them. You can select multiple tags.</p>
                    
                    <!-- Tag selector (like Batch Tag page) -->
                    <div style="margin-bottom: 20px;">
                        <label style="display: block; margin-bottom: 10px; font-weight: bold;">Select Tags:</label>
                        
                        <!-- Search bar -->
                        <div style="margin-bottom: 10px;">
                            <input type="text" id="tagSearchInput" placeholder="Search tags..." 
                                   style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 3px; font-size: 14px;">
                        </div>
                        
                        <div id="tagSelector" style="display: flex; gap: 10px; align-items: center; flex-wrap: wrap; max-height: 200px; overflow-y: auto; border: 1px solid #dee2e6; border-radius: 4px; padding: 10px; background: #f8f9fa;">
                            <!-- Tags will be populated here -->
                        </div>
                        <div style="margin-top: 10px; font-size: 12px; color: #666;">Click on tags to select them. Selected tags will be highlighted.</div>
                    </div>
                    
                    <!-- Selected tags display -->
                    <div style="margin-bottom: 20px; padding: 10px; background: #e9ecef; border-radius: 5px;">
                        <label style="display: block; margin-bottom: 5px; font-weight: bold;">Selected Tags:</label>
                        <div id="selectedTagsDisplay" style="min-height: 20px; color: #666;">
                            <div style="text-align: center; padding: 10px; color: #999;">No tags selected yet</div>
                        </div>
                    </div>
                    
                    <!-- Create new tag section -->
                    <div style="margin-bottom: 20px; padding: 15px; background: #f9f9f9; border-radius: 5px;">
                        <h4 style="margin-top: 0;">Create New Tag</h4>
                        <div style="display: flex; gap: 10px; align-items: end;">
                            <div style="flex: 1;">
                                <label style="display: block; margin-bottom: 5px; font-size: 12px;">Name:</label>
                                <input type="text" id="newTagName" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 3px;">
                            </div>
                            <div style="flex: 1;">
                                <label style="display: block; margin-bottom: 5px; font-size: 12px;">RGB Color:</label>
                                <select id="newTagRGB" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 3px;">
                                    <option value="">Select RGB color...</option>
                                    <option value="#FF0000">Red (#FF0000)</option>
                                    <option value="#00FF00">Green (#00FF00)</option>
                                    <option value="#0000FF">Blue (#0000FF)</option>
                                    <option value="#FFFF00">Yellow (#FFFF00)</option>
                                    <option value="#FF00FF">Magenta (#FF00FF)</option>
                                    <option value="#00FFFF">Cyan (#00FFFF)</option>
                                    <option value="#FFA500">Orange (#FFA500)</option>
                                    <option value="#800080">Purple (#800080)</option>
                                    <option value="#008000">Dark Green (#008000)</option>
                                    <option value="#000080">Navy (#000080)</option>
                                    <option value="#800000">Maroon (#800000)</option>
                                    <option value="#808000">Olive (#808000)</option>
                                    <option value="#008080">Teal (#008080)</option>
                                    <option value="#C0C0C0">Silver (#C0C0C0)</option>
                                    <option value="#808080">Gray (#808080)</option>
                                    <option value="#000000">Black (#000000)</option>
                                    <option value="#FFFFFF">White (#FFFFFF)</option>
                                    <option value="#FF4500">Orange Red (#FF4500)</option>
                                    <option value="#FF6347">Tomato (#FF6347)</option>
                                    <option value="#FF7F50">Coral (#FF7F50)</option>
                                    <option value="#FF8C00">Dark Orange (#FF8C00)</option>
                                    <option value="#FFD700">Gold (#FFD700)</option>
                                    <option value="#FFC0CB">Pink (#FFC0CB)</option>
                                    <option value="#FFB6C1">Light Pink (#FFB6C1)</option>
                                    <option value="#F0E68C">Khaki (#F0E68C)</option>
                                    <option value="#F5F5DC">Beige (#F5F5DC)</option>
                                    <option value="#E6E6FA">Lavender (#E6E6FA)</option>
                                    <option value="#DDA0DD">Plum (#DDA0DD)</option>
                                    <option value="#D3D3D3">Light Gray (#D3D3D3)</option>
                                    <option value="#A9A9A9">Dark Gray (#A9A9A9)</option>
                                </select>
                            </div>
                            <button onclick="addNewTagToSelection('${quId}')" style="background: #28a745; color: white; padding: 8px 16px; border: none; border-radius: 3px; font-size: 12px;">Create & Add</button>
                        </div>
                    </div>
                    
                    <div style="text-align: right;">
                        <button onclick="this.closest('.modal').remove()" style="margin-right: 10px;">Cancel</button>
                        <button onclick="batchAddTagsToAnswer('${quId}')" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Add Selected Tags</button>
                    </div>
                </div>
            `;
            modal.className = 'modal';
            document.body.appendChild(modal);
            
            // Populate the tag selector
            populateTagSelector();
        })
        .catch(error => {
            console.error('Error fetching Tag data:', error);
            if (error.message.includes('Authentication')) {
                alert('Please log in to access Tag data');
            } else {
                alert('Error loading Tag data');
            }
        });
}

// Global variable to store selected tags
let selectedTags = [];
// Global variable to store all tags for filtering
let allTags = [];

function populateTagSelector() {
    let tagSelector = document.getElementById('tagSelector');
    
    // Get the tag data
    fetch('/admin/core/qu/get_tag_list/')
        .then(response => {
            // Check if response is a redirect (authentication issue)
            if (response.redirected || response.status === 302) {
                throw new Error('Authentication required. Please log in.');
            }
            
            // Check if response is OK
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            // Check if response is JSON
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                throw new Error('Response is not JSON. Authentication may be required.');
            }
            
            return response.json();
        })
        .then(data => {
            if (data.success) {
                // Store all tags globally for filtering
                allTags = data.tags;
                
                // Render all tags initially
                renderTagOptions(allTags);
                
                // Add search functionality
                const searchInput = document.getElementById('tagSearchInput');
                if (searchInput) {
                    let searchTimeout;
                    searchInput.addEventListener('input', function() {
                        clearTimeout(searchTimeout);
                        const searchTerm = this.value.toLowerCase().trim();
                        
                        searchTimeout = setTimeout(() => {
                            if (searchTerm === '') {
                                renderTagOptions(allTags);
                            } else {
                                const filteredTags = allTags.filter(tag => {
                                    const codeStr = (tag.code != null ? String(tag.code) : String(tag.id || ''));
                                    return tag.name.toLowerCase().includes(searchTerm) || codeStr.toLowerCase().includes(searchTerm);
                                });
                                renderTagOptions(filteredTags);
                            }
                        }, 300);
                    });
                }
            } else {
                tagSelector.innerHTML = '<div style="padding: 20px; text-align: center; color: #666;">Error loading tags</div>';
            }
        })
        .catch(error => {
            console.error('Error loading tags:', error);
            tagSelector.innerHTML = '<div style="padding: 20px; text-align: center; color: #666;">Error loading tags</div>';
        });
}

function renderTagOptions(tags) {
    let tagSelector = document.getElementById('tagSelector');
    
    if (tags.length === 0) {
        tagSelector.innerHTML = '<div style="padding: 20px; text-align: center; color: #666;">No tags found</div>';
        return;
    }
    
    let tagsHtml = '';
    tags.forEach(tag => {
        const tagId = tag.id != null ? tag.id : tag.code;
        // Check if this tag is selected
        const isSelected = selectedTags.some(selectedTag => String(selectedTag.id) === String(tagId));
        const selectedStyle = isSelected ? 'background: #007bff; color: white;' : '';
        
        tagsHtml += `
            <div class="tag-option" data-tag-code="${tagId}" data-tag-name="${tag.name}" data-tag-rgb="${tag.rgb || '#666666'}" 
                 style="display: flex; align-items: center; gap: 5px; padding: 5px 10px; border: 1px solid #dee2e6; border-radius: 4px; cursor: pointer; transition: all 0.2s ease; ${selectedStyle}"
                 onmouseover="this.style.backgroundColor='${isSelected ? '#0056b3' : '#f8f9fa'}" 
                 onmouseout="this.style.backgroundColor='${isSelected ? '#007bff' : 'transparent'}"
                 onclick="toggleTagSelection('${String(tagId).replace(/'/g, "\\'")}', '${tag.name.replace(/'/g, "\\'")}')">
                <div style="width: 12px; height: 12px; border-radius: 50%; background-color: ${tag.rgb || '#666666'}; border: 1px solid #ccc;"></div>
                <span>${tag.name}</span>
            </div>
        `;
    });
    tagSelector.innerHTML = tagsHtml;
}

function toggleTagSelection(tagId, tagName) {
    // Check if tag is already selected
    const existingIndex = selectedTags.findIndex(tag => tag.id === tagId);
    
    if (existingIndex !== -1) {
        // Remove from selection
        selectedTags.splice(existingIndex, 1);
    } else {
        // Add to selection
        selectedTags.push({
            id: tagId,
            code: tagId, // Keep both for compatibility
            name: tagName
        });
    }
    
    // Re-render the tag options to update the visual state
    const searchInput = document.getElementById('tagSearchInput');
    if (searchInput && searchInput.value.trim() !== '') {
        // If there's a search term, filter and render
        const searchTerm = searchInput.value.toLowerCase().trim();
        const filteredTags = allTags.filter(tag => {
            const codeStr = (tag.code != null ? String(tag.code) : String(tag.id || ''));
            return tag.name.toLowerCase().includes(searchTerm) || codeStr.toLowerCase().includes(searchTerm);
        });
        renderTagOptions(filteredTags);
    } else {
        // Otherwise render all tags
        renderTagOptions(allTags);
    }
    
    // Update the display
    updateSelectedTagsDisplay();
}

function removeTagFromSelection(tagId) {
    selectedTags = selectedTags.filter(tag => tag.id !== tagId);
    
    // Re-render the tag options to update the visual state
    const searchInput = document.getElementById('tagSearchInput');
    if (searchInput && searchInput.value.trim() !== '') {
        // If there's a search term, filter and render
        const searchTerm = searchInput.value.toLowerCase().trim();
        const filteredTags = allTags.filter(tag => {
            const codeStr = (tag.code != null ? String(tag.code) : String(tag.id || ''));
            return tag.name.toLowerCase().includes(searchTerm) || codeStr.toLowerCase().includes(searchTerm);
        });
        renderTagOptions(filteredTags);
    } else {
        // Otherwise render all tags
        renderTagOptions(allTags);
    }
    
    updateSelectedTagsDisplay();
}

function updateSelectedTagsDisplay() {
    let selectedTagsDisplay = document.getElementById('selectedTagsDisplay');
    
    if (selectedTags.length === 0) {
        selectedTagsDisplay.innerHTML = '<div style="text-align: center; padding: 20px; color: #999;">No tags selected yet</div>';
    } else {
        let tagsList = selectedTags.map(tag => `
            <div style="display: flex; justify-content: space-between; align-items: center; padding: 6px; margin-bottom: 5px; background: white; border-radius: 3px; border: 1px solid #ddd;">
                <div style="display: flex; align-items: center; gap: 6px;">
                    <span style="background: #007cba; color: white; padding: 2px 6px; border-radius: 3px; font-size: 11px;">${tag.name}</span>
                </div>
                <button onclick="removeTagFromSelection('${tag.id}')" 
                        style="background: #dc3545; color: white; border: none; border-radius: 2px; padding: 2px 6px; font-size: 10px; cursor: pointer;">
                    ×
                </button>
            </div>
        `).join('');
        selectedTagsDisplay.innerHTML = tagsList;
    }
}

function addNewTagToSelection(quId) {
    let name = document.getElementById('newTagName').value.trim();
    let rgb = document.getElementById('newTagRGB').value;
    
    if (!name) {
        alert('Please enter a name for the new tag');
        return;
    }
    
    if (!rgb) {
        alert('Please select an RGB color for the new tag');
        return;
    }
    
    // Create the new tag via AJAX
    fetch('/admin/core/tag/create_tag/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            name: name,
            rgb: rgb
        })
    })
    .then(response => {
        // Check if response is a redirect (authentication issue)
        if (response.redirected || response.status === 302) {
            throw new Error('Authentication required. Please log in.');
        }
        
        // Check if response is OK
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            throw new Error('Response is not JSON. Authentication may be required.');
        }
        
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Add the new tag to the selection
            selectedTags.push({
                id: data.tag_code,
                code: data.tag_code,
                name: name
            });
            
            // Update the display
            updateSelectedTagsDisplay();
            
            // Add the new tag to the allTags array and re-render
            const newTag = {
                code: data.tag_code,
                name: name,
                rgb: rgb
            };
            allTags.push(newTag);
            
            // Re-render the tag options to include the new tag
            const searchInput = document.getElementById('tagSearchInput');
            if (searchInput && searchInput.value.trim() !== '') {
                // If there's a search term, filter and render
                const searchTerm = searchInput.value.toLowerCase().trim();
                const filteredTags = allTags.filter(tag => 
                    tag.name.toLowerCase().includes(searchTerm) ||
                    tag.code.toLowerCase().includes(searchTerm)
                );
                renderTagOptions(filteredTags);
            } else {
                // Otherwise render all tags
                renderTagOptions(allTags);
            }
            
            // Clear the form
            document.getElementById('newTagName').value = '';
            document.getElementById('newTagRGB').value = '';
            
            alert('New tag created and added to selection: ' + name);
        } else {
            alert('Error creating tag: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error creating tag:', error);
        alert('Error creating tag');
    });
}

function batchAddTagsToAnswer(quId) {
    if (selectedTags.length === 0) {
        alert('Please select at least one tag to add');
        return;
    }
    
    // Extract tag IDs from selectedTags
    let tagIds = selectedTags.map(tag => tag.id || tag.code);
    
    // Send all tags in a single request
    fetch('/admin/core/qu/add_multiple_tags_to_answer/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            qu_id: quId,
            tag_ids: tagIds
        })
    })
    .then(response => {
        // Check if response is a redirect (authentication issue)
        if (response.redirected || response.status === 302) {
            throw new Error('Authentication required. Please log in.');
        }
        
        // Check if response is OK
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            throw new Error('Response is not JSON. Authentication may be required.');
        }
        
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Show success message
            alert(data.message);
            
            // Close modal and refresh page
            document.querySelector('.modal').remove();
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error adding tags:', error);
        if (error.message.includes('Authentication')) {
            alert('Please log in to add tags');
        } else {
            alert('Error adding tags');
        }
    });
}

function saveQUTagToAnswer(quId) {
    // Ensure quId is treated as a string
    quId = String(quId);
    let select = document.getElementById('tagSelect');
    let selectedId = select.value;
    
    if (!selectedId) {
        alert('Please select a Tag');
        return;
    }
    
    if (selectedId === '__create_new__') {
        // Handle creating new Tag
        let name = document.getElementById('newTagName').value.trim();
        let rgb = document.getElementById('newTagRGB').value;
        
        if (!name) {
            alert('Please enter a name for the new Tag');
            return;
        }
        
        if (!rgb) {
            alert('Please select an RGB color for the new Tag');
            return;
        }
        
        // Create the new Tag via AJAX
        fetch('/admin/core/tag/create_tag/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                name: name,
                rgb: rgb
            })
        })
        .then(response => {
            // Check if response is a redirect (authentication issue)
            if (response.redirected || response.status === 302) {
                throw new Error('Authentication required. Please log in.');
            }
            
            // Check if response is OK
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            // Check if response is JSON
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                throw new Error('Response is not JSON. Authentication may be required.');
            }
            
            return response.json();
        })
        .then(data => {
            if (data.success) {
                // Now add the newly created Tag to the answer
                addTagToAnswerAjax(quId, data.tag_code, true);
            } else {
                alert('Error creating Tag: ' + data.error);
            }
        })
        .catch(error => {
            console.error('Error creating Tag:', error);
            if (error.message.includes('Authentication')) {
                alert('Please log in to create tags');
            } else {
                alert('Error creating Tag');
            }
        });
    } else {
        // Add existing Tag to answer
        addTagToAnswerAjax(quId, selectedId, true);
    }
}

function addTagToAnswerAjax(quId, tagId, keepOpen = false) {
    // Make AJAX call to save the tag to the answer
    fetch('/admin/core/qu/add_tag_to_answer/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            qu_id: quId,
            tag_code: tagId
        })
    })
    .then(response => {
        // Check if response is a redirect (authentication issue)
        if (response.redirected || response.status === 302) {
            throw new Error('Authentication required. Please log in.');
        }
        
        // Check if response is OK
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            throw new Error('Response is not JSON. Authentication may be required.');
        }
        
        return response.json();
    })
    .then(data => {
        if (data.success) {
            if (keepOpen) {
                // Keep the modal open and reset the form
                let select = document.getElementById('tagSelect');
                let createForm = document.getElementById('createNewForm');
                let newTagName = document.getElementById('newTagName');
                let newTagRGB = document.getElementById('newTagRGB');
                
                // Reset form
                select.value = '';
                createForm.style.display = 'none';
                if (newTagName) newTagName.value = '';
                if (newTagRGB) newTagRGB.value = '';
                
                // Show success message
                alert(data.message);
                
                // Refresh the page to show the updated tags
                window.location.reload();
            } else {
                // Close the modal
                document.querySelector('.modal').remove();
                // Show success message
                alert(data.message);
                // Refresh the page to show the updated tags
                window.location.reload();
            }
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error adding tag to answer:', error);
        if (error.message.includes('Authentication')) {
            alert('Please log in to add tags to answers');
        } else {
            alert('Error adding tag to answer');
        }
    });
}

function showRemoveQUAnswerTagMenu(quId) {
    // Ensure quId is treated as a string
    quId = String(quId);
    // Get the tags for this answer
    fetch(`/admin/core/qu/get_answer_tags/?qu_id=${quId}`)
        .then(response => {
            // Check if response is a redirect (authentication issue)
            if (response.redirected || response.status === 302) {
                throw new Error('Authentication required. Please log in.');
            }
            
            // Check if response is OK
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            // Check if response is JSON
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                throw new Error('Response is not JSON. Authentication may be required.');
            }
            
            return response.json();
        })
        .then(data => {
            if (!data.success) {
                alert('Error: ' + data.error);
                return;
            }
            
            if (data.tags.length === 0) {
                alert('No tags to remove');
                return;
            }
            
            // Create dropdown with all tags
            let options = '<option value="">Select a tag to remove...</option>';
            data.tags.forEach(function(tag) {
                options += `<option value="${tag.code}_${tag.instance}">${tag.name} (Instance ${tag.instance})</option>`;
            });
            
            // Show modal with dropdown
            let modal = document.createElement('div');
            modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
            modal.innerHTML = `
                <div style="background: white; padding: 20px; border-radius: 8px; min-width: 400px;">
                    <h3>Remove Tag from Answer</h3>
                    <p>Select a tag to remove:</p>
                    <select id="tagToRemove" style="width: 100%; padding: 8px; margin-bottom: 15px;">
                        ${options}
                    </select>
                    
                    <div style="text-align: right;">
                        <button onclick="this.closest('.modal').remove()" style="margin-right: 10px;">Cancel</button>
                        <button onclick="removeSelectedQUAnswerTag('${quId}')" style="background: #dc3545; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Remove</button>
                    </div>
                </div>
            `;
            modal.className = 'modal';
            document.body.appendChild(modal);
        })
        .catch(error => {
            console.error('Error fetching tags:', error);
            if (error.message.includes('Authentication')) {
                alert('Please log in to view tags');
            } else {
                alert('Error loading tags');
            }
        });
}

function removeSelectedQUAnswerTag(quId) {
    // Ensure quId is treated as a string
    quId = String(quId);
    let select = document.getElementById('tagToRemove');
    let selectedValue = select.value;
    
    if (!selectedValue) {
        alert('Please select a tag to remove');
        return;
    }
    
    // Parse the selected value (format: code_instance)
    let parts = selectedValue.split('_');
    let tagId = parts[0];
    let instance = parts[1];
    
    // Confirm before removing
    if (!confirm('Are you sure you want to remove this tag?')) {
        return;
    }
    
    // Make AJAX call to remove the tag
    fetch('/admin/core/qu/remove_tag_from_answer/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            qu_id: quId,
            tag_code: tagId,
            instance: instance
        })
    })
    .then(response => {
        // Check if response is a redirect (authentication issue)
        if (response.redirected || response.status === 302) {
            throw new Error('Authentication required. Please log in.');
        }
        
        // Check if response is OK
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            throw new Error('Response is not JSON. Authentication may be required.');
        }
        
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Close the modal
            document.querySelector('.modal').remove();
            // Show success message
            alert(data.message);
            // Refresh the page to show the updated tags
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error removing tag:', error);
        if (error.message.includes('Authentication')) {
            alert('Please log in to remove tags');
        } else {
            alert('Error removing tag');
        }
    });
}

function removeTagFromAnswer(quId) {
    // Ensure quId is treated as a string
    quId = String(quId);
    showRemoveQUAnswerTagMenu(quId);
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

// Unified add/remove functionality
function showAddOptions(quId) {
    // Unified modal with two search boxes and combined selection
    let modal = document.createElement('div');
    modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
    modal.innerHTML = `
        <div style="background: white; padding: 20px; border-radius: 8px; min-width: 700px; max-height: 80vh; overflow-y: auto;">
            <h3>Add Annotations</h3>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px;">
                <div>
                    <h4 style="margin: 0 0 8px 0;">Search Texts</h4>
                    <input type="text" id="psUnifiedSearchInput" placeholder="Search PS records..." style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 3px;">
                    <div id="psUnifiedResults" style="max-height: 220px; overflow-y: auto; border: 1px solid #ddd; border-radius: 3px; padding: 8px; margin-top: 8px; background: #f9f9f9;"></div>
                </div>
                <div>
                    <h4 style="margin: 0 0 8px 0;">Search Tags</h4>
                    <input type="text" id="tagUnifiedSearchInput" placeholder="Search tags..." style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 3px;">
                    <div id="tagUnifiedResults" style="max-height: 220px; overflow-y: auto; border: 1px solid #ddd; border-radius: 3px; padding: 8px; margin-top: 8px; background: #f9f9f9;"></div>
                </div>
            </div>
            <div style="margin-top: 12px; padding: 10px; background: #e9ecef; border-radius: 5px;">
                <label style="display: block; margin-bottom: 5px; font-weight: bold;">Selected:</label>
                <div id="unifiedSelectionsDisplay" style="min-height: 20px; color: #666; display: flex; gap: 8px; flex-wrap: wrap;"></div>
            </div>
            <div style="text-align: right; margin-top: 12px;">
                <button onclick="this.closest('.modal').remove()" style="margin-right: 10px;">Cancel</button>
                <button onclick="submitUnifiedAnnotations('${quId}')" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Add Selected</button>
            </div>
        </div>
    `;
    modal.className = 'modal';
    document.body.appendChild(modal);

    // Setup PS search
    const psInput = document.getElementById('psUnifiedSearchInput');
    const psResults = document.getElementById('psUnifiedResults');
    let psSearchTimeout;
    psInput.addEventListener('input', function() {
        clearTimeout(psSearchTimeout);
        const term = this.value.trim();
        if (term.length < 2) {
            psResults.innerHTML = '<div style="text-align:center;color:#666;">Enter at least 2 characters</div>';
            return;
        }
        psSearchTimeout = setTimeout(() => unifiedSearchPS(term), 300);
    });

    // Setup Tag search and initial load
    const tagInput = document.getElementById('tagUnifiedSearchInput');
    const tagResults = document.getElementById('tagUnifiedResults');
    let tagSearchTimeout;
    tagInput.addEventListener('input', function() {
        clearTimeout(tagSearchTimeout);
        const term = this.value.toLowerCase().trim();
        tagSearchTimeout = setTimeout(() => unifiedRenderTags(term), 200);
    });
    unifiedRenderTags('');
}
// Unified selections store
let unifiedSelectedPS = [];
let unifiedSelectedTags = [];

function unifiedSearchPS(searchTerm) {
    const resultsDiv = document.getElementById('psUnifiedResults');
    resultsDiv.innerHTML = '<div style="text-align:center;color:#666;">Searching...</div>';
    fetch(`/admin/core/qu/get_ps_list/?search=${encodeURIComponent(searchTerm)}`)
        .then(r => r.json())
        .then(data => {
            if (!data.success) {
                resultsDiv.innerHTML = '<div style="text-align:center;color:red;">Error</div>';
                return;
            }
            if (data.ps_records.length === 0) {
                resultsDiv.innerHTML = '<div style="text-align:center;color:#666;">No results</div>';
                return;
            }
            let html = '';
            data.ps_records.forEach(ps => {
                const isSelected = unifiedSelectedPS.some(p => String(p.id) === String(ps.id));
                const buttonText = isSelected ? 'Remove' : 'Add';
                const buttonStyle = isSelected ? 'background:#dc3545;' : 'background:#28a745;';
                html += `
                    <div style="display:flex;justify-content:space-between;align-items:center;padding:6px;border-bottom:1px solid #eee;">
                        <span>${ps.name}</span>
                        <button style="${buttonStyle} color:#fff;border:none;border-radius:3px;padding:3px 8px;font-size:11px;cursor:pointer;" onclick="toggleUnifiedPS('${ps.id}','${ps.name.replace(/'/g, "\\'")}')">${buttonText}</button>
                    </div>
                `;
            });
            resultsDiv.innerHTML = html;
        })
        .catch(() => {
            resultsDiv.innerHTML = '<div style="text-align:center;color:red;">Error</div>';
        });
}

function unifiedRenderTags(searchTerm) {
    const resultsDiv = document.getElementById('tagUnifiedResults');
    fetch('/admin/core/qu/get_tag_list/')
        .then(r => r.json())
        .then(data => {
            if (!data.success) {
                resultsDiv.innerHTML = '<div style="text-align:center;color:red;">Error</div>';
                return;
            }
            let tags = data.tags || [];
            if (searchTerm) {
                const s = searchTerm.toLowerCase();
                tags = tags.filter(t => (t.name || '').toLowerCase().includes(s) || String(t.id || t.code || '').toLowerCase().includes(s));
            }
            if (tags.length === 0) {
                resultsDiv.innerHTML = '<div style="text-align:center;color:#666;">No tags</div>';
                return;
            }
            let html = '';
            tags.forEach(tag => {
                const tagId = tag.id != null ? tag.id : tag.code;
                const isSelected = unifiedSelectedTags.some(t => String(t.id) === String(tagId));
                const buttonText = isSelected ? 'Remove' : 'Add';
                const buttonStyle = isSelected ? 'background:#dc3545;' : 'background:#28a745;';
                const rgb = tag.rgb || '#666666';
                html += `
                    <div style="display:flex;justify-content:space-between;align-items:center;padding:6px;border-bottom:1px solid #eee;">
                        <span><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${rgb};border:1px solid #ccc;margin-right:6px;"></span>${tag.name}</span>
                        <button style="${buttonStyle} color:#fff;border:none;border-radius:3px;padding:3px 8px;font-size:11px;cursor:pointer;" onclick="toggleUnifiedTag('${String(tagId).replace(/'/g, "\\'")}', '${tag.name.replace(/'/g, "\\'")}')">${buttonText}</button>
                    </div>
                `;
            });
            resultsDiv.innerHTML = html;
        })
        .catch(() => {
            resultsDiv.innerHTML = '<div style="text-align:center;color:red;">Error</div>';
        });
}

function toggleUnifiedPS(id, name) {
    const idx = unifiedSelectedPS.findIndex(p => String(p.id) === String(id));
    if (idx !== -1) {
        unifiedSelectedPS.splice(idx, 1);
    } else {
        unifiedSelectedPS.push({ id, name });
    }
    updateUnifiedSelectionsDisplay();
    const input = document.getElementById('psUnifiedSearchInput');
    if (input && input.value.trim().length >= 2) unifiedSearchPS(input.value.trim());
}

function toggleUnifiedTag(id, name) {
    const idx = unifiedSelectedTags.findIndex(t => String(t.id) === String(id));
    if (idx !== -1) {
        unifiedSelectedTags.splice(idx, 1);
    } else {
        unifiedSelectedTags.push({ id, name });
    }
    updateUnifiedSelectionsDisplay();
    const input = document.getElementById('tagUnifiedSearchInput');
    const term = input ? input.value.trim().toLowerCase() : '';
    unifiedRenderTags(term);
}

function updateUnifiedSelectionsDisplay() {
    const display = document.getElementById('unifiedSelectionsDisplay');
    const items = [];
    unifiedSelectedPS.forEach(p => {
        items.push(`<span style="background:#007cba;color:#fff;padding:2px 6px;border-radius:3px;font-size:11px;">PS: ${p.name}</span>`);
    });
    unifiedSelectedTags.forEach(t => {
        items.push(`<span style="background:#28a745;color:#fff;padding:2px 6px;border-radius:3px;font-size:11px;">Tag: ${t.name}</span>`);
    });
    display.innerHTML = items.join(' ');
}

function submitUnifiedAnnotations(quId) {
    const tagIds = unifiedSelectedTags.map(t => t.id);
    const psIds = unifiedSelectedPS.map(p => p.id);
    if (tagIds.length === 0 && psIds.length === 0) {
        alert('Please select at least one item');
        return;
    }
    fetch('/admin/core/qu/batch_add_annotations/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
        body: JSON.stringify({ qu_id: quId, tag_ids: tagIds, ps_ids: psIds })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            alert(data.message);
            document.querySelector('.modal').remove();
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(err => {
        console.error(err);
        alert('Error creating annotations');
    });
}

// Global variable to store selected PS hyperlinks
let selectedPSHyperlinks = [];

function showPSSearchModal(quId) {
    // Reset selected PS hyperlinks when opening new modal
    selectedPSHyperlinks = [];
    
    // Create modal with search bar and batch selection
    let modal = document.createElement('div');
    modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
    modal.innerHTML = `
        <div style="background: white; padding: 20px; border-radius: 8px; min-width: 600px; max-height: 80vh; overflow-y: auto;">
            <h3>Add PS Hyperlinks</h3>
            <p>Search for PS records and select multiple to add as hyperlinks:</p>
            
            <!-- Search bar -->
            <div style="margin-bottom: 15px;">
                <input type="text" id="psSearchInput" placeholder="Search PS records..." 
                       style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 3px; font-size: 14px;">
            </div>
            
            <!-- Search results -->
            <div id="psSearchResults" style="max-height: 200px; overflow-y: auto; border: 1px solid #ddd; border-radius: 3px; padding: 10px; background: #f9f9f9; margin-bottom: 15px;">
                <div style="text-align: center; color: #666;">Enter search term to find PS records</div>
            </div>
            
            <!-- Selected PS hyperlinks display -->
            <div style="margin-bottom: 15px; padding: 10px; background: #e9ecef; border-radius: 5px;">
                <label style="display: block; margin-bottom: 5px; font-weight: bold;">Selected PS Hyperlinks:</label>
                <div id="selectedPSHyperlinksDisplay" style="min-height: 20px; color: #666;">
                    <div style="text-align: center; padding: 10px; color: #999;">No PS records selected yet</div>
                </div>
            </div>
            
            <div style="text-align: right;">
                <button onclick="this.closest('.modal').remove()" style="margin-right: 10px;">Cancel</button>
                <button onclick="batchAddPSHyperlinksToAnswer('${quId}')" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Add Selected Hyperlinks</button>
            </div>
        </div>
    `;
    
    modal.className = 'modal';
    document.body.appendChild(modal);
    
    // Add search functionality
    const searchInput = document.getElementById('psSearchInput');
    let searchTimeout;
    
    searchInput.addEventListener('input', function() {
        clearTimeout(searchTimeout);
        const searchTerm = this.value.trim();
        
        if (searchTerm.length < 2) {
            document.getElementById('psSearchResults').innerHTML = '<div style="text-align: center; color: #666;">Enter at least 2 characters to search</div>';
            return;
        }
        
        // Debounce search
        searchTimeout = setTimeout(() => {
            searchPSRecords(quId, searchTerm);
        }, 300);
    });
    
    // Focus on search input
    searchInput.focus();
}

function searchPSRecords(quId, searchTerm) {
    const resultsDiv = document.getElementById('psSearchResults');
    resultsDiv.innerHTML = '<div style="text-align: center; color: #666;">Searching...</div>';
    
    fetch(`/admin/core/qu/get_ps_list/?search=${encodeURIComponent(searchTerm)}`)
        .then(response => {
            // Check if response is a redirect (authentication issue)
            if (response.redirected || response.status === 302) {
                throw new Error('Authentication required. Please log in.');
            }
            
            // Check if response is OK
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            // Check if response is JSON
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                throw new Error('Response is not JSON. Authentication may be required.');
            }
            
            return response.json();
        })
        .then(data => {
            if (data.success) {
                if (data.ps_records.length === 0) {
                    resultsDiv.innerHTML = '<div style="text-align: center; color: #666;">No PS records found</div>';
                } else {
                    let resultsHtml = '';
                    data.ps_records.forEach(ps => {
                        // Check if this PS is already selected
                        const isSelected = selectedPSHyperlinks.some(h => h.ps_id === ps.id);
                        const buttonText = isSelected ? 'Remove' : 'Add';
                        const buttonStyle = isSelected ? 'background: #dc3545;' : 'background: #28a745;';
                        
                        resultsHtml += `
                            <div style="display: flex; justify-content: space-between; align-items: center; padding: 8px; border-bottom: 1px solid #eee; cursor: pointer;" 
                                 onmouseover="this.style.backgroundColor='#f8f9fa'" 
                                 onmouseout="this.style.backgroundColor='transparent'"
                                 onclick="togglePSHyperlinkSelection('${ps.id}', '${ps.name.replace(/'/g, "\\'")}')">
                                <span style="font-size: 14px;">${ps.name}</span>
                                <button style="${buttonStyle} color: white; border: none; border-radius: 3px; padding: 4px 8px; font-size: 11px; cursor: pointer;">${buttonText}</button>
                            </div>
                        `;
                    });
                    resultsDiv.innerHTML = resultsHtml;
                }
            } else {
                resultsDiv.innerHTML = '<div style="text-align: center; color: red;">Error loading PS records</div>';
            }
        })
        .catch(error => {
            console.error('Error searching PS records:', error);
            resultsDiv.innerHTML = '<div style="text-align: center; color: red;">Error searching PS records</div>';
        });
}

function togglePSHyperlinkSelection(psId, psName) {
    // Check if PS is already selected
    const existingIndex = selectedPSHyperlinks.findIndex(h => h.ps_id === psId);
    
    if (existingIndex !== -1) {
        // Remove from selection
        selectedPSHyperlinks.splice(existingIndex, 1);
    } else {
        // Add to selection
        selectedPSHyperlinks.push({
            ps_id: psId,
            text_to_link: psName
        });
    }
    
    // Update the display
    updateSelectedPSHyperlinksDisplay();
    
    // Re-render the search results to update button states
    const searchInput = document.getElementById('psSearchInput');
    if (searchInput && searchInput.value.trim().length >= 2) {
        searchPSRecords('', searchInput.value.trim());
    }
}

function updateSelectedPSHyperlinksDisplay() {
    const displayDiv = document.getElementById('selectedPSHyperlinksDisplay');
    
    if (selectedPSHyperlinks.length === 0) {
        displayDiv.innerHTML = '<div style="text-align: center; padding: 10px; color: #999;">No PS records selected yet</div>';
    } else {
        let html = '';
        selectedPSHyperlinks.forEach((hyperlink, index) => {
            html += `
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 5px; margin-bottom: 5px; background: white; border-radius: 3px;">
                    <span style="font-size: 12px;">${hyperlink.text_to_link}</span>
                    <button onclick="removePSHyperlinkFromSelection(${index})" style="background: #dc3545; color: white; border: none; border-radius: 2px; padding: 2px 6px; font-size: 10px; cursor: pointer;">Remove</button>
                </div>
            `;
        });
        displayDiv.innerHTML = html;
    }
}

function removePSHyperlinkFromSelection(index) {
    selectedPSHyperlinks.splice(index, 1);
    updateSelectedPSHyperlinksDisplay();
    
    // Re-render the search results to update button states
    const searchInput = document.getElementById('psSearchInput');
    if (searchInput && searchInput.value.trim().length >= 2) {
        searchPSRecords('', searchInput.value.trim());
    }
}

function batchAddPSHyperlinksToAnswer(quId) {
    if (selectedPSHyperlinks.length === 0) {
        alert('Please select at least one PS record to add as hyperlink');
        return;
    }
    
    // Send all hyperlinks in a single request
    fetch('/admin/core/qu/add_multiple_hyperlinks_to_answer/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            qu_id: quId,
            hyperlinks: selectedPSHyperlinks
        })
    })
    .then(response => {
        // Check if response is a redirect (authentication issue)
        if (response.redirected || response.status === 302) {
            throw new Error('Authentication required. Please log in.');
        }
        
        // Check if response is OK
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            throw new Error('Response is not JSON. Authentication may be required.');
        }
        
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Show success message
            alert(data.message);
            
            // Close modal and refresh page
            document.querySelector('.modal').remove();
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error adding hyperlinks:', error);
        if (error.message.includes('Authentication')) {
            alert('Please log in to add hyperlinks');
        } else {
            alert('Error adding hyperlinks');
        }
    });
}

// This function is deprecated - use batchAddPSHyperlinksToAnswer instead
// Keeping for backward compatibility but it should not be used
function selectPSForHyperlink(quId, psId, psName) {
    console.warn('selectPSForHyperlink is deprecated. Use the batch interface instead.');
    // For backward compatibility, add single hyperlink using the single method
    fetch('/admin/core/qu/add_hyperlink_to_answer/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            qu_id: quId,
            ps_id: psId,
            text_to_link: psName
        })
    })
    .then(response => {
        // Check if response is a redirect (authentication issue)
        if (response.redirected || response.status === 302) {
            throw new Error('Authentication required. Please log in.');
        }
        
        // Check if response is OK
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        if (!contentType || !contentType.includes('application/json')) {
            throw new Error('Response is not JSON. Authentication may be required.');
        }
        
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Close the modal
            document.querySelector('.modal').remove();
            // Show success message
            alert(data.message);
            // Refresh the page to show the updated hyperlinks
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error adding hyperlink:', error);
        if (error.message.includes('Authentication')) {
            alert('Please log in to add hyperlinks');
        } else {
            alert('Error adding hyperlink');
        }
    });
}

function showRemoveOptions(quId) {
    // New remove modal: list current UnifiedAnnotations with checkboxes; batch remove
    let modal = document.createElement('div');
    modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
    modal.innerHTML = `
        <div style="background: white; padding: 20px; border-radius: 8px; min-width: 520px; max-height: 70vh; overflow-y: auto;">
            <h3>Remove Annotations</h3>
            <div id="uaList" style="border: 1px solid #ddd; border-radius: 4px; padding: 8px; background:#f9f9f9; max-height: 50vh; overflow-y:auto;">
                <div style="text-align:center;color:#666;">Loading...</div>
            </div>
            <div style="text-align: right; margin-top: 12px;">
                <button onclick="this.closest('.modal').remove()" style="margin-right: 10px;">Cancel</button>
                <button onclick="submitBatchRemoval('${quId}')" style="background: #dc3545; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Remove Selected</button>
            </div>
        </div>
    `;
    modal.className = 'modal';
    document.body.appendChild(modal);

    // Load current annotations
    fetch(`/admin/core/qu/get_unified_annotations/?qu_id=${quId}`)
        .then(r => r.json())
        .then(data => {
            const uaList = document.getElementById('uaList');
            if (!data.success) {
                uaList.innerHTML = '<div style="text-align:center;color:red;">Error loading annotations</div>';
                return;
            }
            if (!data.annotations || data.annotations.length === 0) {
                uaList.innerHTML = '<div style="text-align:center;color:#666;">No annotations</div>';
                return;
            }
            let html = '<div style="display:flex;flex-direction:column;gap:6px;">';
            data.annotations.forEach(a => {
                const color = a.target_type === 'tag' ? (a.rgb || '#666666') : '#007cba';
                html += `
                    <label style="display:flex;align-items:center;gap:8px;padding:6px;background:#fff;border:1px solid #eee;border-radius:4px;">
                        <input type="checkbox" class="ua-checkbox" value="${a.id}">
                        <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${color};border:1px solid #ccc;"></span>
                        <span style="font-size:13px;">${a.target_type.toUpperCase()}: ${a.target_name}</span>
                    </label>
                `;
            });
            html += '</div>';
            uaList.innerHTML = html;
        })
        .catch(() => {
            const uaList = document.getElementById('uaList');
            uaList.innerHTML = '<div style="text-align:center;color:red;">Error</div>';
        });
}

function proceedWithRemove(quId) {}

function submitBatchRemoval(quId) {
    const checkboxes = document.querySelectorAll('.ua-checkbox:checked');
    const ids = Array.from(checkboxes).map(cb => cb.value);
    if (ids.length === 0) {
        alert('Please select at least one annotation to remove');
        return;
    }
    fetch('/admin/core/qu/batch_remove_annotations/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
        body: JSON.stringify({ qu_id: quId, annotation_ids: ids })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            alert(data.message);
            document.querySelector('.modal').remove();
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(err => {
        console.error(err);
        alert('Error removing annotations');
    });
}
