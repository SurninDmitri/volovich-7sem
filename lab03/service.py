import importlib.util
import json
from contextlib import closing
from pathlib import Path

import psycopg
import redis
from neo4j import GraphDatabase
from psycopg.rows import dict_row
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent


def load_student_cards(*, cache, expected, pg_config):
    record_books = sorted(expected)
    with cache.pipeline(transaction=False) as pipeline:
        for record_book in record_books:
            pipeline.hgetall(record_book)
        cards = pipeline.execute()
    students, missing = {}, []
    fields = {'id', 'group_id', 'record_book', 'last_name', 'first_name', 'patronymic',
              'email', 'phone', 'enrollment_date', 'status'}
    for record_book, card in zip(record_books, cards):
        identity = expected[record_book]
        if (not fields.issubset(card) or card['record_book'] != record_book
                or card['id'] != str(identity['id']) or card['group_id'] != str(identity['group_id'])):
            missing.append(record_book)
            continue
        student = {key: value or None for key, value in card.items()}
        student['id'], student['group_id'] = int(card['id']), int(card['group_id'])
        students[student['id']] = student
    if missing:
        with psycopg.connect(**pg_config, row_factory=dict_row, connect_timeout=5) as connection:
            rows = connection.execute(
                'SELECT * FROM practice03.students WHERE record_book = ANY(%s)', (missing,),
            ).fetchall()
        with cache.pipeline(transaction=True) as pipeline:
            for student in rows:
                identity = expected[student['record_book']]
                if student['id'] != identity['id'] or student['group_id'] != identity['group_id']:
                    raise RuntimeError('Студент в Neo4j не соответствует PostgreSQL.')
                student['enrollment_date'] = student['enrollment_date'].isoformat()
                students[student['id']] = student
                card = {key: '' if value is None else str(value) for key, value in student.items()}
                pipeline.hset(student['record_book'], mapping=card)
            pipeline.execute()
    if len(students) != len(expected):
        raise RuntimeError('Карточка студента отсутствует в Redis и PostgreSQL.')
    return students


def build_hours_report(*, group_code):
    path = ROOT.parent / 'practice03-storage/load_data.py'
    spec = importlib.util.spec_from_file_location('storage_configuration', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = module.credentials()
    with closing(GraphDatabase.driver(
        f"bolt://{config['neo']['host']}:{config['neo']['port']}",
        auth=(config['neo']['user'], config['neo']['password']),
        connection_timeout=5, connection_acquisition_timeout=15,
    )) as neo:
        with neo.session(database='neo4j', default_access_mode='READ') as session:
            events = session.run(
                (ROOT / 'queries/hours.cypher').read_text(encoding='utf-8'), group_code=group_code,
            ).data()
    expected, groups = {}, {}
    for event in events:
        group = event.pop('study_group')
        groups[group['id']] = group
        members = event.pop('students')
        event['student_ids'] = [student['id'] for student in members]
        for student in members:
            expected[student['record_book']] = {**student, 'group_id': group['id']}
    with closing(redis.Redis(
        **config['redis'], decode_responses=True, socket_connect_timeout=5, socket_timeout=5,
    )) as cache:
        students = load_student_cards(cache=cache, expected=expected, pg_config=config['pg'])
    course_path = 'institutes.departments.specialties.courses'
    with MongoClient(**config['mongo'], serverSelectionTimeoutMS=5000, socketTimeoutMS=30000) as mongo:
        documents = mongo.practice03.universities.aggregate([
            {'$unwind': '$institutes'},
            {'$unwind': '$institutes.departments'},
            {'$unwind': '$institutes.departments.specialties'},
            {'$unwind': '$' + course_path},
            {'$unwind': '$' + course_path + '.lectures'},
            {'$match': {
                course_path + '.lectures.id': {'$in': sorted({e['lecture_id'] for e in events})},
                course_path + '.lectures.tags': 'special_discipline',
            }},
            {'$project': {
                '_id': 0, 'course': '$' + course_path,
                'department_id': '$institutes.departments.id',
                'specialty_id': '$institutes.departments.specialties.id',
            }},
        ])
        courses, lecture_ids = {}, set()
        for document in documents:
            course = document['course']
            lecture_ids.add(course.pop('lectures')['id'])
            course['department_id'] = document['department_id']
            course['specialty_id'] = document['specialty_id']
            courses[course['id']] = course
    events = [e for e in events if e['lecture_id'] in lecture_ids]
    with psycopg.connect(**config['pg'], row_factory=dict_row, connect_timeout=5) as connection:
        rows = connection.execute(
            (ROOT / 'queries/hours.sql').read_text(encoding='utf-8'), {'events': json.dumps(events)},
        ).fetchall()
    for row in rows:
        row['student'] = students[row.pop('student_id')]
        row['study_group'] = groups[row['student']['group_id']]
        row['course'] = courses[row.pop('course_id')]
    rows.sort(key=lambda r: (r['student']['id'], r['course']['academic_year_start'],
                             r['course']['semester'], r['course']['id']))
    return {'parameters': {'group_code': group_code}, 'students': rows}
