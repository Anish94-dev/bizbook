from django.contrib import admin
from .models import Follow, BusinessFollow, Like, Comment, Share, UserActivity, Notification

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
	list_display = ('id','recipient','notification_type','title','is_read','created_at')
	list_filter = ('notification_type','is_read','is_seen','created_at')
	search_fields = ('title','message','recipient__username','sender__username')
	autocomplete_fields = ('recipient','sender')

admin.site.register([Follow, BusinessFollow, Like, Comment, Share, UserActivity])
