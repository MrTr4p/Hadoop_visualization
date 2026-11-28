SET mapreduce.framework.name=local;
SET hive.query.results.cache.enabled=false;
SET hive.input.format=org.apache.hadoop.hive.ql.io.HiveInputFormat;

CREATE DATABASE IF NOT EXISTS movie_tv_stream;
USE movie_tv_stream;

-- Raw CSV files written to HDFS by the streaming consumer
CREATE EXTERNAL TABLE IF NOT EXISTS pageviews (article STRING, `timestamp` STRING, views STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES ('escapeChar' = '\u0000')
LOCATION 'hdfs://namenode:8020/movie_tv/stream/pageviews';

CREATE EXTERNAL TABLE IF NOT EXISTS edits (article STRING, day STRING, edit_time STRING, user_name STRING, bot STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES ('escapeChar' = '\u0000')
LOCATION 'hdfs://namenode:8020/movie_tv/stream/edits';

-- One row per article per day (views is a running counter, so take the max)
CREATE OR REPLACE VIEW daily_views AS
SELECT article, SUBSTR(`timestamp`, 1, 8) AS day, MAX(CAST(views AS BIGINT)) AS views
FROM pageviews
GROUP BY article, SUBSTR(`timestamp`, 1, 8);

-- Model input: daily views + number of edits that day
INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/model'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
SELECT v.article, v.day, v.views, COALESCE(e.edits, 0) AS edits
FROM daily_views v
LEFT JOIN (SELECT article, day, COUNT(*) AS edits FROM edits GROUP BY article, day) e
  ON v.article = e.article AND v.day = e.day
ORDER BY v.article, v.day;

-- Total views per article
INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/articles'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
SELECT article, SUM(views) AS total_views FROM daily_views GROUP BY article ORDER BY total_views DESC;

-- Total views per day
INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/days'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
SELECT day, SUM(views) AS total_views FROM daily_views GROUP BY day ORDER BY day;
