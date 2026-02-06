import uuid
from typing import Literal

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.exc import SQLAlchemyError

from app.auth.errors import AuthError
from app.auth.service import AuthService
from app.auth.tokens import TokenError, authenticate_header
from app.logs import log_event

router = APIRouter()


class RegisterBody(BaseModel):
    email: EmailStr
    password: str
    display_name: str
    birth_year: int
    gender: Literal["male", "female", "undisclosed"]


class ProfileBody(BaseModel):
    birth_year: int
    gender: Literal["male", "female", "undisclosed"]


class VerifyBody(BaseModel):
    email: EmailStr
    code: str


class ResendBody(BaseModel):
    email: EmailStr
    purpose: Literal["verify_email", "reset_password"]


class LoginBody(BaseModel):
    email: EmailStr
    password: str


class RefreshBody(BaseModel):
    refresh_token: str


class ForgotBody(BaseModel):
    email: EmailStr


class ResetBody(BaseModel):
    email: EmailStr
    code: str
    new_password: str


class GoogleBody(BaseModel):
    id_token: str


def _service(request: Request) -> AuthService:
    return request.app.state.auth


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("cf-connecting-ip")  # Cloudflare Tunnel
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


@router.post("/auth/register", status_code=201)
async def register(body: RegisterBody, request: Request) -> dict:
    await _service(request).register(
        body.email, body.password, body.display_name, body.birth_year, body.gender, ip=client_ip(request)
    )
    return {"status": "verification_required"}


@router.post("/auth/verify-email")
async def verify_email(body: VerifyBody, request: Request) -> dict:
    return await _service(request).verify_email(body.email, body.code)


@router.post("/auth/resend-otp", status_code=204)
async def resend_otp(body: ResendBody, request: Request) -> Response:
    await _service(request).resend_otp(body.email, body.purpose, ip=client_ip(request))
    return Response(status_code=204)


@router.post("/auth/login")
async def login(body: LoginBody, request: Request) -> dict:
    return await _service(request).login(body.email, body.password, ip=client_ip(request))


@router.post("/auth/refresh")
async def refresh(body: RefreshBody, request: Request) -> dict:
    return await _service(request).refresh(body.refresh_token)


@router.post("/auth/logout", status_code=204)
async def logout(body: RefreshBody, request: Request) -> Response:
    await _service(request).logout(body.refresh_token)
    return Response(status_code=204)


@router.post("/auth/forgot-password", status_code=204)
async def forgot_password(body: ForgotBody, request: Request) -> Response:
    await _service(request).forgot_password(body.email, ip=client_ip(request))
    return Response(status_code=204)


@router.post("/auth/reset-password", status_code=204)
async def reset_password(body: ResetBody, request: Request) -> Response:
    await _service(request).reset_password(body.email, body.code, body.new_password)
    return Response(status_code=204)


@router.post("/auth/google")
async def google(body: GoogleBody, request: Request) -> dict:
    return await _service(request).google_login(body.id_token)


def _user_id(request: Request) -> uuid.UUID:
    try:
        claims = authenticate_header(request.headers.get("authorization"), request.app.state.settings.jwt_secret)
    except TokenError as exc:
        raise AuthError("invalid_token") from exc
    return claims.user_id


@router.get("/me")
async def me(request: Request) -> dict:
    return await _service(request).get_user(_user_id(request))


@router.patch("/me/profile")
async def update_profile(body: ProfileBody, request: Request) -> dict:
    return await _service(request).update_profile(_user_id(request), body.birth_year, body.gender)


def _error_response(error: AuthError) -> JSONResponse:
    body: dict = {"code": error.code, "message": error.message}
    headers = None
    if error.retry_after is not None:
        body["retry_after"] = error.retry_after
        headers = {"Retry-After": str(error.retry_after)}
    return JSONResponse(status_code=error.status, content={"error": body}, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AuthError)
    async def auth_error(request: Request, exc: AuthError) -> JSONResponse:
        return _error_response(exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _error_response(AuthError("invalid_request"))

    async def unavailable(request: Request, exc: Exception) -> JSONResponse:
        log_event("db_unavailable", path=request.url.path, error=type(exc).__name__)
        return _error_response(AuthError("service_unavailable"))

    app.add_exception_handler(SQLAlchemyError, unavailable)
    app.add_exception_handler(OSError, unavailable)
