from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_serializer, field_validator, model_validator

from app.core.time_utils import to_display_datetime


class UserRegisterRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "username": "testuser",
                    "password": "testpassword123",
                    "password_confirm": "testpassword123",
                    "email": "user@example.com",
                    "verification_code": "123456",
                    "nickname": "Test User",
                }
            ]
        }
    )

    username: str
    password: str
    password_confirm: str
    email: str
    verification_code: str
    nickname: Optional[str] = ""

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        if len(value) < 4 or len(value) > 32:
            raise ValueError("Username must be 4-32 characters")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value) < 8 or len(value) > 64:
            raise ValueError("Password must be 8-64 characters")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Email is required")
        pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
        if not re.match(pattern, value.strip()):
            raise ValueError("Invalid email format")
        return value.strip().lower()

    @field_validator("verification_code")
    @classmethod
    def validate_verification_code(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Verification code is required")
        code = value.strip()
        if len(code) != 6 or not code.isdigit():
            raise ValueError("Verification code must be 6 digits")
        return code

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: Optional[str]) -> Optional[str]:
        if value and len(value) > 50:
            raise ValueError("Nickname cannot exceed 50 characters")
        return value

    @model_validator(mode="after")
    def validate_password_match(self):
        if self.password != self.password_confirm:
            raise ValueError("Passwords do not match")
        return self


class SendRegisterEmailCodeRequest(BaseModel):
    """Request body for sending a registration verification code to an email."""

    email: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Email is required")
        pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
        if not re.match(pattern, value.strip()):
            raise ValueError("Invalid email format")
        return value.strip().lower()


class UserLoginRequest(BaseModel):
    username: str
    password: str


class UserUpdateRequest(BaseModel):
    nickname: Optional[str] = None
    old_password: Optional[str] = None
    new_password: Optional[str] = None

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: Optional[str]) -> Optional[str]:
        if value and len(value) > 50:
            raise ValueError("Nickname cannot exceed 50 characters")
        return value

    @model_validator(mode="after")
    def validate_password_change(self):
        if self.new_password:
            if len(self.new_password) < 8 or len(self.new_password) > 64:
                raise ValueError("New password must be 8-64 characters")
            if not self.old_password:
                raise ValueError("Old password is required to change password")
        return self


class UserDTO(BaseModel):
    user_id: int
    username: str
    nickname: Optional[str] = None
    email: Optional[str] = None
    role: str
    status: str = "active"
    created_at: datetime
    updated_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("created_at", "updated_at", "last_login_at")
    def serialize_timestamps(self, value: Optional[datetime], _info) -> Optional[datetime]:
        return to_display_datetime(value)


class UserMeResponse(BaseModel):
    user: UserDTO
    favorite_count: int = 0
    history_count: int = 0


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserDTO


class QueryHistoryDTO(BaseModel):
    history_id: int
    user_id: Optional[int] = None
    query_type: str
    origin_name: Optional[str] = None
    origin_longitude: Optional[float] = None
    origin_latitude: Optional[float] = None
    destination_name: Optional[str] = None
    destination_longitude: Optional[float] = None
    destination_latitude: Optional[float] = None
    selected_route_id: Optional[int] = None
    query_content: Optional[str] = None
    query_params: Optional[str] = None
    result_summary: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime, _info) -> datetime:
        return to_display_datetime(value)


class QueryHistoryResponse(BaseModel):
    histories: list[QueryHistoryDTO]
    total: int


class UserQueryHistoryCreate(BaseModel):
    """Record one route selection so the assistant can personalise at read time."""

    origin_name: Optional[str] = None
    destination_name: Optional[str] = None
    selected_route_id: Optional[int] = None
    query_type: str = "route"
    query_content: Optional[str] = None
    result_summary: Optional[str] = None

    @field_validator("selected_route_id")
    @classmethod
    def validate_selected_route_id(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and value <= 0:
            raise ValueError("selected_route_id must be positive")
        return value

    @field_validator("query_type")
    @classmethod
    def validate_query_type(cls, value: str) -> str:
        text = (value or "route").strip()
        if not text or text.startswith("__"):
            raise ValueError("query_type is invalid")
        return text


class UserFavoriteDTO(BaseModel):
    favorite_id: int
    user_id: int
    favorite_type: str
    target_id: int
    target_name: str = ""
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime, _info) -> datetime:
        return to_display_datetime(value)


class UserFavoriteRequest(BaseModel):
    favorite_type: str
    target_id: int
    target_name: Optional[str] = ""

    @field_validator("favorite_type")
    @classmethod
    def validate_favorite_type(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Favorite type is required")
        if len(value) > 30:
            raise ValueError("Favorite type cannot exceed 30 characters")
        return value

    @field_validator("target_id")
    @classmethod
    def validate_target_id(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Target id must be positive")
        return value


class UserFavoriteResponse(BaseModel):
    favorites: list[UserFavoriteDTO]
    total: int


class ApiResponse(BaseModel):
    code: int
    message: str
    data: Optional[dict | list] = None
    trace_id: str
    timestamp: str