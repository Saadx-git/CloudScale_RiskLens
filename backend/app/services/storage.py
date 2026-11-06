from ..config import get_settings


class FakeStorage:
    def presign_put(self, bucket: str, key: str, content_type: str, metadata: dict | None = None,
                    expires: int = 300) -> dict:
        return {"url": f"http://fake-s3/{bucket}/{key}", "headers": {"Content-Type": content_type,
                **{f"x-amz-meta-{k}": v for k, v in (metadata or {}).items()}}}

    def presign_get(self, bucket: str, key: str, expires: int = 900) -> str:
        return f"http://fake-s3/{bucket}/{key}?expires={expires}"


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

    def presign_get(self, bucket: str, key: str, expires: int = 900) -> str:
        return self._c.generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=expires)


_fake, _real = FakeStorage(), None


def get_storage():
    global _real
    if get_settings().use_fakes:
        return _fake
    _real = _real or S3Storage()
    return _real
