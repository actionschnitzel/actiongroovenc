#!/bin/sh
set -eu

root="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
export ACTIONGROOVENC_BUNDLE_ROOT="$root/usr"
export PYTHONPATH="$root/python${PYTHONPATH:+:$PYTHONPATH}"
export GSETTINGS_SCHEMA_DIR="$root/usr/share/glib-2.0/schemas"
export XDG_DATA_DIRS="$root/usr/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"

exec python3 "$root/usr/bin/actiongroovenc" "$@"
