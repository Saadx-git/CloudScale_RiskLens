"""SageMaker runtime wrapper for the forecast endpoint (C1-C4). Follows the bedrock.py get_x()/Fake pattern."""
import re

from ..config import get_settings


class SageMakerError(Exception):
    pass


def parse_predictions(body: str) -> list[float]:
    """Built-in XGBoost answers newline- or comma-separated floats; accept both."""
    return [float(x) for x in re.split(r"[,\s]+", body.strip()) if x]


class RealSageMaker:
    def __init__(self):
        import boto3

        s = get_settings()
        self._name = s.sagemaker_endpoint
        self._c = boto3.client("sagemaker-runtime", region_name=s.region)

    def invoke(self, csv_body: str) -> list[float]:
        if not self._name:
            raise SageMakerError("no forecast endpoint configured")
        try:
            r = self._c.invoke_endpoint(EndpointName=self._name, ContentType="text/csv", Body=csv_body)
            return parse_predictions(r["Body"].read().decode())
        except Exception as e:  # ClientError, endpoint cold/unreachable, bad payload
            raise SageMakerError(str(e)) from e


class FakeSageMaker:
    """Deterministic stand-in for local tests: +1% on every line."""

    def invoke(self, csv_body: str) -> list[float]:
        return [0.01] * len([ln for ln in csv_body.splitlines() if ln.strip()])


_fake, _real = FakeSageMaker(), None


def get_sagemaker():
    global _real
    if get_settings().use_fakes:
        return _fake
    _real = _real or RealSageMaker()
    return _real
