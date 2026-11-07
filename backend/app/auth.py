from dataclasses import dataclass

import jwt
from fastapi import Depends, Header
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .db import get_session
from .errors import api_error

_jwks: jwt.PyJWKClient | None = None


@dataclass
class Claims:
    sub: str
    email: str | None
    groups: list[str]


def _verify(token: str) -> Claims:
    global _jwks
    s = get_settings()
    if s.dev_auth and token.startswith("dev:"):
        parts = token.split(":")
        return Claims(parts[1], parts[2] if len(parts) > 2 else None, ["admin"] if "admin" in parts[3:] else [])
    if not s.cognito_pool_id:
        raise api_error(401, "auth_unconfigured", "Authentication is not configured")
    issuer = f"https://cognito-idp.{s.region}.amazonaws.com/{s.cognito_pool_id}"
    if _jwks is None:
        _jwks = jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_keys=True)
    try:
        key = _jwks.get_signing_key_from_jwt(token).key
        c = jwt.decode(token, key, algorithms=["RS256"], issuer=issuer, options={"verify_aud": False})
    except jwt.PyJWTError as e:
        raise api_error(401, "invalid_token", "Invalid or expired token") from e
    if c.get("token_use") != "access" or c.get("client_id") != s.cognito_client_id:
        raise api_error(401, "invalid_token", "Token was not issued for this app")
    return Claims(c["sub"], c.get("email"), c.get("cognito:groups", []))


def _email_from_cognito(token: str) -> str | None:
    """Access tokens carry no email claim; ask Cognito once, on first sign-in."""
    try:
        import boto3

        attrs = boto3.client("cognito-idp", region_name=get_settings().region).get_user(AccessToken=token)
        return next((a["Value"] for a in attrs["UserAttributes"] if a["Name"] == "email"), None)
    except Exception:
        return None


@dataclass
class CurrentUser:
    id: str
    sub: str
    email: str
    is_admin: bool


async def current_user(authorization: str | None = Header(default=None),
                       session: AsyncSession = Depends(get_session)) -> CurrentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise api_error(401, "missing_token", "Authorization: Bearer <token> required")
    token = authorization[7:].strip()
    claims = _verify(token)
    row = (await session.execute(text("SELECT id, email FROM users WHERE cognito_sub = :s"), {"s": claims.sub})).first()
    if row is None:
        email = claims.email or _email_from_cognito(token) or f"{claims.sub}@unknown"
        row = (await session.execute(
            text("""INSERT INTO users (cognito_sub, email) VALUES (:s, :e)
                    ON CONFLICT (cognito_sub) DO UPDATE SET email = users.email RETURNING id, email"""),
            {"s": claims.sub, "e": email})).first()
        await session.commit()
    elif row.email.endswith("@unknown") and (email := claims.email or _email_from_cognito(token)):
        # repairs users created before the token carried the Cognito user-admin scope
        row = (await session.execute(text("UPDATE users SET email = :e WHERE id = :i RETURNING id, email"),
                                     {"e": email, "i": row.id})).first()
        await session.commit()
    return CurrentUser(str(row.id), claims.sub, row.email, "admin" in claims.groups)


async def admin_user(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    if not user.is_admin:
        raise api_error(403, "forbidden", "Admin only")
    return user
