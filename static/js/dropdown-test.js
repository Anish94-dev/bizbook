// Simple test script to verify dropdown functionality
console.log('Testing profile dropdown...');

// Wait for DOM to be ready
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM ready, checking for dropdown elements...');
    
    const userMenuBtn = document.getElementById('user-menu-button');
    const userMenu = document.getElementById('user-menu');
    
    console.log('User menu button:', userMenuBtn);
    console.log('User menu dropdown:', userMenu);
    
    if (userMenuBtn && userMenu) {
        console.log('✅ Both elements found!');
        
        // Add test click handler
        userMenuBtn.addEventListener('click', function(e) {
            console.log('🎯 Profile icon clicked!');
            e.preventDefault();
            e.stopPropagation();
            
            // Toggle the dropdown
            const isHidden = userMenu.classList.contains('hidden');
            console.log('Dropdown currently hidden:', isHidden);
            
            if (isHidden) {
                userMenu.classList.remove('hidden');
                console.log('✅ Showing dropdown');
            } else {
                userMenu.classList.add('hidden');
                console.log('✅ Hiding dropdown');
            }
        });
        
        console.log('✅ Click handler added successfully!');
    } else {
        console.log('❌ Missing elements:');
        if (!userMenuBtn) console.log('  - user-menu-button not found');
        if (!userMenu) console.log('  - user-menu not found');
    }
});
