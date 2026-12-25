import argparse
import json
import os
import sys
from contextlib import closing
from datetime import date
from pathlib import Path

from elasticsearch.helpers import scan

ROOT = Path(__file__).resolve().parent


def search_materials(client, term):
    query = {
        "query": {
            "multi_match": {"query": term, "type": "phrase", "fields": ["title", "content_text"]}
        },
        "_source": ["lecture_id"],
    }
    materials = scan(client, index="practice03_materials", query=query)
    return sorted({material["_source"]["lecture_id"] for material in materials})


def expected_students(driver, lecture_ids, date_from, date_to):
    query = (ROOT / "queries/expected.cypher").read_text()
    with driver.session(database="neo4j", default_access_mode="READ") as session:
        return session.run(
            query,
            lecture_ids=lecture_ids,
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        ).data()


def select_attendance(connection, expected):
    query = (ROOT / "queries/attendance.sql").read_text()
    return connection.execute(query, {"expected": json.dumps(expected, default=str)}).fetchall()


def enrich_students(cache, rows):
    with cache.pipeline(transaction=False) as pipeline:
        for row in rows:
            pipeline.hgetall(row["record_book"])
        cards = pipeline.execute()

    result = []
    for row, student in zip(rows, cards, strict=True):
        if not student:
            raise RuntimeError(f"Карточка {row['record_book']} отсутствует в Redis.")
        student["id"] = int(student["id"])
        student["group_id"] = int(student["group_id"])
        result.append(
            {
                "student": {key: value or None for key, value in student.items()},
                "attendance_percent": row["attendance_percent"],
            }
        )
    return result


def run_report(term, date_from, date_to):
    import psycopg
    from psycopg.rows import dict_row
    import redis
    from neo4j import GraphDatabase
    from elasticsearch import Elasticsearch

    env = os.environ
    with (
        closing(
            Elasticsearch(
                f"http://{env['PRACTICE03_ES_HOST']}:{env['PRACTICE03_ES_PORT']}",
                request_timeout=30,
            )
        ) as es,
        closing(
            GraphDatabase.driver(
                f"bolt://{env['PRACTICE03_NEO4J_HOST']}:{env['PRACTICE03_NEO4J_PORT']}",
                auth=(env["PRACTICE03_NEO4J_USER"], env["PRACTICE03_NEO4J_PASSWORD"]),
                connection_timeout=5,
                connection_acquisition_timeout=15,
            )
        ) as neo,
        closing(
            redis.Redis(
                host=env["PRACTICE03_REDIS_HOST"],
                port=int(env["PRACTICE03_REDIS_PORT"]),
                password=env["PRACTICE03_REDIS_PASSWORD"],
                db=int(env["PRACTICE03_REDIS_DB"]),
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
        ) as cache,
        psycopg.connect(
            host=env["PRACTICE03_PG_HOST"],
            port=int(env["PRACTICE03_PG_PORT"]),
            dbname=env["PRACTICE03_PG_DATABASE"],
            user=env["PRACTICE03_PG_USER"],
            password=env["PRACTICE03_PG_PASSWORD"],
            row_factory=dict_row,
            connect_timeout=5,
        ) as connection,
    ):
        lecture_ids = search_materials(es, term)
        expected = expected_students(neo, lecture_ids, date_from, date_to)
        rows = select_attendance(connection, expected)
        students = enrich_students(cache, rows)
    return {
        "parameters": {
            "term": term,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
        },
        "students": students,
    }


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="ЛР1: 10 студентов с минимальной посещаемостью найденных лекций"
    )
    parser.add_argument("--term", required=True)
    parser.add_argument("--date-from", required=True, type=date.fromisoformat)
    parser.add_argument("--date-to", required=True, type=date.fromisoformat)
    parser.add_argument("--output", type=Path, default=ROOT / "results/latest.json")
    args = parser.parse_args()
    args.term = " ".join(args.term.split())
    if not args.term or len(args.term) > 200:
        parser.error("Термин должен содержать от 1 до 200 символов")
    if args.date_from > args.date_to:
        parser.error("Начало периода не может быть позже окончания")
    return args


def main():
    args = parse_arguments()
    try:
        report = run_report(args.term, args.date_from, args.date_to)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    except Exception as error:
        print(
            f"Выборка не выполнена ({type(error).__name__}). Проверьте подключения и хранилища.",
            file=sys.stderr,
        )
        return 1
    for row in report["students"]:
        student = row["student"]
        name = " ".join(
            student[key] for key in ("last_name", "first_name", "patronymic") if student[key]
        )
        print(f"{student['record_book']} | {name} | {row['attendance_percent']:.2f}%")
    print(f"Результат: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
