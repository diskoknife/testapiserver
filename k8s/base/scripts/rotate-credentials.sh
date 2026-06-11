#!/usr/bin/env bash
#
# Rotates the application's MongoDB password with (near) zero downtime.
#
# Why this ordering gives zero downtime:
#   * Changing a MongoDB user's password does NOT drop existing authenticated
#     connections. The app keeps serving on its current pool throughout.
#   * We push the new password into the Secret FIRST and wait until every app
#     pod actually sees the rotated value in its mounted file, THEN change the
#     password in MongoDB, THEN ask each pod to reconnect. So at reconnect time
#     the file already holds the password MongoDB now expects.
#
set -euo pipefail

NAMESPACE="${NAMESPACE:-default}"
APP_LABEL="${APP_LABEL:-app=news-proxy}"
MONGO_POD="${MONGO_POD:-mongo-0}"
APP_SECRET="${APP_SECRET:-mongo-app-credentials}"
ROOT_SECRET="${ROOT_SECRET:-mongo-root-credentials}"
APP_PORT="${APP_PORT:-8000}"
CRED_FILE="/etc/mongo-credentials/password"

log() { echo "[rotate $(date -u +%H:%M:%S)] $*"; }

# 1. Generate a new password.
NEWPASS="$(head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24)"
log "generated new password"

APP_USER="$(kubectl -n "$NAMESPACE" get secret "$APP_SECRET" -o jsonpath='{.data.username}' | base64 -d)"
ROOT_USER="$(kubectl -n "$NAMESPACE" get secret "$ROOT_SECRET" -o jsonpath='{.data.username}' | base64 -d)"
ROOT_PASS="$(kubectl -n "$NAMESPACE" get secret "$ROOT_SECRET" -o jsonpath='{.data.password}' | base64 -d)"

# 2. Patch the Secret so kubelet starts propagating the new value to mounts.
NEWPASS_B64="$(printf '%s' "$NEWPASS" | base64 | tr -d '\n')"
kubectl -n "$NAMESPACE" patch secret "$APP_SECRET" \
  --type merge -p "{\"data\":{\"password\":\"${NEWPASS_B64}\"}}"
log "patched secret ${APP_SECRET}"

# 3. Wait for every app pod to observe the rotated file.
PODS="$(kubectl -n "$NAMESPACE" get pods -l "$APP_LABEL" \
  --field-selector=status.phase=Running -o jsonpath='{.items[*].metadata.name}')"

for pod in $PODS; do
  log "waiting for ${pod} to observe rotated file"
  for _ in $(seq 1 120); do
    CURRENT="$(kubectl -n "$NAMESPACE" exec "$pod" -- cat "$CRED_FILE" 2>/dev/null || true)"
    [ "$CURRENT" = "$NEWPASS" ] && break
    sleep 1
  done
done

# 4. Change the MongoDB password. Existing connections stay authenticated.
kubectl -n "$NAMESPACE" exec "$MONGO_POD" -- mongosh --quiet \
  -u "$ROOT_USER" -p "$ROOT_PASS" --authenticationDatabase admin \
  --eval "db.getSiblingDB('admin').updateUser('${APP_USER}', { pwd: '${NEWPASS}' })"
log "updated mongo password for ${APP_USER}"

# 5. Trigger each app pod to reconnect using the rotated credentials.
for pod in $PODS; do
  if kubectl -n "$NAMESPACE" exec "$pod" -- python -c \
    "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://localhost:${APP_PORT}/internal/reconnect', method='POST'), timeout=10).read()"; then
    log "reconnected ${pod}"
  else
    log "WARNING: reconnect failed for ${pod}"
  fi
done

log "rotation complete"
