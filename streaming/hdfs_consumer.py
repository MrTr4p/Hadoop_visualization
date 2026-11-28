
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
    file_name = f"{folder}-{time.strftime('%Y%m%d-%H%M%S')}.csv"
    pd.DataFrame(rows).to_csv(f"data/stream/{file_name}", index=False, header=False)
    subprocess.run(["docker", "compose", "exec", "-T", "namenode", "hdfs", "dfs", "-put",
                    f"/input/stream/{file_name}", f"/movie_tv/stream/{folder}/"], check=True)
    os.remove(f"data/stream/{file_name}")
    print("Uploaded", len(rows), "rows to HDFS:", folder)


pageviews = []
edits = []
last_upload = time.time()

while True:
    for messages in consumer.poll(timeout_ms=1000).values():
        for message in messages:
            row = json.loads(message.value)
            if message.topic == "pageviews":
                pageviews.append(row)
            else:
                edits.append(row)

    if time.time() - last_upload > config.UPLOAD_EVERY_MINUTES * 60 or len(pageviews) > 100_000:
        upload("pageviews", pageviews)
        upload("edits", edits)
        consumer.commit()
        pageviews = []
        edits = []
        last_upload = time.time()
