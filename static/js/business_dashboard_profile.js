// Business Dashboard Profile Management JavaScript Functions
document.addEventListener('DOMContentLoaded', function() {
    // Add event listeners for image gallery actions
    const editImageButtons = document.querySelectorAll('[data-action="edit-image"]');
    const deleteImageButtons = document.querySelectorAll('[data-action="delete-image"]');
    
    editImageButtons.forEach(button => {
        button.addEventListener('click', function() {
            const imageId = this.dataset.imageId;
            editImage(imageId);
        });
    });
    
    deleteImageButtons.forEach(button => {
        button.addEventListener('click', function() {
            const imageId = this.dataset.imageId;
            deleteImage(imageId);
        });
    });
    
    // Replace feather icons
    if (typeof feather !== 'undefined') {
        feather.replace();
    }
    
    // Initialize any profile-specific functionality
    initializeProfileFeatures();
});

function editImage(imageId) {
    // Open image editor modal or redirect to edit page
    window.location.href = `/business/dashboard/profile/images/${imageId}/edit/`;
}

function deleteImage(imageId) {
    if (confirm('Are you sure you want to delete this image? This action cannot be undone.')) {
        // Send DELETE request
        fetch(`/business/dashboard/profile/images/${imageId}/delete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'Content-Type': 'application/json',
            }
        })
        .then(response => {
            if (response.ok) {
                // Remove image from DOM or reload page
                const imageElement = document.querySelector(`[data-image-id="${imageId}"]`);
                if (imageElement) {
                    imageElement.remove();
                } else {
                    location.reload();
                }
            } else {
                alert('Error deleting image. Please try again.');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error deleting image. Please try again.');
        });
    }
}

function uploadImage() {
    // Open file picker or navigate to upload page
    document.getElementById('imageUpload').click();
}

function handleImageUpload(event) {
    const files = event.target.files;
    if (files.length > 0) {
        const formData = new FormData();
        formData.append('image', files[0]);
        formData.append('csrfmiddlewaretoken', getCsrfToken());
        
        // Show loading state
        showLoadingState();
        
        fetch('/business/dashboard/profile/images/upload/', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            hideLoadingState();
            if (data.success) {
                location.reload(); // Refresh to show new image
            } else {
                alert('Error uploading image: ' + data.error);
            }
        })
        .catch(error => {
            hideLoadingState();
            console.error('Error:', error);
            alert('Error uploading image. Please try again.');
        });
    }
}

function updateBusinessInfo() {
    // Validate form
    const form = document.getElementById('businessInfoForm');
    if (!form.checkValidity()) {
        form.reportValidity();
        return;
    }
    
    // Collect form data
    const formData = new FormData(form);
    
    // Show loading state
    showLoadingState();
    
    fetch('/business/dashboard/profile/update/', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        hideLoadingState();
        if (data.success) {
            showSuccessMessage('Business information updated successfully!');
        } else {
            alert('Error updating business information: ' + data.error);
        }
    })
    .catch(error => {
        hideLoadingState();
        console.error('Error:', error);
        alert('Error updating business information. Please try again.');
    });
}

function toggleVerificationInfo() {
    const verificationInfo = document.getElementById('verificationInfo');
    if (verificationInfo) {
        verificationInfo.classList.toggle('hidden');
    }
}

function initializeProfileFeatures() {
    // Set up file upload handler
    const imageUploadInput = document.getElementById('imageUpload');
    if (imageUploadInput) {
        imageUploadInput.addEventListener('change', handleImageUpload);
    }
    
    // Set up form submission
    const businessForm = document.getElementById('businessInfoForm');
    if (businessForm) {
        businessForm.addEventListener('submit', function(e) {
            e.preventDefault();
            updateBusinessInfo();
        });
    }
    
    // Initialize any tooltips or help text
    initializeTooltips();
}

function initializeTooltips() {
    // Add hover effects for help text
    const helpButtons = document.querySelectorAll('[data-help]');
    helpButtons.forEach(button => {
        button.addEventListener('mouseenter', function() {
            showTooltip(this, this.dataset.help);
        });
        
        button.addEventListener('mouseleave', function() {
            hideTooltip();
        });
    });
}

function showTooltip(element, text) {
    // Create and show tooltip
    const tooltip = document.createElement('div');
    tooltip.id = 'tooltip';
    tooltip.className = 'absolute z-50 px-2 py-1 text-xs text-white bg-gray-800 rounded shadow-lg';
    tooltip.textContent = text;
    
    const rect = element.getBoundingClientRect();
    tooltip.style.left = rect.left + 'px';
    tooltip.style.top = (rect.top - 30) + 'px';
    
    document.body.appendChild(tooltip);
}

function hideTooltip() {
    const tooltip = document.getElementById('tooltip');
    if (tooltip) {
        tooltip.remove();
    }
}

function showLoadingState() {
    // Show loading spinner or disable buttons
    const submitButtons = document.querySelectorAll('button[type="submit"]');
    submitButtons.forEach(button => {
        button.disabled = true;
        button.textContent = 'Loading...';
    });
}

function hideLoadingState() {
    // Hide loading spinner and re-enable buttons
    const submitButtons = document.querySelectorAll('button[type="submit"]');
    submitButtons.forEach(button => {
        button.disabled = false;
        button.textContent = 'Save Changes';
    });
}

function showSuccessMessage(message) {
    // Show success notification
    const notification = document.createElement('div');
    notification.className = 'fixed top-4 right-4 bg-green-500 text-white px-4 py-2 rounded shadow-lg z-50';
    notification.textContent = message;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

function openGalleryUpload() {
    const galleryModal = document.getElementById('galleryModal');
    if (galleryModal) {
        galleryModal.classList.remove('hidden');
    }
}

function closeGalleryModal() {
    const galleryModal = document.getElementById('galleryModal');
    if (galleryModal) {
        galleryModal.classList.add('hidden');
    }
}

function previewProfile() {
    // Open business profile in new tab
    const businessSlug = document.querySelector('[data-business-slug]')?.dataset.businessSlug;
    if (businessSlug) {
        window.open(`/business/${businessSlug}/`, '_blank');
    }
}

function getCsrfToken() {
    const cookieValue = document.cookie
        .split('; ')
        .find(row => row.startsWith('csrftoken='))
        ?.split('=')[1];
    return cookieValue || '';
}
