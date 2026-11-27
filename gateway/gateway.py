import os
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

import httpx
import jwt
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.security import OAuth2PasswordRequestForm

from auth import TOKEN_MINUTES, USERNAME, authenticated, create_token

PASSWORD = os.environ["AUTH_PASSWORD"]
LAB01_URL = os.environ["LAB01_URL"]
LAB02_URL = os.environ["LAB02_URL"]
LAB03_URL = os.environ["LAB03_URL"]
SERVICE_PRIVATE_KEY = load_pem_private_key(
    Path(os.environ["SERVICE_PRIVATE_KEY_FILE"]).read_bytes(),
    password=None,
)
app = FastAPI(
    title="Учебные лабораторные: API Gateway", version="1.0", redoc_url=None
)


def create_service_token(audience):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "gateway",
            "iss": "gateway",
            "aud": audience,
            "iat": now,
            "exp": now + timedelta(seconds=60),
        },
        SERVICE_PRIVATE_KEY,
        algorithm="RS256",
    )


@app.get("/health", tags=["Состояние"])
def health():
    return {"status": "ok"}


@app.post("/token", tags=["Вход"])
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    username_ok = secrets.compare_digest(
        form.username.encode(), USERNAME.encode()
    )
    password_ok = secrets.compare_digest(
        form.password.encode(), PASSWORD.encode()
    )
    if not username_ok or not password_ok:
        raise HTTPException(
            401,
            "Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {
        "access_token": create_token(),
        "token_type": "bearer",
        "expires_in": TOKEN_MINUTES * 60,
    }


@app.get(
    "/reports/attendance",
    tags=["Лабораторная №1"],
    summary="10 студентов с минимальной посещаемостью",
    dependencies=[Depends(authenticated)],
)
def attendance(
    term: Annotated[
        str, Query(min_length=1, max_length=200, examples=["целостность"])
    ],
    date_from: Annotated[date, Query(examples=["2026-09-07"])],
    date_to: Annotated[date, Query(examples=["2026-10-29"])],
):
    term = " ".join(term.split())
    if not term or date_from > date_to:
        raise HTTPException(
            422, "Укажите непустой термин и период: date_from <= date_to"
        )
    return forward_report(
        f"{LAB01_URL}/reports/attendance",
        {
            "term": term,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
        },
        "lab01",
    )


@app.get(
    "/reports/classrooms",
    tags=["Лабораторная №2"],
    summary="Вместимость аудиторий",
    dependencies=[Depends(authenticated)],
)
def classrooms(
    academic_year: Annotated[int, Query(ge=1900, le=2200, examples=[2026])],
    semester: Annotated[int, Query(ge=1, le=12, examples=[5])],
):
    return forward_report(
        f"{LAB02_URL}/reports/classrooms",
        {"academic_year": academic_year, "semester": semester},
        "lab02",
    )


@app.get(
    "/reports/hours",
    tags=["Лабораторная №3"],
    summary="Плановые и посещённые часы лекций",
    dependencies=[Depends(authenticated)],
)
def hours(
    group_code: Annotated[
        str, Query(min_length=1, max_length=32, examples=["БСБО-16-23"])
    ],
):
    group_code = group_code.strip()
    if not group_code:
        raise HTTPException(422, "Укажите код группы")
    return forward_report(
        f"{LAB03_URL}/reports/hours", {"group_code": group_code}, "lab03"
    )


def forward_report(url, parameters, audience):
    try:
        response = httpx.get(
            url,
            params=parameters,
            headers={
                "Authorization": f"Bearer {create_service_token(audience)}"
            },
            timeout=120,
        )
    except httpx.TimeoutException:
        raise HTTPException(504, "Сервис не ответил за 120 секунд")
    except httpx.RequestError:
        raise HTTPException(502, "Сервис лабораторной недоступен")
    return Response(
        response.content,
        status_code=response.status_code,
        media_type="application/json",
    )
