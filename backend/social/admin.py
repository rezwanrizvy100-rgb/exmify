from django.contrib import admin

from .models import Comment, Friendship, Post

admin.site.register(Friendship)


@admin.register(Post, Comment)
class TextAdmin(admin.ModelAdmin):
    list_display = ('text', 'author', 'created')
    search_fields = ('text', 'author__student_id', 'author__full_name')
