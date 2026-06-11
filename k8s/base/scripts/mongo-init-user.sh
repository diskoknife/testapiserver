#!/bin/bash
# Runs once on first MongoDB initialisation (empty data dir). Creates the
# application user whose password the rotation CronJob will later rotate.
set -euo pipefail

mongosh --quiet \
  -u "$MONGO_INITDB_ROOT_USERNAME" \
  -p "$MONGO_INITDB_ROOT_PASSWORD" \
  --authenticationDatabase admin <<EOF
db.getSiblingDB('admin').createUser({
  user: "${APP_USERNAME}",
  pwd: "${APP_PASSWORD}",
  roles: [{ role: "readWrite", db: "newsproxy" }]
});
EOF
