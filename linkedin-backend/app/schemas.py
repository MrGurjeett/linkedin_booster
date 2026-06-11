from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime


class LoginRequest(BaseModel):
    email: str
    password: str


class UserCreate(BaseModel):
    email: str
    password: str
    invite_code: Optional[str] = None


class UserOut(BaseModel):
    id: int
    email: str
    is_active: bool
    is_approved: bool
    is_admin: bool
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str


class CampaignCreate(BaseModel):
    name: str
    message: str = ""
    type: str = "lead"
    message_template: Optional[str] = None
    linkedin_account_id: Optional[int] = None
    connection_limit: int = Field(default=50, ge=0)
    message_limit: int = Field(default=50, ge=0)
    profile_visit_limit: int = Field(default=20, ge=0)
    like_limit: int = Field(default=15, ge=0)
    comment_limit: int = Field(default=5, ge=0)
    delay_seconds: int = Field(default=10, ge=0)


class LeadCreate(BaseModel):
    name: str
    company: str
    linkedin_url: Optional[str] = None
    campaign: Optional[str] = None
    campaign_id: Optional[int] = None

    @field_validator("linkedin_url")
    @classmethod
    def linkedin_url_not_empty(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v.strip() == "":
            raise ValueError("linkedin_url must not be empty")
        return v


class AccountCreate(BaseModel):
    email: str
    daily_limit: int = 100


class SettingsUpdate(BaseModel):
    openai_api_key: str = ""
    daily_connection_limit: int = 20
    daily_message_limit: int = 40
    daily_profile_visit_limit: int = 60
    daily_like_limit: int = 50
    daily_comment_limit: int = 20
    action_delay_seconds: int = 20
    proxy_server: str = ""


class ActivityLogCreate(BaseModel):
    campaign_id: int
    action: str
    target: str
    status: str = "success"


class LinkedInAccountConnect(BaseModel):
    email: str
    password: str
    proxy: Optional[str] = None


class LinkedInCookieConnect(BaseModel):
    li_at: str = Field(min_length=20)
    linkedin_email: Optional[str] = None
    proxy_id: Optional[int] = None


class LinkedInAccountOut(BaseModel):
    id: int
    user_id: int
    email: str
    linkedin_email: Optional[str] = None
    session_path: Optional[str] = None
    proxy: Optional[str] = None
    proxy_id: Optional[int] = None
    status: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LinkedInAccountUpdate(BaseModel):
    status: Optional[str] = None
    proxy: Optional[str] = None
    proxy_id: Optional[int] = None


class LinkedInAssignProxy(BaseModel):
    proxy_id: int


class LinkedInConnectSessionRequest(BaseModel):
    account_id: int


class LinkedInConnectSessionResponse(BaseModel):
    session_id: str
    ws_url: str


class RemoteLoginRequest(BaseModel):
    linkedin_email: str
    proxy_id: Optional[int] = None


class RemoteLoginResponse(BaseModel):
    account_id: int
    ws_url: str


class AutomationLimitsOut(BaseModel):
    id: int
    profile_visit_limit: int
    like_limit: int
    comment_limit: int
    connection_limit: int
    message_limit: int
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AutomationLimitsUpdate(BaseModel):
    profile_visit_limit: int = Field(default=80, ge=1, le=500)
    like_limit: int = Field(default=30, ge=1, le=500)
    comment_limit: int = Field(default=10, ge=1, le=100)
    connection_limit: int = Field(default=15, ge=1, le=100)
    message_limit: int = Field(default=20, ge=1, le=200)


class ProxyCreate(BaseModel):
    host: str
    port: int = Field(ge=1, le=65535)
    username: Optional[str] = None
    password: Optional[str] = None
    type: str = "residential"
    status: str = "active"


class ProxyOut(BaseModel):
    id: int
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    type: str
    status: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ProxyUpdate(BaseModel):
    host: Optional[str] = None
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    username: Optional[str] = None
    password: Optional[str] = None
    type: Optional[str] = None
    status: Optional[str] = None


class LimitRequestCreate(BaseModel):
    profile_visit_limit: Optional[int] = Field(default=None, ge=1)
    like_limit: Optional[int] = Field(default=None, ge=1)
    comment_limit: Optional[int] = Field(default=None, ge=1)
    connection_limit: Optional[int] = Field(default=None, ge=1)
    message_limit: Optional[int] = Field(default=None, ge=1)


class LimitRequestOut(BaseModel):
    id: int
    user_id: int
    profile_visit_limit: Optional[int] = None
    like_limit: Optional[int] = None
    comment_limit: Optional[int] = None
    connection_limit: Optional[int] = None
    message_limit: Optional[int] = None
    status: str
    admin_response: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LimitRequestDecision(BaseModel):
    approve: bool
    admin_response: Optional[str] = None


class ProfileOut(BaseModel):
    name: str = ""
    mobile: str = ""
    primary_email: str
    alternate_email: str = ""
    address: str = ""


class ProfileUpdate(BaseModel):
    name: Optional[str] = ""
    mobile: Optional[str] = ""
    alternate_email: Optional[str] = ""
    address: Optional[str] = ""


class BrowserExecuteRequest(BaseModel):
    account_id: int
    action: str
    target: Optional[str] = None
    campaign_id: Optional[int] = None


class BrowserExecuteResponse(BaseModel):
    success: bool
    action: str
    account_id: int
    reason: Optional[str] = None
    detail: Optional[str] = None