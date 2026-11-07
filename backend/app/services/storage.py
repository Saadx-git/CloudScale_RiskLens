import base64
import json
import time

from ..config import get_settings


def cloudfront_sign(url: str, private_key_pem: str, key_pair_id: str, expires_at: int) -> str:
    """CloudFront signed URL with a canned policy (RSA-SHA1, URL-safe base64 as CloudFront requires)."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    policy = json.dumps({"Statement": [{"Resource": url, "Condition": {"DateLessThan": {"AWS:EpochTime": expires_at}}}]},
                        separators=(",", ":"))
    key = serialization.load_pem_private_key(private_key_pem.encode(), password=None)
    sig = key.sign(policy.encode(), padding.PKCS1v15(), hashes.SHA1())  # noqa: S303 - CloudFront mandates SHA-1 here
    b64 = base64.b64encode(sig).decode().replace("+", "-").replace("=", "_").replace("/", "~")
    return f"{url}?Expires={expires_at}&Signature={b64}&Key-Pair-Id={key_pair_id}"


class FakeStorage:
    def __init__(self):
        self.deleted: list[tuple[str, str]] = []

    def delete_prefix(self, bucket: str, prefix: str) -> int:
        self.deleted.append((bucket, prefix))
        return 0

    def presign_put(self, bucket: str, key: str, content_type: str, metadata: dict | None = None,
                    expires: int = 300) -> dict:
        return {"url": f"http://fake-s3/{bucket}/{key}", "headers": {"Content-Type": content_type,
                **{f"x-amz-meta-{k}": v for k, v in (metadata or {}).items()}}}

    def presign_get(self, bucket: str, key: str, expires: int = 900) -> str:
        return f"http://fake-s3/{bucket}/{key}?expires={expires}"

    def report_url(self, bucket: str, key: str, expires: int = 900) -> str:
        return self.presign_get(bucket, key, expires)


class S3Storage:
    def __init__(self):
        import boto3
        from botocore.config import Config

        s = get_settings()
        self._c = boto3.client("s3", region_name=s.region, config=Config(signature_version="s3v4"))

    def presign_put(self, bucket: str, key: str, content_type: str, metadata: dict | None = None,
                    expires: int = 300) -> dict:
        params = {"Bucket": bucket, "Key": key, "ContentType": content_type}
        if metadata:
            params["Metadata"] = metadata
        url = self._c.generate_presigned_url("put_object", Params=params, ExpiresIn=expires)
        headers = {"Content-Type": content_type, **{f"x-amz-meta-{k}": v for k, v in (metadata or {}).items()}}
        return {"url": url, "headers": headers}

    def delete_prefix(self, bucket: str, prefix: str) -> int:
        n = 0
        for page in self._c.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
            keys = [{"Key": o["Key"]} for o in page.get("Contents", [])]
            if keys:
                self._c.delete_objects(Bucket=bucket, Delete={"Objects": keys, "Quiet": True})
                n += len(keys)
        return n

    def presign_get(self, bucket: str, key: str, expires: int = 900) -> str:
        return self._c.generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=expires)

    def report_url(self, bucket: str, key: str, expires: int = 900) -> str:
        """15-minute CloudFront signed URL on /reports/*; falls back to an S3 presigned GET if signing is unavailable."""
        try:
            import boto3

            ssm = boto3.client("ssm", region_name=get_settings().region)
            get = lambda n: ssm.get_parameter(Name=n, WithDecryption=True)["Parameter"]["Value"]  # noqa: E731
            domain, kid, pem = get("/risklens/cf/domain"), get("/risklens/cf/key_pair_id"), get("/risklens/cf/private_key")
            return cloudfront_sign(f"https://{domain}/{key}", pem, kid, int(time.time()) + expires)
        except Exception:  # noqa: BLE001
            return self.presign_get(bucket, key, expires)


_fake, _real = FakeStorage(), None


def get_storage():
    global _real
    if get_settings().use_fakes:
        return _fake
    _real = _real or S3Storage()
    return _real
