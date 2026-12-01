"""
Aviso de devolución (PR-03.2-T02: "préstamo con fecha de devolución y aviso").
Envía un correo a quien tiene un préstamo vencido. Pensado para ejecutarse a
diario (cron). No repite el aviso antes de `--every-days` días.

El sistema de mensajería y notificaciones push es PR-03.3; cuando exista, este
comando solo tendrá que cambiar el canal de envío.
"""
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from inventory.models import Loan


class Command(BaseCommand):
    help = "Envía recordatorios de devolución de préstamos vencidos."

    def add_arguments(self, parser):
        parser.add_argument("--every-days", type=int, default=7)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        threshold = timezone.now() - timedelta(days=opts["every_days"])
        loans = (
            Loan.objects.overdue()
            .filter(borrower__is_active=True)
            .filter(Q(last_reminder_at__isnull=True) | Q(last_reminder_at__lte=threshold))
            .select_related("item", "borrower")
        )
        sent = 0
        for loan in loans:
            subject = f"Recordatorio: devolución de {loan.item.name}"
            body = (
                f"Hola {loan.borrower.first_name},\n\n"
                f"Tienes prestado «{loan.item.name}» ({loan.quantity} ud.) y la fecha de "
                f"devolución prevista era el {loan.due_date:%d/%m/%Y}.\n"
                "Cuando puedas, devuélvelo al área de Préstamo de instrumentos o "
                "avísanos si necesitas más tiempo.\n\nGracias."
            )
            if opts["dry_run"]:
                self.stdout.write(f"[dry-run] {loan.borrower.email}: {subject}")
                continue
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [loan.borrower.email])
            loan.last_reminder_at = timezone.now()
            loan.save(update_fields=["last_reminder_at"])
            sent += 1
        self.stdout.write(self.style.SUCCESS(f"{sent} recordatorios enviados."))
