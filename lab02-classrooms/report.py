import os
from contextlib import closing
from pathlib import Path

from neo4j import GraphDatabase
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent


def read_organization(mongo, department_id, specialty_id):
    documents = list(mongo.practice03.universities.aggregate([
        {'$unwind': '$institutes'},
        {'$unwind': '$institutes.departments'},
        {'$match': {'institutes.departments.id': department_id}},
        {'$unwind': '$institutes.departments.specialties'},
        {'$match': {'institutes.departments.specialties.id': specialty_id}},
        {
            '$project': {
                '_id': 0,
                'university': '$name',
                'institute': '$institutes.name',
                'department': '$institutes.departments.name',
                'specialty': '$institutes.departments.specialties.name',
            }
        },
    ]))
    if not documents:
        raise RuntimeError(
            f'Кафедра {department_id} и специальность {specialty_id} отсутствуют в MongoDB.'
        )
    return documents[0]


def run_report(course_id, academic_year, semester):
    env = os.environ
    with closing(
        GraphDatabase.driver(
            f"bolt://{env['PRACTICE03_NEO4J_HOST']}:{env['PRACTICE03_NEO4J_PORT']}",
            auth=(env['PRACTICE03_NEO4J_USER'], env['PRACTICE03_NEO4J_PASSWORD']),
            connection_timeout=5,
            connection_acquisition_timeout=15,
        )
    ) as neo:
        with neo.session(database='neo4j', default_access_mode='READ') as session:
            classes = session.run(
                (ROOT / 'queries/classrooms.cypher').read_text(encoding='utf-8'),
                course_id=course_id,
                academic_year=academic_year,
                semester=semester,
            ).data()
    organization = {}
    if classes:
        department_id = classes[0]['department_id']
        specialty_id = classes[0]['specialty_id']
        for row in classes:
            row.pop('department_id')
            row.pop('specialty_id')
        with MongoClient(
            host=env['PRACTICE03_MONGO_HOST'],
            port=int(env['PRACTICE03_MONGO_PORT']),
            username=env['PRACTICE03_MONGO_USER'],
            password=env['PRACTICE03_MONGO_PASSWORD'],
            serverSelectionTimeoutMS=5000,
            socketTimeoutMS=30000,
        ) as mongo:
            organization = read_organization(mongo, department_id, specialty_id)
    return {
        'parameters': {
            'academic_year': academic_year,
            'semester': semester,
        },
        'course': {'id': course_id, **organization},
        'classes': classes,
    }
