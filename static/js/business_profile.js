// Business Profile JavaScript Functions
document.addEventListener('DOMContentLoaded', function() {
    // Get configuration from data attributes
    const pageConfig = document.getElementById('page-config');
    const businessDataElement = document.getElementById('business-data');
    
    if (!pageConfig || !businessDataElement) {
        console.error('Business profile configuration not found');
        return;
    }
    
    const config = {
        userAuthenticated: pageConfig.dataset.userAuthenticated === 'true',
        businessData: JSON.parse(businessDataElement.textContent),
        csrfToken: pageConfig.dataset.csrfToken,
        loginUrl: pageConfig.dataset.loginUrl
    };
    
    // Initialize business profile functions
    window.businessProfileInit(config);
});

window.businessProfileInit = function(config) {
    const { userAuthenticated, businessData, csrfToken, loginUrl } = config;

    // Follow business functionality
    const followBtn = document.getElementById('followBtn');
    if (followBtn) {
        followBtn.addEventListener('click', function() {
            const businessId = this.dataset.businessId;
            followBusiness(businessId);
        });
    }

    // Share business functionality
    const shareBtn = document.querySelector('.share-business-btn');
    if (shareBtn) {
        shareBtn.addEventListener('click', shareBusiness);
    }

    // Write review functionality
    const writeReviewBtn = document.querySelector('.write-review-btn');
    if (writeReviewBtn) {
        writeReviewBtn.addEventListener('click', writeReview);
    }

    // Post card click handlers
    const postCards = document.querySelectorAll('.content-card[data-post-id]');
    postCards.forEach(card => {
        card.addEventListener('click', function() {
            const postId = this.dataset.postId;
            openPost(postId);
        });
    });

    // Post like button handlers
    const likeButtons = document.querySelectorAll('.like-post-btn[data-post-id]');
    likeButtons.forEach(button => {
        button.addEventListener('click', function(event) {
            event.stopPropagation(); // Prevent triggering the post card click
            const postId = this.dataset.postId;
            likePost(postId, event);
        });
    });

    // Reel thumbnail click handlers
    const reelThumbnails = document.querySelectorAll('.reel-thumbnail[data-reel-id]');
    reelThumbnails.forEach(thumbnail => {
        thumbnail.addEventListener('click', function() {
            const reelId = this.dataset.reelId;
            openReel(reelId);
        });
    });

    function followBusiness(businessId) {
        if (userAuthenticated) {
            fetch('/api/business/follow/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken,
                },
                body: JSON.stringify({
                    'business_id': businessId
                })
            })
            .then(response => response.json())
            .then(data => {
                const followBtn = document.getElementById('followBtn');
                const followText = document.getElementById('followText');
                const icon = followBtn.querySelector('i');
                
                if (data.following) {
                    followBtn.classList.remove('bg-purple-600', 'hover:bg-purple-700');
                    followBtn.classList.add('bg-gray-600', 'hover:bg-gray-700');
                    followText.textContent = 'Following';
                    icon.setAttribute('data-feather', 'user-check');
                } else {
                    followBtn.classList.remove('bg-gray-600', 'hover:bg-gray-700');
                    followBtn.classList.add('bg-purple-600', 'hover:bg-purple-700');
                    followText.textContent = 'Follow';
                    icon.setAttribute('data-feather', 'user-plus');
                }
                
                feather.replace();
            })
            .catch(error => {
                console.error('Error:', error);
                alert('Something went wrong. Please try again.');
            });
        } else {
            window.location.href = loginUrl;
        }
    }

    function likePost(postId, event) {
        if (userAuthenticated) {
            // Implement post like functionality
            console.log('Like post:', postId);
            // TODO: Add actual API call for liking posts
        } else {
            window.location.href = loginUrl;
        }
    }

    function openPost(postId) {
        // Navigate to post detail page
        window.location.href = `/posts/${postId}/`;
    }

    function openReel(reelId) {
        // Navigate to reel player
        window.location.href = `/reels/${reelId}/`;
    }

    function shareBusiness() {
        if (navigator.share) {
            navigator.share({
                title: businessData.name,
                text: businessData.tagline,
                url: window.location.href,
            });
        } else {
            // Fallback: Copy to clipboard
            navigator.clipboard.writeText(window.location.href).then(() => {
                alert('Business link copied to clipboard!');
            });
        }
    }

    function writeReview() {
        if (userAuthenticated) {
            // Open review modal or navigate to review page
            alert('Review functionality coming soon!');
        } else {
            window.location.href = loginUrl;
        }
    }

    // Initialize feather icons
    feather.replace();
};
