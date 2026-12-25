#!/usr/bin/env bash
# Runs on the existing server using deploy credentials, before rsync/recreate.
# No secrets or data are printed. Only backs up when deployment configs differ.
set -euo pipefail
umask 077
app_path="$1"
expected_compose="$2"
expected_overlay="$3"
expected_nginx="$4"
cd "$app_path"
for file in docker-compose.yml nginx/default.conf .env; do
  [[ -s "$file" ]] || { echo "Preflight: missing $file" >&2; exit 1; }
done

if docker info >/dev/null 2>&1; then
  d=(docker)
elif sudo -n docker info >/dev/null 2>&1; then
  d=(sudo -n docker)
else
  echo "Preflight: cannot access Docker" >&2
  exit 1
fi

# Check existing shared reverse proxy; no changes to Traefik or Bazaar.
"${d[@]}" network inspect proxy >/dev/null
[[ $("${d[@]}" inspect -f '{{.State.Running}}' traefik) == true ]]
for container in boyarskiy-kray-api boyarskiy-kray; do
  [[ $("${d[@]}" inspect -f '{{.State.Running}}' "$container") == true ]] ||
    { echo "Preflight: $container is not running" >&2; exit 1; }
done
for label in traefik.http.routers.boyarkray.rule traefik.http.services.boyarkray.loadbalancer.server.port; do
  matching=$("${d[@]}" ps --filter "label=$label" --format '{{.Names}}')
  while IFS= read -r container; do
    [[ -z "$container" || "$container" == boyarskiy-kray ]] ||
      { echo "Preflight: conflicting Boyarkray Traefik label on $container" >&2; exit 1; }
  done <<<"$matching"
done

# Verify the existing app and current Compose resolve to the same named data volume.
mount=$("${d[@]}" inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Type}} {{.Name}}{{end}}{{end}}' boyarskiy-kray-api)
read -r mount_type volume <<<"$mount"
[[ "$mount_type" == volume && -n "$volume" ]]
compose=(-f docker-compose.yml)
if [[ -f docker-compose.prod.yml ]]; then compose+=(-f docker-compose.prod.yml); fi
current_volume=$("${d[@]}" compose "${compose[@]}" config --format json |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["volumes"]["boyarskiy_data"]["name"])')
[[ "$volume" == "$current_volume" ]] ||
  { echo "Preflight: existing /data volume differs from Compose; aborting" >&2; exit 1; }
"${d[@]}" volume inspect "$volume" >/dev/null
echo "Preflight: proxy and existing app data volume verified"

# If routing configuration will change, take an online SQLite backup and a
# separate media/config copy outside site/. No volume deletion or DB mutation.
same_file() {
  [[ -f "$1" && $(sha256sum "$1" | awk '{print $1}') == "$2" ]]
}
if same_file docker-compose.yml "$expected_compose" &&
   same_file docker-compose.prod.yml "$expected_overlay" &&
   same_file nginx/default.conf "$expected_nginx"; then
  echo "Preflight: config unchanged; no duplicate cutover backup"
  exit 0
fi

backup_root="$HOME/.boyarkray-release-backups"
mkdir -p "$backup_root"
chmod 700 "$backup_root"
# Check disk headroom before materialising a backup.
data_bytes=$("${d[@]}" exec -i boyarskiy-kray-api python - <<'PY'
import os
total = sum(os.path.getsize(p) for p in ("/data/boyarskiy.db", "/data/boyarskiy.db-wal") if os.path.isfile(p))
for root, _, files in os.walk("/data/media"):
    total += sum(os.path.getsize(os.path.join(root, f)) for f in files if os.path.isfile(os.path.join(root, f)))
print(total)
PY
)
free_kb=$(df -Pk "$backup_root" | awk 'END {print $4}')
[[ "$data_bytes" =~ ^[0-9]+$ && "$free_kb" =~ ^[0-9]+$ ]]
(( free_kb * 1024 > data_bytes * 2 + 268435456 )) ||
  { echo "Preflight: insufficient free space for verified backup and rebuild" >&2; exit 1; }
backup=$(mktemp -d "$backup_root/cutover-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
cp docker-compose.yml "$backup/docker-compose.yml"
cp nginx/default.conf "$backup/default.conf"
cp .env "$backup/.env"
if [[ -f docker-compose.prod.yml ]]; then cp docker-compose.prod.yml "$backup/docker-compose.prod.yml"; fi

"${d[@]}" exec -i boyarskiy-kray-api python - <<'PY' > "$backup/boyarskiy.db"
import pathlib, shutil, sqlite3, sys, tempfile
source = sqlite3.connect("file:/data/boyarskiy.db?mode=ro", uri=True, timeout=30)
with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp) / "backup.db"
    with sqlite3.connect(path) as dest:
        source.backup(dest)
        if dest.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise SystemExit("SQLite backup integrity check failed")
    dest.close()
    with path.open("rb") as f:
        shutil.copyfileobj(f, sys.stdout.buffer)
source.close()
PY
test -s "$backup/boyarskiy.db"
"${d[@]}" exec -i boyarskiy-kray-api python - <<'PY' > "$backup/media.tar.gz"
import tarfile, sys, os
if not os.path.isdir("/data/media"):
    raise SystemExit("Missing media directory")
with tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz") as archive:
    archive.add("/data/media", arcname="media")
PY
gzip -t "$backup/media.tar.gz"
# Verify the copy on the host without exposing its contents.
python3 - "$backup/boyarskiy.db" <<'PY'
import sqlite3, sys
with sqlite3.connect("file:" + sys.argv[1] + "?mode=ro", uri=True) as db:
    if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise SystemExit("Host backup integrity check failed")
PY
echo "Preflight: config, verified SQLite and media backup created at $backup"
