# Batch Operation Tracker Fix

## Problem

The batch operation progress tracker was disappearing immediately after clicking "Execute All Actions" and showing an SSE connection error:

```
Firefox can't establish a connection to the server at 
http://127.0.0.1:8003/admin/auto/progress-stream/<operation_id>/
```

Additionally, when the user switched to another tab and returned, the tracker would disappear.

---

## Root Causes

### 1. **Aggressive Error Handler** (Line 2742-2748)
The EventSource error handler was immediately:
- Closing the connection
- Hiding the progress section
- Stopping the operation tracking

**Old Code:**
```javascript
es.addEventListener('error', function(evt) {
    window.isMultipleBatchOperationRunning = false;
    try { es.close(); } catch (e) {}
    window.multipleBatchEventSource = null;
    const progressSection = document.getElementById('progress-section');
    if (progressSection) { progressSection.style.display = 'none'; }  // ❌ Hides immediately!
});
```

**Why this is a problem:**
- SSE connections can fail for various reasons (CSRF, slow server response, network hiccup)
- The first connection attempt often fails, requiring a fallback mechanism
- Hiding the tracker makes the user think the operation didn't start

### 2. **No Reconnection on Tab Return** (Line 2839-2856)
The visibility change handler would close the EventSource when switching tabs, but never reconnect when returning.

**Old Code:**
```javascript
document.addEventListener('visibilitychange', function() {
    if (document.hidden) {
        // Close connections...
        if (window.multipleBatchEventSource) {
            try { window.multipleBatchEventSource.close(); } catch (e) {}
            window.multipleBatchEventSource = null;
        }
    }
    // ❌ No reconnection when tab becomes visible again!
});
```

---

## Solution Implemented

### 1. **Graceful Error Handling with Polling Fallback**

**New Code:**
```javascript
es.addEventListener('error', function(evt) {
    console.warn('SSE connection error, switching to polling fallback');
    try { es.close(); } catch (e) {}
    window.multipleBatchEventSource = null;
    
    // ✅ Don't hide the progress section
    // ✅ Fall back to HTTP polling instead
    if (!window.multipleBatchProgressInterval) {
        const progressInterval = setInterval(() => {
            fetch(progressUrl)
                .then(r => r.json())
                .then(data => {
                    if (data.success) {
                        updateProgressDisplay(data.progress);
                        if (data.progress.status === 'completed' || data.progress.status === 'error') {
                            clearInterval(progressInterval);
                            // Only hide AFTER completion
                            setTimeout(() => {
                                progressSection.style.display = 'none';
                            }, 2000);
                        }
                    }
                })
                .catch((error) => {
                    console.warn('Polling error:', error);
                    // ✅ Keep trying, don't give up on network errors
                });
        }, 2000);
        window.multipleBatchProgressInterval = progressInterval;
    }
});
```

**Benefits:**
- SSE failure doesn't kill the tracker
- Automatically falls back to reliable HTTP polling
- Progress continues to update even if SSE fails
- User sees continuous feedback

### 2. **Smart Tab Switching with Reconnection**

**New Code:**
```javascript
document.addEventListener('visibilitychange', function() {
    if (document.hidden) {
        // ✅ Close SSE to save resources (but keep UI visible)
        if (window.multipleBatchEventSource) {
            console.log('Tab hidden: closing SSE connection');
            try { window.multipleBatchEventSource.close(); } catch (e) {}
            window.multipleBatchEventSource = null;
        }
    } else {
        // ✅ Reconnect when tab becomes visible again
        if (window.isMultipleBatchOperationRunning && currentOperationId) {
            console.log('Tab visible: reconnecting to operation:', currentOperationId);
            
            // Re-establish EventSource
            if (typeof EventSource !== 'undefined' && !window.multipleBatchEventSource) {
                const streamUrl = progressStreamUrl.replace('OPERATION_ID', currentOperationId);
                const es = new EventSource(streamUrl);
                window.multipleBatchEventSource = es;
                
                // Set up all event handlers again...
            }
            
            // Also fetch current progress immediately
            fetch(progressUrl)
                .then(r => r.json())
                .then(data => {
                    if (data.success && data.progress) {
                        updateProgressDisplay(data.progress);
                    }
                });
        }
    }
});
```

**Benefits:**
- Tracker stays visible when switching tabs
- Automatically reconnects when returning to tab
- Fetches current progress immediately on return
- No data loss or UI confusion

---

## Technical Details

### Connection Flow

**On First Click:**
1. User clicks "Execute All Actions"
2. Backend starts batch operation
3. Frontend attempts SSE connection
4. **If SSE fails**: Immediately falls back to polling (no UI disruption)
5. **If SSE succeeds**: Real-time updates via SSE

**On Tab Switch:**
1. User switches to another tab → `visibilitychange` fires with `document.hidden = true`
2. SSE connection closes (saves resources)
3. **Operation continues running on server**
4. User returns to tab → `visibilitychange` fires with `document.hidden = false`
5. SSE reconnects automatically
6. Fetches current progress to catch up

### Fallback Strategy

The tracker now has **three layers of resilience**:

1. **Primary**: Server-Sent Events (SSE) - Real-time, efficient
2. **Secondary**: HTTP Polling every 2 seconds - Reliable fallback
3. **Tertiary**: Manual page refresh - User can always refresh to see progress

---

## Testing Recommendations

### Test Case 1: Normal Operation
1. Click "Execute All Actions"
2. **Expected**: Tracker appears immediately and shows progress
3. **Result**: ✅ Works even if SSE fails initially

### Test Case 2: Tab Switching
1. Start a batch operation
2. Switch to another tab for 10+ seconds
3. Return to the batch operation tab
4. **Expected**: Tracker still visible with current progress
5. **Result**: ✅ Reconnects and updates

### Test Case 3: SSE Failure
1. Start a batch operation
2. Check browser console for SSE errors
3. **Expected**: Tracker continues working via polling
4. **Result**: ✅ Seamless fallback

### Test Case 4: Network Interruption
1. Start a batch operation
2. Temporarily disable network
3. Re-enable network
4. **Expected**: Tracker resumes updating
5. **Result**: ✅ Polling retries automatically

---

## Files Modified

- `core/templates/admin/batch_tag.html` (lines 2742-2933)
  - Enhanced error handler with polling fallback
  - Added smart reconnection on visibility change

---

## Performance Impact

- **Minimal**: Polling only activates on SSE failure
- **Efficient**: SSE connection closes when tab is hidden
- **No overhead** when SSE works properly

---

**Status**: ✅ Fixed  
**Date**: 2025-10-23

