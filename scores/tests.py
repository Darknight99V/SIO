import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.factories import make_user
from accounts.models import Area, Section

from .models import Piece, ScoreDownload, ScoreVersion

MEDIA = tempfile.mkdtemp(prefix="ocgc-scores-test-")


def tearDownModule():
    shutil.rmtree(MEDIA, ignore_errors=True)


def results(response):
    data = response.data
    return data["results"] if isinstance(data, dict) and "results" in data else data


def pdf(name="parte.pdf", marker="a"):
    return SimpleUploadedFile(
        name, b"%PDF-1.4\n% " + marker.encode() * 20 + b"\n%%EOF", content_type="application/pdf"
    )


@override_settings(MEDIA_ROOT=MEDIA)
class ScoresBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_organization", verbosity=0)
        cls.violines2 = Section.objects.get(name="Violines II")
        cls.violas = Section.objects.get(name="Violas")
        cls.sopranos = Section.objects.get(name="Sopranos")
        cls.archivo = Area.objects.get(slug="archivo")
        cls.produccion = Area.objects.get(slug="produccion-de-conciertos")

        cls.archivist = make_user("archivo@ocgc.test", roles=[("area_member", cls.archivo)])
        cls.v2_player = make_user("v2@ocgc.test", roles=[("section_member", cls.violines2)])
        cls.viola_player = make_user("viola@ocgc.test", roles=[("section_member", cls.violas)])
        cls.no_section = make_user("prod@ocgc.test", roles=[("area_member", cls.produccion)])
        cls.director = make_user("director@ocgc.test", roles=[("director", None)])

        cls.symphony = Piece.objects.create(
            title="Sinfonía n.º 5", composer="Beethoven", ensemble="orchestra"
        )
        cls.requiem = Piece.objects.create(title="Réquiem", composer="Mozart", ensemble="choir")

    def upload(self, user, piece, section, file, **extra):
        self.client.force_authenticate(user)
        data = {"piece": piece.pk, "file": file, **extra}
        if section is not None:
            data["section"] = section.pk
        return self.client.post(reverse("scoreversion-list"), data, format="multipart")


class UploadTests(ScoresBase):
    def test_archivo_sube_y_la_version_queda_vigente(self):
        res = self.upload(self.archivist, self.symphony, self.violines2, pdf())
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["version_number"], 1)
        self.assertTrue(res.data["is_current"])

    def test_una_nueva_version_sustituye_a_la_vigente(self):
        self.upload(self.archivist, self.symphony, self.violines2, pdf(marker="a"))
        res = self.upload(self.archivist, self.symphony, self.violines2, pdf(marker="b"))
        self.assertEqual(res.data["version_number"], 2)
        current = ScoreVersion.objects.filter(
            piece=self.symphony, section=self.violines2, is_current=True
        )
        self.assertEqual([v.version_number for v in current], [2])

    def test_se_puede_subir_sin_hacerla_vigente(self):
        self.upload(self.archivist, self.symphony, self.violines2, pdf(marker="a"))
        res = self.upload(
            self.archivist, self.symphony, self.violines2, pdf(marker="b"), make_current="false"
        )
        self.assertFalse(res.data["is_current"])
        self.assertEqual(ScoreVersion.objects.filter(is_current=True).count(), 1)

    def test_cada_seccion_tiene_su_propia_vigente(self):
        self.upload(self.archivist, self.symphony, self.violines2, pdf(marker="a"))
        self.upload(self.archivist, self.symphony, self.violas, pdf(marker="b"))
        self.assertEqual(ScoreVersion.objects.filter(is_current=True).count(), 2)

    def test_el_mismo_archivo_no_se_sube_dos_veces(self):
        self.upload(self.archivist, self.symphony, self.violines2, pdf(marker="a"))
        res = self.upload(self.archivist, self.symphony, self.violines2, pdf(marker="a"))
        self.assertEqual(res.status_code, 400)

    def test_formato_no_permitido(self):
        bad = SimpleUploadedFile("virus.exe", b"MZ\x90\x00", content_type="application/octet-stream")
        self.assertEqual(self.upload(self.archivist, self.symphony, self.violines2, bad).status_code, 400)

    def test_el_contenido_debe_corresponder_a_la_extension(self):
        fake = SimpleUploadedFile("falso.pdf", b"esto no es un pdf", content_type="application/pdf")
        self.assertEqual(self.upload(self.archivist, self.symphony, self.violines2, fake).status_code, 400)

    @override_settings(SCORES_MAX_UPLOAD_MB=0)
    def test_tamano_maximo(self):
        self.assertEqual(
            self.upload(self.archivist, self.symphony, self.violines2, pdf()).status_code, 400
        )

    def test_la_seccion_debe_participar_en_la_obra(self):
        res = self.upload(self.archivist, self.symphony, self.sopranos, pdf())
        self.assertEqual(res.status_code, 400)

    def test_solo_archivo_puede_subir(self):
        self.assertEqual(self.upload(self.v2_player, self.symphony, self.violines2, pdf()).status_code, 403)
        self.assertEqual(self.upload(self.no_section, self.symphony, self.violines2, pdf()).status_code, 403)

    def test_el_nombre_en_disco_lo_decide_el_sistema(self):
        res = self.upload(
            self.archivist, self.symphony, self.violines2, pdf(name="../../etc/passwd.pdf")
        )
        self.assertEqual(res.status_code, 201, res.data)
        version = ScoreVersion.objects.get(pk=res.data["id"])
        self.assertTrue(version.file.name.startswith(f"scores/{self.symphony.pk}/"))
        self.assertNotIn("..", version.file.name)
        self.assertEqual(version.original_filename, "passwd.pdf")


class AccessTests(ScoresBase):
    def setUp(self):
        self.v1 = ScoreVersion.objects.get(pk=self.upload(
            self.archivist, self.symphony, self.violines2, pdf(marker="a")).data["id"])
        self.v2 = ScoreVersion.objects.get(pk=self.upload(
            self.archivist, self.symphony, self.violines2, pdf(marker="b")).data["id"])
        self.general = ScoreVersion.objects.get(pk=self.upload(
            self.archivist, self.symphony, None, pdf(marker="c", name="general.pdf")).data["id"])
        self.client.force_authenticate(None)

    def test_el_musico_solo_ve_la_vigente_de_sus_secciones_y_el_material_general(self):
        self.client.force_authenticate(self.v2_player)
        ids = {row["id"] for row in results(self.client.get(reverse("scoreversion-list")))}
        self.assertEqual(ids, {self.v2.pk, self.general.pk})

    def test_otra_seccion_no_ve_partes_ajenas(self):
        self.client.force_authenticate(self.viola_player)
        ids = {row["id"] for row in results(self.client.get(reverse("scoreversion-list")))}
        self.assertEqual(ids, {self.general.pk})
        res = self.client.get(reverse("scoreversion-download", args=[self.v2.pk]))
        self.assertEqual(res.status_code, 404)

    def test_quien_no_es_de_ninguna_seccion_no_ve_nada(self):
        self.client.force_authenticate(self.no_section)
        self.assertEqual(results(self.client.get(reverse("scoreversion-list"))), [])

    def test_archivo_y_direccion_ven_tambien_las_versiones_antiguas(self):
        for user in (self.archivist, self.director):
            self.client.force_authenticate(user)
            ids = {row["id"] for row in results(self.client.get(reverse("scoreversion-list")))}
            self.assertEqual(ids, {self.v1.pk, self.v2.pk, self.general.pk})

    def test_descarga_y_registro(self):
        self.client.force_authenticate(self.v2_player)
        res = self.client.get(reverse("scoreversion-download", args=[self.v2.pk]))
        self.assertEqual(res.status_code, 200)
        self.assertTrue(b"".join(res.streaming_content).startswith(b"%PDF-"))
        self.assertIn("attachment", res["Content-Disposition"])
        self.assertEqual(ScoreDownload.objects.filter(version=self.v2, user=self.v2_player).count(), 1)

    def test_una_version_antigua_no_se_descarga_salvo_archivo(self):
        self.client.force_authenticate(self.v2_player)
        self.assertEqual(
            self.client.get(reverse("scoreversion-download", args=[self.v1.pk])).status_code, 404
        )
        self.client.force_authenticate(self.archivist)
        self.assertEqual(
            self.client.get(reverse("scoreversion-download", args=[self.v1.pk])).status_code, 200
        )

    def test_sin_autenticar_no_hay_descarga(self):
        self.client.force_authenticate(None)
        self.assertEqual(
            self.client.get(reverse("scoreversion-download", args=[self.v2.pk])).status_code, 401
        )

    def test_marcar_como_vigente(self):
        self.client.force_authenticate(self.archivist)
        res = self.client.post(reverse("scoreversion-make-current", args=[self.v1.pk]))
        self.assertEqual(res.status_code, 200, res.data)
        self.v1.refresh_from_db()
        self.v2.refresh_from_db()
        self.assertTrue(self.v1.is_current)
        self.assertFalse(self.v2.is_current)

    def test_un_musico_no_cambia_la_vigencia(self):
        self.client.force_authenticate(self.v2_player)
        res = self.client.post(reverse("scoreversion-make-current", args=[self.v2.pk]))
        self.assertEqual(res.status_code, 403)

    def test_el_catalogo_de_obras_solo_enseña_lo_descargable(self):
        self.client.force_authenticate(self.viola_player)
        rows = {r["title"]: r for r in results(self.client.get(reverse("piece-list")))}
        self.assertEqual(len(rows), 2)  # ve el catálogo
        self.assertEqual(
            [v["id"] for v in rows["Sinfonía n.º 5"]["current_versions"]], [self.general.pk]
        )


class PieceTests(ScoresBase):
    def test_alta_de_obra_solo_archivo(self):
        data = {"title": "Nueva", "composer": "X", "ensemble": "both"}
        self.client.force_authenticate(self.v2_player)
        self.assertEqual(self.client.post(reverse("piece-list"), data, format="json").status_code, 403)
        self.client.force_authenticate(self.archivist)
        self.assertEqual(self.client.post(reverse("piece-list"), data, format="json").status_code, 201)

    def test_indicador_de_cobertura(self):
        self.upload(self.archivist, self.symphony, self.violines2, pdf())
        self.client.force_authenticate(self.archivist)
        res = self.client.get(reverse("piece-stats"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["pieces_in_repertoire"], 2)
        self.assertEqual(res.data["with_current_version"], 1)
        self.assertEqual(res.data["percentage"], 50.0)
        self.assertEqual([m["title"] for m in res.data["missing"]], ["Réquiem"])

    def test_el_indicador_no_es_para_los_musicos(self):
        self.client.force_authenticate(self.v2_player)
        self.assertEqual(self.client.get(reverse("piece-stats")).status_code, 403)
