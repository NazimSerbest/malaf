// Force enable text selection for content_text cells
document.addEventListener('DOMContentLoaded', function() {
    function enableTextSelection() {
        // Find all content_text editable cells
        const cleanTextCells = document.querySelectorAll('.editable-cell[data-field="content_text"]');
        
        cleanTextCells.forEach(function(cell) {
            // Remove any event listeners that might prevent text selection
            cell.style.userSelect = 'text';
            cell.style.webkitUserSelect = 'text';
            cell.style.mozUserSelect = 'text';
            cell.style.msUserSelect = 'text';
            
            // Enable text selection on all child elements
            const allElements = cell.querySelectorAll('*');
            allElements.forEach(function(element) {
                element.style.userSelect = 'text';
                element.style.webkitUserSelect = 'text';
                element.style.mozUserSelect = 'text';
                element.style.msUserSelect = 'text';
            });
            
            // Remove any event listeners that prevent text selection
            cell.addEventListener('mousedown', function(e) {
                // Allow text selection to work normally
                e.stopImmediatePropagation();
            }, true);
            
            cell.addEventListener('selectstart', function(e) {
                // Allow text selection to start
                e.stopImmediatePropagation();
            }, true);
        });
    }
    
    // Run immediately
    enableTextSelection();
    
    // Run again after a short delay to catch dynamically loaded content
    setTimeout(enableTextSelection, 1000);
    
    // Run when new content is loaded (for AJAX updates)
    const observer = new MutationObserver(function(mutations) {
        mutations.forEach(function(mutation) {
            if (mutation.addedNodes.length > 0) {
                setTimeout(enableTextSelection, 100);
            }
        });
    });
    
    observer.observe(document.body, {
        childList: true,
        subtree: true
    });
});

