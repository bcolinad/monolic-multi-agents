"""Pydantic schemas for authentication endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Request body for user login."""

    email: str = Field(min_length=1, description="User email address")
    password: str = Field(min_length=1, description="User password")


class TokenResponse(BaseModel):
    """Response body containing JWT tokens."""

    access_token: str = Field(description="JWT access token")
    refresh_token: str = Field(description="JWT refresh token")
    token_type: str = Field(default="bearer", description="Token type")


class RefreshRequest(BaseModel):
    """Request body for token refresh."""

    refresh_token: str = Field(min_length=1, description="JWT refresh token")


class LogoutResponse(BaseModel):
    """Response body for logout."""

    message: str = Field(description="Logout confirmation message")
