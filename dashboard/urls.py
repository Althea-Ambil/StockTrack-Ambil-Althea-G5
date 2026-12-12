from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard_redirect, name="dashboard"),
    path("admin/", views.admin_dashboard, name="admin_dashboard"),
    path("farmer/", views.farmer_dashboard, name="farmer_dashboard"),
    path("monitoring/", views.system_monitoring, name="system_monitoring"),
    path("reports/", views.reports_summary, name="reports_summary"),
    path("reports/export/", views.reports_export_csv, name="reports_export_csv"),
]
