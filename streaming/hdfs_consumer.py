import json
import os
import subprocess
import time

import pandas as pd
from kafka import KafkaConsumer

import config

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


pageviews = []
edits = []
last_upload = time.time()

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
        pageviews = []
        edits = []
        last_upload = time.time()
