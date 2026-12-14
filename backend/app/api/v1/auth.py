from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.domain.entities.user import User
from app.domain.exceptions import DuplicateEntityError, InvalidCredentialsError
from app.schemas.auth import (
    RegisterRequest, LoginRequest, RefreshTokenRequest,
    AuthResponse, TokenResponse, UserResponse, UserUpdateRequest,
    ForgotPasswordRequest, ResetPasswordRequest, ChangePasswordRequest,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService
from app.services.user_service import UserService
from app.api.deps import get_current_user
from app.infrastructure.di.container import get_service
from app.infrastructure.email.provider import email_provider
from app.infrastructure.email.templates import email_verification_email, password_reset_email

router = APIRouter()


@router.post("/register", response_model=AuthResponse, status_code=201)
async def register(
    body: RegisterRequest,
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    try:
        user, org, access_token, refresh_token = await auth_service.register(
            name=body.name,
            email=body.email,
            password=body.password,
            company_name=body.company_name,
        )
    except DuplicateEntityError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse(
            _id=user.id,
            email=user.email,
            name=user.name,
            organization_id=user.organization_id,
            role=user.role.value,
            avatar_url=user.avatar_url,
            status=user.status,
            created_at=user.created_at,
            updated_at=user.updated_at,
        ),
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    try:
        user, org, access_token, refresh_token = await auth_service.login(
            email=body.email,
            password=body.password,
        )
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=401, detail=str(e))

    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse(
            _id=user.id,
            email=user.email,
            name=user.name,
            organization_id=user.organization_id,
            role=user.role.value,
            avatar_url=user.avatar_url,
            status=user.status,
            created_at=user.created_at,
            updated_at=user.updated_at,
        ),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    body: RefreshTokenRequest,
    request: Request,
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    try:
        access_token, refresh_token = await auth_service.refresh_token(
            body.refresh_token,
            meta=_request_meta(request),
        )
    except (InvalidCredentialsError) as e:
        raise HTTPException(status_code=401, detail=str(e))

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=900,
    )


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    return UserResponse(
        _id=user.id,
        email=user.email,
        name=user.name,
        organization_id=user.organization_id,
        role=user.role.value,
        avatar_url=user.avatar_url,
        status=user.status,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@router.put("/me", response_model=UserResponse)
async def update_me(
    body: UserUpdateRequest,
    user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_service(UserService)),
):
    updated = await user_service.update_user(
        user_id=user.id,
        name=body.name,
        avatar_url=body.avatar_url,
    )
    return UserResponse(
        _id=updated.id,
        email=updated.email,
        name=updated.name,
        organization_id=updated.organization_id,
        role=updated.role.value,
        avatar_url=updated.avatar_url,
        status=updated.status,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    body: RefreshTokenRequest | None = None,
    user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    if body and body.refresh_token:
        await auth_service.logout(body.refresh_token)
    return MessageResponse(message="Logged out successfully")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    body: ForgotPasswordRequest,
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    token = await auth_service.request_password_reset(body.email)
    if token:
        subject, html = password_reset_email(token)
        await email_provider.send(to=body.email, subject=subject, html=html)
    return MessageResponse(message="If the email exists, a password reset link has been sent")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    body: ResetPasswordRequest,
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    ok = await auth_service.reset_password(body.token, body.password)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    return MessageResponse(message="Password has been reset successfully")


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    token: str = Query(..., min_length=1),
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    ok = await auth_service.verify_email(token)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token")
    return MessageResponse(message="Email verified successfully")


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(
    user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    token = await auth_service.request_email_verification(user.id)
    if token:
        subject, html = email_verification_email(token)
        await email_provider.send(to=user.email, subject=subject, html=html)
    return MessageResponse(message="Verification email sent")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    body: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_service(AuthService)),
):
    try:
        await auth_service.change_password(user.id, body.current_password, body.new_password)
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return MessageResponse(message="Password changed successfully")


def _request_meta(request: Request) -> dict:
    return {
        "user_agent": request.headers.get("user-agent", ""),
        "ip": request.client.host if request.client else "",
    }
