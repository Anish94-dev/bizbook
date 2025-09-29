/**
 * Facebook-Style Social Interactions for Bizbook
 * Professional implementation of like, comment, share functionality
 */

class FacebookStyleInteractions {
    constructor() {
        this.csrfToken = this.getCSRFToken();
        this.currentUser = this.getCurrentUser();
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.initializeExistingContent();
        this.setupKeyboardShortcuts();
    }

    getCSRFToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || 
               document.cookie.match(/csrftoken=([^;]+)/)?.[1] || '';
    }

    getCurrentUser() {
        const userElement = document.querySelector('[data-current-user]');
        return userElement ? JSON.parse(userElement.textContent) : null;
    }

    setupEventListeners() {
        // Use event delegation for better performance
        document.addEventListener('click', this.handleClick.bind(this));
        document.addEventListener('keydown', this.handleKeydown.bind(this));
        document.addEventListener('input', this.handleInput.bind(this));
        document.addEventListener('submit', this.handleSubmit.bind(this));
    }

    handleClick(e) {
        const target = e.target.closest('[data-action]');
        if (!target) return;

        e.preventDefault();
        const action = target.dataset.action;
        const contentType = target.dataset.type;
        const contentId = target.dataset.id;

        switch (action) {
            case 'like':
                this.handleLike(target, contentType, contentId);
                break;
            case 'comment':
                this.toggleComments(target, contentType, contentId);
                break;
            case 'share':
                this.handleShare(target, contentType, contentId);
                break;
            case 'save':
                this.handleSave(target, contentType, contentId);
                break;
            case 'reaction':
                this.showReactionPicker(target, contentType, contentId);
                break;
        }
    }

    async handleLike(button, contentType, contentId) {
        if (button.dataset.loading === 'true') return;

        // Optimistic UI update
        button.dataset.loading = 'true';
        const isLiked = button.classList.contains('liked');
        const countElement = button.querySelector('.count');
        const iconElement = button.querySelector('.icon');
        const currentCount = parseInt(countElement?.textContent || '0');

        // Animate button
        this.animateLikeButton(button, !isLiked);

        try {
            const response = await fetch('/api/interactions/like/', {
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
                this.updateLikeButton(button, data.is_liked, data.likes_count);
                
                // Show floating reaction if liked
                if (data.is_liked) {
                    this.showFloatingReaction(button, '👍');
                }
            } else {
                // Revert optimistic update
                this.updateLikeButton(button, isLiked, currentCount);
                this.showNotification('Failed to like post', 'error');
            }
        } catch (error) {
            console.error('Like error:', error);
            this.updateLikeButton(button, isLiked, currentCount);
            this.showNotification('Network error', 'error');
        } finally {
            button.dataset.loading = 'false';
        }
    }

    animateLikeButton(button, isLiking) {
        const icon = button.querySelector('.icon');
        
        if (isLiking) {
            // Facebook-style bounce animation
            button.classList.add('animate-like');
            icon.style.transform = 'scale(1.3)';
            
            setTimeout(() => {
                icon.style.transform = 'scale(1)';
                button.classList.remove('animate-like');
            }, 300);
        }
    }

    updateLikeButton(button, isLiked, count) {
        const countElement = button.querySelector('.count');
        const iconElement = button.querySelector('.icon');
        const textElement = button.querySelector('.text');

        // Update count
        if (countElement) {
            countElement.textContent = count > 0 ? count : '';
        }

        // Update visual state
        if (isLiked) {
            button.classList.add('liked');
            iconElement.style.color = '#1877f2';
            textElement.style.color = '#1877f2';
            textElement.textContent = 'Liked';
        } else {
            button.classList.remove('liked');
            iconElement.style.color = '#65676b';
            textElement.style.color = '#65676b';
            textElement.textContent = 'Like';
        }
    }

    showFloatingReaction(button, emoji) {
        const floating = document.createElement('div');
        floating.textContent = emoji;
        floating.className = 'floating-reaction';
        floating.style.cssText = `
            position: absolute;
            font-size: 20px;
            pointer-events: none;
            animation: floatUp 1s ease-out forwards;
            z-index: 1000;
        `;

        const rect = button.getBoundingClientRect();
        floating.style.left = rect.left + rect.width / 2 + 'px';
        floating.style.top = rect.top + 'px';

        document.body.appendChild(floating);
        setTimeout(() => floating.remove(), 1000);
    }

    toggleComments(button, contentType, contentId) {
        const postCard = button.closest('[data-post-id]');
        let commentsSection = postCard.querySelector('.comments-section');

        if (!commentsSection) {
            this.createCommentsSection(postCard, contentType, contentId);
        } else {
            commentsSection.classList.toggle('hidden');
            if (!commentsSection.classList.contains('hidden')) {
                const textarea = commentsSection.querySelector('textarea');
                textarea?.focus();
            }
        }
    }

    createCommentsSection(postCard, contentType, contentId) {
        const commentsHTML = `
            <div class="comments-section border-t bg-gray-50 p-4" data-comments="${contentType}-${contentId}">
                <!-- Comments List -->
                <div class="comments-list space-y-3 mb-4" data-comments-list>
                    <div class="loading-comments text-center py-4">
                        <div class="inline-flex items-center">
                            <div class="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600 mr-2"></div>
                            Loading comments...
                        </div>
                    </div>
                </div>

                <!-- Comment Form -->
                <div class="comment-form flex items-start space-x-3">
                    <img src="${this.currentUser?.avatar || '/static/images/default-avatar.jpg'}" 
                         class="w-8 h-8 rounded-full flex-shrink-0">
                    <div class="flex-1">
                        <div class="relative">
                            <textarea 
                                placeholder="Write a comment..." 
                                class="w-full p-3 pr-12 border border-gray-300 rounded-full resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                rows="1"
                                data-comment-input
                                data-type="${contentType}"
                                data-id="${contentId}"
                                style="min-height: 40px; max-height: 120px;"
                            ></textarea>
                            <button 
                                type="button"
                                class="absolute right-2 top-1/2 transform -translate-y-1/2 p-2 text-blue-600 hover:bg-blue-50 rounded-full disabled:opacity-50 disabled:cursor-not-allowed"
                                data-submit-comment
                                disabled
                            >
                                <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                                    <path d="M10.894 2.553a1 1 0 00-1.788 0l-7 14a1 1 0 001.169 1.409l5-1.429A1 1 0 009 15.571V11a1 1 0 112 0v4.571a1 1 0 00.725.962l5 1.429a1 1 0 001.17-1.409l-7-14z"></path>
                                </svg>
                            </button>
                        </div>
                        
                        <!-- Comment Actions -->
                        <div class="flex items-center space-x-4 mt-2 text-sm text-gray-500">
                            <button type="button" class="hover:text-blue-600" data-emoji-picker>
                                😊 Emoji
                            </button>
                            <button type="button" class="hover:text-blue-600" data-gif-picker>
                                GIF
                            </button>
                            <button type="button" class="hover:text-blue-600" data-photo-picker>
                                📷 Photo
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        postCard.insertAdjacentHTML('beforeend', commentsHTML);
        this.loadComments(contentType, contentId);
        this.setupCommentForm(postCard);
    }

    async loadComments(contentType, contentId) {
        try {
            const response = await fetch(`/api/interactions/comments/?type=${contentType}&id=${contentId}`);
            const data = await response.json();

            const commentsList = document.querySelector(`[data-comments="${contentType}-${contentId}"] .comments-list`);
            
            if (data.success && data.comments.length > 0) {
                commentsList.innerHTML = data.comments.map(comment => this.createCommentHTML(comment)).join('');
            } else {
                commentsList.innerHTML = '<div class="text-center text-gray-500 text-sm py-4">No comments yet. Be the first to comment!</div>';
            }
        } catch (error) {
            console.error('Load comments error:', error);
            const commentsList = document.querySelector(`[data-comments="${contentType}-${contentId}"] .comments-list`);
            commentsList.innerHTML = '<div class="text-center text-red-500 text-sm py-4">Failed to load comments</div>';
        }
    }

    createCommentHTML(comment) {
        const timeAgo = this.formatTimeAgo(comment.created_at);
        
        return `
            <div class="comment-item" data-comment-id="${comment.id}">
                <div class="flex items-start space-x-3">
                    <img src="${comment.author.avatar || '/static/images/default-avatar.jpg'}" 
                         class="w-8 h-8 rounded-full flex-shrink-0">
                    <div class="flex-1">
                        <div class="bg-gray-100 rounded-2xl px-3 py-2">
                            <div class="font-semibold text-sm text-gray-900">${comment.author.name}</div>
                            <div class="text-gray-800">${this.formatCommentText(comment.content)}</div>
                        </div>
                        
                        <div class="flex items-center space-x-4 mt-1 ml-3">
                            <button class="text-xs text-gray-500 hover:text-blue-600 font-semibold" 
                                    data-action="like-comment" data-comment-id="${comment.id}">
                                Like
                            </button>
                            <button class="text-xs text-gray-500 hover:text-blue-600 font-semibold"
                                    data-action="reply-comment" data-comment-id="${comment.id}">
                                Reply
                            </button>
                            <span class="text-xs text-gray-500">${timeAgo}</span>
                            ${comment.likes_count > 0 ? `
                                <span class="text-xs text-gray-500">
                                    👍 ${comment.likes_count}
                                </span>
                            ` : ''}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    setupCommentForm(postCard) {
        const textarea = postCard.querySelector('[data-comment-input]');
        const submitBtn = postCard.querySelector('[data-submit-comment]');

        // Auto-resize textarea
        textarea.addEventListener('input', (e) => {
            e.target.style.height = 'auto';
            e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px';
            
            // Enable/disable submit button
            submitBtn.disabled = !e.target.value.trim();
        });

        // Submit on Enter (but allow Shift+Enter for new line)
        textarea.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                if (textarea.value.trim()) {
                    this.submitComment(textarea);
                }
            }
        });

        // Submit button click
        submitBtn.addEventListener('click', () => {
            if (textarea.value.trim()) {
                this.submitComment(textarea);
            }
        });
    }

    async submitComment(textarea) {
        const contentType = textarea.dataset.type;
        const contentId = textarea.dataset.id;
        const content = textarea.value.trim();
        
        if (!content) return;

        const submitBtn = textarea.parentElement.querySelector('[data-submit-comment]');
        const originalText = submitBtn.innerHTML;
        
        // Show loading state
        submitBtn.innerHTML = '<div class="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600"></div>';
        submitBtn.disabled = true;
        textarea.disabled = true;

        try {
            const response = await fetch('/api/interactions/comment/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId,
                    comment: content
                })
            });

            const data = await response.json();

            if (data.success) {
                // Add comment to UI
                const commentsList = textarea.closest('.comments-section').querySelector('.comments-list');
                const newCommentHTML = this.createCommentHTML(data.comment);
                
                if (commentsList.querySelector('.text-center')) {
                    commentsList.innerHTML = newCommentHTML;
                } else {
                    commentsList.insertAdjacentHTML('beforeend', newCommentHTML);
                }

                // Update comment count in button
                const commentButton = textarea.closest('[data-post-id]').querySelector('[data-action="comment"] .count');
                if (commentButton) {
                    commentButton.textContent = data.total_comments;
                }

                // Clear form
                textarea.value = '';
                textarea.style.height = 'auto';
                
                // Show success animation
                this.showCommentSuccess(textarea);
                
            } else {
                this.showNotification('Failed to post comment', 'error');
            }
        } catch (error) {
            console.error('Comment error:', error);
            this.showNotification('Network error', 'error');
        } finally {
            submitBtn.innerHTML = originalText;
            submitBtn.disabled = true;
            textarea.disabled = false;
            textarea.focus();
        }
    }

    showCommentSuccess(textarea) {
        const success = document.createElement('div');
        success.textContent = '✓ Comment posted!';
        success.className = 'absolute top-0 left-0 right-0 bg-green-500 text-white text-center py-2 rounded-t-lg text-sm font-medium';
        success.style.transform = 'translateY(-100%)';
        
        const container = textarea.closest('.comments-section');
        container.style.position = 'relative';
        container.appendChild(success);
        
        setTimeout(() => {
            success.style.transition = 'transform 0.3s ease';
            success.style.transform = 'translateY(0)';
        }, 10);
        
        setTimeout(() => {
            success.style.transform = 'translateY(-100%)';
            setTimeout(() => success.remove(), 300);
        }, 2000);
    }

    async handleShare(button, contentType, contentId) {
        // Show share modal with Facebook-style options
        this.showShareModal(contentType, contentId);
    }

    showShareModal(contentType, contentId) {
        const modal = document.createElement('div');
        modal.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50';
        modal.innerHTML = `
            <div class="bg-white rounded-lg shadow-xl max-w-md w-full mx-4 overflow-hidden">
                <div class="p-4 border-b">
                    <div class="flex items-center justify-between">
                        <h3 class="text-lg font-semibold">Share Post</h3>
                        <button class="p-1 hover:bg-gray-100 rounded-full" data-close-modal>
                            <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                            </svg>
                        </button>
                    </div>
                </div>
                
                <div class="p-4 space-y-3">
                    <button class="w-full flex items-center space-x-3 p-3 hover:bg-gray-50 rounded-lg transition-colors" 
                            data-share-action="timeline">
                        <div class="w-10 h-10 bg-blue-100 rounded-full flex items-center justify-center">
                            <svg class="w-5 h-5 text-blue-600" fill="currentColor" viewBox="0 0 20 20">
                                <path d="M18 3a1 1 0 00-1.196-.98l-10 2A1 1 0 006 5v6.114a4 4 0 10.114 7.886 1 1 0 00.886-1V10.114L16 8.886V15a1 1 0 11-2 0V9a1 1 0 01.804-.98L18 7V3z"></path>
                            </svg>
                        </div>
                        <div class="text-left">
                            <div class="font-medium">Share to your timeline</div>
                            <div class="text-sm text-gray-500">Share with your followers</div>
                        </div>
                    </button>
                    
                    <button class="w-full flex items-center space-x-3 p-3 hover:bg-gray-50 rounded-lg transition-colors" 
                            data-share-action="message">
                        <div class="w-10 h-10 bg-green-100 rounded-full flex items-center justify-center">
                            <svg class="w-5 h-5 text-green-600" fill="currentColor" viewBox="0 0 20 20">
                                <path d="M2 5a2 2 0 012-2h7a2 2 0 012 2v4a2 2 0 01-2 2H9l-3 3v-3H4a2 2 0 01-2-2V5z"></path>
                            </svg>
                        </div>
                        <div class="text-left">
                            <div class="font-medium">Send in message</div>
                            <div class="text-sm text-gray-500">Share privately with friends</div>
                        </div>
                    </button>
                    
                    <button class="w-full flex items-center space-x-3 p-3 hover:bg-gray-50 rounded-lg transition-colors" 
                            data-share-action="copy">
                        <div class="w-10 h-10 bg-gray-100 rounded-full flex items-center justify-center">
                            <svg class="w-5 h-5 text-gray-600" fill="currentColor" viewBox="0 0 20 20">
                                <path d="M8 3a1 1 0 011-1h2a1 1 0 110 2H9a1 1 0 01-1-1z"></path>
                                <path d="M6 3a2 2 0 00-2 2v11a2 2 0 002 2h8a2 2 0 002-2V5a2 2 0 00-2-2 3 3 0 01-3 3H9a3 3 0 01-3-3z"></path>
                            </svg>
                        </div>
                        <div class="text-left">
                            <div class="font-medium">Copy link</div>
                            <div class="text-sm text-gray-500">Copy link to clipboard</div>
                        </div>
                    </button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        this.setupShareModalEvents(modal, contentType, contentId);
    }

    setupShareModalEvents(modal, contentType, contentId) {
        modal.addEventListener('click', async (e) => {
            if (e.target.matches('[data-close-modal]') || e.target === modal) {
                modal.remove();
                return;
            }

            const shareAction = e.target.closest('[data-share-action]');
            if (shareAction) {
                const action = shareAction.dataset.shareAction;
                await this.executeShare(action, contentType, contentId);
                modal.remove();
            }
        });
    }

    async executeShare(action, contentType, contentId) {
        const shareUrl = `${window.location.origin}/content/${contentType}/${contentId}/`;
        
        try {
            switch (action) {
                case 'timeline':
                    // Open share to timeline modal (would be implemented)
                    this.showNotification('Share to timeline feature coming soon!', 'info');
                    break;
                    
                case 'message':
                    // Open message composer (would be implemented)
                    this.showNotification('Send message feature coming soon!', 'info');
                    break;
                    
                case 'copy':
                    await navigator.clipboard.writeText(shareUrl);
                    this.showNotification('Link copied to clipboard!', 'success');
                    break;
            }

            // Track the share
            await this.trackShare(contentType, contentId, action);
            
        } catch (error) {
            console.error('Share error:', error);
            this.showNotification('Failed to share', 'error');
        }
    }

    async trackShare(contentType, contentId, platform) {
        try {
            await fetch('/api/interactions/share/', {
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

    formatTimeAgo(dateString) {
        const date = new Date(dateString);
        const now = new Date();
        const diffInSeconds = Math.floor((now - date) / 1000);

        if (diffInSeconds < 60) return 'Just now';
        if (diffInSeconds < 3600) return `${Math.floor(diffInSeconds / 60)}m`;
        if (diffInSeconds < 86400) return `${Math.floor(diffInSeconds / 3600)}h`;
        if (diffInSeconds < 604800) return `${Math.floor(diffInSeconds / 86400)}d`;
        
        return date.toLocaleDateString();
    }

    formatCommentText(text) {
        // Basic text formatting (can be enhanced)
        return text
            .replace(/\n/g, '<br>')
            .replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank" class="text-blue-600 hover:underline">$1</a>');
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `fixed top-4 right-4 z-50 px-4 py-3 rounded-lg text-white font-medium shadow-lg transition-all duration-300 transform translate-x-full ${
            type === 'success' ? 'bg-green-500' : 
            type === 'error' ? 'bg-red-500' : 'bg-blue-500'
        }`;
        notification.textContent = message;
        
        document.body.appendChild(notification);
        
        // Animate in
        setTimeout(() => {
            notification.style.transform = 'translateX(0)';
        }, 10);
        
        // Animate out and remove
        setTimeout(() => {
            notification.style.transform = 'translateX(full)';
            setTimeout(() => notification.remove(), 300);
        }, 3000);
    }

    initializeExistingContent() {
        // Initialize any existing content on page load
        document.querySelectorAll('[data-post-id]').forEach(post => {
            this.initializePost(post);
        });
    }

    initializePost(postElement) {
        // Set up any post-specific initialization
        const likeButton = postElement.querySelector('[data-action="like"]');
        if (likeButton && likeButton.classList.contains('liked')) {
            const icon = likeButton.querySelector('.icon');
            const text = likeButton.querySelector('.text');
            icon.style.color = '#1877f2';
            text.style.color = '#1877f2';
        }
    }

    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // L key to like focused post
            if (e.key === 'l' && !e.target.matches('input, textarea')) {
                const focusedPost = document.querySelector('[data-post-id]:hover');
                if (focusedPost) {
                    const likeButton = focusedPost.querySelector('[data-action="like"]');
                    likeButton?.click();
                }
            }
        });
    }

    handleKeydown(e) {
        // Handle any global keyboard events
    }

    handleInput(e) {
        // Handle input events
    }

    handleSubmit(e) {
        // Handle form submissions
    }
}

// Add required CSS animations
const style = document.createElement('style');
style.textContent = `
    @keyframes floatUp {
        0% {
            opacity: 1;
            transform: translateY(0) scale(1);
        }
        100% {
            opacity: 0;
            transform: translateY(-30px) scale(0.8);
        }
    }

    .animate-like {
        animation: likeAnimation 0.3s ease-out;
    }

    @keyframes likeAnimation {
        0% { transform: scale(1); }
        50% { transform: scale(1.2); }
        100% { transform: scale(1); }
    }

    .floating-reaction {
        animation: floatUp 1s ease-out forwards;
    }

    /* Smooth transitions for all interactive elements */
    [data-action] {
        transition: all 0.2s ease;
    }

    [data-action]:hover {
        transform: translateY(-1px);
    }

    /* Comment textarea auto-resize */
    [data-comment-input] {
        transition: height 0.2s ease;
    }
`;
document.head.appendChild(style);

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.facebookInteractions = new FacebookStyleInteractions();
});

// Export for use in other scripts
window.FacebookStyleInteractions = FacebookStyleInteractions;