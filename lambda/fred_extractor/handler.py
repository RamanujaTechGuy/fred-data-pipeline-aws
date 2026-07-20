import json
import os
import urllib.request
import boto3
from datetime import datetime, timezone

ssm = boto3.client("ssm")
s3 = boto3.client("s3")

# Series IDs we want to pull - add more as needed
SERIES_IDS = {
    "GDP": "GDP",
    "CPI": "CPIAUCSL",
    "UNEMPLOYMENT": "UNRATE",
    "FED_FUNDS_RATE": "FEDFUNDS",
}

def get_api_key():
    param = ssm.get_parameter(
        Name="/econ-pipeline/dev/fred-api-key",
        WithDecryption=True
    )
    return param["Parameter"]["Value"]

def fetch_series(series_id, api_key):
    url = (
        f"https://api.stlouisfed.org/fred/series/observations"
        f"?series_id={series_id}&api_key={api_key}&file_type=json"
        f"&sort_order=desc&limit=10"
    )
    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read().decode())
    return data

def lambda_handler(event, context):
    bucket_name = os.environ["RAW_BUCKET_NAME"]
    api_key = get_api_key()

    run_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    results = {}

    for label, series_id in SERIES_IDS.items():
        try:
            data = fetch_series(series_id, api_key)
            results[label] = data

            key = f"fred/{label}/{run_date}/{series_id}.json"
            s3.put_object(
                Bucket=bucket_name,
                Key=key,
                Body=json.dumps(data),
                ContentType="application/json"
            )
            print(f"Successfully wrote {label} to s3://{bucket_name}/{key}")

        except Exception as e:
            print(f"Error fetching {label} ({series_id}): {str(e)}")
            raise

    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "FRED data extraction complete",
            "series_processed": list(SERIES_IDS.keys()),
            "run_date": run_date
        })
    }