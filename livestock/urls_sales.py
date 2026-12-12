from django.urls import path
from . import views_sales as views

urlpatterns = [
    path("", views.sale_list, name="sale_list"),
    path("add/", views.sale_create, name="sale_create"),
    path("edit/<int:pk>/", views.sale_update, name="sale_update"),
    path("delete/<int:pk>/", views.sale_delete, name="sale_delete"),
]
