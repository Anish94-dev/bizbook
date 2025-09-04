// Business Content Management JavaScript Functions
document.addEventListener('DOMContentLoaded', function() {
    // Tab functionality
    const tabButtons = document.querySelectorAll('.tab-button');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabButtons.forEach(button => {
        button.addEventListener('click', function() {
            const tab = this.dataset.tab;
            
            // Update button states
            tabButtons.forEach(btn => {
                btn.classList.remove('border-purple-500', 'text-purple-600');
                btn.classList.add('border-transparent', 'text-gray-500');
            });
            this.classList.add('border-purple-500', 'text-purple-600');
            this.classList.remove('border-transparent', 'text-gray-500');
            
            // Update content visibility
            tabContents.forEach(content => {
                content.classList.add('hidden');
            });
            const targetContent = document.getElementById(tab + '-tab');
            if (targetContent) {
                targetContent.classList.remove('hidden');
            }
        });
    });
    
    // Replace feather icons
    if (typeof feather !== 'undefined') {
        feather.replace();
    }
    
    // Calculate totals for stats
    calculateContentStats();
    
    // Add event listeners for post actions
    const editPostButtons = document.querySelectorAll('[data-action="edit-post"]');
    const deletePostButtons = document.querySelectorAll('[data-action="delete-post"]');
    const editReelButtons = document.querySelectorAll('[data-action="edit-reel"]');
    const deleteReelButtons = document.querySelectorAll('[data-action="delete-reel"]');
    
    editPostButtons.forEach(button => {
        button.addEventListener('click', function() {
            const postId = this.dataset.postId;
            editPost(postId);
        });
    });
    
    deletePostButtons.forEach(button => {
        button.addEventListener('click', function() {
            const postId = this.dataset.postId;
            deletePost(postId);
        });
    });
    
    editReelButtons.forEach(button => {
        button.addEventListener('click', function() {
            const reelId = this.dataset.reelId;
            editReel(reelId);
        });
    });
    
    deleteReelButtons.forEach(button => {
        button.addEventListener('click', function() {
            const reelId = this.dataset.reelId;
            deleteReel(reelId);
        });
    });
});

function editPost(postId) {
    // Redirect to edit post page or open modal
    window.location.href = `/business/dashboard/content/posts/${postId}/edit/`;
}

function deletePost(postId) {
    if (confirm('Are you sure you want to delete this post? This action cannot be undone.')) {
        // Send DELETE request
        fetch(`/business/dashboard/content/posts/${postId}/delete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'Content-Type': 'application/json',
            }
        })
        .then(response => {
            if (response.ok) {
                // Remove post from DOM or reload page
                location.reload();
            } else {
                alert('Error deleting post. Please try again.');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error deleting post. Please try again.');
        });
    }
}

function editReel(reelId) {
    // Redirect to edit reel page or open modal
    window.location.href = `/business/dashboard/content/reels/${reelId}/edit/`;
}

function deleteReel(reelId) {
    if (confirm('Are you sure you want to delete this reel? This action cannot be undone.')) {
        // Send DELETE request
        fetch(`/business/dashboard/content/reels/${reelId}/delete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'Content-Type': 'application/json',
            }
        })
        .then(response => {
            if (response.ok) {
                // Remove reel from DOM or reload page
                location.reload();
            } else {
                alert('Error deleting reel. Please try again.');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error deleting reel. Please try again.');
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

function filterContent(type) {
    const allSections = document.querySelectorAll('.content-section');
    const allTabs = document.querySelectorAll('.content-tab');
    
    // Hide all sections
    allSections.forEach(section => {
        section.style.display = 'none';
    });
    
    // Remove active class from all tabs
    allTabs.forEach(tab => {
        tab.classList.remove('border-blue-500', 'text-blue-600');
        tab.classList.add('border-transparent', 'text-gray-500');
    });
    
    // Show selected section
    const targetSection = document.getElementById(`${type}-section`);
    if (targetSection) {
        targetSection.style.display = 'block';
    }
    
    // Add active class to clicked tab
    const activeTab = document.querySelector(`[data-tab="${type}"]`);
    if (activeTab) {
        activeTab.classList.add('border-blue-500', 'text-blue-600');
        activeTab.classList.remove('border-transparent', 'text-gray-500');
    }
}

function calculateContentStats() {
    // This would be populated by AJAX call or server-side calculation
    // For now, we'll leave it as is
}
