#!/usr/bin/env bash
# Rebuild the prebuilt iOS catalog ZIP that /api/ios/public/catalog/latest.zip serves.
# The export endpoint builds on the fly when the cache is absent; we persist that result.
set -euo pipefail
DEST=/home/claudeg/portal/public/ios_catalog_v2_latest.zip
TMP=$(mktemp /tmp/ios_catalog.XXXXXX.zip)
trap 'rm -f "$TMP"' EXIT
# The endpoint short-circuits to the existing cache, so a rebuild must clear it
# first — otherwise this just downloads the stale zip and writes it straight back.
STASH=""
if [ -f "$DEST" ]; then
    STASH=$(mktemp /tmp/ios_catalog_prev.XXXXXX.zip)
    mv "$DEST" "$STASH"
fi
if ! curl -sf --max-time 600 -o "$TMP" http://127.0.0.1:8899/api/ios/catalog/export/zip/v2; then
    [ -n "$STASH" ] && mv "$STASH" "$DEST"   # restore the previous cache on failure
    echo "$(date -Is) FAILED: export request failed" >&2
    exit 1
fi
# only publish a non-empty, valid zip
if [ -s "$TMP" ] && unzip -tq "$TMP" >/dev/null 2>&1; then
    mv "$TMP" "$DEST"
    [ -n "$STASH" ] && rm -f "$STASH"
    echo "$(date -Is) rebuilt $(stat -c%s "$DEST") bytes, $(unzip -l "$DEST" | tail -1 | awk '{print $2}') files"
else
    [ -n "$STASH" ] && mv "$STASH" "$DEST"   # restore the previous cache on failure
    echo "$(date -Is) FAILED: invalid or empty zip" >&2
    exit 1
fi
