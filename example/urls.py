from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path, re_path
from wagtail import urls as wagtail_urls
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

from example.media import serve_media

ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M8 0q9 14 0 16-9-2 0-16"/></svg>'

urlpatterns = [
    path("favicon.ico", lambda request: HttpResponse(ICON, content_type="image/svg+xml")),
    path("admin/", admin.site.urls),
    path("cast/", include("cast.urls", namespace="cast")),
    path("show/comments/", include("cast.comments.urls")),
    path("cms/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("", include(wagtail_urls)),
]

if settings.DEBUG:
    media_prefix = settings.MEDIA_URL.strip("/")
    urlpatterns = [re_path(rf"^{media_prefix}/(?P<path>.+)$", serve_media), *urlpatterns]
