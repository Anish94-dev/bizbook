#!/bin/bash

# BIZBOOK Project Cleanup Script
# Run this script to clean up temporary files and caches

echo "🧹 BIZBOOK Project Cleanup"
echo "=========================="
echo ""

# Clean Python cache files
echo "Cleaning Python cache files..."
find . -name "__pycache__" -type d -not -path "./my_env/*" -exec rm -rf {} + 2>/dev/null || true
find . -name "*.pyc" -not -path "./my_env/*" -delete 2>/dev/null || true
echo "✅ Python cache cleaned"

# Clean backup files
echo "Cleaning backup files..."
find . -name "*_backup.*" -not -path "./my_env/*" -delete 2>/dev/null || true
find . -name "*_clean.*" -not -path "./my_env/*" -delete 2>/dev/null || true
find . -name "*.backup" -not -path "./my_env/*" -delete 2>/dev/null || true
echo "✅ Backup files cleaned"

# Clean temporary files
echo "Cleaning temporary files..."
find . -name "*.tmp" -not -path "./my_env/*" -delete 2>/dev/null || true
find . -name "*.temp" -not -path "./my_env/*" -delete 2>/dev/null || true
find . -name "*~" -not -path "./my_env/*" -delete 2>/dev/null || true
echo "✅ Temporary files cleaned"

# Clean test files (with confirmation)
if find . -name "test_*" -not -path "./my_env/*" -not -path "./accounts/tests/*" | grep -q .; then
    echo ""
    echo "Found test files outside of proper test directories:"
    find . -name "test_*" -not -path "./my_env/*" -not -path "./accounts/tests/*"
    read -p "Delete these test files? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        find . -name "test_*" -not -path "./my_env/*" -not -path "./accounts/tests/*" -delete
        echo "✅ Test files cleaned"
    else
        echo "⏭️  Test files skipped"
    fi
fi

# Truncate large log files
if [ -f "logs/django.log" ] && [ $(stat -f%z "logs/django.log" 2>/dev/null || stat -c%s "logs/django.log" 2>/dev/null || echo 0) -gt 1048576 ]; then
    echo ""
    echo "Large log file detected (>1MB)"
    read -p "Truncate django.log? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "# Django Log File - Cleaned on $(date)" > logs/django.log
        echo "✅ Log file truncated"
    else
        echo "⏭️  Log file skipped"
    fi
fi

echo ""
echo "🎉 Cleanup complete!"
echo ""
echo "Project size (excluding virtual env):"
du -sh . --exclude=my_env 2>/dev/null || du -sh . | grep -v my_env

echo ""
echo "💡 Tip: Add this script to your regular maintenance routine"
