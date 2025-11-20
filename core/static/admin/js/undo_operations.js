/**
 * Undo Operations JavaScript for Batch Tag Undo Log Admin
 */

window.undoOperation = function(undoLogId) {
    if (!undoLogId) {
        alert('Error: No undo log ID provided');
        return;
    }
    
    // Confirm the undo operation
    if (!confirm('Are you sure you want to undo this operation? This will remove all annotations that were added in this batch operation.')) {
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
    
    // Disable the button immediately
    const button = document.getElementById('undo-btn-' + undoLogId);
    if (button) {
        button.disabled = true;
        button.style.opacity = '0.5';
        button.style.cursor = 'not-allowed';
        button.textContent = 'Processing...';
    }
    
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
            // Re-enable button on error
            if (button) {
                button.disabled = false;
                button.style.opacity = '1';
                button.style.cursor = 'pointer';
                button.textContent = 'Undo';
            }
        }
    })
    .catch(error => {
        console.error('Undo operation failed:', error);
        alert(`Error: ${error.message}`);
        // Re-enable button on error
        if (button) {
            button.disabled = false;
            button.style.opacity = '1';
            button.style.cursor = 'pointer';
            button.textContent = 'Undo';
        }
    });
};

// Redo functionality removed as requested by user
// The redo button has been removed from the admin interface

// Add some styling for better UX
document.addEventListener('DOMContentLoaded', function() {
    // Add hover effects to undo buttons
    const undoButtons = document.querySelectorAll('button[onclick*="undoOperation"]');
    undoButtons.forEach(button => {
        button.addEventListener('mouseenter', function() {
            if (!this.disabled) {
                this.style.transform = 'translateY(-1px)';
                this.style.boxShadow = '0 2px 4px rgba(0,0,0,0.2)';
            }
        });
        
        button.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0)';
            this.style.boxShadow = 'none';
        });
    });
});
