
import json
import time
from datetime import datetime, timezone

import requests
from kafka import KafkaProducer

import config

producer = KafkaProducer(bootstrap_servers=config.KAFKA_SERVER)
articles = set(open("data/articles.txt", encoding="utf-8").read().splitlines())
stream_url = "https://stream.wikimedia.org/v2/stream/recentchange"

while True:
    try:
        response = requests.get(stream_url, stream=True, timeout=60,
                                headers={"User-Agent": "MovieTVInterest/1.0"})
        for line in response.iter_lines():
            if not line.startswith(b"data: "):
                continue
            event = json.loads(line[6:])

            title = event.get("title", "").replace(" ", "_")
            if event.get("wiki") != "enwiki" or title not in articles:
                continue

            edit_time = datetime.fromtimestamp(event["timestamp"], timezone.utc)
            edit = {
                "article": title,
                "day": edit_time.strftime("%Y%m%d"),
                "time": edit_time.strftime("%H:%M:%S"),
                "user": event.get("user", ""),
                "bot": event.get("bot", False),
            }
            producer.send("edits", json.dumps(edit).encode())
            producer.flush()
            print("Edit:", edit)
    except Exception as error:
        print("Connection lost:", error)
        time.sleep(10)
