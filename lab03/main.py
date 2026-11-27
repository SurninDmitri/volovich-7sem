import logging
import os
from pathlib import Path
from typing import Annotated

import jwt
import psycopg
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer
from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired
from pymongo.errors import PyMongoError
from redis.exceptions import RedisError

from service import build_hours_report

SERVICE_PUBLIC_KEY = load_pem_public_key(Path(os.environ['SERVICE_PUBLIC_KEY_FILE']).read_bytes())
bearer = OAuth2PasswordBearer(tokenUrl='token')
app = FastAPI(title='Лабораторная №3', docs_url=None, redoc_url=None, openapi_url=None)


def authenticated_service(*, token: Annotated[str, Depends(bearer)]):
    try:
        payload = jwt.decode(
            token, SERVICE_PUBLIC_KEY, algorithms=['RS256'], issuer='gateway', audience='lab03',
            options={'require': ['sub', 'exp', 'iat', 'iss', 'aud']},
        )
        if payload['sub'] != 'gateway':
            raise jwt.InvalidTokenError('Unknown service')
    except jwt.InvalidTokenError:
        raise HTTPException(401, 'Недействительный или истёкший сервисный токен',
                            headers={'WWW-Authenticate': 'Bearer'})


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/reports/hours', dependencies=[Depends(authenticated_service)])
def hours(*, group_code: Annotated[str, Query(min_length=1, max_length=32)]):
    group_code = group_code.strip()
    if not group_code:
        raise HTTPException(422, 'Укажите код группы')
    try:
        return build_hours_report(group_code=group_code)
    except RuntimeError as error:
        raise HTTPException(409, str(error))
    except (psycopg.Error, Neo4jError, ServiceUnavailable, SessionExpired, PyMongoError, RedisError):
        logging.exception('Не удалось прочитать хранилища')
        raise HTTPException(503, 'Хранилище недоступно. Проверьте контейнеры и данные.')
