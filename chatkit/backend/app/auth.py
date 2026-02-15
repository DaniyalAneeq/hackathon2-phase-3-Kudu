"""
JWT token verification for Better Auth integration in chat backend.

Reuses the same JWKS pattern from backend/app/core/auth.py:
fetch JWKS from {BETTER_AUTH_URL}/api/auth/jwks, verify RS256 JWT,
return user_id UUID from sub claim.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Dict, Optional

import httpx
from jose import jwt
from jose.exceptions import JWTError, JWKError

BETTER_AUTH_URL = os.getenv("BETTER_AUTH_URL", "http://localhost:3000")


@lru_cache(maxsize=1)
def get_jwks() -> Dict[str, Any]:
    """Fetch JWKS from Better Auth server. Cached to avoid repeated calls."""
    jwks_url = f"{BETTER_AUTH_URL}/api/auth/jwks"
    response = httpx.get(jwks_url, timeout=5.0)
    response.raise_for_status()
    return response.json()


def verify_jwt_token(token: str) -> Optional[str]:
    """
    Verify JWT token using JWKS and extract user_id from sub claim.

    Returns:
        user_id string if valid, None otherwise.

    Raises:
        JWTError: If token is invalid, expired, or signature fails.
    """
    try:
        jwks = get_jwks()

        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")

        if not kid:
            raise JWTError("Token missing 'kid' in header")

        matching_key = None
        for key in jwks.get("keys", []):
            if key.get("kid") == kid:
                matching_key = key
                break

        if not matching_key:
            raise JWTError(f"No matching key found for kid: {kid}")

        payload: Dict[str, Any] = jwt.decode(
            token,
            matching_key,
            algorithms=["RS256", "PS256", "ES256"],
            audience=BETTER_AUTH_URL,
            issuer=BETTER_AUTH_URL,
        )

        user_id: Optional[str] = payload.get("sub")
        if not user_id:
            raise JWTError("Missing user_id in token payload")

        return user_id

    except (JWTError, JWKError) as e:
        raise JWTError(f"Token verification failed: {str(e)}")
