#!/usr/bin/env bash
# Try comments by hand: the built sample behind nginx (Docker) and the comments service, on this machine only.
#   dev/comments-try.sh [port] [data dir]   (default 8790; the service takes port+1)
# Prints three invite links (member, admin, guest). Ctrl-C stops everything. Without a data dir the data goes to a new
# temporary directory; pass that directory back to start again with the same sessions and comments. Each start
# re-anchors the threads to the current build's dist/comment-anchors.json first.
set -euo pipefail
cd "$(dirname "$0")/.."
WEB="${1:-8790}"; SVC=$((WEB + 1))
[ -f dist/schemes/kitchen-layout/index.html ] || { echo 'build the sample first: pnpm run build:sample' >&2; exit 1; }
[ -d comments/node_modules ] || pnpm --dir comments install --frozen-lockfile
pnpm --dir comments run -s build:client >/dev/null
DATA="${2:-$(mktemp -d)}"; mkdir -p "$DATA"
[ -s "$DATA/secret" ] || (umask 077; head -c 48 /dev/urandom | base64 > "$DATA/secret")
export BOOKLIGHT_AUTH_SECRET="$(cat "$DATA/secret")" BOOKLIGHT_AUTH_DB="$DATA/auth.db" \
       BOOKLIGHT_COMMENTS_DB="$DATA/comments.db" BOOKLIGHT_AUTH_LISTEN="127.0.0.1:$SVC" \
       BOOKLIGHT_AUTH_ORIGIN="http://127.0.0.1:$WEB" BOOKLIGHT_AUTH_INSECURE=1 \
       BOOKLIGHT_COMMENTS_ANCHORS="$PWD/dist/comment-anchors.json"   # threads follow the build (comments-changing-pages.md)
sed "s/127.0.0.1:4390/127.0.0.1:$SVC/g" auth/nginx-book.conf.example > "$DATA/snippet.conf"
printf 'events {}\nhttp {\n include /etc/nginx/mime.types;\n server {\n  listen 127.0.0.1:%s;\n  include /etc/nginx/snippet.conf;\n }\n}\n' "$WEB" > "$DATA/nginx.conf"
NAME="booklight-comments-try-$WEB"
node comments/src/main.ts & SVC_PID=$!
docker run -d --rm --name "$NAME" --network host -v "$DATA/nginx.conf:/etc/nginx/nginx.conf:ro" \
  -v "$DATA/snippet.conf:/etc/nginx/snippet.conf:ro" -v "$PWD/dist:/srv/booklight/dist:ro" nginx:alpine >/dev/null
trap 'docker rm -f "$NAME" >/dev/null 2>&1; kill "$SVC_PID" 2>/dev/null; wait "$SVC_PID" 2>/dev/null; echo; echo "data kept in $DATA (start again: bash dev/comments-try.sh $WEB $DATA)"' EXIT
sleep 1
PAGE='%2Fbook%2Fschemes%2Fkitchen-layout%2F'
echo "member Anna:  $(node auth/src/cli.ts invite --name Anna)&next=$PAGE"
echo "admin Boss:   $(node auth/src/cli.ts invite --name Boss --role admin)&next=$PAGE"
echo "guest link:   $(node auth/src/cli.ts invite --guest)&next=$PAGE"
echo "export:       BOOKLIGHT_COMMENTS_DB=$DATA/comments.db node comments/src/cli.ts export"
echo "Ctrl-C to stop."
wait "$SVC_PID"
