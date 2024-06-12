// Simple hyperlink highlighting fix for malaf_0.2
// This script directly overrides the problematic behavior

(function() {
    'use strict';
    
    console.log('Hyperlink fix script loaded');
    
    // Store original functions
    let originalApplyHoverHighlight = null;
    let originalClearHoverHighlight = null;
    
    // Wait for the original functions to be available
    function waitForOriginalFunctions() {
        if (typeof applyHoverHighlight !== 'undefined') {
            console.log('Original functions found, applying fix');
            applyFix();
        } else {
            setTimeout(waitForOriginalFunctions, 100);
        }
    }
    
    function applyFix() {
        // Store original functions
        originalApplyHoverHighlight = applyHoverHighlight;
        originalClearHoverHighlight = clearHoverHighlight;
        
        // Override applyHoverHighlight
        window.applyHoverHighlight = function(objectId, sourceCell) {
            console.log('Fixed applyHoverHighlight called with:', objectId, sourceCell);
            
            // Clear any existing highlights first
            if (originalClearHoverHighlight) {
                originalClearHoverHighlight();
            }
            
            // Find the cell that contains the hovered link
            const targetCell = sourceCell || document.querySelector('.linked-name-below[data-code="' + objectId + '"]')?.closest('.editable-cell, .annotated-text-cell');
            
            if (!targetCell) {
                console.log('No target cell found');
                return;
            }
            
            // Check if this is an annotated-text-cell or editable-cell
            const isAnnotatedCell = targetCell.classList.contains('annotated-text-cell');
            console.log('Cell type:', isAnnotatedCell ? 'annotated' : 'regular');
            
            if (isAnnotatedCell) {
                // For annotated-text cells, highlight only within the annotated-content div
                const annotatedContent = targetCell.querySelector('.annotated-content');
                if (annotatedContent) {
                    // Highlight annotation spans within the annotated content
                    const annotationSpans = annotatedContent.querySelectorAll('.annotation[data-tag-code="' + objectId + '"]');
                    console.log('Found annotation spans:', annotationSpans.length);
                    annotationSpans.forEach(function(el) {
                        el.style.backgroundColor = '#ffff00';
                        el.style.color = '#000000';
                        el.style.fontWeight = 'bold';
                    });
                    
                    // Highlight linked names within the same cell
                    const linkedNames = targetCell.querySelectorAll('.linked-name-below[data-code="' + objectId + '"]');
                    console.log('Found linked names:', linkedNames.length);
                    linkedNames.forEach(function(el) {
                        el.style.backgroundColor = '#ffff00';
                        el.style.color = '#000000';
                        el.style.fontWeight = 'bold';
                    });
                }
            } else {
                // For regular editable cells (content_text)
                const inlineLinks = targetCell.querySelectorAll('.content-hyperlink.inline-hyperlink[data-code="' + objectId + '"]');
                console.log('Found inline links:', inlineLinks.length);
                inlineLinks.forEach(function(el) {
                    el.style.backgroundColor = '#ffff00';
                    el.style.color = '#000000';
                    el.style.fontWeight = 'bold';
                });
                
                const linkedNames = targetCell.querySelectorAll('.linked-name-below[data-code="' + objectId + '"]');
                console.log('Found linked names:', linkedNames.length);
                linkedNames.forEach(function(el) {
                    el.style.backgroundColor = '#ffff00';
                    el.style.color = '#000000';
                    el.style.fontWeight = 'bold';
                });
            }
        };
        
        // Override clearHoverHighlight
        window.clearHoverHighlight = function() {
            console.log('Fixed clearHoverHighlight called');
            
            // Clear highlights from all cells
            document.querySelectorAll('.editable-cell, .annotated-text-cell').forEach(function(cell) {
                const isAnnotatedCell = cell.classList.contains('annotated-text-cell');
                
                if (isAnnotatedCell) {
                    // For annotated-text cells, clear from annotated-content
                    const annotatedContent = cell.querySelector('.annotated-content');
                    if (annotatedContent) {
                        annotatedContent.querySelectorAll('.annotation').forEach(function(el) {
                            el.style.backgroundColor = '';
                            el.style.color = '';
                            el.style.fontWeight = '';
                        });
                    }
                } else {
                    // For regular editable cells
                    cell.querySelectorAll('.content-hyperlink.inline-hyperlink').forEach(function(el) {
                        el.style.backgroundColor = '';
                        el.style.color = '';
                        el.style.fontWeight = '';
                    });
                }
                
                // Clear linked names highlighting from both types
                cell.querySelectorAll('.linked-name-below').forEach(function(el) {
                    el.style.backgroundColor = '';
                    el.style.color = '';
                    el.style.fontWeight = '';
                });
            });
        };
        
        console.log('Hyperlink highlighting fix applied');
    }
    
    // Start the fix process
    waitForOriginalFunctions();
    
})();
