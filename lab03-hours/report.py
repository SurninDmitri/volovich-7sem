import os
from contextlib import closing
from pathlib import Path

import redis
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent


def read_hours(neo, group_code):
    with neo.session(database='neo4j', default_access_mode='READ') as session:
        return session.run(
            (ROOT / 'queries/hours.cypher').read_text(encoding='utf-8'),
            group_code=group_code,
        ).data()


def read_students(cache, record_books):
    with cache.pipeline(transaction=False) as pipeline:
        for record_book in record_books:
            pipeline.hgetall(record_book)
        cards = pipeline.execute()

    students = {}
    for record_book, student in zip(record_books, cards, strict=True):
        if not student:
            raise RuntimeError(f'Карточка {record_book} отсутствует в Redis.')
        student['id'] = int(student['id'])
        student['group_id'] = int(student['group_id'])
        students[record_book] = {key: None if value == '' else value for key, value in student.items()}
    return students


def run_report(group_code):
    env = os.environ

    with closing(
        GraphDatabase.driver(
            f"bolt://{env['PRACTICE03_NEO4J_HOST']}:{env['PRACTICE03_NEO4J_PORT']}",
            auth=(env['PRACTICE03_NEO4J_USER'], env['PRACTICE03_NEO4J_PASSWORD']),
            connection_timeout=5,
            connection_acquisition_timeout=15,
        )
    ) as neo:
        rows = read_hours(neo, group_code)

    record_books = sorted({row['record_book'] for row in rows})
    with closing(
        redis.Redis(
            host=env['PRACTICE03_REDIS_HOST'],
            port=int(env['PRACTICE03_REDIS_PORT']),
            password=env['PRACTICE03_REDIS_PASSWORD'],
            db=int(env['PRACTICE03_REDIS_DB']),
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
    ) as cache:
        students = read_students(cache, record_books)
    for row in rows:
        row['student'] = students[row.pop('record_book')]
    rows.sort(
        key=lambda row: (
            row['student']['id'],
            row['course']['academic_year_start'],
            row['course']['semester'],
            row['course']['id'],
        )
    )
    return {'parameters': {'group_code': group_code}, 'students': rows}
