"""
Qué puntos tiene la lista de un ensayo, quién es responsable y con qué plazo.

QUÉ viene de P1/P2 (pasos 8, 9 y 11 del ciclo semanal y tabla de recursos):
- Traslado de músicos de otras islas: área Traslado de músicos (Finanzas), si
  hay asistentes de Tenerife o La Palma.
- Pedido de comida, recogida y devolución de bandejas al Hotel Santa Catalina:
  área Desayuno y limpieza.
- Traslado de material (empresa subcontratada): área Transporte de
  instrumentos, si el ensayo es fuera del Colegio Jaime Balmes.
- Reserva del espacio: área Espacios de ensayos.

LOS PLAZOS no vienen en P1: son una propuesta razonable para ajustar con las
áreas. Se cambian aquí, en un único sitio.
"""
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable, Optional

from rehearsals.attendance import AttendanceSummary
from rehearsals.models import Rehearsal

from .models import ChecklistItem

Kind = ChecklistItem.Kind


@dataclass(frozen=True)
class Rule:
    kind: str
    area_slug: str
    due: Callable[[Rehearsal], object]
    applies: Callable[[Rehearsal, AttendanceSummary], bool]
    quantity: Callable[[AttendanceSummary], Optional[int]] = lambda summary: None


def _always(rehearsal, summary):
    return True


RULES = [
    Rule(
        Kind.ROOM_BOOKING,
        "espacios-de-ensayos",
        due=lambda r: r.starts_at - timedelta(days=7),
        applies=_always,
    ),
    Rule(
        Kind.MUSICIAN_TRAVEL,
        "traslado-de-musicos",
        due=lambda r: r.starts_at - timedelta(days=5),
        applies=lambda r, s: s.from_other_islands > 0,
        quantity=lambda s: s.from_other_islands or None,
    ),
    Rule(
        Kind.MATERIAL_TRANSPORT,
        "transporte-de-instrumentos",
        due=lambda r: r.starts_at - timedelta(days=3),
        applies=lambda r, s: r.venue.requires_material_transport,
    ),
    Rule(
        Kind.CATERING_ORDER,
        "desayuno-y-limpieza",
        due=lambda r: r.starts_at - timedelta(days=3),
        applies=_always,  # si un ensayo concreto no tiene descanso, se marca "no necesario"
        quantity=lambda s: s.total_expected or None,
    ),
    Rule(
        Kind.CATERING_PICKUP,
        "desayuno-y-limpieza",
        due=lambda r: r.starts_at,
        applies=_always,
        quantity=lambda s: s.total_expected or None,
    ),
    Rule(
        Kind.TRAY_RETURN,
        "desayuno-y-limpieza",
        due=lambda r: r.ends_at + timedelta(days=1),
        applies=_always,
    ),
]
