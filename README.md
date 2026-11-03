# Data extraction to HDFS

This project downloads daily Wikipedia pageviews, saves them to HDFS, and trains
a basic prediction model. Python downloads the data; terminal commands upload it
to HDFS. Hive queries the HDFS data and exports CSV results. Separate notebooks
use those results for the Seaborn charts and the prediction model.

The flow is: **extraction → HDFS → Hive → CSV → Pandas → Seaborn and the model**.

## Dataset

The active dataset contains **4,169,115 daily observations for 2,000 movie and TV
articles**, from **2021-01-01 to 2026-10-30**. One row is one article's pageviews
on one day. Together the rows represent **1,916,742,611 pageviews**.
The JSONL file is **703 MB** (about 671 MiB).

These are real Wikipedia observations recovered from the project's earlier full
collection. The previously verified daily export was converted back into the
JSONL layout used here, preserving each article, date, and view count. Duplicate
article/date rows were checked during restoration. No rows were generated or
repeated to increase the size. The 70-row test sample is no longer used.

HDFS stores the full observation dataset. Hive reads all of it and produces
smaller totals for the charts, plus the full article/date data for the model.
The Docker setup uses one DataNode on this computer for learning HDFS and Hive.

## Files

- `data_collection.py`: downloads the data, with the HDFS upload commands in comments.
- `model.ipynb`: reads the Hive model data, trains the model, and shows its scores.
- `visualization.ipynb`: reads the Hive exports for EDA and charts.
- `hive.sql`: defines one external table and exports the results as CSV.
- `data/articles.txt`: Wikipedia article names, one per line.
- `compose.yaml`: starts the HDFS NameNode, DataNode, and Hive.
- `hadoop.env`: HDFS settings.

The short `storage-init` service sets permissions on the Docker storage volumes.

## Run

Python 3 and Docker Compose are required. Run these commands from this folder:

```bash
docker compose up -d --wait
docker compose exec -T namenode hdfs dfs -mkdir -p /movie_tv/raw/pageviews
docker compose exec -T namenode hdfs dfs -put -f /input/pageviews.jsonl /movie_tv/raw/pageviews
docker compose exec -T hive beeline -u jdbc:hive2://localhost:10000 -n hive -f /hive.sql
```

The restored local dataset is already available at `data/pageviews.jsonl` in this
workspace. The data files are ignored by Git. To download a fresh dataset, run
`python3 data_collection.py` before uploading to HDFS. This replaces the local
file and makes requests for all 2,000 articles, so a full download takes time.

The script defaults to the full date range and all articles. Change `start_date`,
`end_date`, and `article_limit` at the top of `data_collection.py` to choose a
different range or number of articles. `article_limit = None` means all articles.

Edit `data/articles.txt` to choose which articles to download. The included names
were selected from Wikidata. The script saves the records returned by the Wikimedia
Pageviews API, without adding extra fields. Counts represent human-classified
English Wikipedia article visits. Missing dates are not filled with zeros.

The local file is `data/pageviews.jsonl`. The HDFS file is
`/movie_tv/raw/pageviews/pageviews.jsonl`. The Python script replaces the local file; the
upload command replaces the HDFS file. Articles without data for the requested
dates are skipped.

Check the uploaded file:

```bash
docker compose exec namenode hdfs dfs -ls /movie_tv/raw/pageviews/pageviews.jsonl
```

The HDFS web interface is at http://localhost:9870.

Stop the containers with `docker compose stop`. Docker volumes keep HDFS data.

## Hive

HDFS stores the JSONL file. The external table `wikipedia.pageviews` tells Hive
the column names and the HDFS folder to read. Hive 4 can read this file directly
with `STORED AS JSONFILE`; no file conversion is needed.

After downloading and uploading the data, run the SQL file:

```bash
docker compose exec -T hive beeline -u jdbc:hive2://localhost:10000 -n hive -f /hive.sql
```

It creates the table if needed, counts the records, and writes three CSV exports:

| File | Contents |
| --- | --- |
| `data/hive/model/000000_0` | Article, observation date, and daily views for the model |
| `data/hive/articles/000000_0` | Total views per article for the bar chart |
| `data/hive/days/000000_0` | Total views per day for the line chart |

Hive names each result file `000000_0`; these files contain CSV rows without a
header. The notebooks supply the column names when reading them with Pandas.
The CSV format preserves article names containing commas or quotation marks.

The Hive container shares the project's `data` folder through `/exports`, so
the exports appear locally without a copy command. Replacing the uploaded JSONL
file changes what the table reads; rerun `hive.sql` to refresh the CSV files.
The HDFS folder contains only this dataset so older downloads are not counted.

The queries run locally inside the Hive container, so exports of the full dataset
can take several minutes. Hive's metadata is kept in a Docker volume. The web interface is at
http://localhost:10002.

To write your own queries, connect interactively:

```bash
docker compose exec hive beeline -u jdbc:hive2://localhost:10000 -n hive
```

Then try:

```sql
USE wikipedia;
SELECT article, views FROM pageviews LIMIT 10;
```

[Hive query exports](https://hive.apache.org/docs/latest/language/languagemanual-dml/),
[JSON table syntax](https://hive.apache.org/docs/latest/language/languagemanual-ddl/),
and [local execution](https://hive.apache.org/development/gettingstarted-latest/)
are described in the Apache Hive documentation.

## EDA and charts

Run `hive.sql`, then open [visualization.ipynb](visualization.ipynb) and run all
16 code-only cells. It reads the three existing Hive exports and runs
independently of the model notebook. It includes:

- Top articles and total daily pageviews.
- Dataset size, date range, summary statistics, missing values, and duplicates.
- Missing dates inside each article's first-to-last observed date range.
- A histogram of all daily view counts, using `views + 1` on a log scale so
  zero-view rows are included and large values remain visible.
- Average pageviews per observed article-day for each weekday.
- The ten highest article/day counts and the history of the article with the
  highest single-day count. Gaps in this line remain missing, not zero.
- Correlation between today's and tomorrow's views, using consecutive dates
  within the same article, plus a plot of 10,000 randomly sampled pairs.

The summary statistics, histogram, and correlation use all eligible rows. Only
the scatter plot is sampled, with a fixed seed so it is repeatable. Gaps are
reported without filling them or assuming dates before an article's first
observation are missing. Weekday averages describe the available observations;
correlation across articles does not measure prediction accuracy.

## Simple model

The model predicts tomorrow's pageviews using today's views, views from 1, 2,
and 7 days ago, the 7-day average ending today, tomorrow's weekday, and
article identity. It uses linear regression with scaled numeric features and one-hot
encoded categories. Both transformations are fitted only on training data.

Missing calendar days remain missing. Rows without the required history or a
next-day label are excluded. The earliest 80% of target dates are used for
training and the remaining dates for testing. This evaluates daily predictions:
each prediction uses observations available through that day, including recent
observations during the test period.

Open [model.ipynb](model.ipynb), select the `Python (Movie TV Interest)` kernel
or the project's `.venv` environment. Run `hive.sql` first, then run all notebook
cells in order. It reads only the Hive model-data export. Seaborn charts are in
`visualization.ipynb`.

The final cell shows MAE in pageviews (lower is better) and R² (1 is perfect,
0 matches predicting the test-set average). R² is not a percentage of correct
predictions. Scores are calculated from the current Hive export.

If those packages need installing:

```bash
uv pip install --python .venv/bin/python pandas scikit-learn matplotlib seaborn ipykernel
```
