#!/bin/sh
# Runs nginx, and the progress service beside it when GOOGLE_CLIENT_ID is set.
set -eu

conf=/tmp/td-api.conf
if [ -z "${GOOGLE_CLIENT_ID:-}" ]; then
  echo "td: GOOGLE_CLIENT_ID is not set, sign-in is off"
  cat > "$conf" <<'EOF'
location = /api/session {
  default_type application/json;
  add_header Cache-Control "no-store" always;
  return 200 '{"clientId":null,"account":null}';
}
location /api/ {
  default_type application/json;
  add_header Cache-Control "no-store" always;
  return 404 '{"error":"not_found"}';
}
EOF
  exec nginx -g 'daemon off;'
fi

DATA_DIR="${DATA_DIR:-/data}"
export DATA_DIR
mkdir -p "$DATA_DIR" || { echo "td: cannot create $DATA_DIR" >&2; exit 1; }
if ! awk -v d="$DATA_DIR" '$5 == d || (index(d, $5 "/") == 1 && $5 != "/") { found = 1 } END { exit !found }' /proc/self/mountinfo; then
  echo "td: warning: $DATA_DIR is not on a mounted volume. Progress is lost when the container is replaced." >&2
fi

run_as=""
if [ "$(id -u)" = 0 ]; then
  # The service runs unprivileged and owns its data. A bind-mounted host
  # directory usually starts out owned by root, so it is handed over here.
  chown td:td "$DATA_DIR" 2>/dev/null || true
  chmod u+rwx "$DATA_DIR" 2>/dev/null || true
  for f in "$DATA_DIR"/td.sqlite*; do
    if [ -e "$f" ]; then chown td:td "$f" 2>/dev/null || true; chmod u+rw "$f" 2>/dev/null || true; fi
  done
  run_as="setpriv --reuid=td --regid=td --clear-groups"
  if ! $run_as sh -c 'p="$1/.td-probe"; : > "$p" && rm -f "$p" && { [ ! -e "$1/td.sqlite" ] || [ -w "$1/td.sqlite" ]; }' _ "$DATA_DIR" 2>/dev/null; then
    # some mounts refuse a change of owner
    echo "td: warning: $DATA_DIR cannot be handed to the td user, so the progress service runs as root" >&2
    run_as=""
  fi
fi

cat > "$conf" <<'EOF'
location /api/ {
  proxy_pass http://127.0.0.1:3000;
  proxy_http_version 1.1;
  proxy_set_header Connection "";
  proxy_set_header Host $http_host;
  proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
  proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
  proxy_read_timeout 20s;
  proxy_hide_header Cache-Control;
  proxy_hide_header X-Content-Type-Options;
  add_header Cache-Control "no-store" always;
  add_header X-Content-Type-Options nosniff always;
  client_max_body_size 64k;
  gzip off;
  brotli off;
}
EOF

$run_as node --max-old-space-size=96 /app/server/main.mjs &
api=$!

# hold nginx back until the service listens, so no request meets a 502
i=0
until curl -fs -o /dev/null http://127.0.0.1:3000/api/health; do
  if ! kill -0 "$api" 2>/dev/null; then echo "td: the progress service did not start" >&2; exit 1; fi
  i=$((i + 1))
  if [ "$i" -gt 100 ]; then echo "td: the progress service is not answering" >&2; kill "$api"; exit 1; fi
  sleep 0.1
done

nginx -g 'daemon off;' &
web=$!

stop() {
  trap '' TERM INT
  kill -QUIT "$web" 2>/dev/null || true
  wait "$web" 2>/dev/null || true
  kill -TERM "$api" 2>/dev/null || true
  wait "$api" 2>/dev/null || true
}
trap 'stop; exit 0' TERM INT

# if either process ends, end the container so that it is restarted
while kill -0 "$api" 2>/dev/null && kill -0 "$web" 2>/dev/null; do
  sleep 1 &
  wait $! || true
done
echo "td: a process stopped unexpectedly" >&2
stop
exit 1
