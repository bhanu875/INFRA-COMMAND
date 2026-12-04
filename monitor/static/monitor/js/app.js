/**
 * Infra Command - Core Client Helpers
 */

window.InfraApp = (function () {
    // CSRF Token reader
    function getCsrfToken() {
        const name = 'csrftoken';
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

    // Number formatter for Indian currency / Crores
    function formatCr(amount) {
        const val = parseFloat(amount) || 0;
        return '₹' + val.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' Cr';
    }

    // Percentage formatter
    function formatPct(pct) {
        const val = parseFloat(pct) || 0;
        return val.toFixed(1) + '%';
    }

    return {
        getCsrfToken: getCsrfToken,
        formatCr: formatCr,
        formatPct: formatPct,
    };
})();
