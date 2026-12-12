from django.urls import path
from . import views_breeding as views

urlpatterns = [
    path("", views.breeding_list, name="breeding_list"),
    path("add/", views.breeding_create, name="breeding_create"),
    path("edit/<int:pk>/", views.breeding_update, name="breeding_update"),
    path("delete/<int:pk>/", views.breeding_delete, name="breeding_delete"),
]
