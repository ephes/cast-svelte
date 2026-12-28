"""The example site with the addresses of django-cast for small pictures, which need version 0.2.71."""

from importlib.util import find_spec

from django.urls import include, path

from example.urls import urlpatterns as example_urlpatterns

urlpatterns = [*example_urlpatterns]
if find_spec("cast.picture_urls"):
    urlpatterns.insert(0, path("pictures/", include("cast.picture_urls")))
