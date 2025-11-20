/**
 * PS Column Resize Functionality - TEMPORARILY DISABLED
 * Fixed widths are now used instead of resizable columns
 * Original resize functionality is commented out for future restoration
 */

// PS Column Resize Script - TEMPORARILY DISABLED

// Global flag to prevent infinite loops
let isReinitializing = false;

document.addEventListener('DOMContentLoaded', function() {

    // Enforce fixed widths immediately
    enforceFixedColumnWidths();
    
    // Wait a bit for other scripts to initialize
    setTimeout(function() {
        // Enforce fixed widths immediately
        enforceFixedColumnWidths();
        // TEMPORARILY DISABLED: initColumnResize();
    }, 1000); // Increased delay to ensure other scripts are done
    
    // Re-initialize after any dynamic content changes
    const observer = new MutationObserver(function(mutations) {
        if (isReinitializing) return; // Prevent infinite loops
        
        let shouldReinitialize = false;
        mutations.forEach(function(mutation) {
            if (mutation.type === 'childList' && mutation.addedNodes.length > 0) {
                // Check if the result list was updated
                const resultList = document.getElementById('result_list');
                if (resultList && !resultList.hasAttribute('data-resize-initialized')) {
                    shouldReinitialize = true;
                }
            }
        });
        
        if (shouldReinitialize) {

            isReinitializing = true;
            setTimeout(function() {
                // Enforce fixed widths first
                enforceFixedColumnWidths();
                // TEMPORARILY DISABLED: initColumnResize();
                // TEMPORARILY DISABLED: loadColumnWidths();
                isReinitializing = false;
            }, 500); // Increased delay to ensure content is stable
        }
    });
    
    observer.observe(document.body, {
        childList: true,
        subtree: true
    });
    
    // Also try to initialize after a longer delay to catch any late-loading content
    setTimeout(function() {
        // Enforce fixed widths first
        enforceFixedColumnWidths();
        // TEMPORARILY DISABLED: initColumnResize();
    }, 2000);
    
    // Listen for HTMX events to preserve column widths (only when not reinitializing)
    document.addEventListener('htmx:afterRequest', function(event) {
        if (!isReinitializing && event.target && event.target.querySelector) {
            setTimeout(function() {
                try {
                    // Enforce fixed widths first
                    enforceFixedColumnWidths();
                    // TEMPORARILY DISABLED: loadColumnWidths();
                } catch (error) {
                    // Silent error handling
                }
            }, 200);
        }
    });
    
    // Listen for HTMX content swaps (only when not reinitializing)
    document.addEventListener('htmx:afterSwap', function(event) {
        if (!isReinitializing && event.target && event.target.querySelector) {
            setTimeout(function() {
                try {
                    // Enforce fixed widths first
                    enforceFixedColumnWidths();
                    // TEMPORARILY DISABLED: loadColumnWidths();
                } catch (error) {
                    // Silent error handling
                }
            }, 200);
        }
    });
    
    // Listen for HTMX errors to prevent crashes
    document.addEventListener('htmx:responseError', function(event) {
        // Silent error handling
    });
    
    document.addEventListener('htmx:sendError', function(event) {
        // Silent error handling
    });
});

// TEMPORARILY DISABLED: function initColumnResize() {
//     const resultList = document.getElementById('result_list');
//     if (!resultList) {
//         return;
//     }
//     
//     // Check if already initialized to prevent double initialization
//     if (resultList.hasAttribute('data-resize-initialized')) {
//         return;
//     }
//     
//     // Mark as initialized to prevent double initialization
//     resultList.setAttribute('data-resize-initialized', 'true');
//     
//     // Override Django's table styles to allow resizing
//     overrideDjangoTableStyles();
//     
//     // Get all table headers
//     const headers = resultList.querySelectorAll('th');
//     
//     if (headers.length === 0) {
//         return;
//     }
//     
//     // Setup resize for each column (skip first two columns - checkbox and name)
//     headers.forEach((header, index) => {
//         // Only make columns 3+ resizable (content_text, translations, editions, commentaries)
//         // Skip checkbox column (index 0) and name column (index 1)
//         if (index >= 2) {
//             setupColumnResize(header, index);
//         }
//     });
//     
//     // Load saved column widths
//     loadColumnWidths();
//     
//     // Ensure fixed columns stay fixed
//     enforceFixedColumnWidths();
// }

// TEMPORARILY DISABLED: function setupColumnResize(header, columnIndex) {
//     // Remove any existing resize handles
//     const existingHandles = header.querySelectorAll('.column-resize-handle');
//     existingHandles.forEach(handle => handle.remove());
//     
//     let isResizing = false;
//     let startX = 0;
//     let startWidth = 0;
//     
//     // Create resize handle
//     const resizeHandle = document.createElement('div');
//     resizeHandle.className = 'column-resize-handle';
//     resizeHandle.style.cssText = `
//         position: absolute;
//         right: 0;
//         top: 0;
//         bottom: 0;
//         width: 6px;
//         background: #007cba;
//         cursor: col-resize;
//         opacity: 0;
//         transition: opacity 0.2s ease;
//         z-index: 1000;
//         border-radius: 2px;
//     `;
//     
//     // Ensure header has relative positioning
//     header.style.position = 'relative';
//     header.appendChild(resizeHandle);
//     
//     // Show handle on hover
//     header.addEventListener('mouseenter', function() {
//         if (!isResizing) {
//             resizeHandle.style.opacity = '1';
//         }
//     });
//     
//     header.addEventListener('mouseleave', function() {
//         if (!isResizing) {
//             resizeHandle.style.opacity = '0';
//         }
//     });
//     
//     // Mouse down event
//     resizeHandle.addEventListener('mousedown', function(e) {
//         isResizing = true;
//         startX = e.clientX;
//         startWidth = header.offsetWidth;
//         
//         // Add visual feedback
//         document.body.style.cursor = 'col-resize';
//         document.body.style.userSelect = 'none';
//         resizeHandle.style.opacity = '1';
//         
//         document.addEventListener('mousemove', handleMouseMove);
//         document.addEventListener('mouseup', handleMouseUp);
//         
//         e.preventDefault();
//         e.stopPropagation();
//     });
//     
//     function handleMouseMove(e) {
//         if (!isResizing) return;
//         
//         const deltaX = e.clientX - startX;
//         const newWidth = Math.max(200, startWidth + deltaX); // Minimum 200px
//         
//         // Update column width with !important to override CSS
//         const cells = document.querySelectorAll(`#result_list th:nth-child(${columnIndex}), #result_list td:nth-child(${columnIndex})`);
//         cells.forEach(function(cell) {
//             cell.style.setProperty('width', newWidth + 'px', 'important');
//             cell.style.setProperty('min-width', newWidth + 'px', 'important');
//             cell.style.setProperty('max-width', newWidth + 'px', 'important');
//         });
//         
//         // Update header width with !important
//         header.style.setProperty('width', newWidth + 'px', 'important');
//         header.style.setProperty('min-width', newWidth + 'px', 'important');
//         header.style.setProperty('max-width', newWidth + 'px', 'important');
//         
//         // IMMEDIATELY enforce fixed widths to prevent other columns from being affected
//         enforceFixedColumnWidths();
//         
//         // Also enforce on next frame to ensure it sticks
//         requestAnimationFrame(function() {
//             enforceFixedColumnWidths();
//         });
//         
//         e.preventDefault();
//     }
//     
//     function handleMouseUp() {
//         if (!isResizing) return;
//         
// 
//         isResizing = false;
//         resizeHandle.style.opacity = '0';
//         
//         // Remove visual feedback
//         document.body.style.cursor = '';
//         document.body.style.userSelect = '';
//         
//         // Save the column width
//         saveColumnWidth(columnIndex, header.offsetWidth);
//         
//         document.removeEventListener('mousemove', handleMouseMove);
//         document.removeEventListener('mouseup', handleMouseUp);
//     }
// }

function enforceFixedColumnWidths() {
    try {
        // Only hide first column if it actually contains checkboxes
        const resultList = document.getElementById('result_list');
        if (!resultList) {
            return; // Don't run on pages without #result_list
        }

        const firstCells = document.querySelectorAll('#result_list td:first-child');
        if (firstCells.length > 0) {
            // Check if the first cell actually contains a checkbox
            const firstCell = firstCells[0];
            const hasCheckbox = firstCell.querySelector('input[type="checkbox"]') !== null;

            if (hasCheckbox) {
                // Only hide if it's actually a checkbox column
                const checkboxCells = document.querySelectorAll('#result_list th:first-child, #result_list td:first-child');
                checkboxCells.forEach(function(cell) {
                    cell.style.setProperty('display', 'none', 'important');
                    cell.style.setProperty('visibility', 'hidden', 'important');
                    cell.style.setProperty('width', '0', 'important');
                    cell.style.setProperty('height', '0', 'important');
                    cell.style.setProperty('padding', '0', 'important');
                    cell.style.setProperty('margin', '0', 'important');
                    cell.style.setProperty('border', 'none', 'important');
                    cell.style.setProperty('position', 'absolute', 'important');
                    cell.style.setProperty('left', '-9999px', 'important');
                    cell.style.setProperty('top', '-9999px', 'important');
                    cell.style.setProperty('overflow', 'hidden', 'important');
                    cell.style.setProperty('pointer-events', 'none', 'important');
                    cell.style.setProperty('z-index', '-9999', 'important');
                });
            }
        }
        
        // Fixed widths for PS columns:
        // name: 400px, content_text: 900px, translations: 900px
        
        // Name column (index 2) - 400px
        const nameCells = document.querySelectorAll('#result_list th:nth-child(2), #result_list td:nth-child(2)');
        if (nameCells.length > 0) {
            nameCells.forEach(function(cell) {
                cell.style.setProperty('width', '400px', 'important');
                cell.style.setProperty('min-width', '400px', 'important');
                cell.style.setProperty('max-width', '400px', 'important');
                cell.style.setProperty('overflow', 'hidden', 'important');
                cell.style.setProperty('text-overflow', 'ellipsis', 'important');
                cell.style.setProperty('white-space', 'nowrap', 'important');
                cell.style.setProperty('flex-shrink', '0', 'important');
                cell.style.setProperty('flex-grow', '0', 'important');
                cell.style.setProperty('box-sizing', 'border-box', 'important');
                cell.style.setProperty('position', 'relative', 'important');
                cell.style.setProperty('display', 'table-cell', 'important');
            });
        }
        
        // Tagged text column (index 3) - 900px
        const taggedTextCells = document.querySelectorAll('#result_list th:nth-child(3), #result_list td:nth-child(3)');
        if (taggedTextCells.length > 0) {
            taggedTextCells.forEach(function(cell) {
                cell.style.setProperty('width', '900px', 'important');
                cell.style.setProperty('min-width', '900px', 'important');
                cell.style.setProperty('max-width', '900px', 'important');
                cell.style.setProperty('flex-shrink', '0', 'important');
                cell.style.setProperty('flex-grow', '0', 'important');
            });
        }
        
        // Translations column (index 4) - 900px
        const translationsCells = document.querySelectorAll('#result_list th:nth-child(4), #result_list td:nth-child(4)');
        if (translationsCells.length > 0) {
            translationsCells.forEach(function(cell) {
                cell.style.setProperty('width', '900px', 'important');
                cell.style.setProperty('min-width', '900px', 'important');
                cell.style.setProperty('max-width', '900px', 'important');
                cell.style.setProperty('flex-shrink', '0', 'important');
                cell.style.setProperty('flex-grow', '0', 'important');
            });
        }
        

    } catch (error) {
        // Silent error handling
    }
}

// TEMPORARILY DISABLED: function overrideDjangoTableStyles() {
//     const resultList = document.getElementById('result_list');
//     if (resultList) {
//         resultList.style.tableLayout = 'fixed';
//         resultList.style.width = '100%';
//     }
// }

// TEMPORARILY DISABLED: function saveColumnWidth(columnIndex, width) {
//     try {
//         const savedWidths = JSON.parse(localStorage.getItem('ps_column_widths') || '{}');
//         savedWidths[columnIndex] = width;
//         localStorage.setItem('ps_column_widths', JSON.stringify(savedWidths));
// 
//     } catch (e) {
//         // Silent error handling
//     }
// }

// TEMPORARILY DISABLED: function loadColumnWidths() {
//     try {
//         const savedWidths = JSON.parse(localStorage.getItem('ps_column_widths') || '{}');
// 
//         // Check if the table exists
//         const resultList = document.getElementById('result_list');
//         if (!resultList) {
//             return;
//         }
//         
//         Object.keys(savedWidths).forEach(function(columnIndex) {
//             // Skip fixed columns (checkbox and name) - only load widths for resizable columns
//             // Note: checkbox is index 0, name is index 1, resizable columns start from index 2
//             if (parseInt(columnIndex) < 2) {
//                 return;
//             }
//             
//             const width = savedWidths[columnIndex];
//             const cells = document.querySelectorAll(`#result_list th:nth-child(${columnIndex}), #result_list td:nth-child(${columnIndex})`);
//             
//             if (cells.length > 0) {
//                 cells.forEach(function(cell) {
//                     if (cell && cell.style) {
//                         cell.style.setProperty('width', width + 'px', 'important');
//                         cell.style.setProperty('min-width', width + 'px', 'important');
//                         cell.style.setProperty('max-width', width + 'px', 'important');
//                     }
//                 });
//             }
//         });
//     } catch (error) {
//         // Silent error handling
//     }
// }

// TEMPORARILY DISABLED: Load saved widths on page load
// document.addEventListener('DOMContentLoaded', function() {
//     setTimeout(function() {
//         loadColumnWidths();
//     }, 1000);
// });

// Call override function periodically to ensure styles persist (less frequent)
setInterval(function() {
    if (!isReinitializing) {
        enforceFixedColumnWidths();
        // TEMPORARILY DISABLED: overrideDjangoTableStyles();
    }
}, 5000); // Reduced frequency to prevent conflicts

// Also call on window resize
window.addEventListener('resize', function() {
    enforceFixedColumnWidths();
    // TEMPORARILY DISABLED: overrideDjangoTableStyles();
});

// TEMPORARILY DISABLED: Override any filter-related style changes
// const originalAddEventListener = EventTarget.prototype.addEventListener;
// EventTarget.prototype.addEventListener = function(type, listener, options) {
//     if (type === 'DOMContentLoaded' || type === 'load') {
//         const originalListener = listener;
//         listener = function(event) {
//             originalListener.call(this, event);
//             setTimeout(function() {
//                 enforceFixedColumnWidths();
//                 overrideDjangoTableStyles();
//             }, 100);
//         };
//     }
//     return originalAddEventListener.call(this, type, listener, options);
// }; 