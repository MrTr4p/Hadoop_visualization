import json
import os
import subprocess
import threading
import time
from pathlib import Path

import pandas as pd
from kafka import KafkaConsumer

import config

HIVE_COMMAND = [
    "docker", "compose", "exec", "-T", "hive",
    "beeline", "-u", "jdbc:hive2://localhost:10000", "-n", "hive", "--silent=true",
    "-f", "/hive/hive.sql",
]
HIVE_DONE = Path("data/hive/last_run")
hive_running = threading.Lock()

consumer = KafkaConsumer(
    "pageviews",
    "edits",
    bootstrap_servers=config.KAFKA_SERVER,
    group_id="hdfs-uploader",
    auto_offset_reset="earliest",
    enable_auto_commit=False,
)


def upload(folder, rows):
    if not rows:
        return

    timestamp = time.strftime("%Y%m%d-%H%M%S")
    file_name = f"{folder}-{timestamp}.csv"
    local_file = f"data/stream/{file_name}"

    data = pd.DataFrame(rows)
    data.to_csv(local_file, index=False, header=False)

    command = [
        "docker", "compose", "exec", "-T", "namenode",
        "hdfs", "dfs", "-put",
        f"/input/stream/{file_name}",
        f"/movie_tv/stream/{folder}/",
    ]
    subprocess.run(command, check=True)
    os.remove(local_file)


def run_hive():
    try:
        subprocess.run(HIVE_COMMAND, check=True)
        HIVE_DONE.touch()
        print("Hive exports refreshed", flush=True)
    except subprocess.CalledProcessError as error:
        print(f"Hive run failed: {error}", flush=True)
    finally:
        hive_running.release()


def refresh_hive():
    got_lock = hive_running.acquire(blocking=False)
    if got_lock:
        thread = threading.Thread(target=run_hive, daemon=True)
        thread.start()
    else:
        print("Hive is still running, skipping this refresh", flush=True)


pageviews = []
edits = []
last_upload = time.time()
refresh_hive()

while True:
    batch = consumer.poll(timeout_ms=1000)
    for messages in batch.values():
        for message in messages:
            row = json.loads(message.value)
            if message.topic == "pageviews":
                pageviews.append(row)
            else:
                edits.append(row)

    elapsed = time.time() - last_upload
    if elapsed > config.UPLOAD_EVERY_MINUTES * 60 or len(pageviews) > 100_000:
        upload("pageviews", pageviews)
        upload("edits", edits)
        consumer.commit()
        if pageviews or edits:
            refresh_hive()
        pageviews = []
        edits = []
        last_upload = time.time()
