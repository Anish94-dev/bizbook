from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Avg
from django.http import JsonResponse

from .models import Business, BusinessCategory, BusinessReview, BusinessFollower
from accounts.models import User


def business_directory(request):
    """Business directory with filtering and search"""
    businesses = Business.objects.filter(is_active=True).select_related('owner', 'category').prefetch_related('services')
    
    # Filters
    category_id = request.GET.get('category')
    search_query = request.GET.get('search')
    location = request.GET.get('location')
    sort_by = request.GET.get('sort', 'rating')
    business_type = request.GET.get('business_type')
    verification_status = request.GET.get('verified')
    
    if category_id:
        businesses = businesses.filter(category_id=category_id)
    
    if search_query:
        # Enhanced search including services
        businesses = businesses.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(tagline__icontains=search_query) |
            Q(services__name__icontains=search_query) |
            Q(services__description__icontains=search_query) |
            Q(category__name__icontains=search_query)
        ).distinct()
    
    if location:
        businesses = businesses.filter(
            Q(city__icontains=location) |
            Q(state__icontains=location) |
            Q(country__icontains=location)
        )
    
    if business_type:
        businesses = businesses.filter(business_type=business_type)
        
    if verification_status == 'verified':
        businesses = businesses.filter(verification_status='verified')
    
    # Sorting
    if sort_by == 'rating':
        businesses = businesses.annotate(avg_rating=Avg('reviews__rating')).order_by('-avg_rating', '-followers_count')
    elif sort_by == 'followers':
        businesses = businesses.order_by('-followers_count')
    elif sort_by == 'newest':
        businesses = businesses.order_by('-created_at')
    elif sort_by == 'name':
        businesses = businesses.order_by('name')
    else:
        businesses = businesses.order_by('-verification_status', '-followers_count')
    
    # Pagination
    paginator = Paginator(businesses, 12)
    page_number = request.GET.get('page')
    businesses_page = paginator.get_page(page_number)
    
    # Get categories for filter
    categories = BusinessCategory.objects.filter(is_active=True).order_by('name')
    
    # Get business types for filter
    business_types = Business.BUSINESS_TYPE_CHOICES
    
    context = {
        'businesses': businesses_page,
        'categories': categories,
        'business_types': business_types,
        'current_category': category_id,
        'search_query': search_query,
        'location': location,
        'sort_by': sort_by,
        'business_type': business_type,
        'verification_status': verification_status,
    }
    return render(request, 'business/directory.html', context)


def business_detail(request, business_id):
    """Business detail page with services catalog"""
    business = get_object_or_404(Business, id=business_id, is_active=True)
    
    # Check if user is following this business
    is_following = False
    if request.user.is_authenticated:
        is_following = BusinessFollower.objects.filter(
            user=request.user,
            business=business
        ).exists()
    
    # Get business services/products
    services = business.services.filter(is_active=True).order_by('order', 'name')
    
    # Get reviews with pagination
    reviews = business.reviews.all().select_related('reviewer').order_by('-created_at')
    paginator = Paginator(reviews, 10)
    page_number = request.GET.get('page')
    reviews_page = paginator.get_page(page_number)
    
    # Get recent posts from this business
    recent_posts = business.posts.filter(is_active=True).order_by('-created_at')[:6]
    
    # Get related businesses
    related_businesses = Business.objects.filter(
        category=business.category,
        is_active=True
    ).exclude(id=business.id)[:4]
    
    # Business statistics
    total_followers = business.followers.count()
    total_posts = business.posts.filter(is_active=True).count()
    
    context = {
        'business': business,
        'services': services,
        'is_following': is_following,
        'reviews': reviews_page,
        'recent_posts': recent_posts,
        'related_businesses': related_businesses,
        'total_followers': total_followers,
        'total_posts': total_posts,
    }
    return render(request, 'business/detail.html', context)


@login_required
def create_business(request):
    """Create a new business"""
    if request.method == 'POST':
        # Handle business creation
        name = request.POST.get('name')
        category_id = request.POST.get('category')
        description = request.POST.get('description')
        tagline = request.POST.get('tagline')
        website = request.POST.get('website')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        address = request.POST.get('address')
        city = request.POST.get('city')
        state = request.POST.get('state')
        country = request.POST.get('country')
        
        if not all([name, category_id, description]):
            messages.error(request, 'Please fill in all required fields')
            return render(request, 'business/create.html', {'categories': BusinessCategory.objects.filter(is_active=True)})
        
        # Check if business name already exists
        if Business.objects.filter(name=name).exists():
            messages.error(request, 'A business with this name already exists')
            return render(request, 'business/create.html', {'categories': BusinessCategory.objects.filter(is_active=True)})
        
        # Create business
        business = Business.objects.create(
            name=name,
            category_id=category_id,
            description=description,
            tagline=tagline,
            website=website,
            email=email,
            phone=phone,
            address=address,
            city=city,
            state=state,
            country=country,
            owner=request.user
        )
        
        # Update user to business type
        if not request.user.is_business_user:
            request.user.user_type = 'business'
            request.user.save()
        
        messages.success(request, 'Business created successfully!')
        return redirect('business:detail', business_id=business.id)
    
    categories = BusinessCategory.objects.filter(is_active=True).order_by('name')
    return render(request, 'business/create.html', {'categories': categories})


@login_required
def my_businesses(request):
    """List user's businesses"""
    businesses = Business.objects.filter(owner=request.user).order_by('-created_at')
    
    context = {
        'businesses': businesses,
    }
    return render(request, 'business/my_businesses.html', context)


@login_required
def add_review(request, business_id):
    """Add a review to a business"""
    if request.method == 'POST':
        business = get_object_or_404(Business, id=business_id, is_active=True)
        
        # Check if user already reviewed this business
        if BusinessReview.objects.filter(business=business, reviewer=request.user).exists():
            messages.error(request, 'You have already reviewed this business')
            return redirect('business:detail', business_id=business_id)
        
        rating = request.POST.get('rating')
        review_text = request.POST.get('review')
        
        if not rating:
            messages.error(request, 'Please provide a rating')
            return redirect('business:detail', business_id=business_id)
        
        BusinessReview.objects.create(
            business=business,
            reviewer=request.user,
            rating=int(rating),
            review=review_text or ''
        )
        
        messages.success(request, 'Review added successfully!')
        return redirect('business:detail', business_id=business_id)
    
    return redirect('business:detail', business_id=business_id)


@login_required
def follow_business(request, business_id):
    """Follow/unfollow a business via AJAX"""
    if request.method == 'POST':
        try:
            business = get_object_or_404(Business, id=business_id, is_active=True)
            
            follower, created = BusinessFollower.objects.get_or_create(
                user=request.user,
                business=business
            )
            
            if not created:
                follower.delete()
                following = False
            else:
                following = True
            
            # Update follower count
            followers_count = business.followers.count()
            
            return JsonResponse({
                'following': following,
                'followers_count': followers_count
            })
            
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)
