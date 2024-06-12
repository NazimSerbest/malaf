function addTagLink(objectId) {
    // Ensure objectId is treated as a string
    objectId = String(objectId);
    // Get all Tag records for the dropdown
    fetch('/admin/core/tag/get_tag_list/')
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
                options += '<option value="' + tag.code + '">' + tag.name + '</option>';
            });
            
            // Show modal or popup with dropdown
            let modal = document.createElement('div');
            modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
            modal.innerHTML = `
                <div style="background: white; padding: 20px; border-radius: 8px; min-width: 400px;">
                    <h3>Add Tag Link</h3>
                    <p>Select a Tag to link to:</p>
                    <select id="tagSelect" style="width: 100%; padding: 8px; margin-bottom: 15px; height: 300px;" onchange="handleTagSelection()">
                        ${options}
                    </select>
            
                    
                    <!-- Create new form (initially hidden) -->
                    <div id="createNewForm" style="display: none; margin-top: 15px; padding: 15px; background: #f9f9f9; border-radius: 5px;">
                        <h4>Create New Tag</h4>
                        <div style="margin-bottom: 10px;">
                            <label style="display: block; margin-bottom: 5px;">Name:</label>
                            <input type="text" id="newTagName" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 3px;">
                        </div>
                        <div style="margin-bottom: 10px;">
                            <label style="display: block; margin-bottom: 5px;">RGB Color:</label>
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
                    </div>
                    
                    <div style="text-align: right;">
                        <button onclick="this.closest('.modal').remove()" style="margin-right: 10px;">Cancel</button>
                        <button onclick="saveTagLink('${objectId}')" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Save</button>
                    </div>
                </div>
            `;
            modal.className = 'modal';
            document.body.appendChild(modal);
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

function handleTagSelection() {
    let select = document.getElementById('tagSelect');
    let createForm = document.getElementById('createNewForm');
    
    if (select.value === '__create_new__') {
        createForm.style.display = 'block';
    } else {
        createForm.style.display = 'none';
    }
}

function saveTagLink(objectId) {
    // Ensure objectId is treated as a string
    objectId = String(objectId);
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
                // Now link the newly created Tag
                linkTag(objectId, data.tag_code);
            } else {
                alert('Error creating Tag: ' + data.error);
            }
        })
        .catch(error => {
            console.error('Error creating Tag:', error);
            alert('Error creating Tag');
        });
    } else {
        // Link existing Tag
        linkTag(objectId, selectedId);
    }
}

function linkTag(objectId, tagId) {
    // Make AJAX call to save the link
    fetch('/admin/core/tag/link_tag/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            source_tag_id: objectId,
            target_tag_id: tagId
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
            // Refresh the page to show the updated links
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error linking Tag:', error);
        alert('Error linking Tag');
    });
}

function showRemoveLinkMenu(sourceObjectId) {
    // Ensure sourceObjectId is treated as a string
    sourceObjectId = String(sourceObjectId);
    // Get the links for this tag
    fetch(`/admin/core/tag/get_tag_links/?tag_code=${sourceObjectId}`)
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
            
            if (data.links.length === 0) {
                alert('No links to remove');
                return;
            }
            
            // Create dropdown with all links
            let options = '<option value="">Select a link to remove...</option>';
            data.links.forEach(function(link) {
                options += `<option value="${link.code}_${link.instance}">${link.name} (Instance ${link.instance})</option>`;
            });
            
            // Show modal with dropdown
            let modal = document.createElement('div');
            modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
            modal.innerHTML = `
                <div style="background: white; padding: 20px; border-radius: 8px; min-width: 400px;">
                    <h3>Remove Tag Link</h3>
                    <p>Select a link to remove:</p>
                    <select id="linkToRemove" style="width: 100%; padding: 8px; margin-bottom: 15px;">
                        ${options}
                    </select>
                    
                    <div style="text-align: right;">
                        <button onclick="this.closest('.modal').remove()" style="margin-right: 10px;">Cancel</button>
                        <button onclick="removeSelectedLink('${sourceObjectId}')" style="background: #dc3545; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Remove</button>
                    </div>
                </div>
            `;
            modal.className = 'modal';
            document.body.appendChild(modal);
        })
        .catch(error => {
            console.error('Error fetching links:', error);
            alert('Error loading links');
        });
}

function removeSelectedLink(sourceObjectId) {
    // Ensure sourceObjectId is treated as a string
    sourceObjectId = String(sourceObjectId);
    let select = document.getElementById('linkToRemove');
    let selectedValue = select.value;
    
    if (!selectedValue) {
        alert('Please select a link to remove');
        return;
    }
    
    // Parse the selected value (format: code_instance)
    let parts = selectedValue.split('_');
    let targetObjectId = parts[0];
    let instance = parts[1];
    
    // Confirm before removing
    if (!confirm('Are you sure you want to remove this link?')) {
        return;
    }
    
    // Make AJAX call to remove the link
    fetch('/admin/core/tag/remove_tag_link/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            source_tag_id: sourceObjectId,
            target_tag_id: targetObjectId,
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
            // Refresh the page to show the updated links
            window.location.reload();
        } else {
            alert('Error: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error removing link:', error);
        alert('Error removing link');
    });
}

function removeTagLink(objectId) {
    // Ensure objectId is treated as a string
    objectId = String(objectId);
    showRemoveLinkMenu(objectId);
}

function openTagPopup(tagId) {
    // Ensure tagId is treated as a string
    tagId = String(tagId);
    // Create a simple popup showing tag information
    let modal = document.createElement('div');
    modal.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 10000; display: flex; align-items: center; justify-content: center;';
    modal.innerHTML = `
        <div style="background: white; padding: 20px; border-radius: 8px; min-width: 300px;">
            <h3>Tag Information</h3>
            <p>Tag ID: ${tagId}</p>
            <p>Loading tag details...</p>
            <div style="text-align: right;">
                <button onclick="this.closest('.modal').remove()" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Close</button>
            </div>
        </div>
    `;
    modal.className = 'modal';
    document.body.appendChild(modal);
    
    // Fetch tag details
    fetch(`/admin/core/tag/get_tag_links/?tag_code=${tagId}`)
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
                let content = `<h3>Tag Information</h3>`;
                content += `<p><strong>Tag ID:</strong> ${tagId}</p>`;
                if (data.tag_info) {
                    content += `<p><strong>Name:</strong> ${data.tag_info.name || 'N/A'}</p>`;
                    content += `<p><strong>RGB:</strong> ${data.tag_info.rgb || 'N/A'}</p>`;
                }
                if (data.links && data.links.length > 0) {
                    content += `<p><strong>Linked to:</strong></p><ul>`;
                    data.links.forEach(link => {
                        content += `<li>${link.name} (Instance ${link.instance})</li>`;
                    });
                    content += `</ul>`;
                } else {
                    content += `<p><strong>Linked to:</strong> None</p>`;
                }
                content += `<div style="text-align: right;"><button onclick="this.closest('.modal').remove()" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Close</button></div>`;
                modal.querySelector('div').innerHTML = content;
            } else {
                modal.querySelector('div').innerHTML = `
                    <h3>Error</h3>
                    <p>Could not load tag information: ${data.error}</p>
                    <div style="text-align: right;">
                        <button onclick="this.closest('.modal').remove()" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Close</button>
                    </div>
                `;
            }
        })
        .catch(error => {
            console.error('Error fetching tag details:', error);
            modal.querySelector('div').innerHTML = `
                <h3>Error</h3>
                <p>Could not load tag information</p>
                <div style="text-align: right;">
                    <button onclick="this.closest('.modal').remove()" style="background: #007cba; color: white; padding: 8px 16px; border: none; border-radius: 4px;">Close</button>
                </div>
            `;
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

// RGB Color Dropdown Functions
function toggleColorDropdown(tagId) {
    // Ensure tagId is treated as a string
    tagId = String(tagId);
    // Close all other dropdowns first
    const allDropdowns = document.querySelectorAll('[id^="color-dropdown-"]');
    allDropdowns.forEach(dropdown => {
        if (dropdown.id !== `color-dropdown-${tagId}`) {
            dropdown.style.display = 'none';
        }
    });
    
    // Toggle the current dropdown
    const dropdown = document.getElementById(`color-dropdown-${tagId}`);
    if (dropdown) {
        const isVisible = dropdown.style.display !== 'none';
        
        if (isVisible) {
            // Hide dropdown
            dropdown.style.display = 'none';
        } else {
            // Show dropdown with a small delay to prevent immediate closing
            setTimeout(() => {
                dropdown.style.display = 'block';
                
                // Focus the dropdown to prevent it from being closed by other events
                dropdown.focus();
            }, 10);
        }
    }
}

// Add hover event handlers for RGB cells
document.addEventListener('DOMContentLoaded', function() {
    // Remove old hover handlers since we now have a single clickable square
});

function selectColor(tagId, color) {
    // Ensure tagId is treated as a string
    tagId = String(tagId);
    // Prevent event bubbling
    event.preventDefault();
    event.stopPropagation();
    
    // Update the color square
    const colorSquare = document.querySelector(`[data-tag-code="${tagId}"] .rgb-color-square-clickable`);
    if (colorSquare) {
        colorSquare.style.backgroundColor = color;
    }
    
    // Close the dropdown with a small delay
    setTimeout(() => {
        const dropdown = document.getElementById(`color-dropdown-${tagId}`);
        if (dropdown) {
            dropdown.style.display = 'none';
        }
    }, 100);
    
    // Get CSRF token with fallback
    let csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (!csrfToken) {
        csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value;
    }
    if (!csrfToken) {
        csrfToken = getCookie('csrftoken');
    }
    
    
    const requestData = {
        tag_code: tagId,
        rgb: color
    };
    
    
    // Save the color via AJAX
    fetch('/admin/core/tag/update_rgb/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken
        },
        body: JSON.stringify(requestData)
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
            // Color updated successfully
        } else {
            console.error('Error updating color:', data.error);
            alert('Error updating color: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error updating color:', error);
        alert('Error updating color');
    });
}

// Close dropdowns when clicking outside
document.addEventListener('click', function(event) {
    // Check if the click is on a dropdown toggle button
    if (event.target && event.target.closest && event.target.closest('[onclick*="toggleColorDropdown"]')) {
        return; // Don't close if clicking on the toggle button
    }
    
    // Check if the click is inside a dropdown
    if (event.target && event.target.closest && event.target.closest('[id^="color-dropdown-"]')) {
        return; // Don't close if clicking inside the dropdown
    }
    
    // Close all dropdowns
    const dropdowns = document.querySelectorAll('[id^="color-dropdown-"]');
    dropdowns.forEach(dropdown => {
        dropdown.style.display = 'none';
    });
}); 