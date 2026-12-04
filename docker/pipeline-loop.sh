#!/bin/sh
# Run the full pipeline now and then every UPDATE_INTERVAL_HOURS (default 24).
# Each run is cheap when nothing changed upstream: the CSV is only downloaded when
# its CKAN timestamp changes and the Sala is only scraped for a new cutoff.
set -u
interval_h="${UPDATE_INTERVAL_HOURS:-24}"

while true; do
    echo "[$(date -u +%FT%TZ)] pipeline run starting"
    if python -m pipeline.run; then
        echo "[$(date -u +%FT%TZ)] pipeline run ok"
    else
        echo "[$(date -u +%FT%TZ)] pipeline run finished with failures (see above)"
    fi
    echo "next run in ${interval_h}h"
    sleep $((interval_h * 3600))
done
