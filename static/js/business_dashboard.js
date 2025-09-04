// Business Dashboard JavaScript Functions - Professional Implementation
document.addEventListener('DOMContentLoaded', function() {
    feather.replace();
    
    // Get configuration from data attributes on main container
    const container = document.querySelector('[data-has-business]');
    if (container) {
        const hasBusiness = container.dataset.hasBusiness === 'true';
        const hasStats = container.dataset.hasStats === 'true';
        const switchUrl = container.dataset.switchUrl;
        
        // Store configuration globally
        window.dashboardConfig = {
            hasBusiness,
            hasStats,
            switchUrl,
            csrfToken: document.querySelector('[name=csrfmiddlewaretoken]')?.value
        };
        
        // Initialize dashboard features
        if (hasBusiness) {
            initializeRealTimeChart();
            initializeStatCards();
            initializeQuickActions();
            loadRealTimeNotifications();
            initializeProgressBars();
            startAutoRefresh();
        }
    }
});

// Real-time chart with database data
function initializeRealTimeChart() {
    const ctx = document.getElementById('performanceChart');
    if (!ctx) return;
    
    // Fetch real chart data from backend
    fetch('/api/business/dashboard/weekly-stats/', {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': window.dashboardConfig.csrfToken || ''
        }
    })
    .then(response => response.json())
    .then(data => {
        createChart(ctx, data);
    })
    .catch(error => {
        console.log('Loading sample data for chart');
        createChart(ctx, getSampleChartData());
    });
}

function createChart(ctx, data) {
    const chartCtx = ctx.getContext('2d');
    
    window.performanceChart = new Chart(chartCtx, {
        type: 'line',
        data: {
            labels: data.labels || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
            datasets: [{
                label: 'Posts',
                data: data.posts || [2, 5, 3, 8, 6, 9, 4],
                borderColor: '#8B5CF6',
                backgroundColor: 'rgba(139, 92, 246, 0.1)',
                fill: true,
                tension: 0.4
            }, {
                label: 'Likes',
                data: data.likes || [15, 42, 28, 67, 45, 89, 32],
                borderColor: '#3B82F6',
                backgroundColor: 'rgba(59, 130, 246, 0.1)',
                fill: true,
                tension: 0.4,
                hidden: true
            }, {
                label: 'Comments',
                data: data.comments || [5, 12, 8, 23, 15, 31, 18],
                borderColor: '#10B981',
                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                fill: true,
                tension: 0.4,
                hidden: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    mode: 'index',
                    intersect: false,
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    titleColor: '#fff',
                    bodyColor: '#fff',
                    borderColor: '#8B5CF6',
                    borderWidth: 1,
                    callbacks: {
                        title: function(context) {
                            return 'Day: ' + context[0].label;
                        },
                        label: function(context) {
                            return context.dataset.label + ': ' + context.parsed.y;
                        }
                    }
                }
            },
            interaction: {
                mode: 'nearest',
                axis: 'x',
                intersect: false
            },
            scales: {
                x: {
                    display: true,
                    grid: {
                        display: false
                    },
                    title: {
                        display: true,
                        text: 'Days of the Week'
                    }
                },
                y: {
                    display: true,
                    grid: {
                        color: 'rgba(0, 0, 0, 0.1)'
                    },
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Count'
                    }
                }
            },
            elements: {
                point: {
                    radius: 4,
                    hoverRadius: 6
                }
            },
            animation: {
                duration: 1000,
                easing: 'easeInOutQuart'
            }
        }
    });
    
    initializeChartFilters();
}

function getSampleChartData() {
    return {
        labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        posts: [2, 5, 3, 8, 6, 9, 4],
        likes: [15, 42, 28, 67, 45, 89, 32],
        comments: [5, 12, 8, 23, 15, 31, 18]
    };
}

// Professional stat cards with real-time updates
function initializeStatCards() {
    const statCards = document.querySelectorAll('.stat-card');
    
    statCards.forEach(card => {
        // Add professional hover effects
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-8px) scale(1.02)';
            this.style.boxShadow = '0 20px 40px rgba(0, 0, 0, 0.15)';
        });
        
        card.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0) scale(1)';
            this.style.boxShadow = '';
        });
        
        // Add click functionality for detailed view
        card.addEventListener('click', function() {
            const cardType = this.querySelector('.text-sm').textContent.toLowerCase();
            showDetailedStats(cardType);
        });
    });
    
    // Load real-time stats
    loadRealTimeStats();
}

function loadRealTimeStats() {
    fetch('/api/business/dashboard/real-time-stats/', {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': window.dashboardConfig.csrfToken || ''
        }
    })
    .then(response => response.json())
    .then(data => {
        updateStatCards(data);
    })
    .catch(error => {
        console.log('Using existing stats from template');
    });
}

function updateStatCards(stats) {
    // Update followers count
    const followersCard = document.querySelector('[data-stat="followers"]');
    if (followersCard && stats.followers !== undefined) {
        animateNumber(followersCard.querySelector('.text-3xl'), stats.followers);
        followersCard.querySelector('.text-xs').textContent = `+${stats.followers_this_week || 0} this week`;
    }
    
    // Update posts count
    const postsCard = document.querySelector('[data-stat="posts"]');
    if (postsCard && stats.total_posts !== undefined) {
        animateNumber(postsCard.querySelector('.text-3xl'), stats.total_posts);
        postsCard.querySelector('.text-xs').textContent = `+${stats.posts_this_week || 0} this week`;
    }
    
    // Update likes count
    const likesCard = document.querySelector('[data-stat="likes"]');
    if (likesCard && stats.total_likes !== undefined) {
        animateNumber(likesCard.querySelector('.text-3xl'), stats.total_likes);
    }
    
    // Update engagement count
    const engagementCard = document.querySelector('[data-stat="engagement"]');
    if (engagementCard && stats.total_comments !== undefined) {
        animateNumber(engagementCard.querySelector('.text-3xl'), stats.total_comments);
    }
}

function animateNumber(element, targetNumber) {
    const currentNumber = parseInt(element.textContent) || 0;
    const increment = Math.ceil((targetNumber - currentNumber) / 20);
    
    if (currentNumber < targetNumber) {
        element.textContent = currentNumber + increment;
        setTimeout(() => animateNumber(element, targetNumber), 50);
    } else {
        element.textContent = targetNumber;
    }
}

// Progressive enhancement for quick actions
function initializeQuickActions() {
    const quickActions = document.querySelectorAll('.quick-action');
    
    quickActions.forEach(action => {
        action.addEventListener('click', function(e) {
            // Add professional click feedback
            this.style.transform = 'scale(0.95)';
            this.style.transition = 'transform 0.1s ease';
            
            // Track action analytics
            const actionType = this.href?.split('/').pop() || 'unknown';
            trackUserAction(actionType);
            
            setTimeout(() => {
                this.style.transform = '';
            }, 150);
        });
        
        // Add loading state for async actions
        action.addEventListener('click', function(e) {
            if (this.classList.contains('async-action')) {
                e.preventDefault();
                showLoadingState(this);
                // Handle async action
                handleAsyncAction(this);
            }
        });
    });
}

function trackUserAction(actionType) {
    fetch('/api/business/dashboard/track-action/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': window.dashboardConfig.csrfToken || ''
        },
        body: JSON.stringify({
            action: actionType,
            timestamp: new Date().toISOString()
        })
    })
    .catch(error => console.log('Action tracking not available'));
}

// Real-time notifications with WebSocket fallback
function loadRealTimeNotifications() {
    // Try WebSocket first, fallback to polling
    if (window.WebSocket) {
        initializeWebSocketNotifications();
    } else {
        startNotificationPolling();
    }
}

function initializeWebSocketNotifications() {
    const wsScheme = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsPath = wsScheme + '//' + window.location.host + '/ws/notifications/';
    
    try {
        const socket = new WebSocket(wsPath);
        
        socket.onmessage = function(e) {
            const data = JSON.parse(e.data);
            updateNotificationBadge(data.unread_count);
            showNotificationToast(data.message);
        };
        
        socket.onclose = function(e) {
            console.log('WebSocket closed, falling back to polling');
            startNotificationPolling();
        };
    } catch (error) {
        startNotificationPolling();
    }
}

function startNotificationPolling() {
    setInterval(() => {
        fetch('/api/business/notifications/unread/', {
            method: 'GET',
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': window.dashboardConfig.csrfToken || ''
            }
        })
        .then(response => response.json())
        .then(data => {
            updateNotificationBadge(data.count);
        })
        .catch(error => console.log('Notification polling failed'));
    }, 30000); // Poll every 30 seconds
}

function updateNotificationBadge(count) {
    const badge = document.querySelector('.notification-badge');
    if (badge) {
        if (count > 0) {
            badge.textContent = count > 99 ? '99+' : count;
            badge.style.display = 'block';
            badge.classList.add('animate-pulse');
        } else {
            badge.style.display = 'none';
            badge.classList.remove('animate-pulse');
        }
    }
}

// Professional progress bars with smooth animations
function initializeProgressBars() {
    const progressBars = document.querySelectorAll('[data-width]');
    
    progressBars.forEach(bar => {
        const targetWidth = parseInt(bar.getAttribute('data-width'));
        if (!isNaN(targetWidth)) {
            // Start from 0 and animate to target
            bar.style.width = '0%';
            bar.style.transition = 'width 1.5s cubic-bezier(0.4, 0.0, 0.2, 1)';
            
            // Delay animation for staggered effect
            setTimeout(() => {
                bar.style.width = Math.min(targetWidth, 100) + '%';
            }, Math.random() * 500 + 200);
        }
    });
}

// Chart filter functionality
function initializeChartFilters() {
    const filterButtons = document.querySelectorAll('.chart-filter');
    
    filterButtons.forEach(button => {
        button.addEventListener('click', function() {
            filterButtons.forEach(btn => {
                btn.classList.remove('active');
                btn.style.backgroundColor = '';
                btn.style.color = '';
            });
            
            this.classList.add('active');
            this.style.backgroundColor = '#8B5CF6';
            this.style.color = 'white';
            
            updateChart(this.textContent.toLowerCase());
        });
    });
    
    // Set initial active state
    if (filterButtons.length > 0) {
        filterButtons[0].click();
    }
}

function updateChart(type) {
    if (!window.performanceChart) return;
    
    // Hide all datasets first
    window.performanceChart.data.datasets.forEach(dataset => {
        dataset.hidden = true;
    });
    
    // Show selected dataset
    if (type === 'posts') {
        window.performanceChart.data.datasets[0].hidden = false;
    } else if (type === 'likes') {
        window.performanceChart.data.datasets[1].hidden = false;
    } else if (type === 'comments') {
        window.performanceChart.data.datasets[2].hidden = false;
    }
    
    window.performanceChart.update('active');
}

// Auto-refresh dashboard data
function startAutoRefresh() {
    setInterval(() => {
        loadRealTimeStats();
        refreshTopPerformingPosts();
    }, 300000); // Refresh every 5 minutes
}

function refreshTopPerformingPosts() {
    fetch('/api/business/dashboard/top-posts/', {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': window.dashboardConfig.csrfToken || ''
        }
    })
    .then(response => response.json())
    .then(data => {
        updateTopPostsSection(data.posts);
    })
    .catch(error => console.log('Top posts refresh failed'));
}

// Professional utility functions
function showDetailedStats(statType) {
    const modal = createStatsModal(statType);
    document.body.appendChild(modal);
    
    // Load detailed data
    fetch(`/api/business/dashboard/detailed-stats/${statType}/`, {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': window.dashboardConfig.csrfToken || ''
        }
    })
    .then(response => response.json())
    .then(data => {
        populateStatsModal(modal, data);
    })
    .catch(error => {
        modal.querySelector('.modal-content').innerHTML = '<p>Detailed stats coming soon!</p>';
    });
}

function createStatsModal(statType) {
    const modal = document.createElement('div');
    modal.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50';
    modal.innerHTML = `
        <div class="bg-white rounded-lg p-6 max-w-md w-full mx-4">
            <div class="flex justify-between items-center mb-4">
                <h3 class="text-lg font-semibold">${statType.charAt(0).toUpperCase() + statType.slice(1)} Details</h3>
                <button class="close-modal text-gray-500 hover:text-gray-700">
                    <i data-feather="x" class="h-5 w-5"></i>
                </button>
            </div>
            <div class="modal-content">
                <div class="flex justify-center py-4">
                    <div class="animate-spin rounded-full h-8 w-8 border-b-2 border-purple-600"></div>
                </div>
            </div>
        </div>
    `;
    
    // Close modal functionality
    modal.querySelector('.close-modal').addEventListener('click', () => {
        modal.remove();
    });
    
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.remove();
        }
    });
    
    return modal;
}

function showNotificationToast(message) {
    const toast = document.createElement('div');
    toast.className = 'fixed top-4 right-4 bg-white border-l-4 border-purple-600 shadow-lg rounded-lg p-4 z-50 transform translate-x-full';
    toast.innerHTML = `
        <div class="flex items-center">
            <i data-feather="bell" class="h-5 w-5 text-purple-600 mr-3"></i>
            <p class="text-sm text-gray-800">${message}</p>
            <button class="ml-4 text-gray-500 hover:text-gray-700">
                <i data-feather="x" class="h-4 w-4"></i>
            </button>
        </div>
    `;
    
    document.body.appendChild(toast);
    feather.replace();
    
    // Animate in
    setTimeout(() => {
        toast.style.transform = 'translateX(0)';
        toast.style.transition = 'transform 0.3s ease-out';
    }, 100);
    
    // Auto remove
    setTimeout(() => {
        toast.style.transform = 'translateX(full)';
        setTimeout(() => toast.remove(), 300);
    }, 5000);
    
    // Manual close
    toast.querySelector('button').addEventListener('click', () => {
        toast.remove();
    });
}

// Legacy functions for compatibility
function switchBusiness(businessId) {
    if (businessId && window.dashboardConfig.switchUrl) {
        showLoadingOverlay();
        window.location.href = window.dashboardConfig.switchUrl.replace('0', businessId);
    }
}

function learnMore() {
    const features = [
        'Create and manage business posts',
        'Track engagement analytics',
        'Connect with customers',
        'Grow your online presence',
        'Monitor performance metrics',
        'Receive real-time notifications'
    ];
    
    const modal = document.createElement('div');
    modal.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50';
    modal.innerHTML = `
        <div class="bg-white rounded-lg p-6 max-w-lg w-full mx-4">
            <h3 class="text-xl font-bold mb-4">BizBook Features</h3>
            <ul class="space-y-2 mb-6">
                ${features.map(feature => `<li class="flex items-center"><i data-feather="check" class="h-4 w-4 text-green-600 mr-2"></i>${feature}</li>`).join('')}
            </ul>
            <button class="w-full bg-purple-600 text-white py-2 rounded-lg hover:bg-purple-700">Get Started</button>
        </div>
    `;
    
    document.body.appendChild(modal);
    feather.replace();
    
    modal.addEventListener('click', (e) => {
        if (e.target === modal || e.target.tagName === 'BUTTON') {
            modal.remove();
        }
    });
}

function showLoadingOverlay() {
    const overlay = document.createElement('div');
    overlay.className = 'fixed inset-0 bg-white bg-opacity-75 flex items-center justify-center z-50';
    overlay.innerHTML = `
        <div class="text-center">
            <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-purple-600 mx-auto mb-4"></div>
            <p class="text-gray-600">Loading...</p>
        </div>
    `;
    document.body.appendChild(overlay);
}
