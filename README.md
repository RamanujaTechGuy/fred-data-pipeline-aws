# 📊 AWS Economic Data Pipeline

A fully automated data pipeline that pulls real US economic indicators from the Federal Reserve, transforms them through a proper lake architecture, and serves them up in a live dashboard — all running on AWS, orchestrated end to end, with zero manual steps once it's deployed.

I built this as a hands-on portfolio project to work through the kind of pipeline a Data Engineer actually ships in production: not a single script that pulls some CSVs, but a chain of services that extract, transform, catalog, and serve data on a schedule, with alerting if something breaks.

**Live dashboard:**https://github.com/RamanujaTechGuy/fred-data-pipeline-aws/blob/main/Dashboard_image.png **

---

## What it actually does

Every morning, this pipeline wakes up on its own and:

1. **Pulls the latest data** for 4 key economic indicators from the FRED API (GDP, CPI, Unemployment Rate, Fed Funds Rate)
2. **Lands it raw** in S3, exactly as the API returned it
3. **Transforms it** with a PySpark job on Glue — parsing the nested JSON, handling FRED's quirky missing-value markers, and writing it back out as partitioned Parquet
4. **Catalogs it** automatically with a Glue Crawler, so it's queryable via SQL without anyone touching a schema by hand
5. **Serves it** through a Streamlit dashboard that queries Athena live and renders it as interactive charts

If any step fails, I get an email. I don't have to go check.

---

## Why economic data

FRED (Federal Reserve Economic Data) publishes clean, well-documented, genuinely useful macroeconomic series for free, with a proper API — no scraping, no rate-limit roulette. It also gave me a legitimate reason to think about *why* a pipeline is built the way it is: GDP updates quarterly, CPI and unemployment monthly, so the "freshness" story isn't always dramatic day to day — but that's realistic. A lot of real-world data engineering is exactly this: reliably capturing data that doesn't change every five minutes, so it's there and correct when someone eventually needs to look back at it.

---

## Metrics tracked

| Indicator | FRED Series ID | Update Frequency |
|---|---|---|
| Gross Domestic Product | `GDP` | Quarterly |
| Consumer Price Index | `CPIAUCSL` | Monthly |
| Unemployment Rate | `UNRATE` | Monthly |
| Federal Funds Rate | `FEDFUNDS` | Monthly |

Easy to extend — adding a new series is a one-line change in the Lambda's `SERIES_IDS` dict.

---

## Architecture

```
FRED API
   │
   ▼
┌─────────────┐    daily @ 6AM UTC (EventBridge)
│   Lambda    │───────────────────────────────────┐
│  (extract)  │                                     │
└─────────────┘                                     │
   │ writes raw JSON                                │
   ▼                                                 │
┌─────────────┐                                     │
│  S3 (raw)   │                                     │
└─────────────┘                                     │
   │                                                 │
   ▼   daily @ 7AM UTC (Glue Trigger)                │
┌─────────────┐                                     │
│  Glue Job   │  PySpark: explode, clean, partition │
│ (transform) │                                     │
└─────────────┘                                     │
   │ writes Parquet                                 │
   ▼                                                 │
┌──────────────┐                                    │
│ S3 (silver)  │                                    │
└──────────────┘                                    │
   │                                                 │
   ▼                                                 │
┌─────────────┐                                     │
│Glue Crawler │  auto-discovers schema               │
└─────────────┘                                     │
   │                                                 │
   ▼                                                 │
┌─────────────┐        ┌──────────────┐              │
│Glue Catalog │───────▶│    Athena    │              │
└─────────────┘        └──────────────┘              │
                              │                        │
                              ▼                        │
                     ┌─────────────────┐               │
                     │ Streamlit App   │               │
                     │  (live queries) │               │
                     └─────────────────┘               │
                                                         │
        SNS + CloudWatch Alarm ◀────── failures ────────┘
              │
              ▼
         Email alert
```

---

## AWS services used

| Service | Role |
|---|---|
| **Lambda** | Pulls data from the FRED API, writes raw JSON to S3 |
| **S3** | Three-layer data lake — raw / silver / gold |
| **Glue (ETL job)** | PySpark transform: JSON → cleaned, partitioned Parquet |
| **Glue Data Catalog + Crawler** | Auto-discovers schema, makes data queryable via SQL |
| **Athena** | Serverless SQL engine, powers both ad-hoc queries and the dashboard |
| **EventBridge** | Daily scheduling for the Lambda extraction |
| **Glue Triggers** | Daily scheduling for the transform job |
| **SNS** | Email alerts when the pipeline fails |
| **CloudWatch** | Metrics, alarms, and logs for every component |
| **IAM** | Scoped, least-privilege roles per service — nothing shares credentials |
| **Systems Manager Parameter Store** | Encrypted storage for the FRED API key |

That's 10 services working together, all defined and deployed as code.

---

## Infrastructure as Code

Everything here — every bucket, role, function, and schedule — is defined in **Terraform**, organized as reusable modules (`s3`, `iam`, `lambda`, `glue`, `eventbridge`, `sns`, `app_reader`) composed together in a single environment. Nothing was clicked into existence through the AWS Console; if this account disappeared tomorrow, `terraform apply` would rebuild it.

```
terraform/
├── environments/dev/     # the actual deployed environment
└── modules/              # reusable building blocks
    ├── s3/
    ├── iam/
    ├── lambda/
    ├── glue/
    ├── eventbridge/
    ├── sns/
    └── app_reader/
```

---

## The dashboard

A small Streamlit app that queries Athena directly — no static exports, no manual refresh. It shows the latest value and trend for each of the four indicators, styled to look like an actual product rather than a default chart dump.

To run it locally:
```bash
cd dashboard
pip install -r requirements.txt
streamlit run app.py
```

(You'll need your own AWS credentials with read access to Athena/Glue/S3 — see `dashboard/.streamlit/secrets.toml.example` for the format.)

---

## What this project is meant to demonstrate

- Designing a **medallion architecture** (raw → silver → gold) rather than one big flat dump
- Writing a **real PySpark transform**, not just a Lambda doing everything
- **Scheduling and chaining** multiple services correctly (extraction has to finish before transform starts)
- **Failure handling** that actually notifies a human, not just logs quietly to CloudWatch and hopes someone checks
- **Least-privilege IAM** — the dashboard's reader user can query Athena and read the silver bucket, and nothing else
- Treating **secrets properly** — API keys live in Parameter Store, never in code or git history
- Building the whole thing **twice-reproducible**: once via Terraform for the infra, once via a clean install for the app

---

## Cost

Built and run almost entirely within AWS's free tier:

- Lambda, S3, EventBridge, SNS, CloudWatch, Parameter Store: **~$0** (within free tier limits)
- Glue: small DPU-hours per run, a few cents to low single digits per month at this data volume
- Athena: billed per data scanned — negligible at this scale (a few MB per query)

No always-on compute anywhere in the pipeline. Everything is triggered, runs, and shuts back down.

---

## How it can be further enhanced?

- Redshift Serverless + dbt for a proper dimensional gold layer
- Managed Airflow (MWAA) in place of EventBridge/Glue Triggers, for real DAG-level orchestration and retry logic
- CI/CD via GitHub Actions to run `terraform plan` on every pull request
- Data quality checks between the raw and silver layers (e.g. Great Expectations)

---
