// Main JavaScript Entry Point for Malaf Admin
import { PaginationManager } from './modules/pagination.js';

// Global popup manager to handle HTMX interference
window.popupManager = {
    activePopup: null,
    
    setActivePopup: function(popup) {
        this.activePopup = popup;
    },
    
    clearActivePopup: function() {
        this.activePopup = null;
    },
    
    preservePopup: function() {
        if (this.activePopup && document.body.contains(this.activePopup)) {
            this.activePopup.setAttribute('data-htmx-preserve', 'true');
        }
    },
    
    restorePopup: function() {
        if (this.activePopup && document.body.contains(this.activePopup)) {
            this.activePopup.setAttribute('data-htmx-preserve', 'true');
        }
    }
};

// Initialize all components when DOM is ready
document.addEventListener('DOMContentLoaded', function() {

    
    // Initialize pagination manager
    const paginationManager = new PaginationManager();
    
    // Configure HTMX to include CSRF token and session cookies
    if (typeof htmx !== 'undefined' && htmx.config) {
        const csrfToken = getCookie('csrftoken');
        if (csrfToken) {
            htmx.config.headers['X-CSRFToken'] = csrfToken;
        }
        
        // Configure HTMX to preserve popups
        htmx.on('beforeRequest', function(evt) {
            window.popupManager.preservePopup();
        });
        
        htmx.on('afterRequest', function(evt) {
            window.popupManager.restorePopup();
        });
    }
    
    // Initialize specific page components based on current page
    const currentPath = window.location.pathname;
    
    if (currentPath.includes('/admin/core/ps/')) {
        // Initialize PS-specific components
        import('./components/ps/toggle.js').then(module => {
            new module.PSToggleManager();
        });
        
        import('./components/ps/column-resize.js').then(module => {
            new module.PSColumnResizeManager();
        });
    }
    
    if (currentPath.includes('/admin/core/tag/')) {
        // Initialize Tag-specific components
        import('./components/tag/hierarchy-filter.js').then(module => {
            new module.TagHierarchyFilter();
        });
        
        import('./components/tag/autofill.js').then(module => {
            new module.TagAutofill();
        });
    }
    
    if (currentPath.includes('/admin/core/qu/')) {
        // Initialize QU-specific components
        import('./components/qu/tag-links.js').then(module => {
            new module.QUTagLinks();
        });
    }
    

});

// Helper function to get CSRF token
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
