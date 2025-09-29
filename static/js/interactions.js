// BIZBOOK Social Interactions - Fixed Implementation
// Handles like, comment, share, and save functionality

class BizBookInteractions {
    constructor() {
        this.csrfToken = this.getCSRFToken();
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.setupAnimations();
    }

    getCSRFToken() {
        const token = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
        if (!token) {
            const cookie = document.cookie.match(/csrftoken=([^;]+)/);
            return cookie ? cookie[1] : '';
        }
        return token;
    }

    setupEventListeners() {
        // Like buttons
        document.addEventListener('click', (e) => {
            const likeBtn = e.target.closest('[data-like]');
            if (likeBtn) {
                e.preventDefault();
                this.handleLike(likeBtn);
            }

            // Comment toggle
            const commentBtn = e.target.closest('[data-comments-toggle]');
            if (commentBtn) {
                e.preventDefault();
                this.toggleComments(commentBtn);
            }

            // Share buttons
            const shareBtn = e.target.closest('[data-share]');
            if (shareBtn) {
                e.preventDefault();
                this.handleShare(shareBtn);
            }

            // Save/Bookmark buttons
            const saveBtn = e.target.closest('[data-save]');
            if (saveBtn) {
                e.preventDefault();
                this.handleSave(saveBtn);
            }
        });

        // Comment form submissions
        document.addEventListener('submit', (e) => {
            if (e.target.matches('[data-comment-form]')) {
                e.preventDefault();
                this.submitComment(e.target);
            }
        });
    }

    async handleLike(button) {
        if (button.dataset.loading) return;
        
        const contentType = button.dataset.type;
        const contentId = button.dataset.id;
        const countElement = button.querySelector('[data-like-count]');
        const icon = button.querySelector('i, svg');
        
        // Optimistic UI update
        button.dataset.loading = 'true';
        const isLiked = button.classList.contains('liked');
        const currentCount = parseInt(countElement.textContent) || 0;
        
        // Animate like
        this.animateLike(button, !isLiked);
        
        try {
            const response = await fetch('/interactions/like/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId
                })
            });

            const data = await response.json();
            
            if (data.success) {
                // Update UI with server response
                countElement.textContent = data.likes_count;
                
                if (data.is_liked) {
                    button.classList.add('liked');
                    icon.style.color = '#ef4444';
                    icon.style.fill = 'currentColor';
                } else {
                    button.classList.remove('liked');
                    icon.style.color = '';
                    icon.style.fill = 'none';
                }
            } else {
                // Revert optimistic update
                this.revertLike(button, isLiked, currentCount);
                this.showNotification('Failed to like post', 'error');
            }
        } catch (error) {
            console.error('Like error:', error);
            this.revertLike(button, isLiked, currentCount);
            this.showNotification('Network error', 'error');
        } finally {
            delete button.dataset.loading;
        }
    }

    animateLike(button, isLiking) {
        const icon = button.querySelector('i, svg');
        
        if (isLiking) {
            // Heart animation
            icon.classList.add('animate-bounce');
            setTimeout(() => icon.classList.remove('animate-bounce'), 600);
            
            // Create floating hearts
            this.createFloatingHearts(button);
        }
    }

    createFloatingHearts(button) {
        for (let i = 0; i < 3; i++) {
            const heart = document.createElement('div');
            heart.innerHTML = '❤️';
            heart.className = 'floating-heart';
            heart.style.cssText = `
                position: absolute;
                pointer-events: none;
                font-size: 12px;
                animation: floatUp 1s ease-out forwards;
                left: ${Math.random() * 20 - 10}px;
                animation-delay: ${i * 0.1}s;
            `;
            
            button.style.position = 'relative';
            button.appendChild(heart);
            
            setTimeout(() => heart.remove(), 1000);
        }
    }

    toggleComments(button) {
        const contentType = button.dataset.type;
        const contentId = button.dataset.id;
        const commentsSection = document.querySelector(`[data-comments="${contentType}-${contentId}"]`);
        
        if (!commentsSection) {
            this.createCommentsSection(contentType, contentId, button);
        } else {
            commentsSection.classList.toggle('hidden');
        }
    }

    createCommentsSection(contentType, contentId, toggleButton) {
        const postCard = toggleButton.closest('[data-item-id]');
        
        const commentsHTML = `
            <div class="comments-section border-t bg-gray-50 p-4" data-comments="${contentType}-${contentId}">
                <div class="comments-list space-y-3 mb-4" data-comments-list>
                    <div class="text-center text-gray-500 text-sm">Loading comments...</div>
                </div>
                <form class="comment-form flex space-x-3" data-comment-form data-type="${contentType}" data-id="${contentId}">
                    <img src="${this.getCurrentUserAvatar()}" class="w-8 h-8 rounded-full">
                    <div class="flex-1">
                        <textarea name="comment" rows="1" placeholder="Write a comment..." 
                                class="w-full p-2 border rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
                                required></textarea>
                        <button type="submit" class="mt-2 px-4 py-1 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700">
                            Post
                        </button>
                    </div>
                </form>
            </div>
        `;
        
        postCard.insertAdjacentHTML('beforeend', commentsHTML);
        this.loadComments(contentType, contentId);
    }

    async loadComments(contentType, contentId) {
        try {
            const response = await fetch(`/interactions/comments/?type=${contentType}&id=${contentId}`);
            const data = await response.json();
            
            const commentsList = document.querySelector(`[data-comments="${contentType}-${contentId}"] [data-comments-list]`);
            
            if (data.comments && data.comments.length > 0) {
                commentsList.innerHTML = data.comments.map(comment => this.createCommentHTML(comment)).join('');
            } else {
                commentsList.innerHTML = '<div class="text-center text-gray-500 text-sm">No comments yet</div>';
            }
        } catch (error) {
            console.error('Load comments error:', error);
        }
    }

    createCommentHTML(comment) {
        return `
            <div class="comment-item flex space-x-3">
                <img src="${comment.author.avatar || '/static/images/default-avatar.jpg'}" class="w-8 h-8 rounded-full">
                <div class="flex-1">
                    <div class="bg-white rounded-lg p-3">
                        <h4 class="font-semibold text-sm">${comment.author.name}</h4>
                        <p class="text-gray-700 text-sm">${comment.content}</p>
                    </div>
                    <div class="flex items-center space-x-4 mt-1 text-xs text-gray-500">
                        <span>${comment.created_at}</span>
                        <button class="hover:text-blue-600">Like</button>
                        <button class="hover:text-blue-600">Reply</button>
                    </div>
                </div>
            </div>
        `;
    }

    async submitComment(form) {
        const contentType = form.dataset.type;
        const contentId = form.dataset.id;
        const textarea = form.querySelector('textarea');
        const comment = textarea.value.trim();
        
        if (!comment) return;
        
        const submitBtn = form.querySelector('button[type="submit"]');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Posting...';
        
        try {
            const response = await fetch('/interactions/comment/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId,
                    comment: comment
                })
            });
            
            const data = await response.json();
            
            if (data.success) {
                // Add comment to UI
                const commentsList = form.parentElement.querySelector('[data-comments-list]');
                commentsList.insertAdjacentHTML('beforeend', this.createCommentHTML(data.comment));
                
                // Update comment count
                const countElement = document.querySelector(`[data-comments-toggle][data-id="${contentId}"] [data-comment-count]`);
                if (countElement) {
                    countElement.textContent = data.total_comments;
                }
                
                // Reset form
                textarea.value = '';
                this.showNotification('Comment posted!', 'success');
            } else {
                this.showNotification('Failed to post comment', 'error');
            }
        } catch (error) {
            console.error('Comment error:', error);
            this.showNotification('Network error', 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Post';
        }
    }

    async handleShare(button) {
        const contentType = button.dataset.type;
        const contentId = button.dataset.id;
        
        const shareUrl = `${window.location.origin}/content/${contentType}/${contentId}/`;
        
        // Try native sharing first
        if (navigator.share) {
            try {
                await navigator.share({
                    title: 'Check out this post on Bizbook',
                    url: shareUrl
                });
                this.trackShare(contentType, contentId, 'native');
                return;
            } catch (error) {
                if (error.name === 'AbortError') return;
            }
        }
        
        // Fallback to copy to clipboard
        try {
            await navigator.clipboard.writeText(shareUrl);
            this.showNotification('Link copied to clipboard!', 'success');
            this.trackShare(contentType, contentId, 'copy');
        } catch (error) {
            // Final fallback - show share modal
            this.showShareModal(shareUrl, contentType, contentId);
        }
    }

    showShareModal(url, contentType, contentId) {
        const modal = document.createElement('div');
        modal.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50';
        modal.innerHTML = `
            <div class="bg-white rounded-xl p-6 max-w-md w-full mx-4">
                <h3 class="text-lg font-semibold mb-4">Share this post</h3>
                <div class="space-y-3">
                    <button class="share-option w-full p-3 text-left border rounded-lg hover:bg-gray-50" data-platform="copy">
                        <i class="fas fa-link mr-3"></i>Copy Link
                    </button>
                    <button class="share-option w-full p-3 text-left border rounded-lg hover:bg-gray-50" data-platform="facebook">
                        <i class="fab fa-facebook mr-3 text-blue-600"></i>Share on Facebook
                    </button>
                    <button class="share-option w-full p-3 text-left border rounded-lg hover:bg-gray-50" data-platform="twitter">
                        <i class="fab fa-twitter mr-3 text-blue-400"></i>Share on Twitter
                    </button>
                    <button class="share-option w-full p-3 text-left border rounded-lg hover:bg-gray-50" data-platform="linkedin">
                        <i class="fab fa-linkedin mr-3 text-blue-700"></i>Share on LinkedIn
                    </button>
                </div>
                <button class="close-modal mt-4 w-full p-2 text-gray-600 hover:text-gray-800">Cancel</button>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // Handle share options
        modal.addEventListener('click', async (e) => {
            const option = e.target.closest('.share-option');
            if (option) {
                const platform = option.dataset.platform;
                await this.shareToplatform(platform, url, contentType, contentId);
                modal.remove();
            }
            
            if (e.target.matches('.close-modal') || e.target === modal) {
                modal.remove();
            }
        });
    }

    async shareToplatform(platform, url, contentType, contentId) {
        const shareUrls = {
            facebook: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`,
            twitter: `https://twitter.com/intent/tweet?url=${encodeURIComponent(url)}&text=Check%20this%20out!`,
            linkedin: `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`
        };
        
        if (platform === 'copy') {
            try {
                await navigator.clipboard.writeText(url);
                this.showNotification('Link copied!', 'success');
            } catch (error) {
                // Fallback for older browsers
                const textArea = document.createElement('textarea');
                textArea.value = url;
                document.body.appendChild(textArea);
                textArea.select();
                document.execCommand('copy');
                document.body.removeChild(textArea);
                this.showNotification('Link copied!', 'success');
            }
        } else if (shareUrls[platform]) {
            window.open(shareUrls[platform], '_blank', 'width=600,height=400');
        }
        
        this.trackShare(contentType, contentId, platform);
    }

    async trackShare(contentType, contentId, platform) {
        try {
            await fetch('/interactions/share/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId,
                    platform: platform
                })
            });
        } catch (error) {
            console.error('Share tracking error:', error);
        }
    }

    async handleSave(button) {
        const contentType = button.dataset.type;
        const contentId = button.dataset.id;
        const icon = button.querySelector('i, svg');
        
        const isSaved = button.classList.contains('saved');
        
        // Optimistic UI update
        button.classList.toggle('saved');
        icon.style.color = isSaved ? '' : '#10b981';
        icon.style.fill = isSaved ? 'none' : 'currentColor';
        
        try {
            const response = await fetch('/interactions/save/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId,
                    action: isSaved ? 'remove' : 'add'
                })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification(
                    data.is_saved ? 'Post saved!' : 'Post removed from saved',
                    'success'
                );
            } else {
                // Revert optimistic update
                button.classList.toggle('saved');
                icon.style.color = isSaved ? '#10b981' : '';
                icon.style.fill = isSaved ? 'currentColor' : 'none';
                this.showNotification('Failed to save post', 'error');
            }
        } catch (error) {
            console.error('Save error:', error);
            // Revert optimistic update
            button.classList.toggle('saved');
            icon.style.color = isSaved ? '#10b981' : '';
            icon.style.fill = isSaved ? 'currentColor' : 'none';
            this.showNotification('Network error', 'error');
        }
    }

    getCurrentUserAvatar() {
        const userAvatar = document.querySelector('.user-avatar img')?.src;
        return userAvatar || '/static/images/default-avatar.jpg';
    }

    revertLike(button, wasLiked, originalCount) {
        const countElement = button.querySelector('[data-like-count]');
        const icon = button.querySelector('i, svg');
        
        countElement.textContent = originalCount;
        
        if (wasLiked) {
            button.classList.add('liked');
            icon.style.color = '#ef4444';
            icon.style.fill = 'currentColor';
        } else {
            button.classList.remove('liked');
            icon.style.color = '';
            icon.style.fill = 'none';
        }
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `fixed top-4 right-4 z-50 px-4 py-2 rounded-lg text-white font-medium transition-all duration-300 ${
            type === 'success' ? 'bg-green-500' : 
            type === 'error' ? 'bg-red-500' : 'bg-blue-500'
        }`;
        notification.textContent = message;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.opacity = '0';
            setTimeout(() => notification.remove(), 300);
        }, 3000);
    }

    setupAnimations() {
        // Add CSS animations
        const style = document.createElement('style');
        style.textContent = `
            @keyframes floatUp {
                0% {
                    opacity: 1;
                    transform: translateY(0) scale(1);
                }
                100% {
                    opacity: 0;
                    transform: translateY(-30px) scale(0.5);
                }
            }
            
            .floating-heart {
                animation: floatUp 1s ease-out forwards;
            }
            
            .animate-bounce {
                animation: bounce 0.6s ease-in-out;
            }
            
            @keyframes bounce {
                0%, 20%, 53%, 80%, 100% {
                    transform: scale(1);
                }
                40%, 43% {
                    transform: scale(1.2);
                }
                70% {
                    transform: scale(1.1);
                }
                90% {
                    transform: scale(1.05);
                }
            }
        `;
        document.head.appendChild(style);
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new BizBookInteractions();
});