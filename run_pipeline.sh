#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"
mkdir -p logs
docker compose up -d --wait

trap 'kill $(jobs -p) 2>/dev/null || true' EXIT

for worker in pageviews_producer edits_producer hdfs_consumer; do
    module="streaming.$worker"
    .venv/bin/python -u -m "$module" >> "logs/$module.log" 2>&1 &
done

echo "Pipeline running. Follow it with: tail -f logs/*.log"
wait
