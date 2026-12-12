from django.urls import path
from . import views_feeding as views

urlpatterns = [
    path("", views.feeding_list, name="feeding_list"),
    path("add/", views.feeding_create, name="feeding_create"),
    path("edit/<int:pk>/", views.feeding_update, name="feeding_update"),
    path("delete/<int:pk>/", views.feeding_delete, name="feeding_delete"),
]
