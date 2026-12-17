#!/bin/bash
# Build the SRE workspace OCI image via buildah and load it into msb (usage: <auto|always> [tag] [src] [state]).
set -euo pipefail

MODE="${1:-auto}"
TAG="${2:-sre/workspace:1}"
SRC="${3:-/var/lib/sre/images/workspace/src}"
STATE="${4:-/var/lib/sre/images/workspace}"
SANDBOX_USER="${SANDBOX_USER:-sre}"
MSB="${MSB:-/opt/microsandbox/bin/msb}"
MSB_LIBKRUNFW="${MSB_LIBKRUNFW:-/opt/microsandbox/lib/libkrunfw-linux-x86_64.so}"
KEY_FILE="${STATE}/.key"
TAR="${STATE}/workspace.tar"
LOCK_FILE="${STATE}/.build.lock"

say() { printf 'sre-image-build: %s\n' "$*" >&2; }

[ "$MODE" = auto ] || [ "$MODE" = always ] || { say "usage: sre-image-build <auto|always> [tag] [src] [state]"; exit 2; }

mkdir -p "$STATE"
exec 9>"$LOCK_FILE"
flock 9
trap 'rm -f "$TAR"' EXIT

MSB_HOME="$(getent passwd "$SANDBOX_USER" | cut -d: -f6)/.microsandbox"
MATERIALIZE="layered"
[ "$(stat -f -c %T "$MSB_HOME" 2>/dev/null || true)" = "xfs" ] && MATERIALIZE="flat"
key="$(cd "$SRC" && { sha256sum Dockerfile verify-tools.sh; printf 'MATERIALIZE=%s\n' "$MATERIALIZE"; } | sha256sum | awk '{print $1}')"

image_loaded() {
  sudo -u "$SANDBOX_USER" -H env MSB_LIBKRUNFW_PATH="$MSB_LIBKRUNFW" \
    "$MSB" image inspect "$TAG" >/dev/null 2>&1
}

loaded_key=""
[ -r "$KEY_FILE" ] && loaded_key="$(<"$KEY_FILE")"

if [ "$MODE" = auto ] && [ "$loaded_key" = "$key" ] && image_loaded; then
  say "inputs unchanged (${key:0:12}); reusing the loaded image"
  exit 0
fi

say "building $TAG (inputs ${key:0:12})"
cd "$SRC"
build_args=()
[ "$MODE" = always ] && build_args+=(--pull=newer --no-cache)
buildah bud --network host --format oci "${build_args[@]}" -t "$TAG" . >&2
rm -f "$TAR"
buildah push "$TAG" "oci-archive:${TAR}" >/dev/null
chmod 0644 "$TAR"

say "loading into microsandbox ($MATERIALIZE)"
sudo -u "$SANDBOX_USER" -H env MSB_LIBKRUNFW_PATH="$MSB_LIBKRUNFW" "$MSB" image prune --yes >/dev/null 2>&1 || true
sudo -u "$SANDBOX_USER" -H env MSB_LIBKRUNFW_PATH="$MSB_LIBKRUNFW" "$MSB" image load -i "$TAR" -t "$TAG" --materialize "$MATERIALIZE" >&2

inspect_out="$(sudo -u "$SANDBOX_USER" -H env MSB_LIBKRUNFW_PATH="$MSB_LIBKRUNFW" "$MSB" image inspect "$TAG" 2>/dev/null || true)"
digest="$(printf '%s\n' "$inspect_out" | awk '$1 == "Digest:" { d = $2 } END { print d }')"
[ -n "$digest" ] || { say "loaded, but msb reports no digest"; exit 3; }

printf '%s\n' "$key" > "$KEY_FILE"
rm -f "$TAR"
buildah rmi --prune >/dev/null 2>&1 || true
say "$TAG ready (${digest})"
