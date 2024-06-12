function previewReExecute(commandId) {
    if (confirm('Are you sure you want to re-execute this batch command? This will apply the same tags and snippets to any new PS entries that match the filters.')) {
        // Redirect to the same page with re_execute parameter
        const currentUrl = new URL(window.location);
        currentUrl.searchParams.set('re_execute', commandId);
        window.location.href = currentUrl.toString();
    }
}
