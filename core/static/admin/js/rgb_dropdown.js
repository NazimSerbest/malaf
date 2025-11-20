document.addEventListener('DOMContentLoaded', function() {
    // Find all RGB dropdown selects
    const rgbSelects = document.querySelectorAll('.rgb-compact-select');
    
    rgbSelects.forEach(function(select) {
        // Get the corresponding preview element
        const previewId = 'preview-' + select.name;
        const preview = document.getElementById(previewId);
        
        if (preview) {
            // Update preview on change
            select.addEventListener('change', function() {
                const selectedValue = this.value;
                if (selectedValue) {
                    preview.style.backgroundColor = selectedValue;
                    preview.innerHTML = '';
                } else {
                    preview.style.backgroundColor = 'transparent';
                    preview.innerHTML = '';
                }
            });
            
            // Set initial preview
            if (select.value) {
                preview.style.backgroundColor = select.value;
                preview.innerHTML = '';
            }
        }
    });
}); 