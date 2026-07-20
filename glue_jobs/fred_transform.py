import sys
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType

args = getResolvedOptions(sys.argv,['JOB_NAME', 'RAW_BUCKET', 'SILVER_BUCKET'])

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args['JOB_NAME'],args)

raw_bucket = args['RAW_BUCKET']
silver_bucket = args['SILVER_BUCKET']
raw_path = f"s3://{raw_bucket}/fred/"
df = spark.read.option("multiline", "true").option("recursiveFileLookup", "true").json(raw_path)
df = df.withColumn("source_file", F.input_file_name())

# Pull series label and run date out of the S3 key path itself
# e.g. .../fred/GDP/2026-07-19/GDP.json
df = df.withColumn("series_label", F.regexp_extract("source_file", r"fred/([^/]+)/", 1))
df = df.withColumn("run_date", F.regexp_extract("source_file", r"fred/[^/]+/([^/]+)/", 1))

# Each file has an "observations" array - explode it into rows
exploded = df.select(
    "series_label",
    "run_date",
    F.explode("observations").alias("obs")
)

flat = exploded.select(
    "series_label",
    "run_date",
    F.col("obs.date").alias("obs_date"),
    F.col("obs.value").alias("value_raw")
)

# FRED uses "." for missing values - cast carefully
flat = flat.withColumn(
    "value",
    F.when(F.col("value_raw") == ".", None).otherwise(F.col("value_raw").cast(DoubleType()))
).drop("value_raw")

flat = flat.withColumnRenamed("run_date", "ingestion_date")

flat.write.mode("append") \
    .partitionBy("series_label", "ingestion_date") \
    .parquet(f"s3://{silver_bucket}/fred_observations/")

job.commit()