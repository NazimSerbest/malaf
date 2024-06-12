// DOM Utility Functions
export function getCookie(name) {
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

export function removeMainPaginators() {
    // Only remove main paginators if filters are actually active
    const hasActiveFilters = document.querySelectorAll('.filter-btn.active').length > 0;
    const hasTagFilters = window.activeTagFilters && window.activeTagFilters.size > 0;
    
    if (hasActiveFilters || hasTagFilters) {
        var paginators = document.querySelectorAll('.main-paginator');
        paginators.forEach(el => {
            el.remove();
        });
    }
}

export function createElement(tag, className, innerHTML = '') {
    const element = document.createElement(tag);
    if (className) {
        element.className = className;
    }
    if (innerHTML) {
        element.innerHTML = innerHTML;
    }
    return element;
}

export function addEventListeners(element, events) {
    Object.entries(events).forEach(([event, handler]) => {
        element.addEventListener(event, handler);
    });
}

export function toggleClass(element, className, condition) {
    if (condition) {
        element.classList.add(className);
    } else {
        element.classList.remove(className);
    }
}
