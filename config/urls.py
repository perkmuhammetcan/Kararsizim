from django.conf import settings
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Kararsızım Yönetim"
admin.site.site_title = "Kararsızım Yönetim"
admin.site.index_title = "Yönetim paneli"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("polls.urls")),
]
