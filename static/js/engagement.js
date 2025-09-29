/**
 * BizBook Engagement System - Production Ready JavaScript
 * Handles likes, comments, shares, and saves with CSRF protection and error handling
 */

class BizBookEngagement {
    constructor() {
        // Prevent double-initialization that can cause duplicate event listeners
        if (window.__BIZBOOK_ENGAGEMENT_INITIALIZED__) {
            return;
        }
        window.__BIZBOOK_ENGAGEMENT_INITIALIZED__ = true;

        this.csrfToken = this.getCSRFToken();
        // Track previous reaction per content for optimistic UI revert
        this._reactionPrev = new Map(); // key: `${type}:${id}` => prevReaction|null
        // Defer init until DOM is ready so we reliably see all like buttons
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.init(), { once: true });
        } else {
            this.init();
        }
    }

    init() {
        this.bindEventListeners();
        // Hydrate any locally stored reactions immediately (pre-fetch)
        this.hydrateStoredReactions();
        // Load user engagement states to show existing reactions
        this.loadUserEngagementStates();
        // Start lightweight auto-refresh for engagement summaries
        this.startEngagementAutoRefresh();
        // Try to connect realtime updates
        this.initRealtimeUpdates();
        // Schedule a reconciliation pass in case buttons loaded slightly after DOMContentLoaded
        setTimeout(() => this.reconcileMissingReactions(), 550);
        // Observe dynamically added content (infinite scroll / ajax loads)
        this.observeDynamicContent();
    }

    getCSRFToken() {
        const fromInput = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
        const fromMeta = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
        const fromCookie = (() => {
            const m = document.cookie.split('; ').find(row => row.startsWith('csrftoken='));
            return m ? m.split('=')[1] : '';
        })();
        return fromInput || fromMeta || fromCookie || '';
    }

    bindEventListeners() {
        // Use event delegation for dynamic content (capture phase helps bypass stopPropagation in inner handlers)
        document.addEventListener('click', (e) => {
            // Prefer explicit data-action; also accept legacy data-* and common class names
            let target = e.target.closest('[data-action], [data-like], [data-comments-toggle], [data-share], [data-save], .like-btn, .comment-btn, .share-btn, .save-btn');
            if (!target) return;

            // Normalize action
            if (!target.dataset.action) {
                if (target.hasAttribute('data-like') || target.classList.contains('like-btn')) target.dataset.action = 'like';
                else if (target.hasAttribute('data-comments-toggle') || target.classList.contains('comment-btn')) target.dataset.action = 'comment';
                else if (target.hasAttribute('data-share') || target.classList.contains('share-btn')) target.dataset.action = 'share';
                else if (target.hasAttribute('data-save') || target.classList.contains('save-btn')) target.dataset.action = 'save';
            }

            const action = target.dataset.action;
            if (!action) return;

            // Prevent default navigation for interactive elements
            const isInteractive = target.tagName === 'A' || target.tagName === 'BUTTON' || target.getAttribute('role') === 'button';
            if (isInteractive) e.preventDefault();

            // Support both new (data-content-*) and legacy (data-*) attributes, or infer from a nearby context container
            let contentType = target.dataset.contentType || target.dataset.type;
            let contentId = target.dataset.contentId || target.dataset.id;
            if (!contentType || !contentId) {
                const ctx = target.closest('[data-content-type][data-content-id], [data-type][data-id], [data-item-id][data-item-type], [data-post-id], [data-reel-id]');
                if (ctx) {
                    contentType = contentType || ctx.dataset.contentType || ctx.dataset.type || (ctx.dataset.itemType) || (ctx.hasAttribute('data-post-id') ? 'post' : (ctx.hasAttribute('data-reel-id') ? 'reel' : undefined));
                    contentId = contentId || ctx.dataset.contentId || ctx.dataset.id || ctx.dataset.itemId || ctx.getAttribute('data-post-id') || ctx.getAttribute('data-reel-id');
                }
            }

            // Normalize type for API routes
            if (contentType && typeof contentType === 'string') {
                contentType = contentType.toLowerCase();
            }

            console.log('🎯 Engagement action triggered:', { action, contentType, contentId, target });

            // If a long-press opened the reaction picker, suppress the immediate like toggle on mobile
            if (action === 'like' && this._suppressNextLikeClick) {
                this._suppressNextLikeClick = false;
                return;
            }

            switch (action) {
                case 'like':
                    this.toggleLike(contentType, contentId, target);
                    break;
                case 'comment':
                    this.showCommentForm(contentType, contentId, target);
                    break;
                case 'share':
                    this.showShareModal(contentType, contentId, target);
                    break;
                case 'react':
                    this.showReactionPicker(target, contentType, contentId);
                    break;
                case 'set-reaction':
                    this.setReaction(target.dataset.reaction, contentType, contentId, target);
                    break;
                case 'remove-reaction':
                    this.removeReaction(contentType, contentId, target);
                    break;
                case 'save':
                    this.toggleSave(contentType, contentId, target);
                    break;
                case 'submit-comment':
                    this.submitComment(target);
                    break;
                case 'reply-comment':
                    this.showReplyForm(target);
                    break;
                case 'load-comments':
                    this.loadComments(contentType, contentId, target);
                    break;
                case 'share-platform':
                    this.shareToExternal(target);
                    break;
                case 'show-reaction-details':
                    this.showReactionDetails(contentType, contentId);
                    break;
                default:
                    console.log('🤔 Unknown action:', action);
            }
        }, true);

        // Show reaction picker on like hover/long-press
        document.addEventListener('mouseover', (e) => {
            const likeBtn = e.target.closest('[data-action="like"], [data-like]');
            if (!likeBtn) return;
            const ct = likeBtn.dataset.contentType || likeBtn.dataset.type;
            const cid = likeBtn.dataset.contentId || likeBtn.dataset.id;
            if (!ct || !cid) return;
            // small delay to avoid accidental triggers
            clearTimeout(this._rxnHoverTimeout);
            this._rxnHoverTimeout = setTimeout(() => this.showReactionPicker(likeBtn, ct, cid), 350);
        });

        document.addEventListener('mouseout', (e) => {
            const fromLike = e.target.closest('[data-action="like"], [data-like]');
            if (fromLike && e.relatedTarget && fromLike.contains(e.relatedTarget)) return;
            if (this._rxnHoverTimeout) clearTimeout(this._rxnHoverTimeout);
        });

        // Long-press on like (mobile)
        let pressTimer = null;
        let touchStartPos = null;
        let longPressFired = false;
        document.addEventListener('touchstart', (e) => {
            const likeBtn = e.target.closest('[data-action="like"], [data-like]');
            if (!likeBtn) return;
            const ct = likeBtn.dataset.contentType || likeBtn.dataset.type;
            const cid = likeBtn.dataset.contentId || likeBtn.dataset.id;
            if (!ct || !cid) return;
            const t = e.touches[0];
            touchStartPos = { x: t.clientX, y: t.clientY };
            longPressFired = false;
            if (pressTimer) clearTimeout(pressTimer);
            pressTimer = setTimeout(() => {
                longPressFired = true;
                this._suppressNextLikeClick = true; // prevent tap from toggling like after long-press
                this.showReactionPicker(likeBtn, ct, cid);
                // auto-reset suppression after a short window
                setTimeout(() => { this._suppressNextLikeClick = false; }, 800);
            }, 400);
        }, { passive: true });
        document.addEventListener('touchmove', (e) => {
            if (!pressTimer || !touchStartPos) return;
            const t = e.touches[0];
            const dx = Math.abs(t.clientX - touchStartPos.x);
            const dy = Math.abs(t.clientY - touchStartPos.y);
            if (dx > 10 || dy > 10) {
                clearTimeout(pressTimer);
                pressTimer = null;
            }
        }, { passive: true });
        const cancelPress = () => { if (pressTimer) { clearTimeout(pressTimer); pressTimer = null; } };
        document.addEventListener('touchend', cancelPress, { passive: true });
        document.addEventListener('touchcancel', cancelPress, { passive: true });

        // Handle comment forms
        document.addEventListener('submit', (e) => {
            if (e.target.classList.contains('comment-form')) {
                e.preventDefault();
                this.submitComment(e.target);
            }
        });

        // Handle keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            // Activate focused engagement control with Enter/Space
            if ((e.key === 'Enter' || e.key === ' ') && e.target) {
                const btn = e.target.closest('[data-action], [data-like], [data-comments-toggle], [data-share], [data-save], .like-btn, .comment-btn, .share-btn, .save-btn');
                if (btn) {
                    e.preventDefault();
                    btn.click();
                    return;
                }
            }
            if (e.key === 'l' && !e.target.matches('input, textarea')) {
                // Double-tap L to like focused post
                const focusedPost = document.querySelector('.post-card:hover, .reel-container:hover');
                if (focusedPost) {
                    const likeBtn = focusedPost.querySelector('[data-action="like"], .like-btn, [data-like]');
                    if (likeBtn) this.toggleLike(
                        likeBtn.dataset.contentType,
                        likeBtn.dataset.contentId,
                        likeBtn
                    );
                }
            }
        });

        // Visibility change handling for auto-refresh
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) {
                this.stopEngagementAutoRefresh();
            } else {
                this.startEngagementAutoRefresh(true);
            }
        });

        // Debounced scroll listener to refresh visible items
        let scrollTimer = null;
        window.addEventListener('scroll', () => {
            if (scrollTimer) clearTimeout(scrollTimer);
            scrollTimer = setTimeout(() => this.refreshVisibleEngagement(), 350);
        }, { passive: true });
    }

    // ===== Reactions (Microsoft Fluent Emoji with text fallback) =====
    allowedReactions() {
        // MUST stay in sync with backend ALLOWED_REACTIONS in engagement_api.py
        return ['like', 'love', 'care', 'haha', 'wow', 'sad', 'angry'];
    }

    getEmojiChar(type) {
        const map = {
            like: '👍',
            love: '❤️',
            care: '🤗',
            haha: '🤣',
            wow:  '😮',
            sad:  '😢',
            angry:'😡'
        };
        return map[type] || '🙂';
    }

    fluentEmojiPath(type) {
        // Expect local APNGs at these paths when available
        return `/static/emoji/fluentui/${type}.png`;
    }

    createFluentEmojiNode(type, sizePx, className) {
        // Try image first; if it fails to load quickly, fall back to native emoji text
        const img = document.createElement('img');
        img.alt = type;
        img.className = className;
        img.width = sizePx;
        img.height = sizePx;
        img.decoding = 'async';
        img.loading = 'eager';
        img.setAttribute('data-reaction-type', type);
        const src = this.fluentEmojiPath(type);
        let settled = false;

        const fallbackToText = () => {
            if (settled) return;
            settled = true;
            const span = document.createElement('span');
            span.className = className.replace('reaction-icon', 'reaction-icon').replace('emoji-option', 'emoji-option');
            span.textContent = this.getEmojiChar(type);
            span.style.fontSize = `${sizePx}px`;
            span.setAttribute('data-reaction-type', type);
            if (img.parentElement) img.replaceWith(span);
        };

        img.onerror = fallbackToText;
        img.onload = () => {
            if (!img.naturalWidth || !img.naturalHeight) {
                fallbackToText();
            } else {
                settled = true;
            }
        };
        // Safety timeout in case the request stalls
        setTimeout(() => {
            if (!settled && (!img.complete || !img.naturalWidth)) {
                fallbackToText();
            }
        }, 1200);

        img.src = src;
        return img;
    }

    showReactionPicker(anchorEl, contentType, contentId) {
        // Remove any existing picker
        if (this._rxnPicker && this._rxnPicker.remove) {
            this._rxnPicker.remove();
        }
        
        // Find the closest post card container to append the picker inside it
        const postCard = anchorEl.closest('.post-card, .reel-container, .feed-card, [data-post-id], [data-reel-id]') || anchorEl.parentElement;
        
        const pop = document.createElement('div');
        pop.className = 'absolute z-50 bg-white dark:bg-gray-800 rounded-xl shadow-xl border border-gray-200 dark:border-gray-700 p-3 flex space-x-3';
        pop.setAttribute('role', 'menu');
        pop.setAttribute('aria-label', 'Choose a reaction');
        
        // Enhanced reaction picker with labels and animation
        pop.innerHTML = this.allowedReactions().map((key) => `
            <button class="reaction-picker-btn group relative w-12 h-12 rounded-full hover:scale-125 transition-all duration-200 flex items-center justify-center hover:bg-gray-100 dark:hover:bg-gray-700"
                    data-action="set-reaction" data-reaction="${key}" data-content-type="${contentType}" data-content-id="${contentId}" 
                    title="${this.getReactionLabel(key)}" aria-label="React with ${this.getReactionLabel(key)}">
                <div class="absolute -top-8 left-1/2 transform -translate-x-1/2 bg-gray-900 text-white text-xs px-2 py-1 rounded opacity-0 group-hover:opacity-100 transition-opacity duration-200 pointer-events-none whitespace-nowrap z-10">
                    ${this.getReactionLabel(key)}
                </div>
            </button>
        `).join('');
        
        // Ensure the container has relative positioning
        const containerStyle = window.getComputedStyle(postCard);
        if (containerStyle.position === 'static') {
            postCard.style.position = 'relative';
        }
        
        postCard.appendChild(pop);
        // Populate each button with Fluent image if available, else text emoji
        pop.querySelectorAll('button[data-action="set-reaction"]').forEach(btn => {
            const key = btn.getAttribute('data-reaction');
            const node = this.createFluentEmojiNode(key, 44, 'emoji-option reaction-emoji');
            btn.appendChild(node);
        });
        this._rxnPicker = pop;
        
        // Position relative to the anchor within the container
        const containerRect = postCard.getBoundingClientRect();
        const anchorRect = anchorEl.getBoundingClientRect();
        const width = pop.offsetWidth || (this.allowedReactions().length * 56);
        const height = pop.offsetHeight || 64;
        
        // Calculate position relative to container
        const relativeLeft = anchorRect.left - containerRect.left + (anchorRect.width / 2) - (width / 2);
        const relativeTop = anchorRect.top - containerRect.top - height - 12;
        
        // Ensure it stays within container bounds
        const maxLeft = postCard.offsetWidth - width - 8;
        const maxTop = postCard.offsetHeight - height - 8;
        
        pop.style.left = `${Math.max(8, Math.min(relativeLeft, maxLeft))}px`;
        pop.style.top = `${Math.max(8, relativeTop)}px`;
        
        // Add entrance animation
        pop.style.opacity = '0';
        pop.style.transform = 'scale(0.8) translateY(10px)';
        setTimeout(() => {
            pop.style.transition = 'all 0.2s ease-out';
            pop.style.opacity = '1';
            pop.style.transform = 'scale(1) translateY(0)';
        }, 10);
        
        const cleanup = (e) => {
            if (!pop.contains(e.target) && e.target !== anchorEl) {
                pop.style.transition = 'all 0.15s ease-in';
                pop.style.opacity = '0';
                pop.style.transform = 'scale(0.8) translateY(10px)';
                setTimeout(() => {
                    if (pop.parentElement) pop.remove();
                }, 150);
                document.removeEventListener('click', cleanup, true);
                this._rxnPicker = null;
            }
        };
        setTimeout(() => document.addEventListener('click', cleanup, true), 0);
    }

    getReactionLabel(type) {
        const labels = {
            like: 'Like',
            love: 'Love',
            care: 'Care',
            haha: 'Haha',
            wow: 'Wow',
            sad: 'Sad',
            angry: 'Angry'
        };
        return labels[type] || type;
    }

    async setReaction(reaction, contentType, contentId) {
        try {
            // Optimistic UI: update emoji immediately across instances
            const key = `${contentType}:${contentId}`;
            if (!this._reactionPrev.has(key)) {
                const btn = document.querySelector(`[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"]`)
                           || document.querySelector(`[data-like][data-type="${contentType}"][data-id="${contentId}"]`);
                let prev = null;
                if (btn) {
                    const existing = btn.querySelector('.reaction-icon');
                    prev = existing ? (existing.getAttribute('data-reaction-type') || (existing.alt || existing.textContent || null)) : null;
                }
                this._reactionPrev.set(key, prev);
            }
            this.updateReactionIconOnly(contentType, contentId, reaction);

            const res = await fetch('/content/api/engagement/reaction/set/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-CSRFToken': this.csrfToken },
                body: JSON.stringify({ content_type: contentType, content_id: contentId, reaction_type: reaction })
            });
            const data = await res.json();
            if (!data.success) throw new Error(data.error || 'Failed to react');
            this.updateReactionUI(contentType, contentId, data.user_reaction, data.reactions);
            // Persist reaction locally for hydration (best-effort; cleared on explicit removal/unlike)
            try {
                const storeKey = this.localStorageReactionKey(contentType, contentId);
                localStorage.setItem(storeKey, data.user_reaction || '');
            } catch (_) {}
            // Also sync like count and liked state on all matching buttons
            if (typeof data.likes_count !== 'undefined') {
                const selector = `[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"], [data-like][data-type="${contentType}"][data-id="${contentId}"]`;
                document.querySelectorAll(selector).forEach(btn => {
                    this.updateLikeUI(btn, true, data.likes_count);
                });
            }
            if (this._rxnPicker && this._rxnPicker.remove) this._rxnPicker.remove();
            this._rxnPicker = null;
            // Clear prev cache on success
            this._reactionPrev.delete(key);
        } catch (err) {
            // Revert optimistic icon if we changed it
            const key = `${contentType}:${contentId}`;
            const prev = this._reactionPrev.get(key);
            if (typeof prev === 'string') {
                this.updateReactionIconOnly(contentType, contentId, prev);
            } else {
                this.clearReactionIconOnly(contentType, contentId);
            }
            this._reactionPrev.delete(key);
            this.showError('Failed to add reaction');
        }
    }

    async removeReaction(contentType, contentId) {
        try {
            // Optimistic: remove icon immediately
            const key = `${contentType}:${contentId}`;
            if (!this._reactionPrev.has(key)) {
                const btn = document.querySelector(`[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"]`)
                           || document.querySelector(`[data-like][data-type="${contentType}"][data-id="${contentId}"]`);
                let prev = null;
                if (btn) {
                    const existing = btn.querySelector('.reaction-icon');
                    prev = existing ? (existing.getAttribute('data-reaction-type') || (existing.alt || existing.textContent || null)) : null;
                }
                this._reactionPrev.set(key, prev);
            }
            this.clearReactionIconOnly(contentType, contentId);

            const res = await fetch('/content/api/engagement/reaction/remove/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-CSRFToken': this.csrfToken },
                body: JSON.stringify({ content_type: contentType, content_id: contentId })
            });
            const data = await res.json();
            if (!data.success) throw new Error(data.error || 'Failed to remove reaction');
            this.updateReactionUI(contentType, contentId, null, data.reactions);
            // Clear stored reaction (but keep liked state) 
            try { localStorage.removeItem(this.localStorageReactionKey(contentType, contentId)); } catch (_) {}
            // Keep like state; sync count if provided
            if (typeof data.likes_count !== 'undefined') {
                const selector = `[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"], [data-like][data-type="${contentType}"][data-id="${contentId}"]`;
                document.querySelectorAll(selector).forEach(btn => {
                    // Assume the user remains liked after removing reaction
                    this.updateLikeUI(btn, btn.classList.contains('liked') || true, data.likes_count);
                });
            }
            if (this._rxnPicker && this._rxnPicker.remove) this._rxnPicker.remove();
            this._rxnPicker = null;
            this._reactionPrev.delete(key);
        } catch (err) {
            // Revert optimistic clear
            const key = `${contentType}:${contentId}`;
            const prev = this._reactionPrev.get(key);
            if (typeof prev === 'string') {
                this.updateReactionIconOnly(contentType, contentId, prev);
            }
            this._reactionPrev.delete(key);
            this.showError('Failed to remove reaction');
        }
    }

    updateReactionIconOnly(contentType, contentId, userReaction) {
        const selector = `[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"], [data-like][data-type="${contentType}"][data-id="${contentId}"]`;
        document.querySelectorAll(selector).forEach(btn => {
            let rxnIcon = btn.querySelector('.reaction-icon');
            const defaultIcons = this.getDefaultLikeIcons(btn);
            const newNode = this.createFluentEmojiNode(userReaction, 24, 'reaction-icon rxn-pill mr-1 reaction-pop');
            if (rxnIcon) {
                rxnIcon.replaceWith(newNode);
            } else {
                btn.prepend(newNode);
            }
            btn.classList.add('has-reaction');
            // A reaction implies liked
            btn.classList.add('liked');
            defaultIcons.forEach(ic => ic.style.display = 'none');
        });
    }

    clearReactionIconOnly(contentType, contentId) {
        const selector = `[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"], [data-like][data-type="${contentType}"][data-id="${contentId}"]`;
        document.querySelectorAll(selector).forEach(btn => {
            const rxnIcon = btn.querySelector('.reaction-icon');
            const defaultIcons = this.getDefaultLikeIcons(btn);
            if (rxnIcon) rxnIcon.remove();
            btn.classList.remove('has-reaction');
            // Keep liked state unchanged here; leave to server sync
            defaultIcons.forEach(ic => ic.style.display = btn.classList.contains('liked') ? 'none' : '');
        });
    }

    updateReactionUI(contentType, contentId, userReaction, summary) {
    let rxnTypes = this.allowedReactions();
    if (summary) {
        // Include any reaction keys returned by backend not in our current list (forward compatibility)
        Object.keys(summary).forEach(k => {
            if (k !== 'total' && !rxnTypes.includes(k)) rxnTypes.push(k);
        });
    }
    const selector = `[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"], [data-like][data-type="${contentType}"][data-id="${contentId}"]`;
        document.querySelectorAll(selector).forEach(btn => {
            // Show a small emoji icon on the Like button
            let rxnIcon = btn.querySelector('.reaction-icon');
            const defaultIcons = this.getDefaultLikeIcons(btn);

            // Only update the button icon when userReaction is explicitly provided (not undefined)
            if (typeof userReaction !== 'undefined') {
                if (userReaction) {
                    if (!rxnIcon) {
                        const node = this.createFluentEmojiNode(userReaction, 24, 'reaction-icon rxn-pill mr-1 reaction-pop');
                        btn.prepend(node);
                    } else {
                        const node = this.createFluentEmojiNode(userReaction, 24, 'reaction-icon rxn-pill mr-1 reaction-pop');
                        rxnIcon.replaceWith(node);
                    }
                    btn.classList.add('has-reaction');
                    // Hide default outline icon when reaction is shown
                    defaultIcons.forEach(ic => ic.style.display = 'none');
                } else {
                    if (rxnIcon) rxnIcon.remove();
                    btn.classList.remove('has-reaction');
                    // If user cleared reaction but the item is still liked, show default like emoji
                    if (btn.classList.contains('liked')) {
                        const node = this.createFluentEmojiNode('like', 24, 'reaction-icon mr-1');
                        node.dataset.autoLike = '1';
                        btn.prepend(node);
                        // Keep default icon hidden since we have a reaction
                        defaultIcons.forEach(ic => ic.style.display = 'none');
                    } else {
                        // Show default outline icon when no reaction and not liked
                        defaultIcons.forEach(ic => ic.style.display = '');
                    }
                }
            }

            // Counters
            const container = btn.closest('[data-content]') || btn.parentElement;
            if (container && summary) {
                // Per request: do not display numeric reaction totals
                const totalEl = container.querySelector('[data-reaction-total]');
                if (totalEl) {
                    totalEl.textContent = '';
                    totalEl.classList.add('hidden');
                }
                rxnTypes.forEach(type => {
                    const el = container.querySelector(`[data-reaction-count="${type}"]`);
                    if (el && typeof summary[type] !== 'undefined') {
                        el.textContent = this.formatCount(summary[type]);
                    }
                });

                // Render reaction cluster as a single rounded card with emojis and counts
                const cluster = container.querySelector('[data-reaction-cluster]');
                if (cluster) {
                    cluster.innerHTML = '';
                    const items = rxnTypes
                        .map(t => ({ type: t, count: summary[t] || 0 }))
                        .filter(x => x.count > 0)
                        .sort((a, b) => b.count - a.count)
                        .slice(0, 3);

                    if (items.length > 0) {
                        const group = document.createElement('span');
                        group.className = 'rxn-chip-group inline-flex items-center rounded-full bg-gray-100 dark:bg-gray-700 text-gray-800 dark:text-gray-200 text-xs px-2 py-0.5';

                        items.forEach((item, idx) => {
                            const itemWrap = document.createElement('span');
                            itemWrap.className = 'rxn-chip-item inline-flex items-center';
                            const iconNode = this.createFluentEmojiNode(item.type, 14, 'rxn-chip-icon');
                            itemWrap.appendChild(iconNode);
                            itemWrap.setAttribute('data-reaction-type', item.type);
                            itemWrap.setAttribute('data-reaction-count', item.count);
                            group.appendChild(itemWrap);
                        });

                        cluster.appendChild(group);

                        // Add hover tooltip and click for details
                        this.addReactionTooltip(cluster, summary);
                        cluster.style.cursor = 'pointer';
                        cluster.setAttribute('data-action', 'show-reaction-details');
                        cluster.setAttribute('data-content-type', contentType);
                        cluster.setAttribute('data-content-id', contentId);
                    }

                    cluster.style.display = items.length ? 'inline-flex' : 'none';
                }
            }
        });
    }

    addReactionTooltip(cluster, summary) {
        // Remove existing tooltip
        const existingTooltip = cluster.querySelector('.reaction-tooltip');
        if (existingTooltip) existingTooltip.remove();
        
        // Create tooltip with reaction breakdown
        const tooltip = document.createElement('div');
        tooltip.className = 'reaction-tooltip absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 bg-gray-900 text-white text-xs px-3 py-2 rounded-lg opacity-0 pointer-events-none transition-opacity duration-200 whitespace-nowrap z-50';
        
        const breakdown = this.allowedReactions()
            .map(type => ({ type, count: summary[type] || 0 }))
            .filter(item => item.count > 0)
            .map(item => `${item.count} ${this.getReactionLabel(item.type)}`)
            .join(', ');
            
        tooltip.textContent = breakdown;
        cluster.style.position = 'relative';
        cluster.appendChild(tooltip);
        
        // Show/hide tooltip on hover
        cluster.addEventListener('mouseenter', () => {
            tooltip.style.opacity = '1';
        });
        cluster.addEventListener('mouseleave', () => {
            tooltip.style.opacity = '0';
        });
    }

    async showReactionDetails(contentType, contentId) {
        try {
            // Fetch detailed reaction data with user info
            const response = await fetch(`/content/api/engagement/${contentType}/${contentId}/reactions/`);
            if (!response.ok) throw new Error('Failed to load reaction details');
            
            // Handle cases where a login page or HTML is returned
            const respCt = response.headers.get('content-type') || '';
            if (!respCt.includes('application/json')) {
                this.showError('Please log in to comment');
                return;
            }

            const data = await response.json();
            if (!data.success) throw new Error(data.error || 'Failed to load reactions');
            
            this.createReactionDetailsModal(data.reactions, contentType, contentId);
        } catch (error) {
            console.error('Error loading reaction details:', error);
            this.showError('Failed to load reaction details');
        }
    }

    createReactionDetailsModal(reactions, contentType, contentId) {
        // Remove existing modal
        const existingModal = document.getElementById('reaction-details-modal');
        if (existingModal) existingModal.remove();
        
        const modal = document.createElement('div');
        modal.id = 'reaction-details-modal';
        modal.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4';
        
        // Group reactions by type
        const groupedReactions = {};
        reactions.forEach(reaction => {
            if (!groupedReactions[reaction.reaction_type]) {
                groupedReactions[reaction.reaction_type] = [];
            }
            groupedReactions[reaction.reaction_type].push(reaction);
        });
        
        const totalCount = reactions.length;
        const reactionTypes = Object.keys(groupedReactions);
        
        modal.innerHTML = `
            <div class="bg-white dark:bg-gray-800 rounded-lg max-w-md w-full max-h-96 overflow-hidden">
                <div class="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700">
                    <h3 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
                        Reactions ${totalCount}
                    </h3>
                    <button class="close-modal text-gray-500 hover:text-gray-700 dark:hover:text-gray-300">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                        </svg>
                    </button>
                </div>
                
                <div class="reaction-tabs border-b border-gray-200 dark:border-gray-700">
                    <div class="flex overflow-x-auto">
                        <button class="reaction-tab active px-4 py-2 text-sm font-medium border-b-2 border-blue-500 text-blue-600" data-tab="all">
                            All ${totalCount}
                        </button>
                        ${reactionTypes.map(type => `
                            <button class="reaction-tab px-4 py-2 text-sm font-medium border-b-2 border-transparent hover:border-gray-300 flex items-center space-x-1" data-tab="${type}">
                                <span class="text-lg">${this.getEmojiChar(type)}</span>
                                <span>${groupedReactions[type].length}</span>
                            </button>
                        `).join('')}
                    </div>
                </div>
                
                <div class="reaction-content overflow-y-auto max-h-64 p-4">
                    <div class="reaction-list space-y-3" data-tab-content="all">
                        ${reactions.map(reaction => this.createReactionUserItem(reaction)).join('')}
                    </div>
                    ${reactionTypes.map(type => `
                        <div class="reaction-list space-y-3 hidden" data-tab-content="${type}">
                            ${groupedReactions[type].map(reaction => this.createReactionUserItem(reaction)).join('')}
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // Handle tab switching
        modal.querySelectorAll('.reaction-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                // Update active tab
                modal.querySelectorAll('.reaction-tab').forEach(t => {
                    t.classList.remove('active', 'border-blue-500', 'text-blue-600');
                    t.classList.add('border-transparent');
                });
                tab.classList.add('active', 'border-blue-500', 'text-blue-600');
                tab.classList.remove('border-transparent');
                
                // Show corresponding content
                const tabName = tab.dataset.tab;
                modal.querySelectorAll('[data-tab-content]').forEach(content => {
                    content.classList.add('hidden');
                });
                modal.querySelector(`[data-tab-content="${tabName}"]`).classList.remove('hidden');
            });
        });
        
        // Handle close
        modal.addEventListener('click', (e) => {
            if (e.target === modal || e.target.closest('.close-modal')) {
                modal.remove();
            }
        });
    }

    createReactionUserItem(reaction) {
        const user = reaction.user;
        const initials = user.full_name ? user.full_name.split(' ').map(n => n[0]).join('').toUpperCase() : 'U';
        
        return `
            <div class="flex items-center space-x-3">
                <div class="flex-shrink-0 relative">
                    ${user.profile_picture ? 
                        `<img src="${user.profile_picture}" alt="${user.full_name || user.username}" class="w-10 h-10 rounded-full object-cover">` :
                        `<div class="w-10 h-10 bg-gradient-to-r from-blue-500 to-purple-600 rounded-full flex items-center justify-center">
                            <span class="text-white text-sm font-bold">${initials}</span>
                        </div>`
                    }
                    <div class="absolute -bottom-1 -right-1 w-6 h-6 bg-white dark:bg-gray-800 rounded-full flex items-center justify-center">
                        <span class="text-lg">${this.getEmojiChar(reaction.reaction_type)}</span>
                    </div>
                </div>
                <div class="flex-1">
                    <p class="text-sm font-medium text-gray-900 dark:text-gray-100">${user.full_name || user.username}</p>
                    <p class="text-xs text-gray-500">${this.formatDate(reaction.created_at)}</p>
                </div>
            </div>
        `;
    }

    async toggleLike(contentType, contentId, element) {
        if (!contentType || !contentId) {
            this.showError('Invalid content information');
            return;
        }

        // Optimistic UI update
        const icon = element.querySelector('i') || element.querySelector('.like-icon');
        const countElement = element.querySelector('.like-count');
        const isLiked = element.classList.contains('liked');
        
        // Update UI immediately
        this.updateLikeUI(element, !isLiked);

        try {
            const response = await fetch('/content/api/engagement/like/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken,
                },
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId
                })
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();

            if (data.success) {
                // Update with server response
                this.updateLikeUI(element, data.is_liked, data.likes_count);
                
                // Show success animation
                this.showLikeAnimation(element, data.is_liked);
                
                // Update all instances of this content
                this.updateAllContentInstances(contentType, contentId, 'like', {
                    is_liked: data.is_liked,
                    likes_count: data.likes_count
                });
            } else {
                throw new Error(data.error || 'Unknown error');
            }
        } catch (error) {
            // Revert optimistic update
            this.updateLikeUI(element, isLiked);
            this.showError('Failed to update like. Please try again.');
        }
    }

    updateLikeUI(element, isLiked, count = null) {
        // We prefer Fluent emoji over the previous red heart icon
        const defaultIcons = this.getDefaultLikeIcons(element);
        const countElement = element.querySelector('.like-count');

        if (isLiked) {
            element.classList.add('liked');
            // Ensure a default like emoji is visible if no explicit reaction icon exists
            let rxnIcon = element.querySelector('.reaction-icon');
            if (!rxnIcon) {
                const node = this.createFluentEmojiNode('like', 24, 'reaction-icon rxn-pill mr-1');
                node.dataset.autoLike = '1';
                element.prepend(node);
                // Hide the default outline icon when reaction is shown
                defaultIcons.forEach(ic => ic.style.display = 'none');
            }
            // Remove legacy color styling
            element.style.color = '';
        } else {
            element.classList.remove('liked');
            // If a reaction icon exists but was auto-added for like, remove it
            const rxnIcon = element.querySelector('.reaction-icon');
            if (rxnIcon && rxnIcon.dataset && rxnIcon.dataset.autoLike === '1') {
                rxnIcon.remove();
            }
            // If an explicitly selected reaction existed (not autoLike) retain it even if like removed only if server logic keeps reaction. Here we trust server to remove reaction on unlike.
            // Show the default outline icons when no reaction
            defaultIcons.forEach(ic => ic.style.display = '');
            element.style.color = '';
        }

        if (count !== null && countElement) {
            countElement.textContent = this.formatCount(count);
        }
    }

    // Collect potential default like outline icons (supports feather pre/post replacement)
    getDefaultLikeIcons(root) {
        const set = new Set();
        root.querySelectorAll('.like-icon').forEach(n => set.add(n));
        root.querySelectorAll('svg.feather.feather-thumbs-up').forEach(n => set.add(n));
        root.querySelectorAll('[data-feather="thumbs-up"]').forEach(n => set.add(n));
        return Array.from(set);
    }

    // ===== Local Reaction Persistence (Client Hydration) =====
    localStorageReactionKey(contentType, contentId) {
        // Optionally could include user id if embedded in meta
        return `bb_rxn:${contentType}:${contentId}`;
    }

    hydrateStoredReactions() {
        const buttons = document.querySelectorAll('[data-action="like"][data-content-type][data-content-id]');
        buttons.forEach(btn => {
            if (btn.querySelector('.reaction-icon')) return; // already hydrated
            const ct = btn.dataset.contentType;
            const cid = btn.dataset.contentId;
            if (!ct || !cid) return;
            try {
                const stored = localStorage.getItem(this.localStorageReactionKey(ct, cid));
                if (stored && stored !== 'null' && stored !== 'undefined') {
                    this.updateReactionIconOnly(ct, cid, stored);
                }
            } catch (_) {}
        });
    }

    showLikeAnimation(element, isLiked) {
        if (isLiked) {
            // Find the closest post card container to ensure animation stays within bounds
            const postCard = element.closest('.post-card, .reel-container, .feed-card, [data-post-id], [data-reel-id]') || element.parentElement;
            
            // Create a floating Fluent thumbs-up emoji animation
            const floatWrap = document.createElement('div');
            floatWrap.className = 'absolute pointer-events-none z-40';
            floatWrap.style.cssText = `
                top: -20px;
                left: 50%;
                transform: translateX(-50%);
                animation: heartFloat 1s ease-out forwards;
            `;

            const emoji = this.createFluentEmojiNode('like', 28, 'reaction-icon');
            floatWrap.appendChild(emoji);

            // Ensure the element has relative positioning for the animation
            const currentPosition = window.getComputedStyle(element).position;
            if (currentPosition === 'static') {
                element.style.position = 'relative';
            }
            element.appendChild(floatWrap);

            setTimeout(() => floatWrap.remove(), 1000);
        }
    }

    showCommentForm(contentType, contentId, target) {
        console.log('🎯 showCommentForm called:', { contentType, contentId, target });
        
        try {
            // Find the comment section for this content (ID-based first)
            let commentSection = document.querySelector(`#comments-${contentType}-${contentId}`);

            // Fallback: search within the closest content card
            if (!commentSection) {
                const card = target.closest('.post-card, .reel-container, .feed-card, [data-post-id], [data-reel-id]') || document;
                commentSection = card.querySelector(`#comments-${contentType}-${contentId}`) || card.querySelector('.comments-section');
                // If still not found, create a minimal comments section on the fly under the action bar
                if (!commentSection && card && card.querySelector('[data-content]')) {
                    commentSection = this.createCommentsSection(contentType, contentId, card);
                }
            }
            
            console.log('🔍 Comment section found:', commentSection);
            
            if (!commentSection) {
                console.warn(`Comment section not found for ${contentType} ${contentId}`);
                return;
            }

            // Toggle visibility
            const currentlyHidden = commentSection.style.display === 'none' || getComputedStyle(commentSection).display === 'none';
            if (currentlyHidden) {
                console.log('📖 Showing comment section');
                commentSection.style.display = 'block';
                
                // Focus on the comment input
                setTimeout(() => {
                    const commentInput = commentSection.querySelector('textarea, input[type="text"]');
                    if (commentInput) {
                        commentInput.focus();
                        console.log('🎯 Focused on comment input');
                    }
                }, 100);
                
                // Update button state
                this.updateCommentButtonState(target, true);
                
                // Load comments if not already loaded
                this.loadComments(contentType, contentId, target);
            } else {
                console.log('📕 Hiding comment section');
                commentSection.style.display = 'none';
                this.updateCommentButtonState(target, false);
            }
        } catch (error) {
            console.error('Error showing comment form:', error);
            this.showError('Unable to show comments');
        }
    }

    createCommentsSection(contentType, contentId, card) {
        try {
            const section = document.createElement('div');
            section.className = 'comments-section border-t border-gray-200 dark:border-gray-600';
            section.id = `comments-${contentType}-${contentId}`;
            section.style.display = 'none';

            section.innerHTML = `
                <div class="p-4 border-b border-gray-200 dark:border-gray-600">
                    <form class="comment-form flex space-x-3" data-content-type="${contentType}" data-content-id="${contentId}">
                        <div class="flex-1">
                            <textarea name="comment" placeholder="Write a comment..." rows="2"
                                class="w-full p-2 border border-gray-300 dark:border-gray-600 rounded-lg resize-none bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100"></textarea>
                            <div class="flex justify-end mt-2">
                                <button type="submit" data-action="submit-comment"
                                    class="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors">Post</button>
                            </div>
                        </div>
                    </form>
                </div>
                <div class="comments-container p-4 space-y-3">
                    <div class="text-center py-4 text-gray-500">No comments yet</div>
                </div>
            `;

            // Insert after the action buttons container if present, else at end of card
            const actionBar = card.querySelector('[data-content]');
            if (actionBar && actionBar.parentElement) {
                actionBar.parentElement.insertAdjacentElement('afterend', section);
            } else {
                card.appendChild(section);
            }
            return section;
        } catch (e) {
            console.warn('Failed to create comments section', e);
            return null;
        }
    }

    updateCommentButtonState(button, isActive) {
        const icon = button.querySelector('i');
        if (icon) {
            if (isActive) {
                icon.classList.remove('far');
                icon.classList.add('fas');
                button.classList.add('text-blue-600');
                button.classList.remove('text-gray-600');
            } else {
                icon.classList.remove('fas');
                icon.classList.add('far');
                button.classList.remove('text-blue-600');
                button.classList.add('text-gray-600');
            }
        }
    }

    async loadComments(contentType, contentId, target) {
        try {
            // Find comments container by ID first, then relative to the clicked card
            let commentsContainer = document.querySelector(`#comments-${contentType}-${contentId} .comments-container`);
            if (!commentsContainer) {
                const card = target.closest('.post-card, .reel-container, .feed-card, [data-post-id], [data-reel-id]') || document;
                commentsContainer = card.querySelector(`#comments-${contentType}-${contentId} .comments-container`) || card.querySelector('.comments-section .comments-container');
            }
            
            if (!commentsContainer) return;

            // Skip only if actual comments are already present
            if (commentsContainer.querySelector('.comment, .comment-item')) return;

            // Show loading
            commentsContainer.innerHTML = '<div class="text-center py-4 text-gray-500">Loading comments...</div>';

            const response = await fetch(`/content/api/engagement/${contentType}/${contentId}/comments/`);

            // If the server didn't respond OK, prefer a calm fallback instead of a scary error
            if (!response.ok) {
                commentsContainer.innerHTML = '<div class="text-center py-4 text-gray-500">No comments yet</div>';
                return;
            }

            // Some setups may redirect to HTML (e.g., auth) – only parse JSON when content-type is JSON
            const ct = response.headers.get('content-type') || '';
            if (!ct.includes('application/json')) {
                commentsContainer.innerHTML = '<div class="text-center py-4 text-gray-500">No comments yet</div>';
                return;
            }

            const data = await response.json();

            if (data && data.success && Array.isArray(data.comments)) {
                this.renderComments(commentsContainer, data.comments);
            } else {
                commentsContainer.innerHTML = '<div class="text-center py-4 text-gray-500">No comments yet</div>';
            }
        } catch (error) {
            console.error('Error loading comments:', error);
            const commentsContainer = document.querySelector(`#comments-${contentType}-${contentId} .comments-container`);
            if (commentsContainer) {
                // Keep UI friendly even on errors
                commentsContainer.innerHTML = '<div class="text-center py-4 text-gray-500">No comments yet</div>';
            }
        }
    }

    renderComments(container, comments) {
        if (!comments || comments.length === 0) {
            container.innerHTML = '<div class="text-center py-4 text-gray-500">No comments yet</div>';
            return;
        }

        const commentsHtml = comments.map(comment => {
            const author = comment.author || {};
            const initials = (author.full_name || author.username || '?')
                .split(' ')
                .map(s => s.charAt(0))
                .slice(0, 2)
                .join('')
                .toUpperCase();
            return `
            <div class="comment flex space-x-3 mb-4" data-comment-id="${comment.id}">
                <div class="flex-shrink-0">
                    ${author.profile_picture ? 
                        `<img src="${author.profile_picture}" alt="${author.full_name || author.username || ''}" class="w-8 h-8 rounded-full object-cover">` :
                        `<div class="w-8 h-8 bg-gradient-to-r from-blue-500 to-purple-600 rounded-full flex items-center justify-center">
                            <span class="text-white text-xs font-bold">${initials}</span>
                        </div>`
                    }
                </div>
                <div class="flex-1">
                    <div class="bg-gray-50 rounded-lg px-3 py-2">
                        <p class="font-medium text-sm text-gray-900">${author.full_name || author.username || 'User'}</p>
                        <p class="text-sm text-gray-700">${this.escapeHtml(comment.content)}</p>
                    </div>
                    <div class="flex items-center space-x-4 mt-1">
                        <span class="text-xs text-gray-500">${this.formatDate(comment.created_at)}</span>
                        <button class="text-xs text-gray-500 hover:text-blue-600" data-action="like-comment" data-comment-id="${comment.id}">
                            <i class="fas fa-thumbs-up mr-1"></i>
                            <span class="like-count">${comment.likes_count || 0}</span>
                        </button>
                        <button class="text-xs text-gray-500 hover:text-blue-600" data-action="reply-comment" data-comment-id="${comment.id}">Reply</button>
                    </div>
                </div>
            </div>`;
        }).join('');

        container.innerHTML = commentsHtml;
    }

    showReplyForm(target) {
        try {
            const commentId = target.dataset.commentId;
            const commentElement = target.closest('.comment');
            
            if (!commentElement) {
                console.warn('Comment element not found');
                return;
            }

            // Check if reply form already exists
            let replyForm = commentElement.querySelector('.reply-form');
            
            if (replyForm) {
                // Toggle existing form
                replyForm.style.display = replyForm.style.display === 'none' ? 'block' : 'none';
                return;
            }

            // Create new reply form; infer content info from surrounding comments section
            const section = commentElement.closest('.comments-section');
            let inferredType = null;
            let inferredId = null;
            if (section && section.id && section.id.startsWith('comments-')) {
                const parts = section.id.split('-');
                // parts: ["comments", contentType, ...UUID parts]
                inferredType = parts[1];
                inferredId = parts.slice(2).join('-');
            }

            const replyFormHtml = `
                <div class="reply-form mt-3 ml-11">
                    <form class="comment-form flex space-x-2" data-content-type="${inferredType || ''}" data-content-id="${inferredId || ''}" data-parent-id="${commentId}">
                        <div class="flex-shrink-0">
                            <div class="w-6 h-6 bg-gradient-to-r from-blue-500 to-purple-600 rounded-full flex items-center justify-center">
                                <span class="text-white text-xs font-bold">U</span>
                            </div>
                        </div>
                        <div class="flex-1">
                            <input type="text" 
                                   name="comment" 
                                   placeholder="Write a reply..." 
                                   class="w-full px-3 py-1 border border-gray-200 rounded-full text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                                   required>
                        </div>
                        <button type="submit" class="bg-blue-500 hover:bg-blue-600 text-white px-3 py-1 rounded-full text-xs font-medium transition-colors">
                            Reply
                        </button>
                    </form>
                </div>
            `;

            commentElement.insertAdjacentHTML('beforeend', replyFormHtml);
            
            // Focus on the input
            const input = commentElement.querySelector('.reply-form input');
            if (input) {
                input.focus();
            }
        } catch (error) {
            console.error('Error showing reply form:', error);
            this.showError('Unable to show reply form');
        }
    }

    async submitComment(formOrElement) {
        const form = formOrElement.tagName === 'FORM' ? formOrElement : formOrElement.closest('form');
        const submitBtn = form.querySelector('[data-action="submit-comment"]') || form.querySelector('button[type="submit"]');
        
        const contentType = form.dataset.contentType;
        const contentId = form.dataset.contentId;
        const parentId = form.dataset.parentId || null;
        const commentText = form.querySelector('textarea, input[type="text"]')?.value?.trim();

        if (!commentText) {
            this.showError('Please enter a comment');
            return;
        }

        // Enforce 200-word limit client-side for better UX
        const words = commentText.trim().split(/\s+/).filter(Boolean);
        if (words.length > 200) {
            this.showError('Comment is too long (maximum 200 words)');
            return;
        }

        const originalText = submitBtn.textContent;
        submitBtn.disabled = true;
        submitBtn.textContent = 'Posting...';

        try {
            const response = await fetch('/content/api/engagement/comment/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken,
                },
                credentials: 'same-origin',
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId,
                    comment: commentText,
                    parent_id: parentId
                })
            });

            if (!response.ok) {
                let message = 'Failed to post comment. Please try again.';
                if (response.status === 401) message = 'Please log in to comment';
                else if (response.status === 403) message = 'Session expired. Please refresh and try again.';
                try {
                    const maybeJson = response.headers.get('content-type') || '';
                    if (maybeJson.includes('application/json')) {
                        const errData = await response.json();
                        if (errData && errData.error) message = errData.error;
                    }
                } catch (_) { /* ignore body parse errors */ }
                this.showError(message);
                return;
            }

            const data = await response.json();

            if (data.success) {
                form.reset();
                // Updated to pass content context for proper targeting
                this.addCommentToUI(data.comment, parentId, contentType, contentId);
                this.updateCommentCount(contentType, contentId, data.comments_count);
                this.showSuccess('Comment posted successfully');
                if (parentId) {
                    // Hide reply form when it's a reply
                    form.style.display = 'none';
                } else {
                    // For top-level comment: close the whole comments section (the "comment box")
                    const sectionById = document.querySelector(`#comments-${contentType}-${contentId}`);
                    const section = sectionById || form.closest('.comments-section');
                    if (section) {
                        section.style.display = 'none';
                    }
                    // Reset the comment button active state
                    const commentBtn = document.querySelector(`[data-action="comment"][data-content-type="${contentType}"][data-content-id="${contentId}"]`);
                    if (commentBtn) {
                        this.updateCommentButtonState(commentBtn, false);
                    }
                }
            } else {
                // Show server-provided error (e.g., 200-word limit) for better feedback
                this.showError(data.error || 'Failed to post comment. Please try again.');
                return;
            }
        } catch (error) {
            console.error('Comment error:', error);
            // If error contains a useful message, display it; otherwise fallback
            if (error && error.message && !/^HTTP\s\d+/.test(error.message)) {
                this.showError(error.message);
            } else {
                this.showError('Failed to post comment. Please try again.');
            }
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = originalText;
        }
    }

    addCommentToUI(comment, parentId, contentType, contentId) {
        const commentHTML = this.createCommentHTML(comment);
        if (parentId) {
            const parentComment = document.querySelector(`[data-comment-id="${parentId}"]`);
            if (parentComment) {
                let repliesContainer = parentComment.querySelector('.replies-container');
                if (!repliesContainer) {
                    repliesContainer = document.createElement('div');
                    repliesContainer.className = 'replies-container ml-8 mt-2 space-y-2';
                    parentComment.appendChild(repliesContainer);
                }
                repliesContainer.insertAdjacentHTML('beforeend', commentHTML);
            }
        } else {
            const commentsContainer = document.querySelector(`#comments-${contentType}-${contentId} .comments-container`);
            if (commentsContainer) {
                commentsContainer.insertAdjacentHTML('afterbegin', commentHTML);
            }
        }
    }

    createCommentHTML(comment) {
        const author = comment.author || {};
        const initials = (author.full_name || author.username || '?')
            .split(' ')
            .map(s => s.charAt(0))
            .slice(0, 2)
            .join('')
            .toUpperCase();
        return `
            <div class="comment-item bg-gray-50 dark:bg-gray-800 rounded-lg p-3" data-comment-id="${comment.id}">
                <div class="flex items-start space-x-3">
                    <div class="flex-shrink-0">
                        ${author.profile_picture 
                            ? `<img src="${author.profile_picture}" alt="${author.full_name || author.username || ''}" class="w-8 h-8 rounded-full">`
                            : `<div class="w-8 h-8 rounded-full bg-purple-500 flex items-center justify-center text-white font-semibold text-sm">${initials}</div>`
                        }
                    </div>
                    <div class="flex-1">
                        <div class="flex items-center space-x-2">
                            <span class="font-semibold text-sm">${author.full_name || author.username || 'User'}</span>
                            <span class="text-xs text-gray-500">${this.formatDate(comment.created_at)}</span>
                        </div>
                        <p class="text-sm mt-1">${this.escapeHtml(comment.content)}</p>
                        <div class="flex items-center space-x-4 mt-2">
                            <button class="text-xs text-gray-500 hover:text-purple-600" data-action="reply-comment" data-comment-id="${comment.id}">Reply</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async toggleSave(contentType, contentId, element) {
        if (!contentType || !contentId) {
            this.showError('Invalid content information');
            return;
        }

        // Optimistic UI update
        const icon = element.querySelector('.save-icon') || element.querySelector('i');
        const isSaved = element.classList.contains('saved');
        
        // Update UI immediately
        this.updateSaveUI(element, !isSaved);

        try {
            const response = await fetch('/content/api/engagement/save/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken,
                },
                credentials: 'same-origin',
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId
                })
            });

            // If not OK or content-type isn't JSON (e.g., redirect to login), handle gracefully
            const ct = response.headers.get('content-type') || '';
            if (!response.ok || !ct.includes('application/json')) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();

            if (data.success) {
                // Update with server response
                this.updateSaveUI(element, data.is_saved, data.saves_count);
                
                // Show success message
                this.showSuccess(data.message);
                
                // Update all instances
                this.updateAllContentInstances(contentType, contentId, 'save', {
                    is_saved: data.is_saved,
                    saves_count: data.saves_count
                });
            } else {
                throw new Error(data.error || 'Unknown error');
            }
        } catch (error) {
            console.error('Save error:', error);
            
            // Revert optimistic update
            this.updateSaveUI(element, isSaved);
            if (String(error).includes('401') || String(error).includes('403')) {
                this.showError('Please sign in to save items.');
            } else {
                this.showError('Failed to save content. Please try again.');
            }
        }
    }

    updateSaveUI(element, isSaved, count = null) {
        const icon = element.querySelector('.save-icon') || element.querySelector('i');
        const countElement = element.querySelector('.save-count');
        const labelEl = element.querySelector('[data-save-label]');

        // Toggle saved class for styling hooks
        element.classList.toggle('saved', !!isSaved);

        // Handle Feather SVG or <i> fallback
        if (icon) {
            // Normalize by removing potential color classes first
            icon.classList.remove('text-gray-600', 'text-gray-700', 'text-gray-400', 'text-purple-500', 'text-yellow-500');
            if (isSaved) {
                // Use a highlighted color and fill for saved state
                icon.classList.add('text-yellow-500');
                // If this is an SVG (Feather), set fill to currentColor for a "filled" look
                if (icon.tagName.toLowerCase() === 'svg') {
                    icon.style.fill = 'currentColor';
                } else {
                    // Fallback for <i> based icons
                    icon.classList.add('fas', 'fa-bookmark');
                }
            } else {
                // Revert to neutral color and remove fill
                icon.classList.add('text-gray-600');
                if (icon.tagName.toLowerCase() === 'svg') {
                    icon.style.fill = '';
                } else {
                    icon.classList.remove('fas');
                    icon.classList.add('far');
                }
            }
        }

        if (labelEl) {
            labelEl.textContent = isSaved ? 'Saved' : (labelEl.dataset.defaultText || 'Save');
        }

        if (count !== null && countElement) {
            countElement.textContent = this.formatCount(count);
        }
    }

    showShareModal(contentType, contentId, element) {
        const modal = this.createShareModal(contentType, contentId);
        document.body.appendChild(modal);
        
        // Show modal with animation
        setTimeout(() => modal.classList.add('show'), 10);
        
        // Handle close
        modal.addEventListener('click', (e) => {
            if (e.target === modal || e.target.closest('.close-modal')) {
                this.closeModal(modal);
            }
        });
    }

    createShareModal(contentType, contentId) {
        const modal = document.createElement('div');
        modal.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 opacity-0 transition-opacity duration-300';
        modal.innerHTML = `
            <div class="bg-white dark:bg-gray-800 rounded-lg p-6 max-w-md w-full mx-4 transform transition-transform duration-300 scale-95">
                <div class="flex justify-between items-center mb-4">
                    <h3 class="text-lg font-semibold">Share ${contentType}</h3>
                    <button class="close-modal text-gray-500 hover:text-gray-700">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                
                <div class="space-y-3">
                    <button class="w-full flex items-center space-x-3 p-3 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
                            data-action="share-platform" data-platform="copy" data-content-type="${contentType}" data-content-id="${contentId}">
                        <i class="fas fa-link text-gray-600"></i>
                        <span>Copy Link</span>
                    </button>
                    
                    <button class="w-full flex items-center space-x-3 p-3 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
                            data-action="share-platform" data-platform="facebook" data-content-type="${contentType}" data-content-id="${contentId}">
                        <i class="fab fa-facebook-f text-blue-600"></i>
                        <span>Share on Facebook</span>
                    </button>
                    
                    <button class="w-full flex items-center space-x-3 p-3 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
                            data-action="share-platform" data-platform="twitter" data-content-type="${contentType}" data-content-id="${contentId}">
                        <i class="fab fa-twitter text-blue-400"></i>
                        <span>Share on Twitter</span>
                    </button>
                    
                    <button class="w-full flex items-center space-x-3 p-3 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
                            data-action="share-platform" data-platform="linkedin" data-content-type="${contentType}" data-content-id="${contentId}">
                        <i class="fab fa-linkedin-in text-blue-700"></i>
                        <span>Share on LinkedIn</span>
                    </button>
                    
                    <button class="w-full flex items-center space-x-3 p-3 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
                            data-action="share-platform" data-platform="whatsapp" data-content-type="${contentType}" data-content-id="${contentId}">
                        <i class="fab fa-whatsapp text-green-500"></i>
                        <span>Share on WhatsApp</span>
                    </button>
                </div>
            </div>
        `;
        return modal;
    }

    async shareToExternal(element) {
        const platform = element.dataset.platform;
        const contentType = element.dataset.contentType;
        const contentId = element.dataset.contentId;
        
        const url = `${window.location.origin}/content/${contentType}/${contentId}/`;
        const text = `Check out this ${contentType} on BizBook!`;

        switch (platform) {
            case 'copy':
                try {
                    await navigator.clipboard.writeText(url);
                    this.showSuccess('Link copied to clipboard!');
                } catch (error) {
                    // Fallback for older browsers
                    const textarea = document.createElement('textarea');
                    textarea.value = url;
                    document.body.appendChild(textarea);
                    textarea.select();
                    document.execCommand('copy');
                    document.body.removeChild(textarea);
                    this.showSuccess('Link copied to clipboard!');
                }
                break;
                
            case 'facebook':
                window.open(`https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`, '_blank');
                break;
                
            case 'twitter':
                window.open(`https://twitter.com/intent/tweet?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text)}`, '_blank');
                break;
                
            case 'linkedin':
                window.open(`https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`, '_blank');
                break;
                
            case 'whatsapp':
                window.open(`https://wa.me/?text=${encodeURIComponent(text + ' ' + url)}`, '_blank');
                break;
        }

        // Track share in backend
        try {
            await fetch('/content/api/engagement/share/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken,
                },
                body: JSON.stringify({
                    content_type: contentType,
                    content_id: contentId,
                    share_type: 'external',
                    platform: platform
                })
            });
        } catch (error) {
            console.warn('Failed to track share:', error);
        }

        // Close modal
        const modal = element.closest('.fixed');
        if (modal) this.closeModal(modal);
    }

    closeModal(modal) {
        modal.classList.remove('show');
        setTimeout(() => modal.remove(), 300);
    }

    updateAllContentInstances(contentType, contentId, action, data) {
        const selectors = [
            `[data-content-type="${contentType}"][data-content-id="${contentId}"]`,
            `[data-${contentType}-id="${contentId}"]`
        ];

        selectors.forEach(selector => {
            const elements = document.querySelectorAll(selector);
            elements.forEach(element => {
                if (action === 'like' && element.dataset.action === 'like') {
                    this.updateLikeUI(element, data.is_liked, data.likes_count);
                } else if (action === 'save' && element.dataset.action === 'save') {
                    this.updateSaveUI(element, data.is_saved, data.saves_count);
                }
            });
        });
    }

    formatCount(count) {
        if (count >= 1000000) {
            return (count / 1000000).toFixed(1) + 'M';
        } else if (count >= 1000) {
            return (count / 1000).toFixed(1) + 'K';
        }
        return count.toString();
    }

    formatDate(dateString) {
        const date = new Date(dateString);
        const now = new Date();
        const diff = now - date;
        
        const minutes = Math.floor(diff / 60000);
        const hours = Math.floor(diff / 3600000);
        const days = Math.floor(diff / 86400000);
        
        if (minutes < 1) return 'now';
        if (minutes < 60) return `${minutes}m`;
        if (hours < 24) return `${hours}h`;
        if (days < 7) return `${days}d`;
        
        return date.toLocaleDateString();
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    showSuccess(message) {
        this.showNotification(message, 'success');
    }

    showError(message) {
        this.showNotification(message, 'error');
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `fixed top-4 right-4 z-50 p-4 rounded-lg shadow-lg transition-all duration-300 transform translate-x-full ${
            type === 'success' ? 'bg-green-500 text-white' :
            type === 'error' ? 'bg-red-500 text-white' :
            'bg-blue-500 text-white'
        }`;
        notification.textContent = message;
        
        document.body.appendChild(notification);
        
        // Show notification
        setTimeout(() => notification.classList.remove('translate-x-full'), 100);
        
        // Hide notification
        setTimeout(() => {
            notification.classList.add('translate-x-full');
            setTimeout(() => notification.remove(), 300);
        }, 3000);
    }

    async loadUserEngagementStates() {
        // Load initial engagement states for visible content
        const contentElements = document.querySelectorAll('[data-content-type][data-content-id]');
        const contentData = new Map();

        contentElements.forEach(element => {
            const type = element.dataset.contentType;
            const id = element.dataset.contentId;
            if (type && id) {
                const key = `${type}:${id}`;
                if (!contentData.has(key)) {
                    contentData.set(key, { type, id });
                }
            }
        });

        // Load engagement data for each unique content
        for (const [key, content] of contentData) {
            try {
                const response = await fetch(`/content/api/engagement/${content.type}/${content.id}/`);
                if (response.ok) {
                    const data = await response.json();
                    if (data.success) {
                        this.updateContentEngagement(content.type, content.id, data.engagement);
                    }
                }
            } catch (error) {
                console.warn(`Failed to load engagement for ${key}:`, error);
            }
        }
    }

    updateContentEngagement(contentType, contentId, engagement) {
        const elements = document.querySelectorAll(`[data-content-type="${contentType}"][data-content-id="${contentId}"]`);
        
        // Extract user engagement data from the nested structure
        const userEngagement = engagement.user_engagement || {};
        const userLiked = userEngagement.is_liked || false;
        const userSaved = userEngagement.is_saved || false;
        const userReaction = userEngagement.user_reaction || null;
        
        elements.forEach(element => {
            const action = element.dataset.action;
            // Mark that we loaded engagement for this element
            element.setAttribute('data-engagement-loaded', '1');
            
            if (action === 'like') {
                this.updateLikeUI(element, userLiked, engagement.likes_count);
                // Also update reaction icon/counters for the like button on initial load
                if (engagement && typeof userReaction !== 'undefined' && engagement.reactions) {
                    this.updateReactionUI(contentType, contentId, userReaction, engagement.reactions);
                }
            } else if (action === 'save') {
                this.updateSaveUI(element, userSaved, engagement.saves_count);
            }
            
            // Update count displays
            const countElement = element.querySelector('.count');
            if (countElement) {
                let count = 0;
                switch (action) {
                    case 'like': count = engagement.likes_count; break;
                    case 'comment': count = engagement.comments_count; break;
                    case 'share': count = engagement.shares_count; break;
                    case 'save': count = engagement.saves_count; break;
                }
                countElement.textContent = this.formatCount(count);
            }
        });

        // If there are dedicated reaction counters outside buttons, update them too
        if (engagement && engagement.reactions) {
            this.updateReactionUI(contentType, contentId, userReaction, engagement.reactions);
        }
    }

    // --- Hydration & Reconciliation Helpers ---
    observeDynamicContent() {
        if (this._contentObserver) return; // singleton
        const observer = new MutationObserver((mutations) => {
            let needsScan = false;
            for (const m of mutations) {
                if (m.addedNodes && m.addedNodes.length) {
                    needsScan = true; break;
                }
            }
            if (needsScan) {
                // Debounce scans
                clearTimeout(this._scanTimeout);
                this._scanTimeout = setTimeout(() => this.scanForNewContent(), 120);
            }
        });
        observer.observe(document.body, { childList: true, subtree: true });
        this._contentObserver = observer;
    }

    scanForNewContent() {
        const buttons = document.querySelectorAll('[data-action="like"][data-content-type][data-content-id]:not([data-engagement-loaded])');
        const toFetch = new Map();
        buttons.forEach(btn => {
            const ct = btn.dataset.contentType;
            const cid = btn.dataset.contentId;
            if (ct && cid) {
                const key = `${ct}:${cid}`;
                if (!toFetch.has(key)) toFetch.set(key, { ct, cid });
            }
        });
        if (toFetch.size) {
            toFetch.forEach(({ ct, cid }) => {
                this.fetchAndHydrateSingle(ct, cid);
            });
        }
    }

    async fetchAndHydrateSingle(contentType, contentId) {
        try {
            const res = await fetch(`/content/api/engagement/${contentType}/${contentId}/`);
            if (!res.ok) return;
            const data = await res.json();
            if (data && data.success && data.engagement) {
                this.updateContentEngagement(contentType, contentId, data.engagement);
            }
        } catch (e) {
            // Silent; hydration is best-effort
        }
    }

    reconcileMissingReactions() {
        // For each liked button without a reaction icon but API says user_reaction in flattened keys
        const likeButtons = document.querySelectorAll('[data-action="like"][data-content-type][data-content-id]');
        likeButtons.forEach(btn => {
            if (btn.querySelector('.reaction-icon')) return; // already has emoji
            const ct = btn.dataset.contentType;
            const cid = btn.dataset.contentId;
            if (!ct || !cid) return;
            // If we already marked engagement loaded and still no reaction icon, fetch once more
            if (btn.hasAttribute('data-engagement-loaded')) {
                this.fetchAndHydrateSingle(ct, cid);
            }
        });
    }

    updateCommentCount(contentType, contentId, count) {
        // Update the comment count for all buttons representing this content
        document.querySelectorAll(`[data-action="comment"][data-content-type="${contentType}"][data-content-id="${contentId}"] .comment-count`).forEach(el => {
            el.textContent = this.formatCount(count);
        });
    }

    // ==== Auto-refresh for engagement (reactions pill) ====
    startEngagementAutoRefresh(runImmediately = false) {
        if (this._engagementTimer) return;
        // Poll every 10s; can tune later
        if (runImmediately) this.refreshVisibleEngagement();
        this._engagementTimer = setInterval(() => this.refreshVisibleEngagement(), 10000);
    }

    stopEngagementAutoRefresh() {
        if (this._engagementTimer) {
            clearInterval(this._engagementTimer);
            this._engagementTimer = null;
        }
    }

    isElementInViewport(el) {
        if (!el) return false;
        const rect = el.getBoundingClientRect();
        const vh = window.innerHeight || document.documentElement.clientHeight;
        const vw = window.innerWidth || document.documentElement.clientWidth;
        // Consider visible if at least top area intersects viewport
        return rect.bottom > 0 && rect.top < vh && rect.right > 0 && rect.left < vw;
    }

    async refreshVisibleEngagement() {
        try {
            // Collect unique content from visible like buttons
            const likeButtons = Array.from(document.querySelectorAll('[data-action="like"],[data-like]'));
            const visible = likeButtons.filter(btn => this.isElementInViewport(btn));
            const seen = new Set();
            const toFetch = [];
            visible.forEach(btn => {
                const type = btn.getAttribute('data-content-type') || btn.getAttribute('data-type');
                const id = btn.getAttribute('data-content-id') || btn.getAttribute('data-id');
                if (!type || !id) return;
                const key = `${type}:${id}`;
                if (!seen.has(key)) {
                    seen.add(key);
                    toFetch.push({ type, id });
                }
            });

            // Fetch sequentially to avoid bursts; small lists per viewport
            for (const item of toFetch) {
                await this.fetchAndApplyEngagement(item.type, item.id);
            }
        } catch (e) {
            // Non-fatal
            console.debug('Engagement auto-refresh error', e);
        }
    }

    async fetchAndApplyEngagement(contentType, contentId) {
        const res = await fetch(`/content/api/engagement/${contentType}/${contentId}/`);
        if (!res.ok) return;
        const data = await res.json();
        if (!data || !data.success) return;
        const engagement = data.engagement;
        if (!engagement) return;
        // Update reaction UI and like state/counts
        const userEngagement = engagement.user_engagement || {};
        const userReaction = userEngagement.user_reaction || null;
        const userLiked = userEngagement.is_liked || false;
        const userSaved = userEngagement.is_saved || false;
        
        this.updateReactionUI(contentType, contentId, userReaction, engagement.reactions);
        const likeBtns = document.querySelectorAll(`[data-action="like"][data-content-type="${contentType}"][data-content-id="${contentId}"], [data-like][data-type="${contentType}"][data-id="${contentId}"]`);
        likeBtns.forEach(btn => this.updateLikeUI(btn, userLiked, engagement.likes_count));
        // Save counts if present
        const saveBtns = document.querySelectorAll(`[data-action="save"][data-content-type="${contentType}"][data-content-id="${contentId}"], [data-save][data-type="${contentType}"][data-id="${contentId}"]`);
        saveBtns.forEach(btn => this.updateSaveUI(btn, userSaved, engagement.saves_count));
    }

    // ==== Realtime updates over WebSocket ====
    initRealtimeUpdates() {
        try {
            const scheme = (location.protocol === 'https:') ? 'wss' : 'ws';
            const url = `${scheme}://${location.host}/ws/engagement/`;
            const ws = new WebSocket(url);
            this._engWS = ws;
            this._wsBackoff = 1000; // start at 1s

            ws.onopen = () => {
                // Reduce polling when socket is live
                this.stopEngagementAutoRefresh();
                // Reset backoff
                this._wsBackoff = 1000;
                // Subscribe to visible content
                this._sendEngagementSubscriptions();
                // Re-subscribe on scroll (debounced)
                let debounce;
                window.addEventListener('scroll', () => {
                    clearTimeout(debounce);
                    debounce = setTimeout(() => this._sendEngagementSubscriptions(), 400);
                }, { passive: true });
                document.addEventListener('visibilitychange', () => {
                    if (!document.hidden) this._sendEngagementSubscriptions();
                });
                // Heartbeat
                if (this._wsPing) clearInterval(this._wsPing);
                this._wsPing = setInterval(() => {
                    try { this._engWS?.readyState === 1 && this._engWS.send(JSON.stringify({ type: 'ping' })); } catch {}
                }, 15000);
            };

            ws.onmessage = (ev) => {
                let data;
                try { data = JSON.parse(ev.data); } catch { return; }
                if (data && (data.type === 'engagement_update' || data.type === 'engagement.update')) {
                    const ct = data.content_type;
                    const cid = String(data.content_id);
                    if (data.reactions) {
                        // We do not know the recipient user's reaction here; keep existing icon and just update counts
                        this.updateReactionUI(ct, cid, undefined, data.reactions);
                    }
                    if (typeof data.likes_count !== 'undefined') {
                        const likeBtns = document.querySelectorAll(`[data-action="like"][data-content-type="${ct}"][data-content-id="${cid}"], [data-like][data-type="${ct}"][data-id="${cid}"]`);
                        likeBtns.forEach(btn => this.updateLikeUI(btn, btn.classList.contains('liked'), data.likes_count));
                    }
                    if (typeof data.saves_count !== 'undefined') {
                        const saveBtns = document.querySelectorAll(`[data-action="save"][data-content-type="${ct}"][data-content-id="${cid}"], [data-save][data-type="${ct}"][data-id="${cid}"]`);
                        saveBtns.forEach(btn => this.updateSaveUI(btn, btn.classList.contains('saved'), data.saves_count));
                    }
                }
            };

            ws.onclose = () => {
                // Fallback to polling and try reconnect
                this.startEngagementAutoRefresh(true);
                if (this._wsPing) { clearInterval(this._wsPing); this._wsPing = null; }
                const delay = Math.min(this._wsBackoff, 30000);
                this._wsBackoff = Math.min(delay * 2, 30000);
                setTimeout(() => this.initRealtimeUpdates(), delay);
            };

            ws.onerror = () => {
                // Non-fatal; polling continues
                try { ws.close(); } catch {}
            };
        } catch (e) {
            // Ignore and keep polling
        }
    }

    _sendEngagementSubscriptions() {
        if (!this._engWS || this._engWS.readyState !== 1) return;
        // Collect visible content keys
        const likeButtons = Array.from(document.querySelectorAll('[data-action="like"],[data-like]'));
        const visible = likeButtons.filter(btn => this.isElementInViewport(btn));
        const items = [];
        const seen = new Set();
        visible.forEach(btn => {
            const type = btn.getAttribute('data-content-type') || btn.getAttribute('data-type');
            const id = btn.getAttribute('data-content-id') || btn.getAttribute('data-id');
            if (!type || !id) return;
            const key = `${type}:${id}`;
            if (seen.has(key)) return;
            seen.add(key);
            items.push({ content_type: String(type).toLowerCase(), content_id: String(id) });
        });
        if (items.length) {
            this._engWS.send(JSON.stringify({ type: 'subscribe', items }));
        }
    }
}

// Initialize when DOM is ready (works even if script loads after DOMContentLoaded)
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        console.log('🚀 BizBookEngagement initializing on DOMContentLoaded');
        window.bizBookEngagement = new BizBookEngagement();
    });
} else {
    console.log('🚀 BizBookEngagement initializing immediately (DOM already loaded)');
    window.bizBookEngagement = new BizBookEngagement();
}

// Add CSS for animations
const style = document.createElement('style');
style.textContent = `
    @keyframes heartFloat {
        0% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); }
        50% { opacity: 1; transform: translateX(-50%) translateY(-20px) scale(1.2); }
        100% { opacity: 0; transform: translateX(-50%) translateY(-40px) scale(0.8); }
    }
    
    .show { opacity: 1 !important; }
    .show > div { transform: scale(1) !important; }
    
    .engagement-btn {
        transition: all 0.2s ease;
    }
    
    .engagement-btn:hover {
        transform: scale(1.05);
    }
    
    .engagement-btn:active {
        transform: scale(0.95);
    }
    
    .liked .like-icon {
        animation: likeHeartbeat 0.5s ease;
    }
    
    @keyframes likeHeartbeat {
        0% { transform: scale(1); }
        50% { transform: scale(1.2); }
        100% { transform: scale(1); }
    }

    /* Mobile touch improvements */
    [data-action="like"] {
        touch-action: manipulation;
        -webkit-tap-highlight-color: transparent;
    }
    .has-reaction img.reaction-icon {
        width: 1.5rem; /* 24px */
        height: 1.5rem;
        margin-right: 0.25rem;
        display: inline-block;
    }

    /* Text-based reaction icon on Like button (fallback) */
    .has-reaction .reaction-icon {
        font-size: 24px;
        line-height: 1;
        margin-right: 0.25rem;
        display: inline-block;
    }

    /* Rounded pill for user reaction emoji on the like button */
    .engagement-btn .rxn-pill {
        background: #f3f4f6; /* gray-100 */
        border: 1px solid rgba(0,0,0,0.06);
        border-radius: 9999px;
        padding: 2px;
        box-sizing: content-box;
        vertical-align: middle;
    }
    .dark .engagement-btn .rxn-pill {
        background: #374151; /* gray-700 */
        border-color: rgba(255,255,255,0.08);
    }

    /* Picker emoji styling */
    .emoji-option {
        font-size: 32px; /* used for text fallback */
        line-height: 1;
        display: inline-block;
        animation: emojiPulse 1.6s ease-in-out infinite;
        transform-origin: center;
    }
    /* Reaction change pop */
    .reaction-pop {
        animation: reactionPop 160ms ease-out;
    }
    @keyframes reactionPop {
        0% { transform: scale(0.8); opacity: 0.6; }
        100% { transform: scale(1); opacity: 1; }
    }

    /* Reaction chips */
    .rxn-chip {
        border: 1px solid rgba(0,0,0,0.05);
    }
    /* Reaction group card */
    .rxn-chip-group {
        border: 1px solid rgba(0,0,0,0.06);
    }
    .dark .rxn-chip-group {
        border-color: rgba(255,255,255,0.08);
    }
    .rxn-chip-item {
        display: inline-flex;
        align-items: center;
    }
    .rxn-chip-sep {
        opacity: 0.6;
    }
    /* Space between emojis inside group pill without separators */
    .rxn-chip-group .rxn-chip-item + .rxn-chip-item { margin-left: 4px; }

    /* Text emoji fallback animation */
    .emoji-fallback {
        animation: emojiPulse 1.6s ease-in-out infinite;
        transform-origin: center;
    }
    @keyframes emojiPulse {
        0% { transform: scale(1); }
        50% { transform: scale(1.15); }
        100% { transform: scale(1); }
    }
    /* Compact reaction cluster (top 3 stacked badges) */
    [data-reaction-cluster] { gap: 0; }
    [data-reaction-cluster] .reaction-badge {
        width: 16px; height: 16px; border-radius: 9999px; box-shadow: 0 0 0 1px rgba(255,255,255,0.9);
        display: inline-block;
    }
    /* No automatic parentheses around reaction cluster */
    
    /* Enhanced reaction picker styling */
    .reaction-picker-btn {
        position: relative;
        background: rgba(255, 255, 255, 0.9);
        backdrop-filter: blur(10px);
        border: 2px solid transparent;
    }
    .reaction-picker-btn:hover {
        border-color: rgba(59, 130, 246, 0.3);
        background: rgba(59, 130, 246, 0.1);
    }
    .reaction-emoji {
        filter: drop-shadow(0 2px 4px rgba(0,0,0,0.1));
    }
    
    /* Reaction details modal styling */
    .reaction-tab.active {
        color: #2563eb !important;
        border-bottom-color: #2563eb !important;
    }
    .reaction-tab:hover:not(.active) {
        color: #6b7280;
        border-bottom-color: #d1d5db;
    }
    
    @media (prefers-color-scheme: dark) {
        [data-reaction-cluster] .reaction-badge { box-shadow: 0 0 0 1px rgba(0,0,0,0.6); }
        .reaction-picker-btn {
            background: rgba(31, 41, 55, 0.9);
        }
        .reaction-picker-btn:hover {
            border-color: rgba(96, 165, 250, 0.3);
            background: rgba(96, 165, 250, 0.1);
        }
    }
`;
document.head.appendChild(style);