SET mapreduce.framework.name=local;
SET hive.query.results.cache.enabled=false;
-- The combined input format includes the CSV header in local MapReduce jobs.
SET hive.input.format=org.apache.hadoop.hive.ql.io.HiveInputFormat;

CREATE DATABASE IF NOT EXISTS wikipedia;
USE wikipedia;

CREATE EXTERNAL TABLE IF NOT EXISTS pageviews_csv (
    project STRING,
    article STRING,
    granularity STRING,
    `timestamp` STRING,
    access STRING,
    agent STRING,
    views STRING
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
-- Python doubles quotes and preserves literal backslashes in CSV fields.
WITH SERDEPROPERTIES ('escapeChar' = '\u0000')
STORED AS TEXTFILE
LOCATION 'hdfs://namenode:8020/movie_tv/raw/pageviews_csv'
TBLPROPERTIES ('skip.header.line.count' = '1');

SELECT COUNT(*) AS records FROM pageviews_csv;

INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/model'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE
SELECT article, SUBSTR(`timestamp`, 1, 8) AS day, CAST(views AS BIGINT) AS views
FROM pageviews_csv
ORDER BY article, day;

INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/articles'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE
SELECT article, SUM(CAST(views AS BIGINT)) AS total_views
FROM pageviews_csv
GROUP BY article
ORDER BY total_views DESC;

INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/days'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE
SELECT SUBSTR(`timestamp`, 1, 8) AS day, SUM(CAST(views AS BIGINT)) AS total_views
FROM pageviews_csv
GROUP BY SUBSTR(`timestamp`, 1, 8)
ORDER BY day;
