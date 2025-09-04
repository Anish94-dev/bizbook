// Business Analytics JavaScript Functions
document.addEventListener('DOMContentLoaded', function() {
    // Get analytics configuration from data attributes
    const container = document.querySelector('[data-analytics-config]');
    if (!container) return;
    
    const hasViewsData = container.dataset.hasViewsData === 'true';
    const hasEngagementData = container.dataset.hasEngagementData === 'true';
    const businessId = container.dataset.businessId;
    const period = container.dataset.period;
    const exportUrl = container.dataset.exportUrl;
    
    // Store data globally for use in other functions
    window.analyticsConfig = {
        businessId: businessId,
        period: period,
        exportUrl: exportUrl
    };
    
    // Initialize charts if data is available
    if (hasViewsData) {
        initializeViewsChart();
    }
    
    if (hasEngagementData) {
        initializeEngagementChart();
    }
});

function initializeViewsChart() {
    const viewsCtx = document.getElementById('viewsChart');
    if (!viewsCtx) return;
    
    // Default data (in production, this would come from the server via data attributes)
    const defaultViewsData = {
        labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        data: [120, 190, 300, 500, 200, 300, 450]
    };
    
    new Chart(viewsCtx.getContext('2d'), {
        type: 'line',
        data: {
            labels: defaultViewsData.labels,
            datasets: [{
                label: 'Views',
                data: defaultViewsData.data,
                borderColor: 'rgb(59, 130, 246)',
                backgroundColor: 'rgba(59, 130, 246, 0.1)',
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)'
                    }
                },
                x: {
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)'
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                }
            }
        }
    });
}

function initializeEngagementChart() {
    const engagementCtx = document.getElementById('engagementChart');
    if (!engagementCtx) return;
    
    // Default data (in production, this would come from the server via data attributes)
    const defaultEngagementData = {
        labels: ['Likes', 'Comments', 'Shares', 'Saves'],
        data: [65, 25, 15, 10]
    };
    
    new Chart(engagementCtx.getContext('2d'), {
        type: 'doughnut',
        data: {
            labels: defaultEngagementData.labels,
            datasets: [{
                data: defaultEngagementData.data,
                backgroundColor: [
                    'rgb(239, 68, 68)',
                    'rgb(245, 158, 11)',
                    'rgb(34, 197, 94)',
                    'rgb(147, 51, 234)'
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                }
            }
        }
    });
}

function updatePeriod(period) {
    const url = new URL(window.location);
    url.searchParams.set('period', period);
    window.location.href = url.toString();
}

function exportData() {
    if (!window.analyticsConfig) return;
    
    const { businessId, period, exportUrl } = window.analyticsConfig;
    const url = `${exportUrl}?period=${period}`.replace('0', businessId);
    window.open(url);
}

function sortTable(column) {
    // Simple sorting functionality
    const table = document.getElementById('performanceTable');
    if (!table) return;
    
    const tbody = table.querySelector('tbody');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    
    rows.sort((a, b) => {
        let aVal, bVal;
        
        switch(column) {
            case 'date':
                aVal = new Date(a.cells[1].textContent);
                bVal = new Date(b.cells[1].textContent);
                break;
            case 'views':
                aVal = parseInt(a.cells[2].textContent);
                bVal = parseInt(b.cells[2].textContent);
                break;
            case 'engagement':
                aVal = parseFloat(a.cells[5].textContent);
                bVal = parseFloat(b.cells[5].textContent);
                break;
            default:
                return 0;
        }
        
        return column === 'date' ? bVal - aVal : bVal - aVal; // Descending order
    });
    
    rows.forEach(row => tbody.appendChild(row));
}
