from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path
from django.views.decorators.clickjacking import xframe_options_sameorigin

from tallerweb.budget_form import budget_editor
from tallerweb.budget_section import budget_pdf_download, budget_section, return_to_pending
from tallerweb.vehicle_form import vehicle_edit, vehicle_merge
from tallerweb.views import (business_indicators, complete_work, dashboard, decide_budget,
                             export_data, monthly_summary, part_create, part_delete, part_edit, part_list,
                             vehicle_detail)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", dashboard, name="dashboard"),
    path("exportar-datos/", export_data, name="export_data"),
    path("resumen-mensual/", monthly_summary, name="monthly_summary"),
    path("indicadores/", business_indicators, name="business_indicators"),
    path("repuestos/", part_list, name="part_list"),
    path("repuestos/nuevo/", part_create, name="part_create"),
    path("repuestos/<int:pk>/editar/", part_edit, name="part_edit"),
    path("repuestos/<int:pk>/eliminar/", part_delete, name="part_delete"),
    path("vehiculos/<int:pk>/", vehicle_detail, name="vehicle_detail"),
    path("vehiculos/<int:pk>/editar/", vehicle_edit, name="vehicle_edit"),
    path("vehiculos/<int:pk>/unificar-con/<int:target>/", vehicle_merge, name="vehicle_merge"),
    path("presupuestos/", budget_section, name="budget_section"),
    path("presupuestos/nuevo/", budget_editor, name="budget_new"),
    path("presupuestos/<int:pk>/corregir/", budget_editor, {"mode": "correct"}, name="budget_correct"),
    path("presupuestos/<int:pk>/duplicar/", budget_editor, {"mode": "duplicate"}, name="budget_duplicate"),
    path("presupuestos/<int:pk>/aprobar-o-rechazar/", decide_budget,
         {"from_section": True}, name="section_decide_budget"),
    path("presupuestos/<int:pk>/registrar-cierre/", complete_work,
         {"from_section": True}, name="section_complete_work"),
    path("presupuestos/<int:pk>/volver-a-pendiente/", return_to_pending, name="return_to_pending"),
    path("presupuestos/<int:pk>/ficha/volver-a-pendiente/", return_to_pending,
         {"from_vehicle": True}, name="vehicle_return_to_pending"),
    path("presupuestos/<int:pk>/vista-previa/", xframe_options_sameorigin(budget_pdf_download),
         {"inline": True}, name="budget_preview"),
    path("presupuestos/<int:pk>/decision/", decide_budget, name="decide_budget"),
    path("presupuestos/<int:pk>/cerrar-trabajo/", complete_work, name="complete_work"),
    path("presupuestos/<int:pk>/pdf/", budget_pdf_download, name="budget_pdf_download"),
]
