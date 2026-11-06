"""Tiny pg8000 helper shared by the VPC Lambdas (pure Python, so no native build)."""
import json
import os
import ssl

import pg8000.native

_password: str | None = None


def _get_password() -> str:
    global _password
    if _password is None:
        _password = os.environ.get("DB_PASSWORD") or _ssm(os.environ["DB_PASSWORD_PARAM"])
    return _password


def _ssm(name: str) -> str:
    import boto3

    return boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def connect() -> pg8000.native.Connection:
    host = os.environ.get("DB_HOST", "localhost")
    ctx = None
    if os.environ.get("DB_SSL", "0" if host in ("localhost", "127.0.0.1") else "1") == "1":
        # shortcut: TLS is on but the RDS CA is not verified; ship the RDS CA bundle when hardening
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return pg8000.native.Connection(
        user=os.environ.get("DB_USER", "risklens"), host=host, port=int(os.environ.get("DB_PORT", "5432")),
        database=os.environ.get("DB_NAME", "risklens"), password=_get_password(), ssl_context=ctx,
    )


def rows(conn, sql: str, **params) -> list[dict]:
    res = conn.run(sql, **params)
    cols = [c["name"] for c in conn.columns or []]
    return [dict(zip(cols, r)) for r in res or []]


def jdump(obj) -> str:
    return json.dumps(obj, default=str)
