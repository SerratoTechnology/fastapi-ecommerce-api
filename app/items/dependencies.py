from typing import Annotated

from fastapi import Depends, Header, HTTPException


def get_current_user_id(
    user_id: Annotated[str, Header(alias="User-ID")],
) -> str:
    cleaned = user_id.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="User-ID header is required")
    return cleaned


CurrentUserIdDep = Annotated[str, Depends(get_current_user_id)]
