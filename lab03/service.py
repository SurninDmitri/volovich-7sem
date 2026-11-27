import os
from contextlib import closing
from pathlib import Path

import redis
from neo4j import GraphDatabase
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent


def load_student_cards(*, cache, expected):
    record_books = sorted(expected)
    with cache.pipeline(transaction=False) as pipeline:
        for record_book in record_books:
            pipeline.hgetall(record_book)
        cards = pipeline.execute()
    students = {}
    fields = {'id', 'group_id', 'record_book', 'last_name', 'first_name', 'patronymic',
              'email', 'phone', 'enrollment_date', 'status'}
    for record_book, card in zip(record_books, cards):
        identity = expected[record_book]
        if (not fields.issubset(card) or card['record_book'] != record_book
                or card['id'] != str(identity['id']) or card['group_id'] != str(identity['group_id'])):
            raise RuntimeError('Карточка студента отсутствует в Redis или не соответствует Neo4j.')
        student = {key: value or None for key, value in card.items()}
        student['id'], student['group_id'] = int(card['id']), int(card['group_id'])
        students[student['id']] = student
    return students


def build_hours_report(*, group_code):
    with closing(GraphDatabase.driver(
        f"bolt://{os.getenv('PRACTICE03_NEO4J_HOST', 'localhost')}:"
        f"{os.getenv('PRACTICE03_NEO4J_PORT', '7687')}",
        auth=(os.environ['NEO4J_USER'], os.environ['NEO4J_PASSWORD']),
        connection_timeout=5, connection_acquisition_timeout=15,
    )) as neo:
        with neo.session(database='neo4j', default_access_mode='READ') as session:
            events = session.run(
                (ROOT / 'queries/hours.cypher').read_text(encoding='utf-8'), group_code=group_code,
            ).data()
    expected, groups = {}, {}
    for event in events:
        group = event['study_group']
        groups[group['id']] = group
        members = event['students']
        for student in members:
            expected[student['record_book']] = {**student, 'group_id': group['id']}
    with closing(redis.Redis(
        host=os.getenv('PRACTICE03_REDIS_HOST', 'localhost'),
        port=int(os.getenv('PRACTICE03_REDIS_PORT', '6379')),
        password=os.environ['REDIS_PASSWORD'], db=3,
        decode_responses=True, socket_connect_timeout=5, socket_timeout=5,
    )) as cache:
        students = load_student_cards(cache=cache, expected=expected)
    course_path = 'institutes.departments.specialties.courses'
    with MongoClient(
        host=os.getenv('PRACTICE03_MONGO_HOST', 'localhost'),
        port=int(os.getenv('PRACTICE03_MONGO_PORT', '27017')),
        username=os.environ['MONGO_USER'], password=os.environ['MONGO_PASSWORD'],
        serverSelectionTimeoutMS=5000, socketTimeoutMS=30000,
    ) as mongo:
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
    totals = {}
    for event in events:
        if event['lecture_id'] not in lecture_ids:
            continue
        for member in event['students']:
            student_id, course_id = member['id'], event['course_id']
            row = totals.setdefault((student_id, course_id), {
                'student': students[student_id], 'study_group': groups[event['group_id']],
                'course': courses[course_id], 'planned_hours': 0, 'attended_hours': 0,
            })
            row['planned_hours'] += 2
            if event['status'] == 'completed' and member['is_present']:
                row['attended_hours'] += 2
    rows = list(totals.values())
    rows.sort(key=lambda r: (r['student']['id'], r['course']['academic_year_start'],
                             r['course']['semester'], r['course']['id']))
    return {'parameters': {'group_code': group_code}, 'students': rows}
