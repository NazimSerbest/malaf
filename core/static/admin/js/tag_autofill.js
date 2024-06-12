// Tag Autofill JavaScript
// This script automatically fills the code field with the new format: '00' + tag name

document.addEventListener('DOMContentLoaded', function() {
    // Check if we're on the Tag add page
    const codeField = document.getElementById('id_code');
    const nameField = document.getElementById('id_name');
    
    if (codeField && !codeField.value) {
        // Generate code based on name field if available
        if (nameField && nameField.value.trim()) {
            const tagName = nameField.value.trim();
            const newCode = '00' + tagName;
            
            // Fill the code field
            codeField.value = newCode;
            
            // Note: Backend will handle duplicate checking and numbering
            
            // Add a visual indicator that the field was auto-filled
            codeField.style.backgroundColor = '#e8f5e8';
            codeField.style.borderColor = '#28a745';
            
            // Add a small note below the field
            const note = document.createElement('small');
            note.textContent = 'Auto-generated code: 00 + tag name';
            note.style.color = '#28a745';
            note.style.fontStyle = 'italic';
            note.style.marginTop = '2px';
            note.style.display = 'block';
            
            // Insert the note after the code field
            const codeRow = codeField.closest('.form-row');
            if (codeRow) {
                codeRow.appendChild(note);
            }
            
            // Remove the visual indicator after 3 seconds
            setTimeout(function() {
                codeField.style.backgroundColor = '';
                codeField.style.borderColor = '';
            }, 3000);
        }
    }
    
    // Update code when name field changes
    if (nameField && codeField) {
        nameField.addEventListener('input', function() {
            const tagName = this.value.trim();
            if (tagName) {
                const newCode = '00' + tagName;
                codeField.value = newCode;
                
                // Add visual indicator
                codeField.style.backgroundColor = '#e8f5e8';
                codeField.style.borderColor = '#28a745';
                
                setTimeout(() => {
                    codeField.style.backgroundColor = '';
                    codeField.style.borderColor = '';
                }, 2000);
            }
        });
    }
    
    // Also add functionality to generate a new code if the user clears the field
    if (codeField) {
        codeField.addEventListener('input', function() {
            if (!this.value && nameField && nameField.value.trim()) {
                // If the field is cleared but name is available, generate a new code
                const tagName = nameField.value.trim();
                const newCode = '00' + tagName;
                this.value = newCode;
                
                // Add visual indicator again
                this.style.backgroundColor = '#e8f5e8';
                this.style.borderColor = '#28a745';
                
                setTimeout(() => {
                    this.style.backgroundColor = '';
                    this.style.borderColor = '';
                }, 2000);
            }
        });
    }
}); 