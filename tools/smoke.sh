#!/bin/sh
# Checks that a built image serves the game with and without sign-in.
# usage: sh tools/smoke.sh IMAGE
set -eu
image="${1:-td:ci}"
name="td-smoke-$$"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; docker volume rm "$name" >/dev/null 2>&1 || true' EXIT

start() {
  docker run -d --name "$name" -p 127.0.0.1::80 "$@" "$image" >/dev/null
  url="http://$(docker port "$name" 80 | head -n 1)"
  i=0
  until curl -fs -o /dev/null "$url/healthz"; do
    i=$((i + 1))
    if [ "$i" -gt 50 ]; then docker logs "$name"; echo "image did not start"; exit 1; fi
    sleep 0.2
  done
}
stop() {
  docker stop -t 8 "$name" >/dev/null
  code=$(docker inspect -f '{{.State.ExitCode}}' "$name")
  if [ "$code" != 0 ]; then docker logs "$name"; echo "exit code $code"; exit 1; fi
  docker rm "$name" >/dev/null
}
expect() { # expect WHAT PATTERN
  if ! printf '%s' "$1" | grep -q "$2"; then docker logs "$name"; echo "expected $2 in: $1"; exit 1; fi
}
post() { curl -s -o /dev/null -w '%{http_code}' -H 'content-type: application/json' -d "$2" "$url$1"; }

start
expect "$(curl -fsS "$url/")" "<canvas"
expect "$(curl -fsS "$url/api/session")" '"clientId":null'
expect "$(curl -fsS "$url/privacy")" "<h1>Privacy</h1>"
expect "$(curl -fsS "$url/terms")" "<h1>Terms</h1>"
expect "$(curl -s -o /dev/null -w '%{http_code}' "$url/assets/missing.ogg")" 404
expect "$(curl -fsS -o /dev/null -w '%{content_type}' "$url/assets/v3/foes/goblin.glb")" "model/gltf-binary"
expect "$(curl -fsS -D - -o /dev/null "$url/api/session")" "no-store"
expect "$(post /api/sync '{}')" 404
stop

start -e GOOGLE_CLIENT_ID=smoke.apps.googleusercontent.com -v "$name:/data"
expect "$(curl -fsS "$url/")" "<canvas"
expect "$(curl -fsS "$url/api/session")" '"clientId":"smoke.apps.googleusercontent.com"'
expect "$(curl -fsS -D - -o /dev/null "$url/api/session")" "no-store"
expect "$(post /api/sync '{}')" 401
expect "$(post /api/auth/google '{"credential":"nope"}')" 401
docker exec "$name" test -s /data/td.sqlite
stop

# an empty directory owned by root, as a bind mount from the host starts out
docker volume create "$name" >/dev/null
docker run --rm -v "$name:/mnt" "$image" sh -c 'chown 0:0 /mnt && chmod 700 /mnt'
start -e GOOGLE_CLIENT_ID=smoke.apps.googleusercontent.com -v "$name:/data"
expect "$(curl -fsS "$url/api/health")" '"ok":true'
docker exec "$name" test -s /data/td.sqlite
stop
# and again over the database it left, handed back to root
docker run --rm -v "$name:/mnt" "$image" sh -c 'chown -R 0:0 /mnt && chmod 600 /mnt/td.sqlite'
start -e GOOGLE_CLIENT_ID=smoke.apps.googleusercontent.com -v "$name:/data"
expect "$(curl -fsS "$url/api/health")" '"ok":true'
expect "$(docker exec "$name" stat -c %u /data/td.sqlite)" 10001
stop
echo "image ok"
