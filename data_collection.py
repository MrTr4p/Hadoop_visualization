import csv
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

start_date = "2021-01-01"
end_date = "2026-10-30"
article_limit = None

api_url = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "en.wikipedia.org/all-access/user"
)
fieldnames = ("project", "article", "granularity", "timestamp", "access", "agent", "views")


def fetch_pageviews(articles, start, end):
    for article in articles:
        title = quote(article, safe="")
        request = Request(
            f"{api_url}/{title}/daily/{start}/{end}",
            headers={"User-Agent": "MovieTVInterest/1.0"},
        )
        try:
            with urlopen(request, timeout=45) as response:
                items = json.load(response)["items"]
        except HTTPError as error:
            if error.code == 404:
                continue
            raise
        yield from items


articles = Path("data/articles.txt").read_text(encoding="utf-8").splitlines()
start = start_date.replace("-", "") + "00"
end = end_date.replace("-", "") + "00"

with open("data/pageviews.csv", "w", encoding="utf-8", newline="") as output:
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(fetch_pageviews(articles[:article_limit], start, end))
