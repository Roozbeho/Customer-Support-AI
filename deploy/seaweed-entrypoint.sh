#!/bin/sh
set -eu
# Compose injects only synthetic alphanumeric credentials.
for credential in "$STORAGE_BUCKET" "$STORAGE_ADMIN_SECRET" "$STORAGE_UPLOAD_SECRET" "$STORAGE_READ_SECRET" "$STORAGE_MAINT_SECRET"; do
    case "$credential" in
        ''|*[!a-zA-Z0-9-]*) exit 2 ;;
    esac
done
umask 077
cat >/tmp/identities.json <<JSON
{"identities":[
{"name":"bootstrap","credentials":[{"accessKey":"bootstrap","secretKey":"$STORAGE_ADMIN_SECRET"}],"actions":["Admin"]},
{"name":"upload","credentials":[{"accessKey":"upload","secretKey":"$STORAGE_UPLOAD_SECRET"}],"actions":["Write:$STORAGE_BUCKET/calls/*","Read:$STORAGE_BUCKET/calls/*"]},
{"name":"reader","credentials":[{"accessKey":"reader","secretKey":"$STORAGE_READ_SECRET"}],"actions":["Read:$STORAGE_BUCKET/calls/*"]},
{"name":"maintenance","credentials":[{"accessKey":"maintenance","secretKey":"$STORAGE_MAINT_SECRET"}],"actions":["Read:$STORAGE_BUCKET/calls/*","Write:$STORAGE_BUCKET/calls/*","List:$STORAGE_BUCKET","ListBucketMultipartUploads:$STORAGE_BUCKET"]}
]}
JSON
exec weed server -dir=/data -ip=seaweedfs -ip.bind=0.0.0.0 -master.volumeSizeLimitMB=128 \
    -volume.max=16 -filer -filer.exposeDirectoryData=false -s3 -s3.iam=false \
    -s3.port.iceberg=0 -s3.port.lance=0 -s3.autoCreateBucket=false -s3.config=/tmp/identities.json
