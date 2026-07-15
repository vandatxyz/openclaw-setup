#!/bin/sh
MITM_DIR=/var/lib/docker/volumes/9router_custom_9router-data/_data/logs/mitm
if [ -d "$MITM_DIR" ]; then
  DELETED=$(find "$MITM_DIR" -type f -mmin +180 -delete -print 2>/dev/null | wc -l)
  echo "Deleted $DELETED old MITM log files (>3h)"
else
  echo "MITM log dir not found, skipping"
fi
