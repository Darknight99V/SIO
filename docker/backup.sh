#!/bin/sh
# Copia diaria: volcado de PostgreSQL + archivo comprimido de las partituras (MEDIA_ROOT).
# Rota: borra lo que tenga más de BACKUP_KEEP_DAYS días.
set -u
export PGPASSWORD="$POSTGRES_PASSWORD"
HOUR="${BACKUP_HOUR:-03}"
KEEP="${BACKUP_KEEP_DAYS:-14}"
DIR=/backups
MARK="$DIR/.last_run"

run_backup() {
  ts=$(date +%Y%m%d-%H%M%S)
  echo "[$(date -Iseconds)] copia $ts"
  # Se escribe a .tmp y se renombra al terminar: nunca queda un archivo a medias con nombre válido.
  if pg_dump -h postgres-dev -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > "$DIR/db-$ts.dump.tmp"; then
    mv "$DIR/db-$ts.dump.tmp" "$DIR/db-$ts.dump"
  else
    echo "  -> pg_dump falló"; rm -f "$DIR/db-$ts.dump.tmp"; return 1
  fi
  if tar -czf "$DIR/media-$ts.tar.gz.tmp" -C /media .; then
    mv "$DIR/media-$ts.tar.gz.tmp" "$DIR/media-$ts.tar.gz"
  else
    echo "  -> tar falló"; rm -f "$DIR/media-$ts.tar.gz.tmp"; return 1
  fi
  find "$DIR" -maxdepth 1 \( -name 'db-*.dump' -o -name 'media-*.tar.gz' \) -mtime +"$KEEP" -delete
  date +%F > "$MARK"
}

echo "backup: diaria a las ${HOUR}h, se conservan $KEEP días"
while true; do
  if [ "$(date +%H)" = "$HOUR" ] && [ "$(cat "$MARK" 2>/dev/null)" != "$(date +%F)" ]; then
    run_backup || true
  fi
  sleep 60
done

# Restaurar:
#   docker compose exec -T postgres-dev pg_restore -U dev_user -d dev_db --clean --if-exists < backups/db-XXXX.dump
#   docker run --rm -v ocgc_media_data:/media -v "$PWD/backups:/b" alpine tar -xzf /b/media-XXXX.tar.gz -C /media
#   (el nombre real del volumen sale de `docker volume ls`: <carpeta-del-proyecto>_media_data)
