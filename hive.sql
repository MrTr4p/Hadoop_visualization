SET mapreduce.framework.name=local;
SET hive.query.results.cache.enabled=false;

CREATE DATABASE IF NOT EXISTS wikipedia;
USE wikipedia;

CREATE EXTERNAL TABLE IF NOT EXISTS pageviews (
    project STRING,
    article STRING,
    granularity STRING,
    `timestamp` STRING,
    access STRING,
    agent STRING,
    views BIGINT
)
STORED AS JSONFILE
LOCATION 'hdfs://namenode:8020/movie_tv/raw/pageviews';

SELECT COUNT(*) AS records FROM pageviews;

INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/model'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE
SELECT article, SUBSTR(`timestamp`, 1, 8) AS day, CAST(views AS STRING) AS views
FROM pageviews
ORDER BY article, day;

INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/articles'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE
SELECT article, CAST(SUM(views) AS STRING) AS total_views
FROM pageviews
GROUP BY article
ORDER BY CAST(total_views AS BIGINT) DESC;

INSERT OVERWRITE LOCAL DIRECTORY '/exports/hive/days'
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE
SELECT SUBSTR(`timestamp`, 1, 8) AS day, CAST(SUM(views) AS STRING) AS total_views
FROM pageviews
GROUP BY SUBSTR(`timestamp`, 1, 8)
ORDER BY day;
