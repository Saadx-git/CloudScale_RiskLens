"""Custom CloudWatch metrics (namespace RiskLens). Never raises; no-op with fakes."""
import threading

from ..config import get_settings


def put(name: str, value: float, unit: str = "None") -> None:
    s = get_settings()
    if s.use_fakes:
        return

    def _send():
        try:
            import boto3

            boto3.client("cloudwatch", region_name=s.region).put_metric_data(
                Namespace="RiskLens", MetricData=[{"MetricName": name, "Value": value, "Unit": unit}])
        except Exception as e:  # noqa: BLE001
            print("metric publish failed:", e)

    threading.Thread(target=_send, daemon=True).start()
