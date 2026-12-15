# Deploying on AWS

Nothing in this repo creates AWS resources by itself. These are the steps to run the same pipeline on AWS when you choose to. Check current prices in the AWS console before you start; the figures below are rough monthly estimates for a demo-sized load in us-east-1.

## Option A: one small box (cheapest, good for a demo)

| Piece | Service | Rough cost |
|---|---|---|
| Object store | S3 bucket `brightvale-lake` (under 1 GB) | well under $1 |
| Warehouse | RDS PostgreSQL `db.t4g.micro`, 20 GB | about $15, free tier eligible for 12 months |
| Airflow + API | EC2 `t3.small` running `docker compose` | about $15 |

1. Create the S3 bucket with public access blocked and default encryption on.
2. Create an IAM role for the EC2 instance with only `s3:GetObject`, `s3:PutObject` and `s3:ListBucket` on that bucket. No access keys on the box.
3. Create the RDS instance in the same VPC; allow port 5432 only from the EC2 security group. Keep the password in Secrets Manager or SSM Parameter Store.
4. On the EC2 box: install Docker, clone the repo, then set in `.env`:
   ```
   STORAGE_BACKEND=s3
   S3_BUCKET=brightvale-lake
   WAREHOUSE_DSN=postgresql://<user>:<password>@<rds-endpoint>:5432/brightvale
   PGHOST=<rds-endpoint>
   ```
   Leave `S3_ENDPOINT_URL` unset so boto3 talks to real S3 with the instance role.
5. `docker compose up -d store-api airflow` (skip the local `warehouse` and `minio` services).
6. Stop the EC2 and RDS instances when you are not demoing; S3 costs almost nothing at rest.

## Option B: managed Airflow

Swap the EC2 box for Amazon MWAA (from about $350 a month for the smallest environment). Upload `airflow/dags/` and the `src/` package to the MWAA bucket, add the requirements from `pyproject.toml`, and run dbt in the same environment or as an ECS task.

## Tear down

Delete the RDS instance (skip the final snapshot for a demo), terminate the EC2 instance, empty and delete the bucket, and remove the IAM role.
