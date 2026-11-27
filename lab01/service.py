import argparse
import importlib.util
import json
import sys
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from elasticsearch.helpers import scan

ROOT = Path(__file__).resolve().parent


def configuration():
    path = ROOT.parent / "practice03-storage/load_data.py"
    spec = importlib.util.spec_from_file_location(
        "storage_configuration", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.credentials()


def search_materials(*, client, term):
    query = {
        "query": {"multi_match": {"query": term, "fields": ["title", "content_text"]}},
        "_source": ["lecture_id"],
    }
    materials = scan(client, index="practice03_materials", query=query)
    return sorted({material["_source"]["lecture_id"] for material in materials})


def expected_students(*, driver, lecture_ids, date_from, date_to):
    query = (ROOT / "queries/expected.cypher").read_text()
    with driver.session(
        database="neo4j", default_access_mode="READ"
    ) as session:
        return session.run(
            query,
            lecture_ids=lecture_ids,
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        ).data()


def calculate_attendance(*, connection, events, date_from, date_to):
    query = (ROOT / "queries/attendance.sql").read_text()
    rows = connection.execute(
        query,
        {
            "events": json.dumps(events),
            "week_from": date_from - timedelta(days=date_from.weekday()),
            "week_after": date_to - timedelta(days=date_to.weekday()) + timedelta(days=7),
        },
    ).fetchall()
    expected_count = rows[0]["total_expected"] if rows else 0
    if expected_count != sum(len(row["student_ids"]) for row in events):
        raise RuntimeError(
            "Расписание или состав групп Neo4j расходятся с PostgreSQL. Обновите представления."
        )
    return [row for row in rows if row["attendance_percent"] is not None]


def enrich_students(*, cache, rows):
    with cache.pipeline(transaction=False) as pipeline:
        for row in rows:
            pipeline.hgetall(row["record_book"])
        cards = pipeline.execute()
    result = []
    fields = {
        "id", "group_id", "record_book", "last_name", "first_name", "patronymic",
        "email", "phone", "enrollment_date", "status",
    }
    for row, card in zip(rows, cards):
        if (
            not fields.issubset(card)
            or card["id"] != str(row["student_id"])
            or card["group_id"] != str(row["group_id"])
            or card["record_book"] != row["record_book"]
        ):
            raise RuntimeError(
                "Карточка Redis отсутствует или не соответствует PostgreSQL. Обновите представления."
            )
        student = {key: value or None for key, value in card.items()}
        student["id"] = int(card["id"])
        student["group_id"] = int(card["group_id"])
        result.append(
            {
                "student": student,
                "attendance_percent": row["attendance_percent"],
            }
        )
    return result


def build_attendance_report(*, term, date_from, date_to):
    import psycopg
    from psycopg.rows import dict_row
    import redis
    from neo4j import GraphDatabase
    from elasticsearch import Elasticsearch

    config = configuration()
    with (
        closing(Elasticsearch(
            f"http://{config['es']['host']}:{config['es']['port']}", request_timeout=30,
        )) as es,
        closing(GraphDatabase.driver(
            f"bolt://{config['neo']['host']}:{config['neo']['port']}",
            auth=(config["neo"]["user"], config["neo"]["password"]),
            connection_timeout=5, connection_acquisition_timeout=15,
        )) as neo,
        closing(redis.Redis(
            **config["redis"], decode_responses=True, socket_connect_timeout=5, socket_timeout=5,
        )) as cache,
        psycopg.connect(**config["pg"], row_factory=dict_row, connect_timeout=5) as connection,
    ):
        lecture_ids = search_materials(client=es, term=term)
        events = expected_students(driver=neo, lecture_ids=lecture_ids, date_from=date_from, date_to=date_to)
        rows = calculate_attendance(connection=connection, events=events, date_from=date_from, date_to=date_to)
        students = enrich_students(cache=cache, rows=rows)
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
    parser.add_argument(
        "--output", type=Path, default=ROOT / "results/latest.json"
    )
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
        report = build_attendance_report(term=args.term, date_from=args.date_from, date_to=args.date_to)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        )
    except Exception as error:
        print(
            f"Выборка не выполнена ({type(error).__name__}). Проверьте подключения и хранилища.",
            file=sys.stderr,
        )
        return 1
    for row in report["students"]:
        student = row["student"]
        name = " ".join(
            student[key]
            for key in ("last_name", "first_name", "patronymic")
            if student[key]
        )
        print(
            f"{student['record_book']} | {name} | {row['attendance_percent']:.2f}%"
        )
    print(f"Результат: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
