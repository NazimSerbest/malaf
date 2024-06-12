// Custom navigation for Malaf admin
document.addEventListener('DOMContentLoaded', function() {
    // Add custom CSS
    const style = document.createElement('style');
    style.textContent = `
        .header-nav {
            display: flex !important;
            align-items: center !important;
            gap: 18px !important;
            margin: 0 32px !important;
            order: 2 !important;
            flex: 1 !important;
            justify-content: center !important;
        }
        
        .header-nav .btn {
            background: #eebbc3 !important;
            color: #232946 !important;
            border: none !important;
            border-radius: 6px !important;
            padding: 10px 20px !important;
            font-size: 1rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.5px !important;
            cursor: pointer !important;
            transition: background 0.2s, color 0.2s, box-shadow 0.2s !important;
            box-shadow: 0 1px 4px rgba(0,0,0,0.04) !important;
            text-decoration: none !important;
            outline: none !important;
            white-space: nowrap !important;
            display: inline-block !important;
        }
        
        .header-nav .btn:hover {
            background: #ffd6e0 !important;
            color: #232946 !important;
            box-shadow: 0 2px 8px rgba(0,0,0,0.10) !important;
            transform: translateY(-1px) !important;
        }
        
        .header-nav .btn-purple { background: #b388ff !important; color: #232946 !important; }
        .header-nav .btn-orange { background: #ffb347 !important; color: #232946 !important; }
        .header-nav .btn-teal { background: #20c997 !important; color: #232946 !important; }
        .header-nav .btn-info { background: #17a2b8 !important; color: #232946 !important; }
        .header-nav .btn-success { background: #28a745 !important; color: #fff !important; }
        .header-nav .btn-danger { background: #dc3545 !important; color: #fff !important; }
        
        .header-nav .btn-purple:hover { background: #d1b3ff !important; }
        .header-nav .btn-orange:hover { background: #ffe0b2 !important; }
        .header-nav .btn-teal:hover { background: #7fffd4 !important; }
        .header-nav .btn-info:hover { background: #b2f0ff !important; }
        .header-nav .btn-success:hover { background: #a5d6a7 !important; color: #232946 !important; }
        .header-nav .btn-danger:hover { background: #ffb3b3 !important; color: #232946 !important; }
        
        /* Override header layout */
        header#header {
            display: flex !important;
            align-items: center !important;
            justify-content: space-between !important;
        }
        
        #branding {
            order: 1 !important;
        }
        
        #user-tools {
            order: 3 !important;
        }
    `;
    document.head.appendChild(style);
    
    // Add navigation to header
    const header = document.querySelector('#header');
    const branding = document.querySelector('#branding');
    
    if (header && branding && !document.querySelector('.header-nav')) {
        const nav = document.createElement('div');
        nav.className = 'header-nav';
        nav.innerHTML = `
            <a href="/admin/" class="btn btn-primary">Home</a>
            <a href="/admin/core/ps/" class="btn btn-purple">PS</a>
            <a href="/admin/core/tag/" class="btn btn-orange">Tags</a>
            <a href="/admin/core/qu/" class="btn btn-teal">Questions</a>
            <a href="/admin/import_export_tools/" class="btn btn-info">Import/Export</a>
            <a href="/admin/core/ps_tagging_mode/" class="btn btn-danger">Tagger</a>
        `;
        
        // Insert navigation after branding
        branding.parentNode.insertBefore(nav, branding.nextSibling);
    }
}); 