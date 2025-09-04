// Business Customers Management JavaScript Functions
document.addEventListener('DOMContentLoaded', function() {
    // Get business configuration from data attributes
    const container = document.querySelector('[data-customers-config]');
    if (container) {
        const businessId = container.dataset.businessId;
        window.customersConfig = { businessId };
    }
    
    // Add event listeners for customer actions
    const viewCustomerButtons = document.querySelectorAll('[data-action="view-customer"]');
    const messageCustomerButtons = document.querySelectorAll('[data-action="message-customer"]');
    
    viewCustomerButtons.forEach(button => {
        button.addEventListener('click', function() {
            const customerId = this.dataset.customerId;
            viewCustomer(customerId);
        });
    });
    
    messageCustomerButtons.forEach(button => {
        button.addEventListener('click', function() {
            const customerId = this.dataset.customerId;
            messageCustomer(customerId);
        });
    });
    
    // Initialize charts if available
    initializeCustomerCharts();
    
    // Replace feather icons
    if (typeof feather !== 'undefined') {
        feather.replace();
    }
});

function viewCustomer(customerId) {
    // Open customer profile in modal or redirect to customer page
    window.location.href = `/business/dashboard/customers/${customerId}/`;
}

function messageCustomer(customerId) {
    // Open messaging interface
    window.location.href = `/business/dashboard/messages/new/?customer=${customerId}`;
}

function exportCustomers() {
    if (!window.customersConfig) return;
    
    const { businessId } = window.customersConfig;
    const url = `/business/dashboard/customers/export/?business=${businessId}`;
    window.open(url);
}

function filterCustomers(segment) {
    const customerRows = document.querySelectorAll('.customer-row');
    const filterButtons = document.querySelectorAll('.filter-button');
    
    // Update filter button states
    filterButtons.forEach(button => {
        button.classList.remove('bg-blue-100', 'text-blue-700');
        button.classList.add('bg-gray-100', 'text-gray-600');
    });
    
    const activeButton = document.querySelector(`[data-segment="${segment}"]`);
    if (activeButton) {
        activeButton.classList.add('bg-blue-100', 'text-blue-700');
        activeButton.classList.remove('bg-gray-100', 'text-gray-600');
    }
    
    // Filter customer rows
    customerRows.forEach(row => {
        const customerSegment = row.dataset.segment;
        if (segment === 'all' || customerSegment === segment) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

function searchCustomers(query) {
    const customerRows = document.querySelectorAll('.customer-row');
    const searchTerm = query.toLowerCase();
    
    customerRows.forEach(row => {
        const customerName = row.querySelector('.customer-name')?.textContent.toLowerCase() || '';
        const customerEmail = row.querySelector('.customer-email')?.textContent.toLowerCase() || '';
        
        if (customerName.includes(searchTerm) || customerEmail.includes(searchTerm)) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

function initializeCustomerCharts() {
    // Initialize acquisition chart if canvas exists
    const acquisitionCanvas = document.getElementById('acquisitionChart');
    if (acquisitionCanvas && typeof Chart !== 'undefined') {
        const ctx = acquisitionCanvas.getContext('2d');
        
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
                datasets: [{
                    label: 'New Customers',
                    data: [12, 19, 15, 25, 22, 30],
                    borderColor: 'rgb(59, 130, 246)',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    tension: 0.4,
                    fill: true
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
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
                }
            }
        });
    }
    
    // Initialize engagement chart if canvas exists
    const engagementCanvas = document.getElementById('engagementChart');
    if (engagementCanvas && typeof Chart !== 'undefined') {
        const ctx = engagementCanvas.getContext('2d');
        
        new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['High Engagement', 'Medium Engagement', 'Low Engagement'],
                datasets: [{
                    data: [45, 35, 20],
                    backgroundColor: [
                        'rgb(34, 197, 94)',
                        'rgb(245, 158, 11)',
                        'rgb(239, 68, 68)'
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
}

function sortCustomersBy(column) {
    const table = document.querySelector('.customers-table');
    if (!table) return;
    
    const tbody = table.querySelector('tbody');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    
    rows.sort((a, b) => {
        let aVal, bVal;
        
        switch(column) {
            case 'name':
                aVal = a.querySelector('.customer-name')?.textContent || '';
                bVal = b.querySelector('.customer-name')?.textContent || '';
                return aVal.localeCompare(bVal);
            case 'engagement':
                aVal = parseFloat(a.querySelector('.engagement-score')?.textContent || '0');
                bVal = parseFloat(b.querySelector('.engagement-score')?.textContent || '0');
                return bVal - aVal; // Descending order
            case 'orders':
                aVal = parseInt(a.querySelector('.order-count')?.textContent || '0');
                bVal = parseInt(b.querySelector('.order-count')?.textContent || '0');
                return bVal - aVal; // Descending order
            default:
                return 0;
        }
    });
    
    rows.forEach(row => tbody.appendChild(row));
}
