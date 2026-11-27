from datetime import date, datetime, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from tallerweb.indicators import Period, ars, build_indicators, parse_period
from tallerweb.models import Budget, CompletedWork, Vehicle, WorkItem

TODAY = date(2026, 11, 19)


def at(day):
    return timezone.make_aware(datetime.combine(day, time(12)))


class IndicatorsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="admin", password="Strong-password-92")
        self.muni = Vehicle.objects.create(plate="AA111AA", make="Ford", model="Ranger",
                                           customer_type=Vehicle.CustomerType.MUNICIPALITY,
                                           customer_name="Municipalidad", customer_phone="1")
        self.private = Vehicle.objects.create(plate="BB222BB", make="Fiat", model="Cronos",
                                              customer_type=Vehicle.CustomerType.PRIVATE,
                                              customer_name="Particular", customer_phone="2")
        self.counter = 0

    def budget(self, vehicle, day, status=Budget.Status.PENDING, **extra):
        self.counter += 1
        budget = Budget.objects.create(vehicle=vehicle, number=f"P-{self.counter:06d}", description="Trabajo",
                                       labor_amount=100, total=1000, status=status, **extra)
        Budget.objects.filter(pk=budget.pk).update(created_at=at(day))
        return budget

    def close(self, budget, day, amount, parts=()):
        work = CompletedWork.objects.create(budget=budget, final_amount=Decimal(amount))
        CompletedWork.objects.filter(pk=work.pk).update(closed_at=at(day))
        WorkItem.objects.bulk_create([WorkItem(work=work, description=name, quantity=qty) for name, qty in parts])
        return work

    def test_cards_count_budgets_by_issue_date_and_collections_by_closing_date(self):
        old = self.budget(self.muni, date(2026, 9, 30), Budget.Status.COMPLETED)
        self.close(old, date(2026, 10, 5), "1500.50")
        self.budget(self.muni, date(2026, 10, 10), Budget.Status.APPROVED)
        self.budget(self.private, date(2026, 10, 11), Budget.Status.REJECTED)
        self.budget(self.private, date(2026, 10, 12))
        data = build_indicators(Period(date(2026, 10, 1), date(2026, 10, 31), "personalizado"), TODAY)

        self.assertEqual(data["collected"], "ARS 1.500,50")
        self.assertEqual(data["works_count"], 1)
        self.assertEqual((data["issued"], data["approved"], data["rejected"], data["pending"]), (3, 1, 1, 1))
        self.assertEqual(data["approval_rate"], 50)
        self.assertEqual([row["label"] for row in data["collected_by_month"]], ["oct 26"])
        self.assertEqual({row["label"]: (row["issued"], row["approved"], row["pending"], row["rejected"])
                          for row in data["customers"]},
                         {"Municipalidad": (1, 1, 0, 0), "Particular": (2, 0, 1, 1)})

    def test_only_current_versions_count(self):
        first = self.budget(self.muni, date(2026, 11, 2))
        self.budget(self.muni, date(2026, 11, 3), previous_version=first, version=2)
        data = build_indicators(Period(date(2026, 11, 1), TODAY, "mes"), TODAY)
        self.assertEqual(data["issued"], 1)

    def test_rankings_use_real_parts_and_merge_spelling_variants(self):
        for day in (date(2026, 11, 2), date(2026, 11, 3)):
            budget = self.budget(self.muni, day, Budget.Status.COMPLETED)
            self.close(budget, day, "10", [("Kit de embrague", 1), ("Aceite de caja", 2)])
        budget = self.budget(self.private, date(2026, 11, 4), Budget.Status.COMPLETED)
        self.close(budget, date(2026, 11, 4), "10", [("aceite de CAJA ", 3)])
        data = build_indicators(Period(date(2026, 11, 1), TODAY, "mes"), TODAY)

        self.assertEqual([(row["label"], row["count"]) for row in data["top_parts"]],
                         [("Aceite de caja", 7), ("Kit de embrague", 2)])
        self.assertEqual([(row["label"], row["count"]) for row in data["top_models"]],
                         [("Ford Ranger", 2), ("Fiat Cronos", 1)])
        self.assertEqual(data["top_parts"][0]["percent"], 100)

    def test_weeks_and_months_mark_the_period_in_progress(self):
        budget = self.budget(self.muni, date(2026, 11, 17), Budget.Status.COMPLETED)
        self.close(budget, date(2026, 11, 18), "200")
        data = build_indicators(Period(date(2026, 6, 1), TODAY, "6-meses"), TODAY)

        self.assertEqual(len(data["collected_by_month"]), 6)
        self.assertTrue(data["collected_by_month"][-1]["partial"])
        self.assertEqual(len(data["collected_by_week"]), 8)
        self.assertEqual(data["collected_by_week"][-1]["label"], "16/11")
        self.assertEqual(data["collected_by_week"][-1]["collected"], Decimal("200"))

    def test_period_parsing(self):
        self.assertEqual(parse_period({}, TODAY)[0].start, date(2026, 6, 1))
        self.assertEqual(parse_period({"periodo": "semana"}, TODAY)[0].start, date(2026, 11, 16))
        period, errors = parse_period({"desde": "2026-10-01", "hasta": "2026-10-31"}, TODAY)
        self.assertEqual((period.start, period.end, period.preset, errors),
                         (date(2026, 10, 1), date(2026, 10, 31), "personalizado", []))
        period, errors = parse_period({"desde": "2026-11-10", "hasta": "2026-11-01"}, TODAY)
        self.assertEqual(errors, ["La fecha de inicio debe ser anterior o igual a la fecha de fin."])
        self.assertEqual(period.preset, "6-meses")
        self.assertEqual(parse_period({"desde": "ayer"}, TODAY)[1], ["La fecha de inicio no es válida."])

    def test_page_requires_session_and_is_linked_from_home(self):
        url = reverse("business_indicators")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("dashboard")), f'href="{url}"', count=2)

    def test_page_renders_values_and_empty_states(self):
        self.client.force_login(self.user)
        empty = self.client.get(reverse("business_indicators"))
        self.assertContains(empty, "Sin cobros registrados en este período.", count=2)
        self.assertContains(empty, "Todavía no hay presupuestos con respuesta.")

        today = timezone.localdate()
        budget = self.budget(self.muni, today, Budget.Status.COMPLETED)
        self.close(budget, today, "1234567.89", [("Kit de distribución", 1)])
        page = self.client.get(reverse("business_indicators"), {"periodo": "mes"})
        self.assertContains(page, "</span> 1.234.567,89")
        self.assertContains(page, "Kit de distribución")
        self.assertContains(page, "height: 100.0%")
        self.assertNotContains(page, "height: 100,0%")

    def test_ars_format(self):
        self.assertEqual(ars(Decimal("7391549.9")), "ARS 7.391.549,90")
        self.assertEqual(ars(None), "ARS 0,00")
