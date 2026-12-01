from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Area, Department, Membership, MembershipRole, Section, User
from .permissions import HR_AREA_SLUG, can_work_in_areas, is_operational_staff

PASSWORD = "Contraseña-segura-123"
R = MembershipRole


class BaseTestCase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_organization", verbosity=0)
        cls.violines2 = Section.objects.get(name="Violines II", kind="orchestra")
        cls.violas = Section.objects.get(name="Violas")
        cls.hr_area = Area.objects.get(slug=HR_AREA_SLUG)
        cls.produccion = Area.objects.get(slug="produccion-de-conciertos")

        cls.musician = cls._user("musico@ocgc.test")
        cls._role(cls.musician, R.SECTION_MEMBER, section=cls.violines2)

        cls.hr = cls._user("hr@ocgc.test")
        cls._role(cls.hr, R.AREA_MEMBER, area=cls.hr_area)

        cls.coordinator = cls._user("coordinadora@ocgc.test")
        cls._role(cls.coordinator, R.COORDINATOR)

        cls.director = cls._user("director@ocgc.test")
        cls._role(cls.director, R.DIRECTOR)

    @staticmethod
    def _user(email, **extra):
        return User.objects.create_user(
            email=email, password=PASSWORD, first_name="Nombre", last_name="Apellido", **extra
        )

    @staticmethod
    def _role(user, role, section=None, area=None):
        return Membership.objects.create(user=user, role=role, section=section, area=area)

    def setUp(self):
        cache.clear()  # reinicia los contadores de throttling

    def login(self, email, password=PASSWORD):
        return self.client.post(
            reverse("login"), {"email": email, "password": password}, format="json"
        )


class AuthTests(BaseTestCase):
    def test_login_ok_devuelve_tokens_y_perfil(self):
        res = self.login("MUSICO@ocgc.test")  # no distingue mayúsculas
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)
        self.assertEqual(res.data["user"]["email"], "musico@ocgc.test")

    def test_login_contraseña_incorrecta(self):
        self.assertEqual(self.login("musico@ocgc.test", "mala").status_code, 401)

    def test_login_cuenta_de_baja(self):
        self.musician.is_active = False
        self.musician.save()
        self.assertEqual(self.login("musico@ocgc.test").status_code, 401)

    def test_me_requiere_autenticacion(self):
        self.assertEqual(self.client.get(reverse("me")).status_code, 401)

    def test_me_con_token(self):
        token = self.login("musico@ocgc.test").data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        res = self.client.get(reverse("me"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["email"], "musico@ocgc.test")

    def test_logout_revoca_el_refresh(self):
        data = self.login("musico@ocgc.test").data
        self.client.force_authenticate(self.musician)
        self.assertEqual(
            self.client.post(reverse("logout"), {"refresh": data["refresh"]}).status_code, 204
        )
        self.client.force_authenticate(None)
        res = self.client.post(reverse("token-refresh"), {"refresh": data["refresh"]})
        self.assertEqual(res.status_code, 401)

    def test_cambio_de_contraseña_cierra_otras_sesiones(self):
        old_refresh = self.login("musico@ocgc.test").data["refresh"]
        self.client.force_authenticate(self.musician)
        res = self.client.post(
            reverse("change-password"),
            {"current_password": PASSWORD, "new_password": "Otra-clave-muy-larga-987"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("refresh", res.data)
        self.client.force_authenticate(None)
        res = self.client.post(reverse("token-refresh"), {"refresh": old_refresh})
        self.assertEqual(res.status_code, 401)
        self.assertEqual(self.login("musico@ocgc.test", "Otra-clave-muy-larga-987").status_code, 200)

    def test_cambio_de_contraseña_exige_la_actual(self):
        self.client.force_authenticate(self.musician)
        res = self.client.post(
            reverse("change-password"),
            {"current_password": "incorrecta", "new_password": "Otra-clave-muy-larga-987"},
        )
        self.assertEqual(res.status_code, 400)

    @override_settings(FRONTEND_URL="http://front.test")
    def test_restablecer_contraseña(self):
        res = self.client.post(reverse("password-reset"), {"email": "musico@ocgc.test"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        uid = body.split("uid=")[1].split("&")[0]
        token = body.split("token=")[1].split()[0]

        res = self.client.post(
            reverse("password-reset-confirm"),
            {"uid": uid, "token": token, "new_password": "Clave-nueva-muy-larga-555"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.login("musico@ocgc.test", "Clave-nueva-muy-larga-555").status_code, 200)
        # el enlace es de un solo uso
        res = self.client.post(
            reverse("password-reset-confirm"),
            {"uid": uid, "token": token, "new_password": "Otra-clave-muy-larga-111"},
        )
        self.assertEqual(res.status_code, 400)

    def test_restablecer_no_revela_si_existe_el_email(self):
        res = self.client.post(reverse("password-reset"), {"email": "nadie@ocgc.test"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)


class MultiRoleTests(BaseTestCase):
    def test_un_usuario_con_varios_roles(self):
        # Ejemplo de P1: fila de Violines II y a la vez equipo de producción
        self._role(self.musician, R.AREA_MEMBER, area=self.produccion)
        self._role(self.musician, R.SECTION_MEMBER, section=Section.objects.get(
            name="Sopranos", kind="choir"))
        self.client.force_authenticate(self.musician)
        roles = {(m["role"], m["section_name"], m["area_name"]) for m in
                 self.client.get(reverse("me")).data["memberships"]}
        self.assertEqual(
            roles,
            {
                ("section_member", "Violines II", None),
                ("area_member", None, "Producción de conciertos"),
                ("section_member", "Sopranos", None),
            },
        )

    def test_el_ambito_debe_corresponder_al_rol(self):
        self.client.force_authenticate(self.hr)
        url = reverse("user-memberships", args=[self.musician.pk])
        # rol de sección sin sección
        self.assertEqual(self.client.post(url, {"role": R.SECTION_HEAD}).status_code, 400)
        # rol de área con sección
        res = self.client.post(url, {"role": R.AREA_MEMBER, "section": self.violas.pk})
        self.assertEqual(res.status_code, 400)

    def test_no_se_duplica_un_rol_activo(self):
        self.client.force_authenticate(self.hr)
        url = reverse("user-memberships", args=[self.musician.pk])
        payload = {"role": R.SECTION_MEMBER, "section": self.violines2.pk}
        self.assertEqual(self.client.post(url, payload).status_code, 400)

    def test_finalizar_rol_conserva_historial(self):
        membership = self._role(self.musician, R.AREA_MEMBER, area=self.produccion)
        self.client.force_authenticate(self.hr)
        res = self.client.delete(
            reverse("user-membership-detail", args=[self.musician.pk, membership.pk])
        )
        self.assertEqual(res.status_code, 200)
        membership.refresh_from_db()
        self.assertIsNotNone(membership.ended_at)
        detail = self.client.get(reverse("user-detail", args=[self.musician.pk])).data
        self.assertEqual(len(detail["past_memberships"]), 1)
        self.assertEqual(len(detail["memberships"]), 1)  # solo queda Violines II

    def test_talento_humano_no_puede_conceder_roles_globales(self):
        self.client.force_authenticate(self.hr)
        url = reverse("user-memberships", args=[self.hr.pk])
        self.assertEqual(self.client.post(url, {"role": R.COORDINATOR}).status_code, 403)

    def test_coordinadora_si_puede_conceder_roles_globales(self):
        self.client.force_authenticate(self.coordinator)
        url = reverse("user-memberships", args=[self.musician.pk])
        self.assertEqual(self.client.post(url, {"role": R.DIRECTOR}).status_code, 201)

    def test_talento_humano_no_puede_tocar_cuentas_con_rol_global(self):
        self.client.force_authenticate(self.hr)
        url = reverse("user-detail", args=[self.coordinator.pk])
        res = self.client.patch(url, {"email": "robada@ocgc.test"})
        self.assertEqual(res.status_code, 403)


class UserLifecycleTests(BaseTestCase):
    def test_alta_crea_cuenta_roles_e_invitacion(self):
        self.client.force_authenticate(self.hr)
        res = self.client.post(
            reverse("user-list"),
            {
                "email": "Nueva@OCGC.test",
                "first_name": "Ana",
                "last_name": "Pérez",
                "instrument": "Viola",
                "memberships": [{"role": R.SECTION_MEMBER, "section": self.violas.pk}],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        user = User.objects.get(email="nueva@ocgc.test")
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.active_memberships().count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["nueva@ocgc.test"])

    def test_alta_rechaza_email_duplicado(self):
        self.client.force_authenticate(self.hr)
        res = self.client.post(
            reverse("user-list"),
            {"email": "MUSICO@ocgc.test", "first_name": "A", "last_name": "B"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_un_musico_no_puede_dar_altas(self):
        self.client.force_authenticate(self.musician)
        res = self.client.post(
            reverse("user-list"),
            {"email": "x@ocgc.test", "first_name": "A", "last_name": "B"},
            format="json",
        )
        self.assertEqual(res.status_code, 403)

    def test_listado_segun_rol(self):
        url = reverse("user-list")
        self.client.force_authenticate(self.musician)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(self.director)  # supervisa: solo lectura
        self.assertEqual(self.client.get(url).status_code, 200)
        res = self.client.post(url, {"email": "x@ocgc.test", "first_name": "A", "last_name": "B"})
        self.assertEqual(res.status_code, 403)

    def test_un_musico_solo_ve_su_propia_ficha(self):
        self.client.force_authenticate(self.musician)
        self.assertEqual(
            self.client.get(reverse("user-detail", args=[self.musician.pk])).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("user-detail", args=[self.hr.pk])).status_code, 403
        )

    def test_filtro_por_seccion(self):
        self.client.force_authenticate(self.hr)
        res = self.client.get(reverse("user-list"), {"section": self.violines2.pk})
        emails = [u["email"] for u in res.data["results"]]
        self.assertEqual(emails, ["musico@ocgc.test"])

    def test_cambio_de_datos(self):
        self.client.force_authenticate(self.hr)
        res = self.client.patch(
            reverse("user-detail", args=[self.musician.pk]), {"phone": "600123456"}
        )
        self.assertEqual(res.status_code, 200)
        self.musician.refresh_from_db()
        self.assertEqual(self.musician.phone, "600123456")

    def test_baja_desactiva_cierra_roles_y_revoca_sesiones(self):
        refresh = self.login("musico@ocgc.test").data["refresh"]
        self.client.force_authenticate(self.hr)
        res = self.client.post(reverse("user-deactivate", args=[self.musician.pk]))
        self.assertEqual(res.status_code, 200)

        self.musician.refresh_from_db()
        self.assertFalse(self.musician.is_active)
        self.assertIsNotNone(self.musician.deactivated_at)
        self.assertEqual(self.musician.active_memberships().count(), 0)
        self.assertEqual(self.musician.memberships.count(), 1)  # el historial se conserva

        self.client.force_authenticate(None)
        self.assertEqual(self.login("musico@ocgc.test").status_code, 401)
        self.assertEqual(
            self.client.post(reverse("token-refresh"), {"refresh": refresh}).status_code, 401
        )

    def test_no_puedes_darte_de_baja_a_ti_mismo(self):
        self.client.force_authenticate(self.hr)
        res = self.client.post(reverse("user-deactivate", args=[self.hr.pk]))
        self.assertEqual(res.status_code, 400)

    def test_reingreso(self):
        self.client.force_authenticate(self.hr)
        self.client.post(reverse("user-deactivate", args=[self.musician.pk]))
        res = self.client.post(reverse("user-reactivate", args=[self.musician.pk]))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.login("musico@ocgc.test").status_code, 200)
        # los roles hay que volver a asignarlos
        self.assertEqual(self.musician.active_memberships().count(), 0)

    def test_no_se_asignan_roles_a_cuentas_de_baja(self):
        self.client.force_authenticate(self.hr)
        self.client.post(reverse("user-deactivate", args=[self.musician.pk]))
        res = self.client.post(
            reverse("user-memberships", args=[self.musician.pk]),
            {"role": R.SECTION_MEMBER, "section": self.violas.pk},
        )
        self.assertEqual(res.status_code, 400)

    def test_reenviar_invitacion_solo_si_no_ha_activado_la_cuenta(self):
        self.client.force_authenticate(self.hr)
        res = self.client.post(reverse("user-resend-invitation", args=[self.musician.pk]))
        self.assertEqual(res.status_code, 400)
        pending = User.objects.create_user(email="pend@ocgc.test", first_name="P", last_name="Q")
        res = self.client.post(reverse("user-resend-invitation", args=[pending.pk]))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)


class DepartmentRoleTests(BaseTestCase):
    """Rol con ámbito de departamento (P3-03.1-T02; "Resp. de Logística" en P3-03.2)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.logistica = Department.objects.get(slug="logistica")
        cls.finanzas = Department.objects.get(slug="finanzas")

    def test_se_asigna_un_rol_de_departamento(self):
        self.client.force_authenticate(self.hr)
        url = reverse("user-memberships", args=[self.musician.pk])
        res = self.client.post(
            url, {"role": R.DEPARTMENT_HEAD, "department": self.logistica.pk}
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["department_name"], "Logística")

    def test_el_rol_de_departamento_exige_departamento_y_nada_mas(self):
        self.client.force_authenticate(self.hr)
        url = reverse("user-memberships", args=[self.musician.pk])
        self.assertEqual(self.client.post(url, {"role": R.DEPARTMENT_HEAD}).status_code, 400)
        res = self.client.post(
            url,
            {"role": R.DEPARTMENT_HEAD, "department": self.logistica.pk, "area": self.produccion.pk},
        )
        self.assertEqual(res.status_code, 400)
        # y un rol de área no admite departamento
        res = self.client.post(
            url, {"role": R.AREA_MEMBER, "area": self.produccion.pk, "department": self.logistica.pk}
        )
        self.assertEqual(res.status_code, 400)

    def test_el_responsable_de_departamento_abarca_todas_sus_areas(self):
        self._role_dept(self.musician, R.DEPARTMENT_HEAD, self.logistica)
        self.assertTrue(can_work_in_areas(self.musician, "inventario", "archivo"))
        self.assertFalse(can_work_in_areas(self.musician, "subvenciones"))

    def _role_dept(self, user, role, department):
        return Membership.objects.create(user=user, role=role, department=department)

    def test_quien_solo_es_musico_de_seccion_no_es_personal(self):
        self.assertFalse(is_operational_staff(self.musician))
        self.assertTrue(is_operational_staff(self.hr))

    def test_la_jefatura_de_seccion_cuenta_como_personal(self):
        head = self._user("jefe@ocgc.test")
        self._role(head, R.SECTION_HEAD, section=self.violines2)
        self.assertTrue(is_operational_staff(head))

    def test_la_coordinadora_trabaja_en_todas_las_areas(self):
        self.assertTrue(can_work_in_areas(self.coordinator, "inventario"))

    def test_el_responsable_de_talento_humano_puede_gestionar_usuarios(self):
        hr_dept = Department.objects.get(slug="gestion-del-talento-humano")
        boss = self._user("resp-th@ocgc.test")
        self._role_dept(boss, R.DEPARTMENT_HEAD, hr_dept)
        self.client.force_authenticate(boss)
        self.assertEqual(self.client.get(reverse("user-list")).status_code, 200)

    def test_un_responsable_de_otro_departamento_no_gestiona_usuarios(self):
        boss = self._user("resp-fin@ocgc.test")
        self._role_dept(boss, R.DEPARTMENT_HEAD, self.finanzas)
        self.client.force_authenticate(boss)
        self.assertEqual(self.client.get(reverse("user-list")).status_code, 403)

    def test_la_baja_cierra_tambien_los_roles_de_departamento(self):
        membership = self._role_dept(self.musician, R.DEPARTMENT_MEMBER, self.logistica)
        self.client.force_authenticate(self.hr)
        self.client.post(reverse("user-deactivate", args=[self.musician.pk]))
        membership.refresh_from_db()
        self.assertIsNotNone(membership.ended_at)
