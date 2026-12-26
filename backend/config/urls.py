import mimetypes

from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

from core import custom, views

# Some Windows PCs send .js with the wrong type, which breaks ES modules.
mimetypes.add_type('text/javascript', '.js')

# The folder that holds index.html (one level above backend/).
FRONTEND = settings.BASE_DIR.parent

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/login/', views.login_view),
    path('api/register/', views.register_view),
    path('api/logout/', views.logout_view),
    path('api/profile/', views.profile),
    path('api/password/', views.change_password),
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
    path('', serve, {'document_root': FRONTEND, 'path': 'index.html'}),
    re_path(r'^(?P<path>(index|dashboard|exam|results|login|register|profile)\.html)$', serve,
            {'document_root': FRONTEND}),
    *[re_path(rf'^{folder}/(?P<path>.*)$', serve, {'document_root': FRONTEND / folder})
      for folder in ('css', 'js', 'assets')],
]