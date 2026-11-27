import os
from contextlib import closing
from pathlib import Path

from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent


def build_classroom_report(*, academic_year, semester):
    with closing(GraphDatabase.driver(
        f"bolt://{os.getenv('PRACTICE03_NEO4J_HOST', 'localhost')}:"
        f"{os.getenv('PRACTICE03_NEO4J_PORT', '7687')}",
        auth=(os.environ['NEO4J_USER'], os.environ['NEO4J_PASSWORD']),
        connection_timeout=5, connection_acquisition_timeout=15,
    )) as neo:
        with neo.session(database='neo4j', default_access_mode='READ') as session:
            rows = session.run(
                (ROOT / 'queries/classrooms.cypher').read_text(encoding='utf-8'),
                academic_year=academic_year, semester=semester,
            ).data()
    rows.sort(key=lambda r: (r['course']['id'], r['lecture']['order_number'],
                             r['scheduled_date'], r['starts_at'], r['classroom']))
    return {'parameters': {'academic_year': academic_year, 'semester': semester}, 'classes': rows}
