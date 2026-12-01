from datetime import timedelta

from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.factories import make_user
from accounts.models import Area, Section
from rehearsals.models import Rehearsal, SectionAttendance, Venue

from .models import ChecklistItem


def kinds(response):
    return {item["kind"] for item in response.data["items"]}


class LogisticsBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_organization", verbosity=0)
        cls.violines2 = Section.objects.get(name="Violines II")
        cls.hotel = Area.objects.get(slug="desayuno-y-limpieza")
        cls.transport = Area.objects.get(slug="transporte-de-instrumentos")
        cls.travel = Area.objects.get(slug="traslado-de-musicos")

        cls.balmes = Venue.objects.create(name="Colegio Jaime Balmes")
        cls.isleta = Venue.objects.create(name="IES La Isleta", requires_material_transport=True)

        cls.hotel_user = make_user("hotel@ocgc.test", roles=[("area_member", cls.hotel)])
        cls.transport_user = make_user("transporte@ocgc.test", roles=[("area_member", cls.transport)])
        cls.travel_user = make_user("traslados@ocgc.test", roles=[("area_member", cls.travel)])
        cls.player = make_user("musico@ocgc.test", roles=[("section_member", cls.violines2)])

        start = timezone.now() + timedelta(days=5)
        cls.rehearsal = Rehearsal.objects.create(
            kind=Rehearsal.Kind.ORCHESTRA,
            venue=cls.isleta,
            starts_at=start,
            ends_at=start + timedelta(hours=4),
        )
        cls.attendance = SectionAttendance.objects.create(
            rehearsal=cls.rehearsal,
            section=cls.violines2,
            expected_count=10,
            from_tenerife=2,
            from_la_palma=1,
            confirmed_at=timezone.now(),
        )

    def generate(self, user=None, rehearsal=None):
        self.client.force_authenticate(user or self.hotel_user)
        return self.client.post(
            reverse("generate-checklist", args=[(rehearsal or self.rehearsal).pk])
        )

    def item(self, kind):
        return ChecklistItem.objects.get(rehearsal=self.rehearsal, kind=kind)


class GenerationTests(LogisticsBase):
    def test_genera_los_puntos_segun_asistencia_y_lugar(self):
        res = self.generate()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["created"], 6)
        self.assertEqual(
            kinds(res),
            {
                "room_booking",
                "musician_travel",
                "material_transport",
                "catering_order",
                "catering_pickup",
                "tray_return",
            },
        )
        self.assertEqual(self.item("catering_order").quantity, 10)
        self.assertEqual(self.item("musician_travel").quantity, 3)
        self.assertEqual(self.item("catering_order").area, self.hotel)
        self.assertEqual(self.item("material_transport").area, self.transport)

    def test_en_el_jaime_balmes_y_sin_viajeros_no_hay_traslados(self):
        start = timezone.now() + timedelta(days=6)
        local = Rehearsal.objects.create(
            kind=Rehearsal.Kind.CHOIR,
            venue=self.balmes,
            starts_at=start,
            ends_at=start + timedelta(hours=2),
        )
        res = self.generate(rehearsal=local)
        self.assertEqual(
            kinds(res), {"room_booking", "catering_order", "catering_pickup", "tray_return"}
        )

    def test_es_idempotente(self):
        self.generate()
        res = self.generate()
        self.assertEqual(res.data["created"], 0)
        self.assertEqual(ChecklistItem.objects.filter(rehearsal=self.rehearsal).count(), 6)

    def test_refresca_las_cantidades_con_la_asistencia_nueva(self):
        self.generate()
        SectionAttendance.objects.filter(pk=self.attendance.pk).update(expected_count=12)
        res = self.generate()
        self.assertEqual(res.data["updated"], 2)  # pedido y recogida de comida
        self.assertEqual(self.item("catering_order").quantity, 12)

    def test_no_toca_lo_ya_hecho(self):
        self.generate()
        ChecklistItem.objects.filter(kind="catering_order").update(status="done")
        SectionAttendance.objects.filter(pk=self.attendance.pk).update(expected_count=12)
        self.generate()
        self.assertEqual(self.item("catering_order").quantity, 10)

    def test_un_musico_no_puede_generar(self):
        self.assertEqual(self.generate(user=self.player).status_code, 403)

    def test_quien_no_es_de_logistica_semanal_no_puede_generar(self):
        other = make_user("otro@ocgc.test", roles=[("area_member", Area.objects.get(slug="archivo"))])
        self.assertEqual(self.generate(user=other).status_code, 403)

    def test_no_se_genera_para_un_ensayo_cancelado(self):
        Rehearsal.objects.filter(pk=self.rehearsal.pk).update(status="cancelled")
        self.assertEqual(self.generate().status_code, 400)

    def test_el_comando_semanal(self):
        call_command("generate_weekly_checklists", days=14, verbosity=0)
        self.assertEqual(ChecklistItem.objects.filter(rehearsal=self.rehearsal).count(), 6)
        call_command("generate_weekly_checklists", days=14, verbosity=0)
        self.assertEqual(ChecklistItem.objects.filter(rehearsal=self.rehearsal).count(), 6)


class ItemTests(LogisticsBase):
    def setUp(self):
        self.generate()

    def patch(self, user, item, data):
        self.client.force_authenticate(user)
        return self.client.patch(reverse("checklistitem-detail", args=[item.pk]), data, format="json")

    def test_cada_area_actualiza_solo_sus_puntos(self):
        material = self.item("material_transport")
        res = self.patch(self.transport_user, material, {"status": "done"})
        self.assertEqual(res.status_code, 200, res.data)
        material.refresh_from_db()
        self.assertEqual(material.completed_by, self.transport_user)
        self.assertIsNotNone(material.completed_at)
        self.assertEqual(self.patch(self.hotel_user, material, {"status": "done"}).status_code, 403)

    def test_reabrir_un_punto_limpia_quien_lo_cerro(self):
        material = self.item("material_transport")
        self.patch(self.transport_user, material, {"status": "done"})
        self.patch(self.transport_user, material, {"status": "pending"})
        material.refresh_from_db()
        self.assertIsNone(material.completed_at)
        self.assertIsNone(material.completed_by)

    def test_el_responsable_debe_ser_del_area(self):
        order = self.item("catering_order")
        self.assertEqual(self.patch(self.hotel_user, order, {"assignee": self.player.pk}).status_code, 400)
        res = self.patch(self.hotel_user, order, {"assignee": self.hotel_user.pk})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["assignee_name"], self.hotel_user.get_full_name())

    def test_un_musico_no_ve_ni_toca_nada(self):
        self.client.force_authenticate(self.player)
        self.assertEqual(self.client.get(reverse("checklistitem-list")).status_code, 403)

    def test_los_puntos_estandar_no_se_borran(self):
        self.client.force_authenticate(self.hotel_user)
        res = self.client.delete(reverse("checklistitem-detail", args=[self.item("catering_order").pk]))
        self.assertEqual(res.status_code, 400)

    def test_tareas_propias(self):
        self.client.force_authenticate(self.hotel_user)
        res = self.client.post(
            reverse("checklistitem-list"),
            {
                "rehearsal": self.rehearsal.pk,
                "area": self.hotel.pk,
                "title": "Comprar vasos",
                "due_at": (timezone.now() + timedelta(days=2)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["kind"], "other")
        res = self.client.delete(reverse("checklistitem-detail", args=[res.data["id"]]))
        self.assertEqual(res.status_code, 204)

    def test_no_se_crean_tareas_para_un_area_ajena(self):
        self.client.force_authenticate(self.hotel_user)
        res = self.client.post(
            reverse("checklistitem-list"),
            {
                "rehearsal": self.rehearsal.pk,
                "area": self.transport.pk,
                "title": "Algo",
                "due_at": (timezone.now() + timedelta(days=2)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(res.status_code, 403)

    def test_mis_tareas(self):
        order = self.item("catering_order")
        self.patch(self.hotel_user, order, {"assignee": self.hotel_user.pk})
        self.client.force_authenticate(self.hotel_user)
        data = self.client.get(reverse("checklistitem-list"), {"mine": "true"}).data
        rows = data["results"] if isinstance(data, dict) else data
        self.assertEqual([r["id"] for r in rows], [order.pk])


class WeeklyTests(LogisticsBase):
    def weekly(self, user=None):
        self.client.force_authenticate(user or self.hotel_user)
        day = timezone.localtime(self.rehearsal.starts_at).date().isoformat()
        return self.client.get(reverse("weekly"), {"date": day})

    def test_vista_semanal_con_asistencia_y_lista(self):
        self.generate()
        res = self.weekly()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data["rehearsals"]), 1)
        entry = res.data["rehearsals"][0]
        self.assertEqual(entry["attendance"]["total_expected"], 10)
        self.assertEqual(entry["attendance"]["from_other_islands"], 3)
        self.assertEqual(entry["progress"]["total"], 6)
        self.assertEqual(entry["progress"]["unassigned"], 6)
        self.assertFalse(entry["progress"]["is_complete"])
        self.assertEqual(res.data["summary"]["percentage_complete"], 0.0)

    def test_indicador_de_listas_completas(self):
        self.generate()
        ChecklistItem.objects.filter(rehearsal=self.rehearsal).update(status="done")
        summary = self.weekly().data["summary"]
        self.assertEqual(summary["checklists_complete"], 1)
        self.assertEqual(summary["percentage_complete"], 100.0)

    def test_un_ensayo_sin_lista_no_cuenta_como_completo(self):
        entry = self.weekly().data["rehearsals"][0]
        self.assertFalse(entry["progress"]["has_checklist"])
        self.assertFalse(entry["progress"]["is_complete"])

    def test_los_ensayos_cancelados_no_aparecen(self):
        Rehearsal.objects.filter(pk=self.rehearsal.pk).update(status="cancelled")
        self.assertEqual(self.weekly().data["rehearsals"], [])

    def test_otra_semana_esta_vacia(self):
        self.client.force_authenticate(self.hotel_user)
        far = (timezone.now() + timedelta(days=60)).date().isoformat()
        self.assertEqual(self.client.get(reverse("weekly"), {"date": far}).data["rehearsals"], [])

    def test_fecha_invalida(self):
        self.client.force_authenticate(self.hotel_user)
        self.assertEqual(self.client.get(reverse("weekly"), {"date": "mañana"}).status_code, 400)

    def test_un_musico_no_accede(self):
        self.assertEqual(self.weekly(user=self.player).status_code, 403)
