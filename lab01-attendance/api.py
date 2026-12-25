import logging
import os
from datetime import date
from pathlib import Path
from typing import Annotated

import jwt
import psycopg
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from redis.exceptions import RedisError
from elastic_transport import TransportError
from elasticsearch import ApiError
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer
from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired

from report import run_report

SERVICE_PUBLIC_KEY = load_pem_public_key(Path(os.environ['SERVICE_PUBLIC_KEY_FILE']).read_bytes())
bearer = OAuth2PasswordBearer(tokenUrl='token')
app = FastAPI(title='Лабораторная №1', docs_url=None, redoc_url=None, openapi_url=None)


def authenticated_service(token: Annotated[str, Depends(bearer)]):
    try:
        payload = jwt.decode(
            token,
            SERVICE_PUBLIC_KEY,
            algorithms=['RS256'],
            issuer='gateway',
            audience='lab01',
            options={'require': ['sub', 'exp', 'iat', 'iss', 'aud']},
        )
        if payload['sub'] != 'gateway':
            raise jwt.InvalidTokenError('Unknown service')
    except jwt.InvalidTokenError:
        raise HTTPException(
            401,
            'Недействительный или истёкший сервисный токен',
            headers={'WWW-Authenticate': 'Bearer'},
        )


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/reports/attendance', dependencies=[Depends(authenticated_service)])
def attendance(
    term: Annotated[str, Query(min_length=1, max_length=200)], date_from: date, date_to: date
):
    term = ' '.join(term.split())
    if not term or date_from > date_to:
        raise HTTPException(422, 'Укажите непустой термин и период: date_from <= date_to')
    try:
        return run_report(term, date_from, date_to)
    except RuntimeError as error:
        raise HTTPException(409, str(error))
    except (
        psycopg.Error,
        RedisError,
        TransportError,
        ApiError,
        Neo4jError,
        ServiceUnavailable,
        SessionExpired,
    ):
        logging.exception('Не удалось прочитать хранилища')
        raise HTTPException(
            503, 'Хранилище недоступно. Проверьте контейнеры и синхронизацию данных.'
        )
