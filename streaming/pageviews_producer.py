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
session = requests.Session()
session.headers["User-Agent"] = "MovieTVInterest/1.0"
last_day_file = "data/last_day.txt"

with open("data/articles.txt", encoding="utf-8") as file:
    articles = file.read().splitlines()


def download_views(article, start, end):
    title = quote(article, safe="")
    url = f"{api_url}/{title}/daily/{start}/{end}"

    while True:
        try:
            response = session.get(url, timeout=30)
            if response.status_code == 404:
                return []

            response.raise_for_status()
            data = response.json()
            return data["items"]
        except requests.RequestException:
            time.sleep(60)


while True:
    if os.path.exists(last_day_file):
        with open(last_day_file) as file:
            last_day = date.fromisoformat(file.read().strip())
        start = last_day - timedelta(days=3)
    else:
        start = date.fromisoformat(config.START_DATE)
    end = date.today() - timedelta(days=1)

    start = start.strftime("%Y%m%d")
    end = end.strftime("%Y%m%d")

    for article in articles:
        items = download_views(article, start, end)
        for item in items:
            row = {
                "article": item["article"],
                "timestamp": item["timestamp"],
                "views": item["views"],
            }
            message = json.dumps(row).encode()
            producer.send("pageviews", message)

    producer.flush()

    with open(last_day_file, "w") as file:
        file.write(end)

    time.sleep(config.COLLECT_EVERY_HOURS * 60 * 60)
