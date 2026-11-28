#!/bin/sh
set -eu
case "$STORAGE_BUCKET" in
    ''|*[!a-z0-9-]*) exit 2 ;;
esac
printf 'fs.configure -locationPrefix=/buckets/%s/ -fsync=true -volumeGrowthCount=1 -apply\n' "$STORAGE_BUCKET" \
    | weed shell -master=seaweedfs:9333 -filer=seaweedfs:8888 >/tmp/fs-config-apply
printf 'fs.configure\n' | weed shell -master=seaweedfs:9333 -filer=seaweedfs:8888 >/tmp/fs-config-check
awk -v prefix="/buckets/$STORAGE_BUCKET/" '
/"locationPrefix"/ { bucket = index($0, "\"" prefix "\"") > 0 }
bucket && /"fsync":[[:space:]]*true/ { synced = 1 }
END { exit !synced }
' /tmp/fs-config-check
echo "SeaweedFS bucket write synchronization verified."
