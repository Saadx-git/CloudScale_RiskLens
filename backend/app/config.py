import os
from dataclasses import dataclass
from functools import lru_cache


def _ssm(name: str) -> str:
    import boto3

    return boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def _secret(env: str, param_env: str) -> str:
    return os.environ.get(env) or (_ssm(os.environ[param_env]) if os.environ.get(param_env) else "")


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    db_ssl: bool
    region: str
    cognito_pool_id: str
    cognito_client_id: str
    uploads_bucket: str
    reports_bucket: str
    data_bucket: str
    jobs_queue_url: str
    alerts_topic_arn: str
    sagemaker_endpoint: str
    bedrock_model_id: str
    bedrock_fallback_model_id: str
    frontend_origin: str
    loadtest_key: str
    dev_auth: bool  # local only: accepts "Bearer dev:<sub>:<email>[:admin]" tokens
    use_fakes: bool  # local only: in-memory queue / SNS / S3 / Bedrock / SageMaker


@lru_cache
def get_settings() -> Settings:
    e = os.environ.get
    host = e("DB_HOST", "localhost")
    return Settings(
        db_host=host, db_port=int(e("DB_PORT", "5432")), db_name=e("DB_NAME", "risklens"),
        db_user=e("DB_USER", "risklens"), db_password=_secret("DB_PASSWORD", "DB_PASSWORD_PARAM"),
        db_ssl=e("DB_SSL", "0" if host in ("localhost", "127.0.0.1") else "1") == "1",
        region=e("AWS_REGION", "us-east-1"), cognito_pool_id=e("COGNITO_POOL_ID", ""),
        cognito_client_id=e("COGNITO_CLIENT_ID", ""), uploads_bucket=e("UPLOADS_BUCKET", ""),
        reports_bucket=e("REPORTS_BUCKET", ""), data_bucket=e("DATA_BUCKET", ""),
        jobs_queue_url=e("JOBS_QUEUE_URL", ""), alerts_topic_arn=e("ALERTS_TOPIC_ARN", ""),
        sagemaker_endpoint=e("SAGEMAKER_ENDPOINT", "risklens-forecast"),
        bedrock_model_id=e("BEDROCK_MODEL_ID", ""), bedrock_fallback_model_id=e("BEDROCK_FALLBACK_MODEL_ID", "us.amazon.nova-lite-v1:0"), frontend_origin=e("FRONTEND_ORIGIN", "http://localhost:5173"),
        loadtest_key=_secret("LOADTEST_KEY", "LOADTEST_KEY_PARAM"),
        dev_auth=e("DEV_AUTH", "0") == "1", use_fakes=e("USE_FAKES", "0") == "1",
    )
