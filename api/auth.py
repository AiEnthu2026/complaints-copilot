from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from agent import config

LOGIN = "https://login.microsoftonline.com"
bearer = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_keys():
    return jwt.PyJWKClient(f"{LOGIN}/{config.ENTRA_TENANT_ID}/discovery/v2.0/keys")


def get_claims(cred: HTTPAuthorizationCredentials | None = Depends(bearer), keys=Depends(get_keys)) -> dict:
    if cred is None:
        raise HTTPException(401, "missing token", headers={"WWW-Authenticate": "Bearer"})
    try:
        key = keys.get_signing_key_from_jwt(cred.credentials)
        return jwt.decode(cred.credentials, key.key, algorithms=["RS256"], audience=config.ENTRA_CLIENT_ID,
                          issuer=f"{LOGIN}/{config.ENTRA_TENANT_ID}/v2.0",
                          options={"require": ["exp", "iss", "aud"]})
    except jwt.PyJWKClientConnectionError as e:
        raise HTTPException(503, "sign-in keys unavailable") from e
    except jwt.PyJWTError as e:
        raise HTTPException(401, "invalid token", headers={"WWW-Authenticate": "Bearer"}) from e


def require(*roles: str):
    def check(claims: dict = Depends(get_claims)) -> dict:
        if not set(roles) & set(claims.get("roles", [])):
            raise HTTPException(403, "missing role")
        return claims
    return check