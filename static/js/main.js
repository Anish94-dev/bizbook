// BIZBOOK - Main JavaScript Application

class BizBookApp {
    constructor() {
        this.csrfToken = this.getCSRFToken();
        this.currentUser = null;
        this.notifications = [];
        this.messages = [];
        this.initializeEventListeners();
    }

    // Initialize the application
    static init() {
        window.app = new BizBookApp();
        console.log('BIZBOOK App initialized');
    }

    // Get CSRF token for Django
    getCSRFToken() {
        const token = document.querySelector('[name=csrfmiddlewaretoken]');
        return token ? token.value : '';
    }

    // Initialize event listeners
    initializeEventListeners() {
        // Navigation
        this.setupNavigation();
        
        // Forms
        this.setupForms();
        
        // Content interactions
        this.setupContentInteractions();
        
        // Modals
        this.setupModals();
        
        // Infinite scroll
        this.setupInfiniteScroll();
        
        // Real-time features
        this.setupRealTime();
        
        // Search
        this.setupSearch();
    }

    // Navigation setup
    setupNavigation() {
        // Mobile menu toggle
        const mobileMenuBtn = document.querySelector('[data-mobile-menu]');
        const mobileMenu = document.querySelector('[data-mobile-menu-content]');
        
        if (mobileMenuBtn && mobileMenu) {
            mobileMenuBtn.addEventListener('click', () => {
                mobileMenu.classList.toggle('hidden');
            });
        }

        // User dropdown menu
        const userMenuBtn = document.getElementById('user-menu-button');
        const userMenu = document.getElementById('user-menu');
        
        if (userMenuBtn && userMenu) {
            // Toggle dropdown on button click
            userMenuBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                userMenu.classList.toggle('hidden');
                
                // Update aria-expanded attribute
                const isExpanded = !userMenu.classList.contains('hidden');
                userMenuBtn.setAttribute('aria-expanded', isExpanded);
            });
            
            // Close dropdown when clicking outside
            document.addEventListener('click', (e) => {
                if (!userMenuBtn.contains(e.target) && !userMenu.contains(e.target)) {
                    userMenu.classList.add('hidden');
                    userMenuBtn.setAttribute('aria-expanded', 'false');
                }
            });

            // Close dropdown on escape key
            document.addEventListener('keydown', (e) => {
                if (e.key === 'Escape' && !userMenu.classList.contains('hidden')) {
                    userMenu.classList.add('hidden');
                    userMenuBtn.setAttribute('aria-expanded', 'false');
                    userMenuBtn.focus();
                }
            });

            // Keyboard navigation for dropdown items
            userMenu.addEventListener('keydown', (e) => {
                const menuItems = userMenu.querySelectorAll('a[role="menuitem"]');
                const currentIndex = Array.from(menuItems).indexOf(document.activeElement);

                switch (e.key) {
                    case 'ArrowDown':
                        e.preventDefault();
                        const nextIndex = currentIndex < menuItems.length - 1 ? currentIndex + 1 : 0;
                        menuItems[nextIndex].focus();
                        break;
                    case 'ArrowUp':
                        e.preventDefault();
                        const prevIndex = currentIndex > 0 ? currentIndex - 1 : menuItems.length - 1;
                        menuItems[prevIndex].focus();
                        break;
                    case 'Enter':
                    case ' ':
                        e.preventDefault();
                        if (document.activeElement) {
                            document.activeElement.click();
                        }
                        break;
                }
            });
        }
    }

    // Form handling
    setupForms() {
        // Auto-submit forms with data-auto-submit
        document.querySelectorAll('form[data-auto-submit]').forEach(form => {
            form.addEventListener('change', () => {
                this.submitForm(form);
            });
        });

        // File upload with preview
        document.querySelectorAll('input[type="file"][data-preview]').forEach(input => {
            input.addEventListener('change', (e) => {
                this.handleFilePreview(e.target);
            });
        });

        // Character counting for textareas
        document.querySelectorAll('textarea[data-char-limit]').forEach(textarea => {
            this.setupCharacterCounter(textarea);
        });
    }

    // Content interaction setup
    setupContentInteractions() {
        // Like buttons
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-like-btn]') || e.target.closest('[data-like-btn]')) {
                e.preventDefault();
                const btn = e.target.closest('[data-like-btn]');
                this.handleLike(btn);
            }
        });

        // Share buttons
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-share-btn]') || e.target.closest('[data-share-btn]')) {
                e.preventDefault();
                const btn = e.target.closest('[data-share-btn]');
                this.handleShare(btn);
            }
        });

        // Follow buttons
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-follow-btn]') || e.target.closest('[data-follow-btn]')) {
                e.preventDefault();
                const btn = e.target.closest('[data-follow-btn]');
                this.handleFollow(btn);
            }
        });

        // Comment forms
        document.querySelectorAll('form[data-comment-form]').forEach(form => {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.handleComment(form);
            });
        });
    }

    // Modal setup
    setupModals() {
        // Open modal buttons
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-modal-open]') || e.target.closest('[data-modal-open]')) {
                const btn = e.target.closest('[data-modal-open]');
                const modalId = btn.dataset.modalOpen || btn.closest('[data-modal-open]').dataset.modalOpen;
                this.openModal(modalId);
            }
        });

        // Close modal buttons
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-modal-close]') || e.target.closest('[data-modal-close]')) {
                const btn = e.target.closest('[data-modal-close]');
                const modalId = btn.dataset.modalClose || btn.closest('[data-modal-close]').dataset.modalClose;
                this.closeModal(modalId);
            }
        });

        // Close on overlay click
        document.addEventListener('click', (e) => {
            if (e.target.matches('.modal-overlay')) {
                this.closeModal(e.target.dataset.modal);
            }
        });

        // Close on escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                const openModal = document.querySelector('.modal-overlay:not(.hidden)');
                if (openModal) {
                    this.closeModal(openModal.dataset.modal);
                }
            }
        });
    }

    // Infinite scroll setup
    setupInfiniteScroll() {
        const feedContainer = document.querySelector('[data-infinite-scroll]');
        if (!feedContainer) return;

        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    this.loadMoreContent(feedContainer);
                }
            });
        }, {
            rootMargin: '100px'
        });

        const loadMore = feedContainer.querySelector('[data-load-more]');
        if (loadMore) {
            observer.observe(loadMore);
        }
    }

    // Real-time features setup
    setupRealTime() {
        // WebSocket connection for real-time features
        if (window.WebSocket && document.querySelector('[data-realtime]')) {
            this.connectWebSocket();
        }

        // Polling fallback
        this.startPolling();
    }

    // Search setup
    setupSearch() {
        const searchInput = document.querySelector('input[data-search]');
        if (!searchInput) return;

        let searchTimeout;
        searchInput.addEventListener('input', (e) => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                this.handleSearch(e.target.value);
            }, 300);
        });
    }

    // API Methods
    async makeRequest(url, options = {}) {
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.csrfToken,
            },
            credentials: 'same-origin'
        };

        const config = { ...defaultOptions, ...options };
        
        try {
            const response = await fetch(url, config);
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            return await response.json();
        } catch (error) {
            console.error('API request failed:', error);
            this.showNotification('An error occurred. Please try again.', 'error');
            throw error;
        }
    }

    // Form submission
    async submitForm(form) {
        const formData = new FormData(form);
        const url = form.action || window.location.pathname;
        
        try {
            const response = await this.makeRequest(url, {
                method: 'POST',
                body: formData,
                headers: {
                    'X-CSRFToken': this.csrfToken,
                }
            });
            
            this.handleFormResponse(response, form);
        } catch (error) {
            console.error('Form submission failed:', error);
        }
    }

    // Handle form responses
    handleFormResponse(response, form) {
        if (response.success) {
            this.showNotification(response.message || 'Success!', 'success');
            
            // Reset form if specified
            if (response.reset_form) {
                form.reset();
            }
            
            // Redirect if specified
            if (response.redirect) {
                window.location.href = response.redirect;
            }
            
            // Reload content if specified
            if (response.reload_section) {
                this.reloadSection(response.reload_section);
            }
        } else {
            this.showNotification(response.message || 'An error occurred', 'error');
            
            // Show field errors
            if (response.errors) {
                this.showFormErrors(form, response.errors);
            }
        }
    }

    // Content interactions
    async handleLike(button) {
        const contentType = button.dataset.contentType;
        const contentId = button.dataset.contentId;
        
        button.disabled = true;
        
        try {
            const response = await this.makeRequest('/accounts/api/like/', {
                method: 'POST',
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId
                })
            });
            
            // Update UI
            this.updateLikeButton(button, response);
            
        } catch (error) {
            console.error('Like failed:', error);
        } finally {
            button.disabled = false;
        }
    }

    async handleFollow(button) {
        const userId = button.dataset.userId;
        
        button.disabled = true;
        
        try {
            const response = await this.makeRequest('/accounts/api/follow/', {
                method: 'POST',
                body: JSON.stringify({
                    user_id: userId
                })
            });
            
            // Update UI
            this.updateFollowButton(button, response);
            
        } catch (error) {
            console.error('Follow failed:', error);
        } finally {
            button.disabled = false;
        }
    }

    async handleShare(button) {
        const contentType = button.dataset.contentType;
        const contentId = button.dataset.contentId;
        
        // Show share modal
        this.openShareModal(contentType, contentId);
    }

    async handleComment(form) {
        const formData = new FormData(form);
        
        try {
            const response = await this.makeRequest(form.action, {
                method: 'POST',
                body: formData,
                headers: {
                    'X-CSRFToken': this.csrfToken,
                }
            });
            
            if (response.success) {
                // Add comment to UI
                this.addCommentToUI(response.comment, form);
                form.reset();
            }
            
        } catch (error) {
            console.error('Comment failed:', error);
        }
    }

    // UI Updates
    updateLikeButton(button, response) {
        const icon = button.querySelector('i');
        const count = button.querySelector('.like-count');
        
        if (response.liked) {
            button.classList.add('active');
            icon.setAttribute('data-feather', 'heart');
            icon.classList.add('text-red-500');
        } else {
            button.classList.remove('active');
            icon.setAttribute('data-feather', 'heart');
            icon.classList.remove('text-red-500');
        }
        
        if (count) {
            count.textContent = response.count;
        }
        
        feather.replace();
    }

    updateFollowButton(button, response) {
        if (response.following) {
            button.textContent = 'Following';
            button.classList.remove('btn-primary');
            button.classList.add('btn-secondary');
        } else {
            button.textContent = 'Follow';
            button.classList.remove('btn-secondary');
            button.classList.add('btn-primary');
        }
    }

    // Modals
    openModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.remove('hidden');
            document.body.classList.add('overflow-hidden');
            
            // Focus first focusable element
            const focusable = modal.querySelector('input, button, textarea, select');
            if (focusable) {
                focusable.focus();
            }
        }
    }

    closeModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.add('hidden');
            document.body.classList.remove('overflow-hidden');
        }
    }

    // Notifications
    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `fixed top-4 right-4 p-4 rounded-lg shadow-lg z-50 animate-fade-in ${this.getNotificationClass(type)}`;
        notification.innerHTML = `
            <div class="flex items-center space-x-2">
                <i data-feather="${this.getNotificationIcon(type)}" class="h-5 w-5"></i>
                <span>${message}</span>
                <button onclick="this.parentElement.parentElement.remove()" class="ml-2 text-white hover:text-gray-200">
                    <i data-feather="x" class="h-4 w-4"></i>
                </button>
            </div>
        `;
        
        document.body.appendChild(notification);
        feather.replace();
        
        // Auto remove after 5 seconds
        setTimeout(() => {
            if (notification.parentElement) {
                notification.remove();
            }
        }, 5000);
    }

    getNotificationClass(type) {
        const classes = {
            success: 'bg-green-500 text-white',
            error: 'bg-red-500 text-white',
            warning: 'bg-yellow-500 text-white',
            info: 'bg-blue-500 text-white'
        };
        return classes[type] || classes.info;
    }

    getNotificationIcon(type) {
        const icons = {
            success: 'check-circle',
            error: 'alert-circle',
            warning: 'alert-triangle',
            info: 'info'
        };
        return icons[type] || icons.info;
    }

    // File handling
    handleFilePreview(input) {
        const files = input.files;
        const previewContainer = document.querySelector(`[data-preview="${input.dataset.preview}"]`);
        
        if (!previewContainer || !files.length) return;
        
        previewContainer.innerHTML = '';
        
        Array.from(files).forEach(file => {
            if (file.type.startsWith('image/')) {
                const reader = new FileReader();
                reader.onload = (e) => {
                    const img = document.createElement('img');
                    img.src = e.target.result;
                    img.className = 'w-20 h-20 object-cover rounded-lg';
                    previewContainer.appendChild(img);
                };
                reader.readAsDataURL(file);
            }
        });
    }

    // Character counter
    setupCharacterCounter(textarea) {
        const limit = parseInt(textarea.dataset.charLimit);
        const counter = document.createElement('div');
        counter.className = 'text-sm text-gray-500 mt-1 text-right';
        textarea.parentElement.appendChild(counter);
        
        const updateCounter = () => {
            const remaining = limit - textarea.value.length;
            counter.textContent = `${remaining} characters remaining`;
            counter.className = remaining < 20 ? 'text-sm text-red-500 mt-1 text-right' : 'text-sm text-gray-500 mt-1 text-right';
        };
        
        textarea.addEventListener('input', updateCounter);
        updateCounter();
    }

    // Search
    async handleSearch(query) {
        if (!query.trim()) return;
        
        try {
            const response = await this.makeRequest(`/api/v1/search/?q=${encodeURIComponent(query)}`);
            this.displaySearchResults(response.results);
        } catch (error) {
            console.error('Search failed:', error);
        }
    }

    // Real-time connection
    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/notifications/`;
        
        this.ws = new WebSocket(wsUrl);
        
        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleRealTimeMessage(data);
        };
        
        this.ws.onclose = () => {
            // Reconnect after 5 seconds
            setTimeout(() => this.connectWebSocket(), 5000);
        };
    }

    handleRealTimeMessage(data) {
        switch (data.type) {
            case 'notification':
                this.showNotification(data.message);
                this.updateNotificationCount();
                break;
            case 'message':
                this.handleNewMessage(data.message);
                break;
            case 'like':
                this.handleRealTimeLike(data);
                break;
        }
    }

    // Polling fallback
    startPolling() {
        setInterval(async () => {
            try {
                const response = await this.makeRequest('/accounts/api/v1/notifications/unread/');
                this.updateNotificationCount(response.count);
            } catch (error) {
                // Silent fail for polling
            }
        }, 30000); // Poll every 30 seconds
    }

    // Utility methods
    updateNotificationCount(count) {
        const badge = document.querySelector('[data-notification-badge]');
        if (badge) {
            badge.textContent = count > 0 ? count : '';
            badge.classList.toggle('hidden', count === 0);
        }
    }

    // Load more content for infinite scroll
    async loadMoreContent(container) {
        const url = container.dataset.infiniteScroll;
        const page = parseInt(container.dataset.page || '1') + 1;
        
        try {
            const response = await this.makeRequest(`${url}?page=${page}`);
            
            if (response.results && response.results.length > 0) {
                this.appendContent(container, response.results);
                container.dataset.page = page;
            } else {
                // No more content
                const loadMore = container.querySelector('[data-load-more]');
                if (loadMore) {
                    loadMore.remove();
                }
            }
        } catch (error) {
            console.error('Load more failed:', error);
        }
    }

    appendContent(container, results) {
        const contentContainer = container.querySelector('[data-content-container]');
        if (!contentContainer) return;
        
        results.forEach(item => {
            const element = this.createContentElement(item);
            contentContainer.appendChild(element);
        });
        
        feather.replace();
    }

    createContentElement(item) {
        // This would create DOM elements based on the content type
        // Implementation depends on the specific content structure
        const div = document.createElement('div');
        div.innerHTML = item.html || `<div class="p-4">${item.title || 'Content'}</div>`;
        return div.firstElementChild;
    }
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', function() {
    BizBookApp.init();
});

// Export for global access
window.BizBookApp = BizBookApp;
