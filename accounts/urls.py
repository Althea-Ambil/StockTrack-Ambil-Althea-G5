from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("profile/", views.profile, name="profile"),
    path("users/", views.user_list, name="user_list"),
    path("users/add/", views.user_create, name="user_create"),
    path("users/edit/<int:pk>/", views.user_update, name="user_update"),
    path(
        "users/toggle/<int:pk>/",
        views.user_toggle_active,
        name="user_toggle_active",
    ),
    path("users/delete/<int:pk>/", views.user_delete, name="user_delete"),
]
