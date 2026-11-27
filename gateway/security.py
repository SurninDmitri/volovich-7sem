import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

SECRET = os.environ['JWT_SECRET']
USERNAME = os.environ['AUTH_USERNAME']
ISSUER = 'lab-gateway'
AUDIENCE = 'gateway'
TOKEN_MINUTES = 30
if len(SECRET.encode()) < 32:
    raise RuntimeError('JWT_SECRET должен содержать не менее 32 байт')

bearer = OAuth2PasswordBearer(tokenUrl='token')


def create_token():
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {'sub': USERNAME, 'iss': ISSUER, 'aud': AUDIENCE, 'iat': now,
         'exp': now + timedelta(minutes=TOKEN_MINUTES)},
        SECRET, algorithm='HS256',
    )


def authenticated(*, token: Annotated[str, Depends(bearer)]):
    try:
        payload = jwt.decode(
            token, SECRET, algorithms=['HS256'], issuer=ISSUER, audience=AUDIENCE,
            options={'require': ['sub', 'exp', 'iat', 'iss', 'aud']},
        )
        if payload['sub'] != USERNAME:
            raise jwt.InvalidTokenError('Unknown user')
    except jwt.InvalidTokenError:
        raise HTTPException(401, 'Недействительный или истёкший токен', headers={'WWW-Authenticate': 'Bearer'})
    return token
