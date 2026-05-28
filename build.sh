#!/usr/bin/env bash
# Build the wled_alert Splunk app tarball.
#
# Reads the version from wled_alert/default/app.conf so a single source of
# truth survives. The staging copy of app.conf is patched with a monotonic
# epoch build number so Splunk's appserver invalidates its static-asset
# cache on every reinstall — source app.conf is left untouched so the
# working tree stays clean.

set -euo pipefail
cd "$(dirname "$0")"

APP=wled_alert
VERSION=$(grep "^version" "${APP}/default/app.conf" | head -1 | awk -F'= ' '{print $2}' | tr -d ' \r\n')
BUILD=$(date +%s)

echo "→ Building ${APP} v${VERSION}"

mkdir -p dist
TARBALL="dist/${APP}-${VERSION}.tar.gz"
STAGE=$(mktemp -d)
trap 'rm -rf "${STAGE}"' EXIT

mkdir -p "${STAGE}/${APP}"

# Splunk-Cloud-prohibited files: anything starting with `.`, dev artefacts,
# editor scratch.
RSYNC_EXCLUDES=(--exclude='.*' --exclude='__pycache__' --exclude='*.pyc'
                --exclude='node_modules' --exclude='*.swp' --exclude='*.swo'
                --exclude='local')

rsync -a "${RSYNC_EXCLUDES[@]}" "${APP}/" "${STAGE}/${APP}/" 2>/dev/null || true

# Patch the staging copy of app.conf — never touch the source.
if [[ "$(uname)" == "Darwin" ]]; then
  sed -i '' -E "s/^(build = ).*/\1${BUILD}/g" "${STAGE}/${APP}/default/app.conf"
else
  sed -i -E "s/^(build = ).*/\1${BUILD}/g" "${STAGE}/${APP}/default/app.conf"
fi
echo "→ Patched staging app.conf: version=${VERSION} build=${BUILD}"

if [[ "$(uname)" == "Darwin" ]]; then
  COPYFILE_DISABLE=1 tar -czf "${TARBALL}" -C "${STAGE}" "${APP}"
else
  tar -czf "${TARBALL}" -C "${STAGE}" "${APP}"
fi

echo "✓ Built ${TARBALL} ($(du -h "${TARBALL}" | awk '{print $1}'))"
echo "→ Install in Splunk: Apps → Manage Apps → Install app from file"
