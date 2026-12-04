from fastapi import Header, HTTPException
from typing import Optional

from app.config import get_settings


async def verify_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """Require X-API-Key only when API_KEY is configured."""
    expected = get_settings().api_key
    if expected and x_api_key != expected:
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid API key.",
        )
