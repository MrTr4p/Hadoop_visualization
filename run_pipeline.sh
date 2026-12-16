#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"
mkdir -p logs data/stream
docker compose up -d --wait
docker compose exec -T namenode hdfs dfs -mkdir -p /movie_tv/stream/pageviews /movie_tv/stream/edits

trap 'kill $(jobs -p) 2>/dev/null || true' EXIT

for worker in pageviews_producer edits_producer hdfs_consumer; do
    module="streaming.$worker"
    .venv/bin/python -u -m "$module" >> "logs/$module.log" 2>&1 &
done

echo "Starting dashboard on http://localhost:5000. Follow the other workers with: tail -f logs/*.log"
.venv/bin/python -u -m visualization.dashboard
