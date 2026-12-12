from django.urls import path
from . import views_health as views

urlpatterns = [
    path("", views.health_list, name="health_list"),
    path("add/", views.health_create, name="health_create"),
    path("edit/<int:pk>/", views.health_update, name="health_update"),
    path("delete/<int:pk>/", views.health_delete, name="health_delete"),
]
