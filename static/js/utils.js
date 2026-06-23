// Utility functions for Edge AI Quantization Explorer

// Format numbers for display
function formatNumber(num, decimals = 2) {
    return Number(num).toFixed(decimals);
}

// Format bytes to human-readable
function formatBytes(bytes) {
    const sizes = ['B', 'KB', 'MB', 'GB'];
    if (bytes === 0) return '0 B';
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    return (bytes / Math.pow(1024, i)).toFixed(2) + ' ' + sizes[i];
}

// Show toast notification
function showToast(message, type = 'info') {
    const toastHtml = `
        <div class="toast align-items-center text-white bg-${type}" role="alert">
            <div class="d-flex">
                <div class="toast-body">${message}</div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        </div>
    `;
    // Implementation would require toast container in HTML
    console.log(`[${type.toUpperCase()}] ${message}`);
}

// Async fetch with error handling
async function fetchAPI(url, options = {}) {
    try {
        const response = await fetch(url, options);
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || 'API request failed');
        }
        return data;
    } catch (error) {
        console.error('API Error:', error);
        showToast(error.message, 'danger');
        throw error;
    }
}

// Poll for status updates
function pollStatus(url, interval, callback, stopCondition) {
    const intervalId = setInterval(async () => {
        try {
            const data = await fetchAPI(url);
            callback(data);
            if (stopCondition(data)) {
                clearInterval(intervalId);
            }
        } catch (error) {
            clearInterval(intervalId);
        }
    }, interval);
    return intervalId;
}

// Export for use in templates
window.EdgeAIUtils = {
    formatNumber,
    formatBytes,
    showToast,
    fetchAPI,
    pollStatus
};
