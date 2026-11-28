
import json
import os
import time
from datetime import date, timedelta
from urllib.parse import quote

import requests
from kafka import KafkaProducer

import config

api_url = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user"
producer = KafkaProducer(bootstrap_servers=config.KAFKA_SERVER)
articles = open("data/articles.txt", encoding="utf-8").read().splitlines()
last_day_file = "data/last_day.txt"

while True:
    if os.path.exists(last_day_file):
        last_day = date.fromisoformat(open(last_day_file).read())
        start = last_day - timedelta(days=3)
    else:
        start = date.fromisoformat(config.START_DATE)
    end = date.today() - timedelta(days=1)

    start = start.strftime("%Y%m%d")
    end = end.strftime("%Y%m%d")

    print("Downloading", start, "to", end)
    for article in articles:
        title = quote(article, safe="")
        url = f"{api_url}/{title}/daily/{start}/{end}"
        response = requests.get(url, headers={"User-Agent": "MovieTVInterest/1.0"})
        if response.status_code == 404:
            continue
        for item in response.json()["items"]:
            row = {"article": item["article"], "timestamp": item["timestamp"], "views": item["views"]}
            producer.send("pageviews", json.dumps(row).encode())
    producer.flush()

    open(last_day_file, "w").write(end)
    print("Done. Next download in", config.COLLECT_EVERY_HOURS, "hours")
    time.sleep(config.COLLECT_EVERY_HOURS * 60 * 60)
