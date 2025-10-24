/**
 * Hyperlink Preview functionality for hxfilter-with-tags
 * Provides hovering preview boxes when clicking on hyperlinks
 */

// Define the class first (only if not already defined)
if (typeof window.HyperlinkPreview === 'undefined') {
window.HyperlinkPreview = class HyperlinkPreview {
    constructor() {
        this.previewBox = null;
        this.currentPreview = null;
        this.previewTimeout = null;
        this.isLoading = false;
        this.clickOutsideHandler = this.handleClickOutside.bind(this);
        this.init();
    }

    init() {
        // Wait for DOM to be ready
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.setupEventListeners());
        } else {
            this.setupEventListeners();
        }
    }

    setupEventListeners() {
        // Remove any existing event listeners to avoid duplicates
        this.removeEventListeners();
        
        // Store event handlers as bound methods to allow proper cleanup
        this.clickHandler = (e) => {
            // Check for any <a> tag with search-by-hyperlink in href, not just .content-hyperlink class
            const hyperlink = e.target.closest('a[href*="search-by-hyperlink"]');
            if (hyperlink && hyperlink.href) {
                // Skip if the hyperlink is inside the preview box - let previewClickHandler handle it
                if (this.previewBox && this.previewBox.contains(hyperlink)) {
                    return;
                }
                e.preventDefault();
                this.handleHyperlinkClick(hyperlink, e);
            }
        };

        this.mouseEnterHandler = (e) => {
            const hyperlink = e.target.closest('a[href*="search-by-hyperlink"]');
            if (hyperlink && hyperlink.href) {
                this.handleHyperlinkHover(hyperlink, e);
            }
        };

        this.mouseLeaveHandler = (e) => {
            const hyperlink = e.target.closest('a[href*="search-by-hyperlink"]');
            if (hyperlink && hyperlink.href) {
                this.handleHyperlinkLeave(hyperlink, e);
            }
        };

        this.quToggleHandler = (e) => {
            // Check for QU toggle headers in hyperlink preview
            const toggleHeader = e.target.closest('.qu-toggle-header');
            if (toggleHeader) {
                e.preventDefault();
                e.stopPropagation();
                console.log('QU toggle header clicked:', toggleHeader);
                this.handleQUToggleClick(toggleHeader, e);
                return;
            }
            
            // Also check for toggle header buttons
            const toggleButton = e.target.closest('.toggle-header-btn');
            if (toggleButton) {
                e.preventDefault();
                e.stopPropagation();
                console.log('Toggle button clicked:', toggleButton);
                this.handleQUToggleClick(toggleButton, e);
                return;
            }
        };
        
        // Add event listeners for hyperlink clicks
        document.addEventListener('click', this.clickHandler);

        // Add event listeners for hyperlink hover (optional)
        document.addEventListener('mouseenter', this.mouseEnterHandler, true);
        document.addEventListener('mouseleave', this.mouseLeaveHandler, true);
        
        // Add event listeners for QU toggle headers
        document.addEventListener('click', this.quToggleHandler);
        
        // Add specific handler for preview box content
        this.previewClickHandler = (e) => {
            if (this.previewBox && this.previewBox.contains(e.target)) {
                // Check if a hyperlink was clicked inside the preview box
                // Check for any <a> tag with search-by-hyperlink in href, not just .content-hyperlink class
                const hyperlink = e.target.closest('a[href*="search-by-hyperlink"]');
                if (hyperlink && hyperlink.href) {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log('Hyperlink clicked inside preview box:', hyperlink);
                    this.handleHyperlinkClick(hyperlink, e);
                    return;
                }
                
                const toggleHeader = e.target.closest('.qu-toggle-header');
                if (toggleHeader) {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log('QU toggle header clicked (preview-specific):', toggleHeader);
                    this.handleQUToggleClick(toggleHeader, e);
            return;
        }

                // Also check for any element with data-qu-id
                const quElement = e.target.closest('[data-qu-id]');
                if (quElement && quElement.classList.contains('qu-toggle-header')) {
                    e.preventDefault();
                    e.stopPropagation();
                    console.log('QU element clicked (data-qu-id):', quElement);
                    this.handleQUToggleClick(quElement, e);
                    return;
                }
            }
        };
        document.addEventListener('click', this.previewClickHandler);
    }

    removeEventListeners() {
        // Remove existing event listeners if they exist
        if (this.clickHandler) {
            document.removeEventListener('click', this.clickHandler);
        }
        if (this.mouseEnterHandler) {
            document.removeEventListener('mouseenter', this.mouseEnterHandler, true);
        }
        if (this.mouseLeaveHandler) {
            document.removeEventListener('mouseleave', this.mouseLeaveHandler, true);
        }
        if (this.quToggleHandler) {
            document.removeEventListener('click', this.quToggleHandler);
        }
        if (this.previewClickHandler) {
            document.removeEventListener('click', this.previewClickHandler);
        }
    }

    handleHyperlinkClick(hyperlink, event) {
        event.preventDefault();
        event.stopPropagation();
        
        const url = hyperlink.href;
        const code = this.extractCodeFromUrl(url);
        
        if (!code) {
            console.warn('Could not extract code from hyperlink URL:', url);
            return;
        }

        this.showPreview(hyperlink, code);
    }

    handleHyperlinkHover(hyperlink, event) {
        // Optional: Show preview on hover with delay
        // For now, we'll only show on click
    }

    handleHyperlinkLeave(hyperlink, event) {
        // Optional: Hide preview on leave
        // For now, we'll keep preview open until user clicks elsewhere
    }

    handleQUToggleClick(toggleElement, event) {
        // Hide any existing QU toggle preview
        this.hideQUTogglePreview();
        
        console.log('Handling QU toggle click:', toggleElement);
        
        // Find the toggle content - it could be next sibling or parent's next sibling
        let toggleContent = toggleElement.nextElementSibling;
        
        // If not found, try looking in the parent container
        if (!toggleContent || !toggleContent.classList.contains('toggle-content')) {
            const parent = toggleElement.closest('.field-answer_toggle, .qu-answer-preview');
            if (parent) {
                toggleContent = parent.querySelector('.toggle-content');
            }
        }
        
        // If still not found, try to find any toggle content in the same container
        if (!toggleContent || !toggleContent.classList.contains('toggle-content')) {
            const container = toggleElement.closest('.qu-item, .field-answer_toggle');
            if (container) {
                toggleContent = container.querySelector('.toggle-content');
            }
        }
        
        console.log('Found toggle content:', toggleContent);
        
        // If no toggle content found, create it from the data attributes
        if (!toggleContent) {
            console.log('No toggle content found, creating from data attributes');
            toggleContent = this.createToggleContentFromData(toggleElement);
        }
        
        if (!toggleContent) {
            console.warn('Could not create toggle content for element:', toggleElement);
            return;
        }
        
        // Show QU toggle preview
        this.showQUTogglePreview(toggleElement, toggleContent, event);
    }

    createToggleContentFromData(toggleElement) {
        // Get the content from data attributes
        const content = toggleElement.getAttribute('data-content');
        const quId = toggleElement.getAttribute('data-qu-id');
        const section = toggleElement.getAttribute('data-section');
        
        if (!content) {
            console.warn('No content found in data attributes for:', toggleElement);
            return null;
        }

        // Create a temporary toggle content element
        const toggleContent = document.createElement('div');
        toggleContent.className = 'toggle-content';
        toggleContent.innerHTML = `
            <div class="qu-toggle-content">
                <div class="qu-content-text">${content}</div>
                <div class="qu-content-meta">
                    <small>QU ID: ${quId} | Section: ${section}</small>
                </div>
            </div>
        `;
        
        console.log('Created toggle content from data:', toggleContent);
        return toggleContent;
    }

    extractCodeFromUrl(url) {
        try {
            const urlObj = new URL(url);
            const code = urlObj.searchParams.get('code');
            return code;
        } catch (e) {
            console.warn('Could not parse URL:', url);
            return null;
        }
    }

    showPreview(hyperlink, code) {
        // Hide any existing preview
        this.hidePreview();

        // Store current preview code and hyperlink reference
        this.currentPreview = code;
        this.currentHyperlink = hyperlink;

        // Create preview box
        this.createPreviewBox();

        // Position the preview box
        this.positionPreviewBox(hyperlink);

        // Load preview content (will be called by setTimeout in createPreviewBox)
        
        // Update position on scroll/resize
        this.updatePositionHandler = () => this.positionPreviewBox(hyperlink);
        window.addEventListener('scroll', this.updatePositionHandler, true);
        window.addEventListener('resize', this.updatePositionHandler);
    }

    createPreviewBox() {
        // Remove any existing preview box
        const existing = document.getElementById('hyperlink-preview-box');
        if (existing) {
            existing.remove();
        }

        // Create new preview box
        this.previewBox = document.createElement('div');
        this.previewBox.id = 'hyperlink-preview-box';
        this.previewBox.className = 'hyperlink-preview-box';
        this.previewBox.innerHTML = `
            <div class="preview-content">
                <div class="preview-loading">Loading preview...</div>
            </div>
        `;

        // Add styles
        this.addPreviewStyles();

        // Add to document
        document.body.appendChild(this.previewBox);

        // Add click outside to close
        setTimeout(() => {
            document.addEventListener('click', this.clickOutsideHandler);
        }, 100);
        
        // Ensure DOM is ready before loading content
        setTimeout(() => {
            if (this.previewBox && this.currentPreview) {
                this.loadPreviewContent(this.currentPreview);
            }
        }, 50);
    }

    addPreviewStyles() {
        if (document.getElementById('hyperlink-preview-styles')) {
            return; // Styles already added
        }

        const style = document.createElement('style');
        style.id = 'hyperlink-preview-styles';
        style.textContent = `
            .hyperlink-preview-box {
                position: fixed;
                z-index: 10000;
                background: white;
                border: 1px solid #ddd;
                border-radius: 8px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.15);
                max-width: 500px;
                max-height: 400px;
                overflow: hidden;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            }


            .preview-close {
                background: none;
                border: none;
                font-size: 18px;
                color: #666;
                cursor: pointer;
                padding: 0;
                width: 20px;
                height: 20px;
                display: flex;
                align-items: center;
                justify-content: center;
            }

            .preview-close:hover {
                color: #333;
            }

            .preview-content {
                padding: 16px;
                max-height: 350px;
                overflow-y: auto;
            }

            .preview-loading {
                text-align: center;
                color: #666;
                padding: 20px;
            }

            .preview-error {
                color: #dc3545;
                padding: 10px;
                background: #f8d7da;
                border: 1px solid #f5c6cb;
                border-radius: 4px;
                margin: 10px 0;
            }
        `;

        document.head.appendChild(style);
    }

    addQUTogglePreviewStyles() {
        if (document.getElementById('qu-toggle-preview-styles')) {
            return; // Styles already added
        }

        const style = document.createElement('style');
        style.id = 'qu-toggle-preview-styles';
        style.textContent = `
            .qu-toggle-preview-box {
                position: fixed;
                z-index: 10001;
                background: white;
                border: 1px solid #ddd;
                border-radius: 8px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.15);
                max-width: 400px;
                max-height: 300px;
                overflow: hidden;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            }

            .qu-toggle-preview-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 8px 12px;
                background: #f8f9fa;
                border-bottom: 1px solid #eee;
            }

            .qu-toggle-preview-title {
                font-weight: 600;
                color: #333;
                font-size: 13px;
            }

            .qu-toggle-preview-close {
                background: none;
                border: none;
                font-size: 16px;
                color: #666;
                cursor: pointer;
                padding: 0;
                width: 20px;
                height: 20px;
                display: flex;
                align-items: center;
                justify-content: center;
                border-radius: 50%;
                transition: background-color 0.2s;
            }

            .qu-toggle-preview-close:hover {
                background-color: #e9ecef;
                color: #333;
            }

            .qu-toggle-preview-content {
                padding: 12px;
                max-height: 250px;
                overflow-y: auto;
                font-size: 12px;
                line-height: 1.4;
                color: #333;
            }
            
            .qu-toggle-content {
                margin-top: 10px;
            }
            
            .qu-content-text {
                font-size: 14px;
                line-height: 1.5;
                color: #333;
                margin-bottom: 10px;
            }
            
            .qu-content-meta {
                font-size: 12px;
                color: #666;
                border-top: 1px solid #eee;
                padding-top: 8px;
            }
            
            .qu-content-meta small {
                font-size: 11px;
            }

            .qu-toggle-preview-content .toggle-content {
                display: block !important;
            }

            .qu-toggle-preview-content .toggle-header-btn {
                display: none !important;
            }
        `;

        document.head.appendChild(style);
    }

    positionPreviewBox(hyperlink) {
        if (!this.previewBox || !hyperlink) return;

        const rect = hyperlink.getBoundingClientRect();
        const viewportWidth = window.innerWidth;
        const viewportHeight = window.innerHeight;
        const previewWidth = 500;
        const previewHeight = 400;
        const margin = 10;
        
        // Start by positioning to the right of the hyperlink
        let left = rect.right + margin;
        let top = rect.top;
        
        // If there's not enough space on the right, position to the left
        if (left + previewWidth > viewportWidth - margin) {
            left = rect.left - previewWidth - margin;
            
            // If still not enough space, center it
            if (left < margin) {
                left = Math.max(margin, (viewportWidth - previewWidth) / 2);
            }
        }
        
        // Adjust vertical position if would go off bottom
        if (top + previewHeight > viewportHeight - margin) {
            // Try to align with bottom of viewport
            top = viewportHeight - previewHeight - margin;
        }
        
        // Ensure it doesn't go off the top
        if (top < margin) {
            top = margin;
        }
        
        // Also ensure preview doesn't go off left edge
        if (left < margin) {
            left = margin;
        }

        // Set position as fixed to viewport
        this.previewBox.style.position = 'fixed';
        this.previewBox.style.left = left + 'px';
        this.previewBox.style.top = top + 'px';
        this.previewBox.style.zIndex = '10000';
    }

    async loadPreviewContent(code) {
        if (this.isLoading) return;
        
        // Ensure preview box exists before loading content
        if (!this.previewBox) {
            console.warn('Preview box not found, cannot load content');
            return;
        }
        
        this.isLoading = true;
        
        try {
            const url = `/admin/core/ps/search-by-hyperlink-preview/?table=tag&code=${code}`;
            const response = await fetch(url, {
                method: 'GET',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            const html = await response.text();
            
            if (this.previewBox) {
                const contentElement = this.previewBox.querySelector('.preview-content');
                if (contentElement) {
                    contentElement.innerHTML = html;
                    
                    // Initialize QU toggle functionality for the new content
                    setTimeout(() => {
                        this.initializeQUToggles();
                        this.debugQUToggles();
                    }, 100);
                    
                    // Note: No need to re-setup event listeners - document-level listeners
                    // already handle the new content automatically
                } else {
                    console.warn('Preview content element not found');
                }
            }

        } catch (error) {
                console.error('Error loading preview:', error);
            if (this.previewBox) {
                const contentElement = this.previewBox.querySelector('.preview-content');
                if (contentElement) {
                    contentElement.innerHTML = 
                        `<div class="preview-error">Error loading preview: ${error.message}</div>`;
                } else {
                    console.warn('Preview content element not found for error display');
                }
            }
        } finally {
            this.isLoading = false;
        }
    }

    hidePreview() {
        if (this.previewBox) {
            this.previewBox.remove();
            this.previewBox = null;
        }
        
        // Clear current preview and hyperlink reference
        this.currentPreview = null;
        this.currentHyperlink = null;
        
        // Remove click outside listener
        document.removeEventListener('click', this.clickOutsideHandler);
        
        // Remove scroll/resize listeners
        if (this.updatePositionHandler) {
            window.removeEventListener('scroll', this.updatePositionHandler, true);
            window.removeEventListener('resize', this.updatePositionHandler);
            this.updatePositionHandler = null;
        }
    }

    handleClickOutside(event) {
        if (this.previewBox && !this.previewBox.contains(event.target)) {
            this.hidePreview();
        }
    }

    showQUTogglePreview(toggleHeader, toggleContent, event) {
        // Create QU toggle preview box
        const quPreviewBox = document.createElement('div');
        quPreviewBox.className = 'qu-toggle-preview-box';
        quPreviewBox.id = 'qu-toggle-preview-box';
        
        // Get header text
        const headerText = toggleHeader.textContent.trim();
        
        // Get content HTML
        const contentHTML = toggleContent.innerHTML;
        
        // Create preview content
        quPreviewBox.innerHTML = `
            <div class="qu-toggle-preview-header">
                <div class="qu-toggle-preview-title">${headerText}</div>
                <button class="qu-toggle-preview-close" onclick="hyperlinkPreview.hideQUTogglePreview()">&times;</button>
            </div>
            <div class="qu-toggle-preview-content">
                ${contentHTML}
            </div>
        `;
        
        // Position the preview box
        const rect = toggleHeader.getBoundingClientRect();
        const viewportWidth = window.innerWidth;
        const viewportHeight = window.innerHeight;
        
        let left = rect.right + 10;
        let top = rect.top;
        
        // Adjust if would go off screen
        if (left + 400 > viewportWidth) {
            left = rect.left - 410; // Position to the left
        }
        
        if (top + 300 > viewportHeight) {
            top = viewportHeight - 320; // Adjust to fit
        }
        
        // Ensure it doesn't go off the top
        if (top < 10) {
            top = 10;
        }
        
        quPreviewBox.style.position = 'fixed';
        quPreviewBox.style.left = left + 'px';
        quPreviewBox.style.top = top + 'px';
        quPreviewBox.style.zIndex = '10001';
        
        // Add styles
        this.addQUTogglePreviewStyles();
        
        // Add to document
        document.body.appendChild(quPreviewBox);
        
        // Add click outside to close
        setTimeout(() => {
            document.addEventListener('click', this.handleQUToggleClickOutside.bind(this));
        }, 100);
    }

    hideQUTogglePreview() {
        const quPreviewBox = document.getElementById('qu-toggle-preview-box');
        if (quPreviewBox) {
            quPreviewBox.remove();
        }
        
        // Remove click outside listener
        document.removeEventListener('click', this.handleQUToggleClickOutside.bind(this));
    }

    handleQUToggleClickOutside(event) {
        const quPreviewBox = document.getElementById('qu-toggle-preview-box');
        if (quPreviewBox && !quPreviewBox.contains(event.target)) {
            this.hideQUTogglePreview();
        }
    }

    initializeQUToggles() {
        // Add click handlers to QU toggle elements in the preview
        const toggleHeaders = this.previewBox.querySelectorAll('.qu-toggle-header');
        const toggleButtons = this.previewBox.querySelectorAll('.toggle-header-btn');
        
        console.log('Initializing QU toggles:', {
            toggleHeaders: toggleHeaders.length,
            toggleButtons: toggleButtons.length
        });
        
        // Also try to find any clickable elements in the QU section
        const quSections = this.previewBox.querySelectorAll('.qu-item, .qu-answer-preview');
        console.log('QU sections found:', quSections.length);
        
        quSections.forEach((section, index) => {
            const clickableElements = section.querySelectorAll('[data-qu-id], .qu-toggle-header, .toggle-header-btn');
            console.log(`QU section ${index} clickable elements:`, clickableElements.length);
        });
        
        // Add click handlers to toggle headers
        toggleHeaders.forEach(header => {
            // Remove any existing listeners first
            header.removeEventListener('click', this.handleQUToggleClick);
            
            // Add new listener with proper binding
            const clickHandler = (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('QU toggle header clicked (direct):', header);
                this.handleQUToggleClick(header, e);
            };
            
            header.addEventListener('click', clickHandler);
            
            // Store reference for cleanup
            header._clickHandler = clickHandler;
        });
        
        // Add click handlers to toggle buttons
        toggleButtons.forEach(button => {
            // Remove any existing listeners first
            button.removeEventListener('click', this.handleQUToggleClick);
            
            // Add new listener with proper binding
            const clickHandler = (e) => {
                e.preventDefault();
                e.stopPropagation();
                console.log('Toggle button clicked (direct):', button);
                this.handleQUToggleClick(button, e);
            };
            
            button.addEventListener('click', clickHandler);
            
            // Store reference for cleanup
            button._clickHandler = clickHandler;
        });
    }

    debugQUToggles() {
        console.log('=== QU Toggle Debug ===');
        console.log('Preview box exists:', !!this.previewBox);
        
        if (this.previewBox) {
            const allToggleHeaders = this.previewBox.querySelectorAll('.qu-toggle-header');
            const allToggleButtons = this.previewBox.querySelectorAll('.toggle-header-btn');
            const allToggleContents = this.previewBox.querySelectorAll('.toggle-content');
            
            console.log('Toggle elements in preview:');
            console.log('- Headers:', allToggleHeaders.length);
            console.log('- Buttons:', allToggleButtons.length);
            console.log('- Contents:', allToggleContents.length);
            
            // Check if any have click handlers
            allToggleHeaders.forEach((header, index) => {
                console.log(`Header ${index}:`, {
                    element: header,
                    hasClickHandler: !!header._clickHandler,
                    textContent: header.textContent.trim()
                });
            });
        }
        
        console.log('=== End Debug ===');
    }

    getCSRFToken() {
        const cookieValue = document.cookie
            .split('; ')
            .find(row => row.startsWith('csrftoken='))
            ?.split('=')[1];
        return cookieValue || '';
    }

    // Debug method to check event listener status
    debug() {
        console.log('HyperlinkPreview Debug Info:');
        console.log('- Preview box exists:', !!this.previewBox);
        console.log('- Click handler exists:', !!this.clickHandler);
        console.log('- Mouse enter handler exists:', !!this.mouseEnterHandler);
        console.log('- Mouse leave handler exists:', !!this.mouseLeaveHandler);
        console.log('- Click outside handler exists:', !!this.clickOutsideHandler);
        console.log('- QU toggle handler exists:', !!this.quToggleHandler);
        console.log('- Is loading:', this.isLoading);
        
        // Check for hyperlinks in DOM
        const hyperlinks = document.querySelectorAll('a[href*="search-by-hyperlink"]');
        console.log('- Hyperlinks found in DOM:', hyperlinks.length);
        
        // Check for QU toggle elements
        const quToggleHeaders = document.querySelectorAll('.qu-toggle-header');
        const toggleButtons = document.querySelectorAll('.toggle-header-btn');
        const toggleContents = document.querySelectorAll('.toggle-content');
        console.log('- QU toggle headers found:', quToggleHeaders.length);
        console.log('- Toggle buttons found:', toggleButtons.length);
        console.log('- Toggle contents found:', toggleContents.length);
        
        return {
            previewBox: !!this.previewBox,
            clickHandler: !!this.clickHandler,
            mouseEnterHandler: !!this.mouseEnterHandler,
            mouseLeaveHandler: !!this.mouseLeaveHandler,
            clickOutsideHandler: !!this.clickOutsideHandler,
            quToggleHandler: !!this.quToggleHandler,
            isLoading: this.isLoading,
            hyperlinkCount: hyperlinks.length,
            quToggleHeadersCount: quToggleHeaders.length,
            toggleButtonsCount: toggleButtons.length,
            toggleContentsCount: toggleContents.length
        };
    }
};
}

// Initialize the hyperlink preview (only if not already initialized)
if (!window.hyperlinkPreview) {
    const hyperlinkPreview = new window.HyperlinkPreview();
    // Make it globally available
    window.hyperlinkPreview = hyperlinkPreview;
}

// Global debug function
window.debugHyperlinkPreview = function() {
    return window.hyperlinkPreview.debug();
};

// Global function to test QU toggles
window.testQUToggles = function() {
    const toggleHeaders = document.querySelectorAll('.qu-toggle-header');
    const toggleButtons = document.querySelectorAll('.toggle-header-btn');
    const toggleContents = document.querySelectorAll('.toggle-content');
    
    console.log('QU Toggle Elements Found:');
    console.log('- Toggle Headers:', toggleHeaders.length);
    console.log('- Toggle Buttons:', toggleButtons.length);
    console.log('- Toggle Contents:', toggleContents.length);
    
    return {
        toggleHeaders: toggleHeaders.length,
        toggleButtons: toggleButtons.length,
        toggleContents: toggleContents.length
    };
};

// Global function to manually test QU toggle click
window.testQUToggleClick = function() {
    const toggleHeaders = document.querySelectorAll('.qu-toggle-header');
    if (toggleHeaders.length > 0) {
        console.log('Manually triggering QU toggle click on first header');
        const firstHeader = toggleHeaders[0];
        const event = new MouseEvent('click', { bubbles: true, cancelable: true });
        firstHeader.dispatchEvent(event);
    } else {
        console.log('No QU toggle headers found');
    }
};

// Reinitialize event listeners after HTMX updates
document.addEventListener('htmx:afterSwap', function() {
    if (window.hyperlinkPreview) {
        window.hyperlinkPreview.setupEventListeners();
    }
});

// Also reinitialize on DOM changes (for dynamic content)
if (!window.hyperlinkPreviewObserver) {
const observer = new MutationObserver(function(mutations) {
    mutations.forEach(function(mutation) {
        if (mutation.type === 'childList' && mutation.addedNodes.length > 0) {
            // Check if any added nodes contain hyperlinks
            const hasHyperlinks = Array.from(mutation.addedNodes).some(node => {
                if (node.nodeType === Node.ELEMENT_NODE) {
                    return node.querySelector('a[href*="search-by-hyperlink"]') || 
                           (node.tagName === 'A' && node.href && node.href.includes('search-by-hyperlink'));
                }
                return false;
            });
            
            if (hasHyperlinks && window.hyperlinkPreview) {
                // Small delay to ensure DOM is fully updated
                setTimeout(() => {
                    window.hyperlinkPreview.setupEventListeners();
                }, 100);
            }
        }
    });
});

// Start observing
if (document.body) {
    observer.observe(document.body, {
        childList: true,
        subtree: true
    });
}

// Store observer globally to prevent redeclaration
window.hyperlinkPreviewObserver = observer;
}
