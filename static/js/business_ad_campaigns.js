// Business Ad Campaigns Management JavaScript Functions
document.addEventListener('DOMContentLoaded', function() {
    // Get campaign configuration from data attributes
    const container = document.querySelector('[data-campaigns-config]');
    if (container) {
        const hasPerformanceData = container.dataset.hasPerformanceData === 'true';
        const hasCampaignTypesData = container.dataset.hasCampaignTypesData === 'true';
        const businessId = container.dataset.businessId;
        
        // Store data globally for use in other functions
        window.campaignsConfig = { businessId };
        
        // Initialize charts if data is available
        if (hasPerformanceData) {
            initializePerformanceChart();
        }
        
        if (hasCampaignTypesData) {
            initializeCampaignTypesChart();
        }
    }
    
    // Add event listeners for campaign actions
    const pauseCampaignButtons = document.querySelectorAll('[data-action="pause-campaign"]');
    const resumeCampaignButtons = document.querySelectorAll('[data-action="resume-campaign"]');
    const editCampaignButtons = document.querySelectorAll('[data-action="edit-campaign"]');
    const deleteCampaignButtons = document.querySelectorAll('[data-action="delete-campaign"]');
    
    pauseCampaignButtons.forEach(button => {
        button.addEventListener('click', function() {
            const campaignId = this.dataset.campaignId;
            pauseCampaign(campaignId);
        });
    });
    
    resumeCampaignButtons.forEach(button => {
        button.addEventListener('click', function() {
            const campaignId = this.dataset.campaignId;
            resumeCampaign(campaignId);
        });
    });
    
    editCampaignButtons.forEach(button => {
        button.addEventListener('click', function() {
            const campaignId = this.dataset.campaignId;
            editCampaign(campaignId);
        });
    });
    
    deleteCampaignButtons.forEach(button => {
        button.addEventListener('click', function() {
            const campaignId = this.dataset.campaignId;
            deleteCampaign(campaignId);
        });
    });
    
    // Replace feather icons
    if (typeof feather !== 'undefined') {
        feather.replace();
    }
});

function initializePerformanceChart() {
    const performanceCanvas = document.getElementById('performanceChart');
    if (!performanceCanvas || typeof Chart === 'undefined') return;
    
    const ctx = performanceCanvas.getContext('2d');
    
    // Default data (in production, this would come from the server)
    const defaultData = {
        labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        clicks: [120, 190, 300, 500, 200, 300, 450],
        impressions: [1200, 1900, 3000, 5000, 2000, 3000, 4500]
    };
    
    new Chart(ctx, {
        type: 'line',
        data: {
            labels: defaultData.labels,
            datasets: [{
                label: 'Clicks',
                data: defaultData.clicks,
                borderColor: 'rgb(59, 130, 246)',
                backgroundColor: 'rgba(59, 130, 246, 0.1)',
                tension: 0.4
            }, {
                label: 'Impressions',
                data: defaultData.impressions,
                borderColor: 'rgb(16, 185, 129)',
                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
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

function initializeCampaignTypesChart() {
    const typesCanvas = document.getElementById('campaignTypesChart');
    if (!typesCanvas || typeof Chart === 'undefined') return;
    
    const ctx = typesCanvas.getContext('2d');
    
    // Default data (in production, this would come from the server)
    const defaultData = {
        labels: ['Awareness', 'Conversion', 'Retargeting', 'Engagement'],
        data: [35, 25, 20, 20]
    };
    
    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: defaultData.labels,
            datasets: [{
                data: defaultData.data,
                backgroundColor: [
                    'rgb(59, 130, 246)',
                    'rgb(16, 185, 129)',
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

function pauseCampaign(campaignId) {
    if (confirm('Are you sure you want to pause this campaign?')) {
        updateCampaignStatus(campaignId, 'paused');
    }
}

function resumeCampaign(campaignId) {
    updateCampaignStatus(campaignId, 'active');
}

function editCampaign(campaignId) {
    // Redirect to edit campaign page
    window.location.href = `/business/dashboard/campaigns/${campaignId}/edit/`;
}

function deleteCampaign(campaignId) {
    if (confirm('Are you sure you want to delete this campaign? This action cannot be undone.')) {
        fetch(`/business/dashboard/campaigns/${campaignId}/delete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'Content-Type': 'application/json',
            }
        })
        .then(response => {
            if (response.ok) {
                location.reload();
            } else {
                alert('Error deleting campaign. Please try again.');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error deleting campaign. Please try again.');
        });
    }
}

function updateCampaignStatus(campaignId, status) {
    fetch(`/business/dashboard/campaigns/${campaignId}/status/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': getCsrfToken(),
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ status: status })
    })
    .then(response => {
        if (response.ok) {
            location.reload();
        } else {
            alert('Error updating campaign status. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error updating campaign status. Please try again.');
    });
}

function createCampaign() {
    // Redirect to create campaign page
    window.location.href = '/business/dashboard/campaigns/create/';
}

function filterCampaigns(status) {
    const campaignRows = document.querySelectorAll('.campaign-row');
    const filterButtons = document.querySelectorAll('.filter-button');
    
    // Update filter button states
    filterButtons.forEach(button => {
        button.classList.remove('bg-blue-100', 'text-blue-700');
        button.classList.add('bg-gray-100', 'text-gray-600');
    });
    
    const activeButton = document.querySelector(`[data-status="${status}"]`);
    if (activeButton) {
        activeButton.classList.add('bg-blue-100', 'text-blue-700');
        activeButton.classList.remove('bg-gray-100', 'text-gray-600');
    }
    
    // Filter campaign rows
    campaignRows.forEach(row => {
        const campaignStatus = row.dataset.status;
        if (status === 'all' || campaignStatus === status) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

function exportCampaigns() {
    if (!window.campaignsConfig) return;
    
    const { businessId } = window.campaignsConfig;
    const url = `/business/dashboard/campaigns/export/?business=${businessId}`;
    window.open(url);
}

function duplicateCampaign(campaignId) {
    if (confirm('Are you sure you want to duplicate this campaign?')) {
        fetch(`/business/dashboard/campaigns/${campaignId}/duplicate/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'Content-Type': 'application/json',
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                location.reload();
            } else {
                alert('Error duplicating campaign: ' + data.error);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error duplicating campaign. Please try again.');
        });
    }
}

function getCsrfToken() {
    const cookieValue = document.cookie
        .split('; ')
        .find(row => row.startsWith('csrftoken='))
        ?.split('=')[1];
    return cookieValue || '';
}
