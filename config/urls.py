from django.contrib import admin
from django.shortcuts import redirect
from django.urls import include, path


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("login")


urlpatterns = [
    path("", home, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("accounts/", include("django.contrib.auth.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("livestock/", include("livestock.urls")),
    path("breeding/", include("livestock.urls_breeding")),
    path("sales/", include("livestock.urls_sales")),
    path("health/", include("livestock.urls_health")),
    path("feeding/", include("livestock.urls_feeding")),
]


# Custom error handlers
handler404 = "django.views.defaults.page_not_found"
handler500 = "django.views.defaults.server_error"
