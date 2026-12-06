from datetime import timedelta
from decimal import Decimal
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from tallerweb.models import Budget, CompletedWork, Vehicle


class BudgetSectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("operador")
        cls.vehicle = Vehicle.objects.create(
            plate="AB 123 CD", make="Ford", model="Ka", customer_type=Vehicle.CustomerType.PRIVATE,
            customer_name="Lucía Méndez", customer_phone="123",
        )

    def budget(self, number, **fields):
        return Budget.objects.create(number=number, **{
            "vehicle": self.vehicle, "description": "Cambio de embrague", "labor_amount": "120", "total": "120",
            **fields,
        })

    def test_section_requires_session_and_defaults_to_document(self):
        url = reverse("budget_section")
        self.assertRedirects(self.client.get(url), f'{reverse("login")}?next={url}')
        self.client.force_login(self.user)
        budget = self.budget("P-DOCUMENTO")
        response = self.client.get(url)
        self.assertContains(response, f'<a href="{url}" aria-current="page">Presupuestos</a>', html=True)
        self.assertContains(response, "Presupuesto " + budget.number)
        self.assertContains(response, "Cambio de embrague")

    def test_search_status_counts_and_historical_filter_in_all_views(self):
        self.client.force_login(self.user)
        old = self.budget("P-ARCHIVO")
        current = self.budget("P-ACTUAL", previous_version=old, version=2)
        rejected = self.budget("P-RECHAZADO", status=Budget.Status.REJECTED)
        unrelated_vehicle = Vehicle.objects.create(
            plate="EF 456 GH", make="Renault", model="Clio", customer_type=Vehicle.CustomerType.PRIVATE,
            customer_name="Otro cliente", customer_phone="456",
        )
        unrelated = self.budget("P-OTRO", vehicle=unrelated_vehicle, description="Cambio de aceite")
        url = reverse("budget_section")

        for view in ("documento", "tablero", "lista"):
            for query in ("ab-123-cd", "MÉNDEZ", "P-ACTUAL", "embrague"):
                with self.subTest(view=view, query=query):
                    response = self.client.get(url, {"vista": view, "q": query, "estado": "pendiente"})
                    self.assertContains(response, current.number)
                    self.assertContains(response, "Pendiente <span>(1)</span>")
                    self.assertNotContains(response, old.number)
                    self.assertNotContains(response, rejected.number)
                    self.assertNotContains(response, unrelated.number)
            response = self.client.get(url, {"vista": view, "historicas": "1"})
            self.assertContains(response, old.number)
            self.assertContains(response, "Histórica")
            self.assertContains(response, rejected.number)

    def test_document_links_to_adjacent_versions_even_with_a_search_filter(self):
        self.client.force_login(self.user)
        old = self.budget("P-PRIMERA")
        current = self.budget("P-SEGUNDA", previous_version=old, version=2)
        url = reverse("budget_section")
        response = self.client.get(url, {"q": current.number})
        self.assertContains(response, f'href="{url}?vista=documento&amp;historicas=1&amp;presupuesto={old.pk}#budget-document-heading"')
        response = self.client.get(f"{url}?vista=documento&historicas=1&presupuesto={old.pk}")
        self.assertContains(response, "Presupuesto " + old.number)
        self.assertContains(response, f'href="{url}?vista=documento&amp;historicas=1&amp;presupuesto={current.pk}#budget-document-heading"')
        self.assertNotContains(response, reverse("section_decide_budget", args=[old.pk]))

    def test_board_limits_closed_and_rejected_but_filtered_list_shows_all(self):
        self.client.force_login(self.user)
        old_date = timezone.now() - timedelta(days=31)
        pending = self.budget("P-PENDIENTE-ANTIGUO")
        recent_rejected = self.budget("P-RECHAZO-RECIENTE", status=Budget.Status.REJECTED)
        old_rejected = self.budget("P-RECHAZO-ANTIGUO", status=Budget.Status.REJECTED)
        recent_work = self.budget("P-CIERRE-RECIENTE", status=Budget.Status.COMPLETED)
        old_work = self.budget("P-CIERRE-ANTIGUO", status=Budget.Status.COMPLETED)
        CompletedWork.objects.create(budget=recent_work, final_amount="120")
        work = CompletedWork.objects.create(budget=old_work, final_amount="120")
        CompletedWork.objects.filter(pk=work.pk).update(closed_at=old_date)
        Budget.objects.filter(pk__in=[pending.pk, old_rejected.pk, recent_work.pk]).update(created_at=old_date)

        url = reverse("budget_section")
        response = self.client.get(url, {"vista": "tablero"})
        self.assertContains(response, "Rechazado <span>(1)</span>")
        self.assertContains(response, "Trabajo terminado <span>(1)</span>")
        for budget in (pending, recent_rejected, recent_work):
            self.assertContains(response, budget.number)
        for status, budget in ((Budget.Status.REJECTED, old_rejected), (Budget.Status.COMPLETED, old_work)):
            self.assertNotContains(response, budget.number)
            list_url = f"{url}?vista=lista&estado={status.replace(' ', '+')}"
            self.assertContains(response, list_url.replace("&", "&amp;"))
            self.assertContains(self.client.get(list_url), budget.number)

    def test_view_selector_remembers_the_view_on_return(self):
        self.client.force_login(self.user)
        url = reverse("budget_section")
        response = self.client.get(url)
        self.assertContains(response, f'href="{url}?vista=tablero&amp;recordar=1"')
        self.assertRedirects(self.client.get(f"{url}?vista=tablero&recordar=1"), f"{url}?vista=tablero")
        self.assertContains(self.client.get(url), "Tablero de presupuestos")
        self.assertContains(self.client.get(f"{url}?vista=documento"), "Presupuestos encontrados")
        self.assertContains(self.client.get(url), "Tablero de presupuestos")

    def test_return_requires_confirmation_and_refuses_completed_or_historical_budgets(self):
        self.client.force_login(self.user)
        for status in (Budget.Status.APPROVED, Budget.Status.REJECTED):
            with self.subTest(status=status):
                budget = self.budget(f"P-{status}", status=status)
                url = reverse("return_to_pending", args=[budget.pk])
                self.assertContains(self.client.get(url), "Confirmar: volver a pendiente")
                self.assertEqual(self.client.post(url).status_code, 400)
                other_status = Budget.Status.REJECTED if status == Budget.Status.APPROVED else Budget.Status.APPROVED
                self.assertEqual(self.client.post(url, {"confirmar": other_status}).status_code, 400)
                budget.refresh_from_db()
                self.assertEqual(budget.status, status)
                self.assertEqual(self.client.post(url, {"confirmar": status}).status_code, 302)
                budget.refresh_from_db()
                self.assertEqual(budget.status, Budget.Status.PENDING)

        historical = self.budget("P-HISTORICO", status=Budget.Status.REJECTED)
        self.budget("P-VIGENTE", previous_version=historical, version=2)
        completed = self.budget("P-TERMINADO", status=Budget.Status.COMPLETED)
        for budget in (historical, completed):
            url = reverse("return_to_pending", args=[budget.pk])
            self.assertEqual(self.client.post(url, {"confirmar": budget.status}).status_code, 404)
            self.assertEqual(Budget.objects.get(pk=budget.pk).status, budget.status)

    def test_close_work_from_section_reuses_the_vehicle_form_and_validation(self):
        self.client.force_login(self.user)
        budget = self.budget("P-CIERRE")
        url = reverse("budget_section")
        decision = reverse("section_decide_budget", args=[budget.pk])
        self.assertEqual(self.client.get(decision, {"decision": "aprobado"}).status_code, 405)
        self.assertEqual(Budget.objects.get(pk=budget.pk).status, Budget.Status.PENDING)
        self.assertEqual(self.client.post(decision, {"decision": "aprobado"}).status_code, 302)
        document = self.client.get(url, {"presupuesto": budget.pk, "cerrar": "1"})
        closure = reverse("section_complete_work", args=[budget.pk])
        self.assertContains(document, f'action="{closure}?vista=documento"')
        self.assertEqual(self.client.get(closure, {"final_amount": 120}).status_code, 405)
        response = self.client.post(closure, {
            "final_amount": "-1", "item_description": ["Filtro"], "item_quantity": ["0"],
        })
        self.assertContains(response, "La cantidad debe ser un entero positivo.")
        self.assertContains(response, 'value="Filtro"')
        self.assertFalse(CompletedWork.objects.filter(budget=budget).exists())
        payload = {"final_amount": "150.50", "item_description": ["Filtro"], "item_quantity": ["2"]}
        for _ in range(2):
            self.assertEqual(self.client.post(closure, payload).status_code, 302)
        budget.refresh_from_db()
        self.assertEqual(budget.status, Budget.Status.COMPLETED)
        self.assertEqual(budget.completed_work.final_amount, Decimal("150.50"))
        self.assertEqual(budget.completed_work.items.get(description="Filtro").quantity, 2)
        rejected = self.budget("P-RECHAZAR")
        self.client.post(reverse("section_decide_budget", args=[rejected.pk]), {"decision": "rechazado"})
        self.assertEqual(Budget.objects.get(pk=rejected.pk).status, Budget.Status.REJECTED)

    def test_new_action_routes_require_session_and_post_requires_csrf(self):
        budget = self.budget("P-SEGURIDAD", status=Budget.Status.APPROVED)
        client = Client(enforce_csrf_checks=True)
        for name in ("section_decide_budget", "section_complete_work", "return_to_pending", "budget_preview"):
            url = reverse(name, args=[budget.pk])
            self.assertRedirects(client.get(url), f'{reverse("login")}?next={url}')
        client.force_login(self.user)
        for name in ("section_decide_budget", "section_complete_work", "return_to_pending"):
            self.assertEqual(client.post(reverse(name, args=[budget.pk])).status_code, 403)

    def test_document_previews_the_original_pdf_inline(self):
        self.client.force_login(self.user)
        budget = self.budget("P-PDF")
        with TemporaryDirectory() as media_dir, override_settings(MEDIA_ROOT=media_dir):
            original = b"%PDF-1.4\noriginal"
            budget.pdf.save("original.pdf", ContentFile(original))
            preview_url = reverse("budget_preview", args=[budget.pk])
            self.assertContains(self.client.get(reverse("budget_section")), f'src="{preview_url}#view=FitH"')
            response = self.client.get(preview_url)
            self.assertEqual(response["X-Frame-Options"], "SAMEORIGIN")
            self.assertTrue(response["Content-Disposition"].startswith("inline"))
            self.assertEqual(b"".join(response.streaming_content), original)
            response.close()
            download = self.client.get(reverse("budget_pdf_download", args=[budget.pk]))
            self.assertTrue(download["Content-Disposition"].startswith("attachment"))
            download.close()
            budget.pdf.storage.delete(budget.pdf.name)
            document = self.client.get(reverse("budget_section"))
            self.assertContains(document, "El PDF no está disponible.")
            self.assertNotContains(document, "<iframe")
            self.assertEqual(self.client.get(preview_url).status_code, 404)
