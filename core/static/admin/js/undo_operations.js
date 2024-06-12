/**
 * Undo Operations JavaScript for Batch Tag Undo Log Admin
 */

window.undoOperation = function(undoLogId) {
    if (!undoLogId) {
        alert('Error: No undo log ID provided');
        return;
    }
    
    // Confirm the undo operation
    if (!confirm('Are you sure you want to undo this operation? This will create a new undo log entry that can be reversed.')) {
        return;
    }
    
    // Get CSRF token
    let csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (!csrfToken) {
        csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value;
    }
    if (!csrfToken) {
        csrfToken = document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
    }
    
    if (!csrfToken) {
        alert('Error: Could not find CSRF token');
        return;
    }
    
    // Show loading state
    const button = event.target;
    const originalText = button.textContent;
    button.textContent = 'Undoing...';
    button.disabled = true;
    button.style.opacity = '0.6';
    
    // Make the undo request
    console.log('Making undo request for undo log ID:', undoLogId);
    fetch('/admin/auto/undo/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken
        },
        body: JSON.stringify({
            undo_log_id: undoLogId
        })
    })
    .then(response => {
        console.log('Undo response status:', response.status);
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        console.log('Undo response data:', data);
        if (data.success) {
            alert(`Success: ${data.message}`);
            // Reload the page to show updated status
            window.location.reload();
        } else {
            alert(`Error: ${data.error}`);
            // Restore button state
            button.textContent = originalText;
            button.disabled = false;
            button.style.opacity = '1';
        }
    })
    .catch(error => {
        console.error('Undo operation failed:', error);
        alert(`Error: ${error.message}`);
        // Restore button state
        button.textContent = originalText;
        button.disabled = false;
        button.style.opacity = '1';
    });
};

// Add some styling for better UX
document.addEventListener('DOMContentLoaded', function() {
    // Add hover effects to undo buttons
    const undoButtons = document.querySelectorAll('button[onclick*="undoOperation"]');
    undoButtons.forEach(button => {
        button.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-1px)';
            this.style.boxShadow = '0 2px 4px rgba(0,0,0,0.2)';
        });
        
        button.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0)';
            this.style.boxShadow = 'none';
        });
    });
});

/**
 * Redo Operation JavaScript for Batch Tag Undo Log Admin
 */
window.redoOperation = function(undoLogId) {
    if (!undoLogId) {
        alert('Error: No undo log ID provided');
        return;
    }
    
    // Confirm the redo operation
    if (!confirm('Are you sure you want to redo this operation? This will restore the original operation.')) {
        return;
    }
    
    // Get CSRF token
    let csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (!csrfToken) {
        csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value;
    }
    if (!csrfToken) {
        csrfToken = document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
    }
    
    if (!csrfToken) {
        alert('Error: Could not find CSRF token');
        return;
    }
    
    // Show loading state
    const button = event.target;
    const originalText = button.textContent;
    button.textContent = 'Redoing...';
    button.disabled = true;
    button.style.opacity = '0.6';
    
    // Make the redo request
    fetch('/admin/auto/redo/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken
        },
        body: JSON.stringify({
            undo_log_id: undoLogId
        })
    })
    .then(response => {
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        if (data.success) {
            alert('Operation redone successfully: ' + data.message);
            // Reload the page to show updated button state
            window.location.reload();
        } else {
            alert('Error redoing operation: ' + data.error);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error redoing operation');
    })
    .finally(() => {
        // Restore button state
        button.textContent = originalText;
        button.disabled = false;
        button.style.opacity = '1';
    });
};
