import logging
import os
from pathlib import Path
from typing import Annotated

import jwt
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer
from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired
from pymongo.errors import PyMongoError

from report import run_report

SERVICE_PUBLIC_KEY = load_pem_public_key(Path(os.environ['SERVICE_PUBLIC_KEY_FILE']).read_bytes())
bearer = OAuth2PasswordBearer(tokenUrl='token')
app = FastAPI(title='Лабораторная №2', docs_url=None, redoc_url=None, openapi_url=None)


def authenticated_service(token: Annotated[str, Depends(bearer)]):
    try:
        payload = jwt.decode(
            token,
            SERVICE_PUBLIC_KEY,
            algorithms=['RS256'],
            issuer='gateway',
            audience='lab02',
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


@app.get('/reports/classrooms', dependencies=[Depends(authenticated_service)])
def classrooms(
    course_id: Annotated[int, Query(ge=1)],
    academic_year: Annotated[int, Query(ge=1900, le=2200)],
    semester: Annotated[int, Query(ge=1, le=12)],
):
    try:
        return run_report(course_id, academic_year, semester)
    except RuntimeError as error:
        raise HTTPException(409, str(error))
    except (Neo4jError, ServiceUnavailable, SessionExpired, PyMongoError):
        logging.exception('Не удалось прочитать хранилища')
        raise HTTPException(503, 'Хранилище недоступно. Проверьте контейнеры и данные.')
