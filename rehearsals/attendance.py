"""
Interfaz de asistencia que consumen otros módulos (logística, etc.).

Mientras la asistencia sea el recuento por sección de `SectionAttendance`, el
resumen se calcula aquí. Cuando exista la asistencia por músico bastará con
cambiar `get_attendance_summary`: la forma de `AttendanceSummary` no cambia.
"""
from dataclasses import dataclass

from accounts.models import Section

SECTION_KINDS = {
    "orchestra": ("orchestra",),
    "choir": ("choir",),
    "joint": ("orchestra", "choir"),
}


def expected_sections(rehearsal):
    """Secciones que deben confirmar asistencia a este ensayo."""
    return Section.objects.filter(kind__in=SECTION_KINDS[rehearsal.kind]).order_by(
        "kind", "name"
    )


@dataclass(frozen=True)
class AttendanceSummary:
    rehearsal_id: int
    sections_expected: int
    sections_confirmed: int
    total_expected: int
    from_tenerife: int
    from_la_palma: int
    by_section: tuple = ()

    @property
    def from_other_islands(self):
        return self.from_tenerife + self.from_la_palma

    @property
    def is_complete(self):
        """Todas las secciones esperadas han confirmado."""
        return self.sections_expected > 0 and self.sections_confirmed >= self.sections_expected

    def as_dict(self):
        return {
            "sections_expected": self.sections_expected,
            "sections_confirmed": self.sections_confirmed,
            "is_complete": self.is_complete,
            "total_expected": self.total_expected,
            "from_tenerife": self.from_tenerife,
            "from_la_palma": self.from_la_palma,
            "from_other_islands": self.from_other_islands,
            "by_section": list(self.by_section),
        }


def get_attendance_summary(rehearsal):
    sections = list(expected_sections(rehearsal))
    records = {a.section_id: a for a in rehearsal.section_attendances.all()}

    by_section = []
    total = tenerife = la_palma = confirmed = 0
    for section in sections:
        rec = records.get(section.pk)
        if rec is not None:
            confirmed += 1
            total += rec.expected_count
            tenerife += rec.from_tenerife
            la_palma += rec.from_la_palma
        by_section.append(
            {
                "section": section.pk,
                "section_name": section.name,
                "kind": section.kind,
                "confirmed": rec is not None,
                "expected_count": rec.expected_count if rec else None,
                "from_tenerife": rec.from_tenerife if rec else None,
                "from_la_palma": rec.from_la_palma if rec else None,
                "confirmed_at": rec.confirmed_at if rec else None,
            }
        )

    return AttendanceSummary(
        rehearsal_id=rehearsal.pk,
        sections_expected=len(sections),
        sections_confirmed=confirmed,
        total_expected=total,
        from_tenerife=tenerife,
        from_la_palma=la_palma,
        by_section=tuple(by_section),
    )
