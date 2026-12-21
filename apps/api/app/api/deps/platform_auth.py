from __future__ import annotations

from fastapi import Header, HTTPException

from app.api.deps.student_auth import extract_bearer_token
from app.schemas.auth import AuthUser
from app.services import auth_service


def require_platform_user(authorization: str | None = Header(default=None)) -> AuthUser:
    token = extract_bearer_token(authorization)
    user = auth_service.me(token or "")
    if user is None:
        raise HTTPException(status_code=401, detail="请先登录")
    return user


def require_enterprise_user(authorization: str | None = Header(default=None)) -> AuthUser:
    user = require_platform_user(authorization)
    if user.role != "enterprise":
        raise HTTPException(status_code=403, detail="仅企业账号可发布技术需求")
    return user
