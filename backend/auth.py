import os
import jwt

from pathlib import Path

from dotenv import load_dotenv

from jwt import PyJWKClient

from jwt.exceptions import (
    InvalidTokenError,
    PyJWKClientError
)

from fastapi import Depends, HTTPException

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)


# Load configuration

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


CLERK_ISSUER = os.environ["CLERK_ISSUER"].rstrip("/")


AUTHORIZED_PARTIES = {
    origin.strip()
    for origin in os.environ[
        "CLERK_AUTHORIZED_PARTIES"
    ].split(",")
    if origin.strip()
}


# Clerk's public signing keys

JWKS_URL = (
    CLERK_ISSUER
    + "/.well-known/jwks.json"
)


jwks_client = PyJWKClient(
    JWKS_URL,
    cache_jwk_set=True,
    lifespan=300,
    timeout=10
)


# Extract Bearer tokens from HTTP requests

security = HTTPBearer(auto_error=False)


# Verify Clerk session token

def verify_token(token: str):

    try:

        signing_key = (
            jwks_client
            .get_signing_key_from_jwt(token)
            .key
        )


        payload = jwt.decode(

            token,

            signing_key,

            algorithms=["RS256"],

            issuer=CLERK_ISSUER,

            options={
                "require": [
                    "exp",
                    "nbf",
                    "iat",
                    "iss",
                    "sub",
                    "sid",
                    "azp"
                ]
            },

            leeway=5
        )


        # Verify permitted frontend origin

        if payload.get("azp") not in AUTHORIZED_PARTIES:

            raise HTTPException(
                status_code=403,
                detail="Unauthorized application"
            )


        # Reject incomplete Clerk sessions

        if payload.get("sts", "active") != "active":

            raise HTTPException(
                status_code=403,
                detail="Session is not active"
            )


        return payload


    except (InvalidTokenError, PyJWKClientError) as e:

        print("\n===== JWT VERIFICATION FAILED =====")

        print("Error type:", type(e).__name__)

        print("Error message:", str(e))

        print("Configured issuer:", CLERK_ISSUER)

        print("JWKS URL:", JWKS_URL)

        print("===================================\n")

    raise HTTPException(

        status_code=401,

        detail="Invalid or expired token",

        headers={
            "WWW-Authenticate": "Bearer"
        }
    )
        


# FastAPI authentication dependency

def get_current_user(

    credentials: HTTPAuthorizationCredentials | None
    = Depends(security)

):

    if credentials is None:

        raise HTTPException(

            status_code=401,

            detail="Authentication required",

            headers={
                "WWW-Authenticate": "Bearer"
            }
        )


    payload = verify_token(
        credentials.credentials
    )


    return {

        "user_id": payload["sub"],

        "session_id": payload["sid"]
    }