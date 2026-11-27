import importlib.util
import json
from contextlib import closing
from pathlib import Path

import psycopg
from neo4j import GraphDatabase
from psycopg.rows import dict_row
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent


def build_classroom_report(*, academic_year, semester):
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
            classes = session.run(
                (ROOT / 'queries/classrooms.cypher').read_text(encoding='utf-8'),
                academic_year=academic_year, semester=semester,
            ).data()
    course_path = 'institutes.departments.specialties.courses'
    descriptions = {}
    with MongoClient(**config['mongo'], serverSelectionTimeoutMS=5000, socketTimeoutMS=30000) as mongo:
        documents = mongo.practice03.universities.aggregate([
            {'$unwind': '$institutes'},
            {'$unwind': '$institutes.departments'},
            {'$unwind': '$institutes.departments.specialties'},
            {'$unwind': '$' + course_path},
            {'$unwind': '$' + course_path + '.lectures'},
            {'$match': {course_path + '.lectures.id': {'$in': sorted({p['lecture_id'] for p in classes})}}},
            {'$project': {
                '_id': 0, 'course': '$' + course_path,
                'department_id': '$institutes.departments.id',
                'specialty_id': '$institutes.departments.specialties.id',
            }},
        ])
        for document in documents:
            course = document['course']
            lecture = course.pop('lectures')
            lecture['course_id'] = course['id']
            course['department_id'] = document['department_id']
            course['specialty_id'] = document['specialty_id']
            descriptions[lecture['id']] = {'course': course, 'lecture': lecture}
    missing = [p for p in classes if p['lecture_id'] not in descriptions]
    if missing:
        with psycopg.connect(**config['pg'], row_factory=dict_row, connect_timeout=5) as connection:
            rows = connection.execute(
                (ROOT / 'queries/classrooms.sql').read_text(encoding='utf-8'),
                {'classes': json.dumps(missing)},
            ).fetchall()
        for row in rows:
            descriptions[row['lecture']['id']] = {'course': row['course'], 'lecture': row['lecture']}
    rows = []
    for event in classes:
        if event['lecture_id'] not in descriptions:
            raise RuntimeError('Описание занятия отсутствует в MongoDB и PostgreSQL.')
        rows.append({**descriptions[event['lecture_id']],
                     **{key: value for key, value in event.items() if key not in ('course_id', 'lecture_id')}})
    rows.sort(key=lambda r: (r['course']['id'], r['lecture']['order_number'],
                             r['scheduled_date'], r['starts_at'], r['classroom']))
    return {'parameters': {'academic_year': academic_year, 'semester': semester}, 'classes': rows}
