from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from tallerweb.models import Budget, Vehicle


class AccesosFichaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = get_user_model().objects.create_user(username="operador")
        cls.vehicle = Vehicle.objects.create(
            plate="AB123DC", make="Fiat", model="Uno", customer_type="particular",
            customer_name="Ana", customer_phone="123",
        )

    def setUp(self):
        self.client.force_login(self.operator)
        self.detail_url = reverse("vehicle_detail", args=[self.vehicle.pk])
        self.section_url = reverse("budget_section")

    def budget(self, number, **fields):
        return Budget.objects.create(number=number, **{
            "vehicle": self.vehicle, "description": "Cambio de embrague", "labor_amount": "100", "total": "100",
            **fields,
        })

    def test_nuevo_presupuesto_desde_la_ficha_abre_el_documento_con_la_patente_y_los_datos(self):
        link = f"{reverse('budget_new')}?patente=AB123DC"
        self.assertContains(self.client.get(self.detail_url), f'href="{link}"')

        editor = self.client.get(link)

        self.assertContains(editor, 'value="AB123DC"')
        self.assertContains(editor, 'value="Ana"')
        self.assertContains(editor, "Nuevo presupuesto")
        self.assertEqual(Budget.objects.count(), 0)

    def test_historial_ofrece_corregir_solo_en_la_version_pendiente_y_duplicar_en_todas(self):
        old = self.budget("P-PRIMERA")
        current = self.budget("P-SEGUNDA", previous_version=old, version=2)

        page = self.client.get(self.detail_url)

        self.assertContains(page, f'href="{reverse("budget_correct", args=[current.pk])}"')
        self.assertNotContains(page, reverse("budget_correct", args=[old.pk]))
        self.assertContains(page, f'href="{reverse("budget_duplicate", args=[current.pk])}"')
        self.assertContains(page, f'href="{reverse("budget_duplicate", args=[old.pk])}"')

        correction = self.client.get(reverse("budget_correct", args=[current.pk]))
        self.assertContains(correction, "Corregir P-SEGUNDA")
        duplicate = self.client.get(reverse("budget_duplicate", args=[old.pk]))
        self.assertContains(duplicate, "Duplicar P-PRIMERA")

    def test_cada_presupuesto_enlaza_a_su_vista_en_la_seccion(self):
        old = self.budget("P-PRIMERA")
        current = self.budget("P-SEGUNDA", previous_version=old, version=2)

        page = self.client.get(self.detail_url)

        current_link = f'{self.section_url}?vista=documento&amp;presupuesto={current.pk}"'
        historical_link = f'{self.section_url}?vista=documento&amp;presupuesto={old.pk}&amp;historicas=1"'
        self.assertContains(page, f'href="{current_link}')
        self.assertContains(page, f'href="{historical_link}')

        opened = self.client.get(self.section_url, {"vista": "documento", "presupuesto": current.pk})
        self.assertContains(opened, "Presupuesto P-SEGUNDA")
        self.assertNotContains(opened, "P-PRIMERA")
        historical = self.client.get(self.section_url, {"vista": "documento", "presupuesto": old.pk,
                                                        "historicas": "1"})
        self.assertContains(historical, "Presupuesto P-PRIMERA")

    def test_volver_a_pendiente_desde_la_ficha_vuelve_a_la_ficha(self):
        approved = self.budget("P-APROBADO", status=Budget.Status.APPROVED)
        url = reverse("vehicle_return_to_pending", args=[approved.pk])
        self.assertContains(self.client.get(self.detail_url), f'href="{url}"')

        confirmation = self.client.get(url)

        self.assertContains(confirmation, "Volver a pendiente")
        self.assertContains(confirmation, f'href="{self.detail_url}"')
        self.assertNotContains(confirmation, 'aria-current="page">Presupuestos')
        approved.refresh_from_db()
        self.assertEqual(approved.status, Budget.Status.APPROVED)
        self.assertRedirects(self.client.post(url, {"confirmar": "aprobado"}), self.detail_url)
        approved.refresh_from_db()
        self.assertEqual(approved.status, Budget.Status.PENDING)

    def test_volver_a_pendiente_desde_la_ficha_sigue_las_reglas_de_la_seccion(self):
        rejected = self.budget("P-RECHAZADO", status=Budget.Status.REJECTED)
        completed = self.budget("P-TERMINADO", status=Budget.Status.COMPLETED)
        old = self.budget("P-PRIMERA", status=Budget.Status.APPROVED)
        self.budget("P-SEGUNDA", previous_version=old, version=2)
        page = self.client.get(self.detail_url)

        self.assertContains(page, reverse("vehicle_return_to_pending", args=[rejected.pk]))
        self.assertNotContains(page, reverse("vehicle_return_to_pending", args=[completed.pk]))
        self.assertNotContains(page, reverse("vehicle_return_to_pending", args=[old.pk]))
        self.assertEqual(self.client.get(reverse("vehicle_return_to_pending", args=[completed.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("vehicle_return_to_pending", args=[completed.pk]),
                                          {"confirmar": "trabajo terminado"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("vehicle_return_to_pending", args=[old.pk]),
                                          {"confirmar": "aprobado"}).status_code, 404)
        completed.refresh_from_db()
        old.refresh_from_db()
        self.assertEqual(completed.status, Budget.Status.COMPLETED)
        self.assertEqual(old.status, Budget.Status.APPROVED)

    def test_acciones_de_estado_dan_el_mismo_resultado_en_la_ficha_y_en_la_seccion(self):
        from_ficha = self.budget("P-FICHA")
        from_section = self.budget("P-SECCION")

        self.assertRedirects(self.client.post(reverse("decide_budget", args=[from_ficha.pk]),
                                              {"decision": "aprobado"}), self.detail_url)
        self.client.post(reverse("section_decide_budget", args=[from_section.pk]), {"decision": "aprobado"})
        for budget in (from_ficha, from_section):
            budget.refresh_from_db()
            self.assertEqual(budget.status, Budget.Status.APPROVED)

        self.assertRedirects(self.client.post(reverse("vehicle_return_to_pending", args=[from_ficha.pk]),
                                              {"confirmar": "aprobado"}), self.detail_url)
        self.client.post(reverse("return_to_pending", args=[from_section.pk]), {"confirmar": "aprobado"})
        for budget in (from_ficha, from_section):
            budget.refresh_from_db()
            self.assertEqual(budget.status, Budget.Status.PENDING)

    def test_rechazar_y_cerrar_trabajo_dan_el_mismo_resultado_en_la_ficha_y_en_la_seccion(self):
        rejected_from_ficha = self.budget("P-RECHAZO-FICHA")
        rejected_from_section = self.budget("P-RECHAZO-SECCION")
        self.assertRedirects(self.client.post(reverse("decide_budget", args=[rejected_from_ficha.pk]),
                                              {"decision": "rechazado"}), self.detail_url)
        self.client.post(reverse("section_decide_budget", args=[rejected_from_section.pk]),
                         {"decision": "rechazado"})
        for budget in (rejected_from_ficha, rejected_from_section):
            budget.refresh_from_db()
            self.assertEqual(budget.status, Budget.Status.REJECTED)

        closed_from_ficha = self.budget("P-CIERRE-FICHA", status=Budget.Status.APPROVED)
        closed_from_section = self.budget("P-CIERRE-SECCION", status=Budget.Status.APPROVED)
        self.assertRedirects(self.client.post(reverse("complete_work", args=[closed_from_ficha.pk]),
                                              {"final_amount": "120"}), self.detail_url)
        self.client.post(reverse("section_complete_work", args=[closed_from_section.pk]),
                         {"final_amount": "120"})
        for budget in (closed_from_ficha, closed_from_section):
            budget.refresh_from_db()
            self.assertEqual(budget.status, Budget.Status.COMPLETED)
            self.assertEqual(str(budget.completed_work.final_amount), "120.00")

    def test_volver_a_pendiente_desde_la_ficha_exige_sesion(self):
        approved = self.budget("P-APROBADO", status=Budget.Status.APPROVED)
        url = reverse("vehicle_return_to_pending", args=[approved.pk])
        self.client.logout()

        self.assertRedirects(self.client.post(url, {"confirmar": "aprobado"}), f'{reverse("login")}?next={url}')
        approved.refresh_from_db()
        self.assertEqual(approved.status, Budget.Status.APPROVED)

    def test_editar_vehiculo_lleva_al_mismo_lugar_desde_la_ficha_y_desde_el_presupuesto(self):
        edit_url = reverse("vehicle_edit", args=[self.vehicle.pk])
        self.assertContains(self.client.get(self.detail_url), f'href="{edit_url}"')

        editor = self.client.get(reverse("budget_new"), {"patente": "AB123DC"})

        self.assertContains(editor, f'href="{edit_url}"')
