#!/bin/sh
# Planificador mínimo, sin dependencias: ejecuta cada tarea una vez al día a su hora
# (hora local, según TZ). Un fallo de una tarea no detiene el planificador.
# Si el contenedor está parado justo a esa hora, la tarea de ese día no se ejecuta;
# ambas son idempotentes, así que se recupera sola al día siguiente.
set -u

NOTIFY_AT="${NOTIFY_AT:-08:00}"
GENERATE_AT="${GENERATE_AT:-07:30}"
GENERATE_DAYS="${GENERATE_DAYS:-14}"
last_notify=""
last_generate=""

echo "scheduler: avisos a las $NOTIFY_AT, listas de logística a las $GENERATE_AT (TZ=${TZ:-UTC})"

while true; do
  today=$(date +%F)
  now=$(date +%H:%M)

  if [ "$now" = "$GENERATE_AT" ] && [ "$last_generate" != "$today" ]; then
    last_generate="$today"
    echo "[$(date -Iseconds)] generate_weekly_checklists"
    python manage.py generate_weekly_checklists --days "$GENERATE_DAYS" || echo "  -> falló"
  fi

  if [ "$now" = "$NOTIFY_AT" ] && [ "$last_notify" != "$today" ]; then
    last_notify="$today"
    echo "[$(date -Iseconds)] notify_overdue_loans"
    python manage.py notify_overdue_loans || echo "  -> falló"
  fi

  sleep 20
done
