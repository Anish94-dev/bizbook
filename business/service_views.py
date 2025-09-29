from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .models import Business, Service
from .forms import ServiceForm


@login_required
def manage_services(request, business_id):
    """Manage services for a business"""
    business = get_object_or_404(Business, id=business_id, owner=request.user)
    services = business.services.all().order_by('order', 'name')
    
    context = {
        'business': business,
        'services': services,
    }
    return render(request, 'business/manage_services.html', context)


@login_required
def add_service(request, business_id):
    """Add a new service to business"""
    business = get_object_or_404(Business, id=business_id, owner=request.user)
    
    if request.method == 'POST':
        form = ServiceForm(request.POST, request.FILES)
        if form.is_valid():
            service = form.save(commit=False)
            service.business = business
            service.save()
            messages.success(request, f'Service "{service.name}" added successfully!')
            return redirect('business:manage_services', business_id=business.id)
    else:
        form = ServiceForm()
    
    context = {
        'business': business,
        'form': form,
    }
    return render(request, 'business/add_service.html', context)


@login_required
def edit_service(request, business_id, service_id):
    """Edit a service"""
    business = get_object_or_404(Business, id=business_id, owner=request.user)
    service = get_object_or_404(Service, id=service_id, business=business)
    
    if request.method == 'POST':
        form = ServiceForm(request.POST, request.FILES, instance=service)
        if form.is_valid():
            form.save()
            messages.success(request, f'Service "{service.name}" updated successfully!')
            return redirect('business:manage_services', business_id=business.id)
    else:
        form = ServiceForm(instance=service)
    
    context = {
        'business': business,
        'service': service,
        'form': form,
    }
    return render(request, 'business/edit_service.html', context)


@login_required
@require_http_methods(["DELETE"])
def delete_service(request, business_id, service_id):
    """Delete a service"""
    business = get_object_or_404(Business, id=business_id, owner=request.user)
    service = get_object_or_404(Service, id=service_id, business=business)
    
    service_name = service.name
    service.delete()
    
    return JsonResponse({
        'success': True,
        'message': f'Service "{service_name}" deleted successfully!'
    })


@login_required
@require_http_methods(["POST"])
def reorder_services(request, business_id):
    """Reorder services"""
    business = get_object_or_404(Business, id=business_id, owner=request.user)
    
    try:
        service_ids = request.POST.getlist('service_ids[]')
        for index, service_id in enumerate(service_ids):
            Service.objects.filter(
                id=service_id, 
                business=business
            ).update(order=index)
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})
