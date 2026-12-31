import mimetypes

from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

from core import competition, custom, push, views
from social import chat, friends_api as social_views, posts, stories

# Some Windows PCs send .js with the wrong type, which breaks ES modules.
mimetypes.add_type('text/javascript', '.js')

# The folder that holds index.html (one level above backend/).
FRONTEND = settings.BASE_DIR.parent

urlpatterns = [
    path('manifest.webmanifest', serve, {'document_root': FRONTEND, 'path': 'manifest.webmanifest'}),
    path('sw.js', serve, {'document_root': FRONTEND, 'path': 'sw.js'}),
    path('offline.html', serve, {'document_root': FRONTEND, 'path': 'offline.html'}),
    path('study.html', serve, {'document_root': FRONTEND, 'path': 'study.html'}),
    path('robots.txt', serve, {'document_root': FRONTEND, 'path': 'robots.txt'}),
    path('sitemap.xml', serve, {'document_root': FRONTEND, 'path': 'sitemap.xml'}),
    re_path(r'^(?P<path>google[0-9a-f]+\.html)$', serve, {'document_root': FRONTEND}),
    path('admin/', admin.site.urls),
    path('api/login/', views.login_view),
    path('api/register/', views.register_view),
    path('api/logout/', views.logout_view),
    path('api/leaderboard/', competition.leaderboard),
    path('api/battles/', competition.battles),
    path('api/battles/<int:battle_id>/accept/', competition.accept_battle),
    path('api/battles/<int:battle_id>/decline/', competition.decline_battle),
    path('api/profile/', views.profile),
    path('api/profile/photo/', views.profile_photo),
    path('api/profile/photo/delete/', views.profile_photo_delete),
    path('api/password/', views.change_password),
    path('api/ai-chat/', chat.ai_chat),
    path('api/ai-buddies/<str:student_id>/', posts.buddy_profile),
    path('api/stories/', stories.stories),
    path('api/posts/', posts.posts),
    path('api/posts/<int:post_id>/image/', posts.post_image),
    path('api/posts/<int:post_id>/react/', posts.react),
    path('api/posts/<int:post_id>/answer/', posts.answer),
    path('api/users/<int:user_id>/photo/', posts.user_photo),
    path('api/posts/<int:post_id>/comment/', posts.add_comment),
    path('api/posts/<int:post_id>/delete/', posts.delete_post),
    path('api/comments/<int:comment_id>/delete/', posts.delete_comment),
    path('api/social/', social_views.social),
    path('api/social/add/', social_views.add_friend),
    path('api/social/accept/', social_views.accept_friend),
    path('api/social/remove/', social_views.remove_friend),
    path('api/push/', push.push),
    path('api/push/send/', push.push_send),
    path('api/exams/', views.exam_list),
    path('api/custom-exam/', custom.custom_exam),
    path('api/exams/<int:exam_id>/', views.exam_detail),
    path('api/exams/<int:exam_id>/start/', views.exam_start),
    path('api/attempts/<int:attempt_id>/', views.attempt_detail),
    path('api/attempts/<int:attempt_id>/photos/', views.photo_upload),
    path('api/attempts/<int:attempt_id>/photos/<int:photo_id>/delete/', views.photo_delete),
    path('api/pages/<int:page_id>/', views.paper_page),
    path('api/photos/<int:photo_id>/', views.photo_detail),
    path('api/attempts/<int:attempt_id>/answers/', views.attempt_answers),
    path('api/attempts/<int:attempt_id>/submit/', views.attempt_submit),

    # Frontend pages. Only these files and folders are public, never backend/.
    path('', views.landing),
    path('index.html', views.landing),
    re_path(r'^(?P<path>(dashboard|exam|results|login|register|profile|community|chat|buddy)\.html)$', serve,
            {'document_root': FRONTEND}),
    *[re_path(rf'^{folder}/(?P<path>.*)$', serve, {'document_root': FRONTEND / folder})
      for folder in ('css', 'js', 'assets')],
]
