// Dynamic Progress Bar Width Handler
// Handles width styling for progress bars with Django template data attributes

document.addEventListener('DOMContentLoaded', function() {
    // Handle progress bars with data-width attributes
    const progressBars = document.querySelectorAll('[data-width]');
    
    progressBars.forEach(function(bar) {
        const width = bar.getAttribute('data-width');
        if (width !== null && width !== '') {
            // Set width percentage
            bar.style.width = width + '%';
            
            // Add smooth transition if not already present
            if (!bar.style.transition) {
                bar.style.transition = 'width 0.5s ease-in-out';
            }
        }
    });
    
    // Handle engagement indicators specifically
    const engagementIndicators = document.querySelectorAll('.engagement-indicator[data-width]');
    engagementIndicators.forEach(function(indicator) {
        const engagement = parseInt(indicator.getAttribute('data-width'));
        if (!isNaN(engagement)) {
            indicator.style.width = engagement + '%';
            
            // Add color based on engagement level
            indicator.classList.remove('bg-green-500', 'bg-yellow-500', 'bg-red-500');
            if (engagement >= 80) {
                indicator.classList.add('bg-green-500');
            } else if (engagement >= 50) {
                indicator.classList.add('bg-yellow-500');
            } else {
                indicator.classList.add('bg-red-500');
            }
        }
    });
    
    // Handle profile progress bars
    const profileProgress = document.querySelectorAll('.profile-progress[data-width]');
    profileProgress.forEach(function(progress) {
        const completeness = parseInt(progress.getAttribute('data-width'));
        if (!isNaN(completeness)) {
            progress.style.width = completeness + '%';
        }
    });
    
    // Handle metric gradients
    const metricGradients = document.querySelectorAll('.metric-gradient[data-width]');
    metricGradients.forEach(function(metric) {
        const value = parseInt(metric.getAttribute('data-width'));
        if (!isNaN(value)) {
            metric.style.width = value + '%';
        }
    });
});
