from datetime import timedelta

from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.factories import make_user
from accounts.models import Area, Section

from .attendance import get_attendance_summary
from .models import Rehearsal, SectionAttendance, Venue


def results(response):
    data = response.data
    return data["results"] if isinstance(data, dict) and "results" in data else data


class RehearsalBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_organization", verbosity=0)
        cls.violines2 = Section.objects.get(name="Violines II")
        cls.violas = Section.objects.get(name="Violas")
        cls.sopranos = Section.objects.get(name="Sopranos")
        cls.rooms = Area.objects.get(slug="espacios-de-ensayos")

        cls.balmes = Venue.objects.create(name="Colegio Jaime Balmes")
        cls.isleta = Venue.objects.create(name="IES La Isleta", requires_material_transport=True)

        cls.player = make_user("musico@ocgc.test", roles=[("section_member", cls.violines2)])
        cls.head = make_user("jefe@ocgc.test", roles=[("section_head", cls.violines2)])
        cls.rooms_user = make_user("espacios@ocgc.test", roles=[("area_member", cls.rooms)])
        cls.director = make_user("director@ocgc.test", roles=[("director", None)])
        cls.choir_director = make_user("coro@ocgc.test", roles=[("choir_director", None)])

        now = timezone.now()
        cls.rehearsal = Rehearsal.objects.create(
            kind=Rehearsal.Kind.ORCHESTRA,
            venue=cls.balmes,
            starts_at=now + timedelta(days=3),
            ends_at=now + timedelta(days=3, hours=4),
        )

    def payload(self, kind="orchestra", days=10):
        start = timezone.now() + timedelta(days=days)
        return {
            "kind": kind,
            "venue": self.balmes.pk,
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=4)).isoformat(),
        }

    def attendance_url(self, rehearsal, section):
        return reverse(
            "rehearsal-confirm-attendance",
            kwargs={"pk": rehearsal.pk, "section_id": section.pk},
        )


class CalendarTests(RehearsalBase):
    def test_todos_ven_el_calendario_pero_solo_el_personal_ve_la_asistencia(self):
        self.client.force_authenticate(self.player)
        row = results(self.client.get(reverse("rehearsal-list")))[0]
        self.assertIsNone(row["attendance"])

        self.client.force_authenticate(self.head)
        row = results(self.client.get(reverse("rehearsal-list")))[0]
        self.assertIsNotNone(row["attendance"])

    def test_sin_autenticar_no_hay_acceso(self):
        self.assertEqual(self.client.get(reverse("rehearsal-list")).status_code, 401)

    def test_quien_gestiona_espacios_puede_crear(self):
        self.client.force_authenticate(self.rooms_user)
        res = self.client.post(reverse("rehearsal-list"), self.payload(), format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_un_musico_no_puede_crear(self):
        self.client.force_authenticate(self.player)
        res = self.client.post(reverse("rehearsal-list"), self.payload(), format="json")
        self.assertEqual(res.status_code, 403)

    def test_la_direccion_solo_gestiona_su_tipo_de_ensayo(self):
        self.client.force_authenticate(self.director)
        self.assertEqual(
            self.client.post(reverse("rehearsal-list"), self.payload("orchestra", 11), format="json").status_code,
            201,
        )
        self.assertEqual(
            self.client.post(reverse("rehearsal-list"), self.payload("choir", 12), format="json").status_code,
            403,
        )
        self.client.force_authenticate(self.choir_director)
        self.assertEqual(
            self.client.post(reverse("rehearsal-list"), self.payload("choir", 12), format="json").status_code,
            201,
        )

    def test_el_ensayo_debe_terminar_despues_de_empezar(self):
        self.client.force_authenticate(self.rooms_user)
        data = self.payload()
        data["ends_at"] = data["starts_at"]
        res = self.client.post(reverse("rehearsal-list"), data, format="json")
        self.assertEqual(res.status_code, 400)

    def test_cancelar(self):
        self.client.force_authenticate(self.rooms_user)
        url = reverse("rehearsal-cancel", args=[self.rehearsal.pk])
        res = self.client.post(url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["status"], "cancelled")
        self.assertEqual(self.client.post(url).status_code, 400)


class AttendanceTests(RehearsalBase):
    def test_el_jefe_de_seccion_confirma_su_seccion(self):
        self.client.force_authenticate(self.head)
        res = self.client.put(
            self.attendance_url(self.rehearsal, self.violines2),
            {"expected_count": 9, "from_tenerife": 2, "from_la_palma": 1},
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["total_expected"], 9)
        self.assertEqual(res.data["from_other_islands"], 3)
        self.assertEqual(res.data["sections_confirmed"], 1)

    def test_confirmar_de_nuevo_corrige_el_dato(self):
        self.client.force_authenticate(self.head)
        url = self.attendance_url(self.rehearsal, self.violines2)
        self.client.put(url, {"expected_count": 9}, format="json")
        res = self.client.put(url, {"expected_count": 7}, format="json")
        self.assertEqual(res.data["total_expected"], 7)
        self.assertEqual(SectionAttendance.objects.count(), 1)

    def test_no_puede_confirmar_otra_seccion(self):
        self.client.force_authenticate(self.head)
        res = self.client.put(
            self.attendance_url(self.rehearsal, self.violas), {"expected_count": 5}, format="json"
        )
        self.assertEqual(res.status_code, 403)

    def test_un_musico_raso_no_puede_confirmar(self):
        self.client.force_authenticate(self.player)
        res = self.client.put(
            self.attendance_url(self.rehearsal, self.violines2), {"expected_count": 5}, format="json"
        )
        self.assertEqual(res.status_code, 403)

    def test_viajeros_no_pueden_superar_a_los_asistentes(self):
        self.client.force_authenticate(self.head)
        res = self.client.put(
            self.attendance_url(self.rehearsal, self.violines2),
            {"expected_count": 2, "from_tenerife": 2, "from_la_palma": 1},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_la_confirmacion_se_cierra_al_empezar_el_ensayo(self):
        now = timezone.now()
        started = Rehearsal.objects.create(
            kind=Rehearsal.Kind.ORCHESTRA,
            venue=self.balmes,
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=3),
        )
        self.client.force_authenticate(self.head)
        url = self.attendance_url(started, self.violines2)
        self.assertEqual(self.client.put(url, {"expected_count": 5}, format="json").status_code, 400)
        # quien gestiona ensayos aún puede corregirla
        self.client.force_authenticate(self.rooms_user)
        self.assertEqual(self.client.put(url, {"expected_count": 5}, format="json").status_code, 200)

    def test_una_seccion_del_coro_no_va_a_un_ensayo_de_orquesta(self):
        self.client.force_authenticate(self.rooms_user)
        res = self.client.put(
            self.attendance_url(self.rehearsal, self.sopranos), {"expected_count": 5}, format="json"
        )
        self.assertEqual(res.status_code, 400)

    def test_el_resumen_cuenta_secciones_confirmadas(self):
        self.client.force_authenticate(self.rooms_user)
        for section in (self.violines2, self.violas):
            self.client.put(
                self.attendance_url(self.rehearsal, section), {"expected_count": 6}, format="json"
            )
        summary = get_attendance_summary(self.rehearsal)
        self.assertEqual(summary.sections_confirmed, 2)
        self.assertEqual(summary.sections_expected, Section.objects.filter(kind="orchestra").count())
        self.assertEqual(summary.total_expected, 12)
        self.assertFalse(summary.is_complete)

    def test_un_musico_raso_no_ve_el_resumen(self):
        self.client.force_authenticate(self.player)
        res = self.client.get(reverse("rehearsal-attendance", args=[self.rehearsal.pk]))
        self.assertEqual(res.status_code, 403)


class DemoDataTests(APITestCase):
    def test_sin_secciones_da_un_error_claro(self):
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("seed_demo_rehearsals", verbosity=0)

    def test_el_comando_demo_es_idempotente(self):
        call_command("seed_organization", verbosity=0)
        call_command("seed_demo_rehearsals", weeks=2, verbosity=0)
        rehearsals = Rehearsal.objects.count()
        records = SectionAttendance.objects.count()
        self.assertGreater(rehearsals, 0)
        self.assertGreater(records, 0)
        call_command("seed_demo_rehearsals", weeks=2, verbosity=0)
        self.assertEqual(Rehearsal.objects.count(), rehearsals)
        self.assertEqual(SectionAttendance.objects.count(), records)
