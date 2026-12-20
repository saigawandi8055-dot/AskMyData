"""Authentication and user account models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class GoogleAuthRequest(BaseModel):
    credential: str = Field(min_length=10)


class UserProfile(BaseModel):
    id: str
    email: str
    name: str
    auth_provider: str = "local"
    is_guest: bool = False


class AuthResponse(BaseModel):
    user: UserProfile
    token: str
    message: str = "Authenticated"
