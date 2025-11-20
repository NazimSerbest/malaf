// Pagination Module
import { getCookie, removeMainPaginators } from '../utils/dom.js';

export class PaginationManager {
    constructor() {
        this.currentPage = 1;
        this.itemsPerPage = 25;
        this.totalItems = 0;
        this.totalPages = 0;
        this.initialized = false;
    }

    init(options = {}) {
        if (this.initialized) return;

        this.currentPage = options.currentPage || 1;
        this.itemsPerPage = options.itemsPerPage || 25;
        this.totalItems = options.totalItems || 0;
        this.totalPages = Math.ceil(this.totalItems / this.itemsPerPage);

        this.bindEvents();
        this.initialized = true;
    }

    bindEvents() {
        // Bind pagination links
        document.addEventListener('click', (e) => {
            if (e.target.matches('.pagination a')) {
                e.preventDefault();
                const page = e.target.getAttribute('data-page');
                if (page) {
                    this.goToPage(parseInt(page));
                }
            }
        });

        // Bind items per page selector
        const itemsPerPageSelect = document.querySelector('select[name="_list_per_page"]');
        if (itemsPerPageSelect) {
            itemsPerPageSelect.addEventListener('change', (e) => {
                this.setItemsPerPage(parseInt(e.target.value));
            });
        }
    }

    goToPage(page) {
        if (page < 1 || page > this.totalPages) return;

        this.currentPage = page;
        this.updateURL();
        this.loadPage();
    }

    setItemsPerPage(itemsPerPage) {
        this.itemsPerPage = itemsPerPage;
        this.currentPage = 1;
        this.totalPages = Math.ceil(this.totalItems / itemsPerPage);
        this.updateURL();
        this.loadPage();
    }

    updateURL() {
        const url = new URL(window.location);
        url.searchParams.set('p', this.currentPage);
        url.searchParams.set('_list_per_page', this.itemsPerPage);
        window.history.pushState({}, '', url);
    }

    loadPage() {
        // This will be overridden by specific implementations

    }

    renderPagination(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;

        if (this.totalPages <= 1) {
            container.innerHTML = '';
            return;
        }

        const pagination = this.createPaginationHTML();
        container.innerHTML = pagination;
    }

    createPaginationHTML() {
        const pages = this.getVisiblePages();
        let html = '<div class="pagination">';

        // Previous button
        if (this.currentPage > 1) {
            html += `<a href="#" data-page="${this.currentPage - 1}" class="prev">‹ Previous</a>`;
        }

        // Page numbers
        pages.forEach(page => {
            if (page === '...') {
                html += '<span class="ellipsis">…</span>';
            } else {
                const isCurrent = page === this.currentPage;
                html += `<a href="#" data-page="${page}" class="${isCurrent ? 'current' : ''}">${page}</a>`;
            }
        });

        // Next button
        if (this.currentPage < this.totalPages) {
            html += `<a href="#" data-page="${this.currentPage + 1}" class="next">Next ›</a>`;
        }

        html += '</div>';
        return html;
    }

    getVisiblePages() {
        const delta = 2;
        const range = [];
        const rangeWithDots = [];

        for (let i = Math.max(2, this.currentPage - delta); 
             i <= Math.min(this.totalPages - 1, this.currentPage + delta); 
             i++) {
            range.push(i);
        }

        if (this.currentPage - delta > 2) {
            rangeWithDots.push(1, '...');
        } else {
            rangeWithDots.push(1);
        }

        rangeWithDots.push(...range);

        if (this.currentPage + delta < this.totalPages - 1) {
            rangeWithDots.push('...', this.totalPages);
        } else {
            rangeWithDots.push(this.totalPages);
        }

        return rangeWithDots;
    }
}
