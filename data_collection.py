import json
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

start_date = "2021-01-01"
end_date = "2026-10-30"
article_limit = None

with open("data/articles.txt", encoding="utf-8") as file:
    articles = file.read().splitlines()
start = start_date.replace("-", "") + "00"
end = end_date.replace("-", "") + "00"

with open("data/pageviews.jsonl", "w", encoding="utf-8") as output:
    for article in articles[:article_limit]:
        title = quote(article, safe="")
        url = (
            "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
            f"en.wikipedia.org/all-access/user/{title}/daily/{start}/{end}"
        )
        request = Request(url, headers={"User-Agent": "MovieTVInterest/1.0"})
        try:
            with urlopen(request, timeout=45) as res:
                data = json.load(res)
        except HTTPError as error:
            if error.code != 404:
                raise
            continue

        for item in data["items"]:
            output.write(json.dumps(item, ensure_ascii=False) + "\n")
