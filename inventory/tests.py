from datetime import timedelta

from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.factories import make_user
from accounts.models import Area, Department, Section

from . import services
from .models import InventoryItem, Loan


def results(response):
    data = response.data
    return data["results"] if isinstance(data, dict) and "results" in data else data


class InventoryBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_organization", verbosity=0)
        violines2 = Section.objects.get(name="Violines II")
        cls.inventario = Area.objects.get(slug="inventario")
        cls.prestamo = Area.objects.get(slug="prestamo-de-instrumentos")
        cls.logistica = Department.objects.get(slug="logistica")
        cls.finanzas = Department.objects.get(slug="finanzas")

        cls.inv_user = make_user("inventario@ocgc.test", roles=[("area_member", cls.inventario)])
        cls.loan_user = make_user("prestamos@ocgc.test", roles=[("area_member", cls.prestamo)])
        cls.logistica_head = make_user(
            "resp-logistica@ocgc.test", roles=[("department_head", cls.logistica)]
        )
        cls.finanzas_head = make_user(
            "resp-finanzas@ocgc.test", roles=[("department_head", cls.finanzas)]
        )
        cls.director = make_user("director@ocgc.test", roles=[("director", None)])
        cls.player = make_user("musico@ocgc.test", roles=[("section_member", violines2)])

        cls.stands = InventoryItem.objects.create(
            name="Atriles", category="music_stand", quantity=10, location="Colegio Jaime Balmes"
        )
        cls.oboe = InventoryItem.objects.create(
            name="Oboe", category="instrument", code="INS-001", quantity=1
        )

    def loan_payload(self, item, quantity=1, days=30, borrower=None):
        return {
            "item": item.pk,
            "borrower": (borrower or self.player).pk,
            "quantity": quantity,
            "due_date": (timezone.localdate() + timedelta(days=days)).isoformat(),
        }


class ItemTests(InventoryBase):
    def test_el_area_de_inventario_da_de_alta_material(self):
        self.client.force_authenticate(self.inv_user)
        res = self.client.post(
            reverse("item-list"),
            {"name": "Pantalla acústica", "category": "acoustic_screen", "quantity": 4, "code": ""},
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertIsNone(InventoryItem.objects.get(pk=res.data["id"]).code)

    def test_dos_altas_sin_codigo_no_chocan(self):
        self.client.force_authenticate(self.inv_user)
        for name in ("A", "B"):
            res = self.client.post(
                reverse("item-list"),
                {"name": name, "category": "other", "code": ""},
                format="json",
            )
            self.assertEqual(res.status_code, 201, res.data)

    def test_el_responsable_del_departamento_abarca_sus_areas(self):
        self.client.force_authenticate(self.logistica_head)
        res = self.client.post(
            reverse("item-list"), {"name": "Soporte", "category": "instrument_support"}, format="json"
        )
        self.assertEqual(res.status_code, 201, res.data)

    def test_el_responsable_de_otro_departamento_no(self):
        self.client.force_authenticate(self.finanzas_head)
        res = self.client.post(
            reverse("item-list"), {"name": "Soporte", "category": "instrument_support"}, format="json"
        )
        self.assertEqual(res.status_code, 403)

    def test_un_musico_no_ve_el_inventario_y_la_direccion_si(self):
        self.client.force_authenticate(self.player)
        self.assertEqual(self.client.get(reverse("item-list")).status_code, 403)
        self.client.force_authenticate(self.director)
        self.assertEqual(self.client.get(reverse("item-list")).status_code, 200)
        res = self.client.post(reverse("item-list"), {"name": "x", "category": "other"}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_la_lista_muestra_disponibilidad(self):
        services.create_loan(
            actor=self.loan_user,
            item=self.stands,
            borrower=self.player,
            quantity=4,
            due_date=timezone.localdate() + timedelta(days=10),
        )
        self.client.force_authenticate(self.inv_user)
        rows = {r["name"]: r for r in results(self.client.get(reverse("item-list")))}
        self.assertEqual(rows["Atriles"]["on_loan_quantity"], 4)
        self.assertEqual(rows["Atriles"]["available_quantity"], 6)
        available = results(self.client.get(reverse("item-list"), {"available": "true"}))
        self.assertEqual(len(available), 2)

    def test_no_se_puede_bajar_el_stock_por_debajo_de_lo_prestado(self):
        services.create_loan(
            actor=self.loan_user,
            item=self.stands,
            borrower=self.player,
            quantity=6,
            due_date=timezone.localdate() + timedelta(days=10),
        )
        self.client.force_authenticate(self.inv_user)
        res = self.client.patch(reverse("item-detail", args=[self.stands.pk]), {"quantity": 5}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_no_se_da_de_baja_material_prestado(self):
        services.create_loan(
            actor=self.loan_user,
            item=self.oboe,
            borrower=self.player,
            quantity=1,
            due_date=timezone.localdate() + timedelta(days=10),
        )
        self.client.force_authenticate(self.inv_user)
        res = self.client.patch(
            reverse("item-detail", args=[self.oboe.pk]), {"condition": "retired"}, format="json"
        )
        self.assertEqual(res.status_code, 400)

    def test_no_hay_borrado_fisico(self):
        self.client.force_authenticate(self.inv_user)
        res = self.client.delete(reverse("item-detail", args=[self.stands.pk]))
        self.assertEqual(res.status_code, 405)


class LoanTests(InventoryBase):
    def test_prestamo_y_devolucion(self):
        self.client.force_authenticate(self.loan_user)
        res = self.client.post(reverse("loan-list"), self.loan_payload(self.stands, 4), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        loan_id = res.data["id"]

        res = self.client.post(reverse("loan-return", args=[loan_id]), {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNotNone(res.data["returned_at"])
        self.assertEqual(InventoryItem.objects.get(pk=self.stands.pk).available_quantity, 10)
        # no se devuelve dos veces
        self.assertEqual(
            self.client.post(reverse("loan-return", args=[loan_id]), {}, format="json").status_code, 400
        )

    def test_no_se_presta_mas_de_lo_disponible(self):
        self.client.force_authenticate(self.loan_user)
        self.assertEqual(
            self.client.post(reverse("loan-list"), self.loan_payload(self.stands, 8), format="json").status_code,
            201,
        )
        res = self.client.post(reverse("loan-list"), self.loan_payload(self.stands, 3), format="json")
        self.assertEqual(res.status_code, 400)

    def test_no_se_presta_una_pieza_unica_dos_veces(self):
        self.client.force_authenticate(self.loan_user)
        self.client.post(reverse("loan-list"), self.loan_payload(self.oboe), format="json")
        res = self.client.post(reverse("loan-list"), self.loan_payload(self.oboe), format="json")
        self.assertEqual(res.status_code, 400)

    def test_no_se_presta_material_en_reparacion(self):
        InventoryItem.objects.filter(pk=self.oboe.pk).update(condition="in_repair")
        self.client.force_authenticate(self.loan_user)
        res = self.client.post(reverse("loan-list"), self.loan_payload(self.oboe), format="json")
        self.assertEqual(res.status_code, 400)

    def test_no_se_presta_a_una_cuenta_de_baja(self):
        self.player.is_active = False
        self.player.save()
        self.client.force_authenticate(self.loan_user)
        res = self.client.post(reverse("loan-list"), self.loan_payload(self.stands), format="json")
        self.assertEqual(res.status_code, 400)

    def test_la_devolucion_no_puede_ser_anterior_al_prestamo(self):
        self.client.force_authenticate(self.loan_user)
        data = self.loan_payload(self.stands)
        data["due_date"] = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.assertEqual(self.client.post(reverse("loan-list"), data, format="json").status_code, 400)

    def test_un_dano_al_devolver_una_pieza_unica_cambia_su_estado(self):
        self.client.force_authenticate(self.loan_user)
        res = self.client.post(reverse("loan-list"), self.loan_payload(self.oboe), format="json")
        self.client.post(
            reverse("loan-return", args=[res.data["id"]]),
            {"condition_on_return": "needs_repair"},
            format="json",
        )
        self.assertEqual(InventoryItem.objects.get(pk=self.oboe.pk).condition, "needs_repair")

    def test_un_musico_no_gestiona_prestamos_ni_ve_los_ajenos(self):
        self.client.force_authenticate(self.player)
        self.assertEqual(
            self.client.post(reverse("loan-list"), self.loan_payload(self.stands), format="json").status_code, 403
        )
        self.assertEqual(self.client.get(reverse("loan-list")).status_code, 403)

    def test_cada_musico_ve_sus_prestamos(self):
        services.create_loan(
            actor=self.loan_user, item=self.stands, borrower=self.player, quantity=2,
            due_date=timezone.localdate() + timedelta(days=10),
        )
        other = make_user("otro@ocgc.test")
        services.create_loan(
            actor=self.loan_user, item=self.stands, borrower=other, quantity=1,
            due_date=timezone.localdate() + timedelta(days=10),
        )
        self.client.force_authenticate(self.player)
        rows = self.client.get(reverse("loan-mine")).data
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["quantity"], 2)
        # y puede abrir su propio préstamo, pero no el ajeno
        own = Loan.objects.get(borrower=self.player)
        foreign = Loan.objects.get(borrower=other)
        self.assertEqual(self.client.get(reverse("loan-detail", args=[own.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("loan-detail", args=[foreign.pk])).status_code, 403)

    def _overdue_loan(self):
        today = timezone.localdate()
        return services.create_loan(
            actor=self.loan_user, item=self.stands, borrower=self.player, quantity=1,
            loaned_at=today - timedelta(days=10), due_date=today - timedelta(days=3),
        )

    def test_filtro_de_vencidos(self):
        self._overdue_loan()
        self.client.force_authenticate(self.loan_user)
        rows = results(self.client.get(reverse("loan-list"), {"overdue": "true"}))
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["is_overdue"])

    def test_aviso_de_devolucion_no_se_repite(self):
        self._overdue_loan()
        call_command("notify_overdue_loans", verbosity=0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["musico@ocgc.test"])
        call_command("notify_overdue_loans", verbosity=0)
        self.assertEqual(len(mail.outbox), 1)

    def test_no_se_avisa_de_lo_que_no_ha_vencido(self):
        services.create_loan(
            actor=self.loan_user, item=self.stands, borrower=self.player, quantity=1,
            due_date=timezone.localdate() + timedelta(days=5),
        )
        call_command("notify_overdue_loans", verbosity=0)
        self.assertEqual(len(mail.outbox), 0)
