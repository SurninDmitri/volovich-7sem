import argparse
import hashlib
import json
import os
import re
import sys
from collections import defaultdict
from contextlib import ExitStack
from datetime import date, datetime, time
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parent
TARGETS = ("redis", "mongodb", "neo4j", "elasticsearch")


def build_sql(data, extend=False):
    parts = []

    def source(table, fields):
        return f"jsonb_to_recordset((SELECT body -> '{table}' FROM pg_temp.load_input)) AS x({fields})"

    def insert(table, fields, columns, expressions=None, joins=""):
        expressions = expressions or ", ".join("x." + column.strip() for column in columns.split(","))
        conflict = "\nWHERE true\nON CONFLICT DO NOTHING" if extend else ""
        parts.append(
            f"INSERT INTO practice03.{table} ({columns})\nSELECT {expressions}\n"
            f"FROM {source(table, fields)}\n{joins}{conflict};\n"
        )

    def mapping(table, fields, id_column, joins):
        parts.append(
            f"CREATE TEMP TABLE map_{table} (input_key text PRIMARY KEY, id integer UNIQUE NOT NULL) "
            f"ON COMMIT DROP;\nINSERT INTO pg_temp.map_{table}\n"
            f"SELECT x.key, {id_column} FROM {source(table, fields)}\n{joins};\n"
        )

    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    tag = "$dataset_" + hashlib.sha256(payload.encode()).hexdigest()[:24] + "$"
    parts.append(
        "BEGIN;\nSET LOCAL search_path=practice03,pg_catalog,public;\n"
        "SET LOCAL TIME ZONE 'Europe/Moscow';\n"
        "CREATE TEMP TABLE load_input (body jsonb NOT NULL) ON COMMIT DROP;\n"
        + f"INSERT INTO pg_temp.load_input VALUES ({tag}{payload}{tag}::jsonb);\n"
    )
    parts.append(
        "SELECT practice03.create_attendance_partitions(week_start_date, 1) FROM ("
        f"SELECT DISTINCT week_start_date FROM {source('schedule', 'week_start_date date')}"
        ") weeks;\n"
    )
    insert("universities", "code text, name text, short_name text, address text, website text",
           "code, name, short_name, address, website")
    insert("institutes", "code text, name text, university_code text", "university_id, code, name",
           "u.id, x.code, x.name", "JOIN practice03.universities u ON u.code=x.university_code")
    insert("departments", "code text, name text, institute_code text", "institute_id, code, name",
           "i.id, x.code, x.name", "JOIN practice03.institutes i ON i.code=x.institute_code")
    insert("specialties", "code text, name text, degree_level text, duration_years smallint",
           "code, name, degree_level, duration_years")
    insert("department_specialties", "department_code text, specialty_code text, is_primary boolean",
           "department_id, specialty_id, is_primary", "d.id, s.id, x.is_primary",
           "JOIN practice03.departments d ON d.code=x.department_code\nJOIN practice03.specialties s "
           "ON s.code=x.specialty_code")
    insert("study_groups",
           "code text, specialty_code text, department_code text, training_profile text, "
           "enrollment_year smallint, curator_name text",
           "specialty_id, department_id, code, training_profile, enrollment_year, curator_name",
           "s.id, d.id, x.code, x.training_profile, x.enrollment_year, x.curator_name",
           "JOIN practice03.specialties s ON s.code=x.specialty_code\nLEFT JOIN "
           "practice03.department_specialties ds ON ds.specialty_id=s.id AND ds.is_primary\nLEFT JOIN "
           "practice03.departments d ON d.id=ds.department_id AND d.code=x.department_code")
    insert("students",
           "group_code text, record_book text, last_name text, first_name text, patronymic text, "
           "email text, phone text, enrollment_date date, status text",
           "group_id, record_book, last_name, first_name, patronymic, email, phone, enrollment_date, status",
           "g.id, x.record_book, x.last_name, x.first_name, x.patronymic, x.email, x.phone, "
           "x.enrollment_date, x.status",
           "JOIN practice03.study_groups g ON g.code=x.group_code")
    parts.append(
        "UPDATE practice03.study_groups g SET group_leader_student_id=s.id\n"
        f"FROM {source('study_groups', 'code text, leader_email text')}\n"
        "JOIN practice03.students s ON s.email=x.leader_email WHERE g.code=x.code;\n")
    insert("courses",
           "code text, specialty_code text, department_code text, title text, description text, "
           "academic_year_start smallint, semester smallint, is_elective boolean",
           "code, specialty_id, department_id, title, description, academic_year_start, semester, is_elective",
           "x.code, sp.id, d.id, x.title, x.description, x.academic_year_start, x.semester, x.is_elective",
           "JOIN practice03.specialties sp ON sp.code=x.specialty_code\nJOIN practice03.departments d "
           "ON d.code=x.department_code")
    insert("lectures",
           "key text, course_code text, title text, annotation text, lesson_type text, order_number "
           "smallint, academic_hours smallint, tags text[], requires_equipment boolean",
           "course_id, title, annotation, lesson_type, order_number, academic_hours, tags, requires_equipment",
           "c.id, x.title, x.annotation, x.lesson_type, x.order_number, x.academic_hours, x.tags, "
           "x.requires_equipment",
           "JOIN practice03.courses c ON c.code=x.course_code")
    mapping("lectures", "key text, course_code text, order_number smallint",
            "l.id", "JOIN practice03.courses c ON c.code=x.course_code\n"
            "JOIN practice03.lectures l ON l.course_id=c.id AND l.order_number=x.order_number")
    insert("lecture_materials", "lecture_key text, position smallint, title text, material_type text, metadata jsonb",
           "lecture_id, position, title, material_type, metadata",
           "l.id, x.position, x.title, x.material_type, x.metadata",
           "JOIN pg_temp.map_lectures l ON l.input_key=x.lecture_key")
    schedule_fields = (
        "key text, lecture_key text, group_code text, scheduled_date date, week_start_date date, "
        "starts_at time, ends_at time, classroom text, teacher_name text, status text"
    )
    schedule_join = (
        "JOIN pg_temp.map_lectures l ON l.input_key=x.lecture_key\nJOIN practice03.study_groups g "
        "ON g.code=x.group_code"
    )
    insert("schedule", schedule_fields,
           "lecture_id, group_id, scheduled_date, week_start_date, starts_at, ends_at, classroom, "
           "teacher_name, status",
           "l.id, g.id, x.scheduled_date, x.week_start_date, x.starts_at, x.ends_at, x.classroom, "
           "x.teacher_name, x.status",
           schedule_join)
    mapping("schedule", schedule_fields,
            "s.id", schedule_join + "\nJOIN practice03.schedule s ON s.lecture_id=l.id AND s.group_id=g.id "
            "AND s.scheduled_date=x.scheduled_date AND s.starts_at=x.starts_at")
    if extend:
        parts.append(
            "UPDATE practice03.schedule s SET status=x.status\n"
            f"FROM {source('schedule', schedule_fields)}\n"
            "JOIN pg_temp.map_schedule m ON m.input_key=x.key\n"
            "WHERE s.id=m.id AND s.status='scheduled' AND x.status='completed';\n"
        )
    insert("attendance",
           "week_start_date date, schedule_key text, student_email text, is_present boolean, "
           "recorded_at timestamptz, marked_by text, note text",
           "week_start_date, schedule_id, student_id, is_present, recorded_at, marked_by, note",
           "x.week_start_date, s.id, st.id, x.is_present, x.recorded_at, x.marked_by, x.note",
           "JOIN pg_temp.map_schedule s ON s.input_key=x.schedule_key\nJOIN practice03.students st ON "
           "st.email=x.student_email")
    parts.append("COMMIT;\nANALYZE practice03.attendance;\n")
    return "".join(parts)


TABLES = ("universities", "institutes", "departments", "specialties", "department_specialties",
          "study_groups", "students", "courses", "lectures", "lecture_materials", "schedule")


def plain(value):
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def build_projections(raw):
    data = plain(raw)
    by_id = {name: {row["id"]: row for row in data[name]}
             for name in ("specialties", "courses", "lectures")}
    students = data["students"]
    cards = {s["record_book"]: {k: "" if v is None else str(v) for k, v in s.items()} for s in students}
    lectures_by_course = defaultdict(list)
    for lecture in data["lectures"]:
        lectures_by_course[lecture["course_id"]].append(
            {k: v for k, v in lecture.items() if k != "course_id"}
        )
    courses_by_specialty = defaultdict(list)
    for course in data["courses"]:
        course_doc = {k: v for k, v in course.items() if k not in ("department_id", "specialty_id")}
        course_doc["lectures"] = lectures_by_course[course["id"]]
        courses_by_specialty[course["department_id"], course["specialty_id"]].append(course_doc)
    specialties_by_department = defaultdict(list)
    for link in data["department_specialties"]:
        specialties_by_department[link["department_id"]].append({
            **by_id["specialties"][link["specialty_id"]],
            "is_primary": link["is_primary"],
            "courses": courses_by_specialty[link["department_id"], link["specialty_id"]],
        })
    departments_by_institute = defaultdict(list)
    for department in data["departments"]:
        departments_by_institute[department["institute_id"]].append({
            "id": department["id"], "code": department["code"], "name": department["name"],
            "specialties": specialties_by_department[department["id"]],
        })
    institutes_by_university = defaultdict(list)
    for institute in data["institutes"]:
        institutes_by_university[institute["university_id"]].append({
            "id": institute["id"], "code": institute["code"], "name": institute["name"],
            "departments": departments_by_institute[institute["id"]],
        })
    university_documents = [
        {"_id": university["id"], **university, "institutes": institutes_by_university[university["id"]]}
        for university in data["universities"]
    ]

    nodes, edges = [], []
    for table, label in (("departments", "Department"), ("specialties", "Specialty"),
                        ("courses", "Course"), ("students", "Student"),
                        ("study_groups", "Group"), ("schedule", "Schedule"), ("lectures", "Lecture")):
        for row in data[table]:
            key = f"{label}:{row['id']}"
            properties = {"key": key, **{k: v for k, v in row.items() if v is not None}}
            nodes.append(dict(key=key, label=label, properties=properties))

    def edge(kind, source, source_id, target, target_id, **properties):
        start, end = f"{source}:{source_id}", f"{target}:{target_id}"
        key = f"{kind}:{start}:{end}"
        edges.append(dict(key=key, type=kind, start=start, end=end, properties={"key": key, **properties}))

    for link in data["department_specialties"]:
        edge("TRAINS_FOR", "Department", link["department_id"], "Specialty", link["specialty_id"],
             is_primary=link["is_primary"])
    for group in data["study_groups"]:
        edge("STUDIES_SPECIALTY", "Group", group["id"], "Specialty", group["specialty_id"])
    for course in data["courses"]:
        edge("TEACHES", "Department", course["department_id"], "Course", course["id"])
        edge("IN_SPECIALTY", "Course", course["id"], "Specialty", course["specialty_id"])
    for lecture in data["lectures"]:
        edge("HAS_LESSON", "Course", lecture["course_id"], "Lecture", lecture["id"])
    group_courses = defaultdict(set)
    for event in data["schedule"]:
        if event["status"] != "cancelled":
            group_courses[event["group_id"]].add(by_id["lectures"][event["lecture_id"]]["course_id"])
        edge("HAS_SCHEDULE", "Group", event["group_id"], "Schedule", event["id"])
        edge("FOR_LECTURE", "Schedule", event["id"], "Lecture", event["lecture_id"])
    for student in students:
        edge("MEMBER_OF", "Student", student["id"], "Group", student["group_id"])
        for course_id in sorted(group_courses[student["group_id"]]):
            edge("ENROLLED_IN", "Student", student["id"], "Course", course_id)

    text_rows = json.loads((ROOT / "data/materials.json").read_text(encoding="utf-8"))
    texts = {(row["lecture_key"], row["position"]): row["content_text"] for row in text_rows}
    materials = []
    for material in data["lecture_materials"]:
        lecture = by_id["lectures"][material["lecture_id"]]
        course = by_id["courses"][lecture["course_id"]]
        key = f"{course['code']}:{lecture['order_number']:02d}"
        materials.append(dict(id=material["id"], lecture_id=lecture["id"], course_id=course["id"],
            title=material["title"], material_type=material["material_type"],
            content_text=texts[(key, material["position"])]))
    return dict(redis=cards, mongo_universities=university_documents, nodes=nodes, edges=edges, es_materials=materials)


def credentials():
    text = (ROOT.parent / "docs/database_credentials.md").read_text(encoding="utf-8")
    sections = dict(re.findall("## ([^\\n]+)\\n(.*?)(?=\\n## |\\Z)", text, re.S))

    def field(section, name):
        match = re.search(
            "^- " + re.escape(name) + ": `([^`]+)`", sections[section], re.M
        )
        return match[1]

    def value(key, section, name):
        return os.environ.get("PRACTICE03_" + key) or field(section, name)

    return {
        "pg": dict(
            host=value("PG_HOST", "PostgreSQL", "Host"),
            port=int(os.environ.get("PRACTICE03_PG_PORT", "5433")),
            dbname=value("PG_DATABASE", "PostgreSQL", "Database"),
            user=value("PG_USER", "PostgreSQL", "User"),
            password=value("PG_PASSWORD", "PostgreSQL", "Password"),
        ),
        "redis": dict(
            host=value("REDIS_HOST", "Redis", "Host"),
            port=int(value("REDIS_PORT", "Redis", "Port")),
            password=value("REDIS_PASSWORD", "Redis", "Password"),
            db=3,
        ),
        "mongo": dict(
            host=value("MONGO_HOST", "MongoDB", "Host"),
            port=int(value("MONGO_PORT", "MongoDB", "Port")),
            username=value("MONGO_USER", "MongoDB", "User"),
            password=value("MONGO_PASSWORD", "MongoDB", "Password"),
        ),
        "neo": dict(
            host=value("NEO4J_HOST", "Neo4j", "Host"),
            port=int(value("NEO4J_PORT", "Neo4j", "Bolt port")),
            user=value("NEO4J_USER", "Neo4j", "User"),
            password=value("NEO4J_PASSWORD", "Neo4j", "Password"),
        ),
        "es": dict(
            host=value("ES_HOST", "Elasticsearch", "Host"),
            port=int(value("ES_PORT", "Elasticsearch", "HTTP port")),
        ),
    }


def read_postgres(config):
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(
        **config, connect_timeout=5, row_factory=dict_row, autocommit=True
    ) as connection:
        with connection.transaction():
            connection.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            connection.execute("SET LOCAL TIME ZONE 'Europe/Moscow'")
            connection.execute("SET LOCAL statement_timeout='30s'")
            rows = {
                name: connection.execute(
                    f'SELECT * FROM practice03."{name}"'
                ).fetchall()
                for name in TABLES
            }
    return plain(rows)


def sync_redis(client, projections):
    cards = projections["redis"]
    old_keys = set(client.scan_iter()) - set(cards)
    with client.pipeline(transaction=True) as pipeline:
        for key, fields in cards.items():
            pipeline.delete(key)
            pipeline.hset(key, mapping=fields)
        if old_keys:
            pipeline.delete(*sorted(old_keys))
        pipeline.execute()
    return {"db": 3, "student_cards": len(cards), "ttl": "none"}


def sync_mongo(client, projections):
    from pymongo import ReplaceOne
    database = client["practice03"]
    documents = projections["mongo_universities"]
    database.universities.bulk_write([ReplaceOne({"_id": row["_id"]}, row, upsert=True) for row in documents])
    database.universities.delete_many({"_id": {"$nin": [row["_id"] for row in documents]}})
    database.universities.create_index("code", unique=True)
    for obsolete in ("groups", "lessons", "departments", "institutes", "courses"):
        database.drop_collection(obsolete)
    return {"database": "practice03", "universities": len(documents)}


def sync_neo(driver, projections):
    nodes, edges = (projections["nodes"], projections["edges"])
    by_label, by_type = (defaultdict(list), defaultdict(list))
    for node in nodes:
        by_label[node["label"]].append(node)
    for edge in edges:
        by_type[edge["type"]].append(edge)

    def write(transaction):
        transaction.run("MATCH (n:Practice03) DETACH DELETE n").consume()
        for label, rows in by_label.items():
            transaction.run(
                f"UNWIND $rows AS row MERGE (n:Practice03:{label} {{key: row.key}}) SET n = row.properties",
                rows=rows,
            ).consume()
        for kind, rows in by_type.items():
            transaction.run(
                "UNWIND $rows AS row MATCH (a:Practice03 {key: row.start}), (b:Practice03 {key: row.end}) "
                f"MERGE (a)-[r:{kind} {{key: row.key}}]->(b) SET r = row.properties",
                rows=rows,
            ).consume()

    with driver.session(database="neo4j") as session:
        session.run(
            "CREATE CONSTRAINT practice03_key_unique IF NOT EXISTS FOR (n:Practice03) REQUIRE n.key IS UNIQUE"
        ).consume()
        session.execute_write(write)
    return {
        "database": "neo4j",
        "label": "Practice03",
        "nodes": len(nodes),
        "relationships": len(edges),
    }


def sync_es(client, projections):
    from elasticsearch.helpers import bulk
    name = "practice03_materials"
    properties = {
        "id": {"type": "long"}, "lecture_id": {"type": "long"}, "course_id": {"type": "long"},
        "title": {"type": "text", "analyzer": "russian"},
        "content_text": {"type": "text", "analyzer": "russian"}, "material_type": {"type": "keyword"}
    }
    if not client.indices.exists(index=name):
        client.indices.create(index=name, settings={"number_of_shards": 1, "number_of_replicas": 0},
                              mappings={"dynamic": "strict", "properties": properties})
    rows = projections["es_materials"]
    bulk(client, ({"_index": name, "_id": str(row["id"]), "_source": row} for row in rows),
         chunk_size=200, raise_on_error=True)
    client.indices.refresh(index=name)
    for obsolete in ("practice03_courses", "practice03_lessons"):
        if client.indices.exists(index=obsolete):
            client.indices.delete(index=obsolete)
    return {name: len(rows)}


def connect_targets(stack, selected, config):
    import redis
    from pymongo import MongoClient
    from neo4j import GraphDatabase
    from elasticsearch import Elasticsearch

    clients = {}
    if "redis" in selected:
        client = redis.Redis(
            **config["redis"],
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=30,
        )
        stack.callback(client.close)
        clients["redis"] = client
    if "mongodb" in selected:
        client = MongoClient(
            **config["mongo"],
            authSource="admin",
            serverSelectionTimeoutMS=5000,
            socketTimeoutMS=30000,
        )
        stack.callback(client.close)
        clients["mongodb"] = client
    if "neo4j" in selected:
        neo = config["neo"]
        driver = GraphDatabase.driver(
            f"bolt://{neo['host']}:{neo['port']}",
            auth=(neo["user"], neo["password"]),
            connection_timeout=5,
            connection_acquisition_timeout=10,
        )
        stack.callback(driver.close)
        clients["neo4j"] = driver
    if "elasticsearch" in selected:
        es = config["es"]
        client = Elasticsearch(f"http://{es['host']}:{es['port']}", request_timeout=30)
        stack.callback(client.close)
        clients["elasticsearch"] = client
    return clients


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["postgres", "others", "all"])
    parser.add_argument("--only", choices=TARGETS)
    parser.add_argument("--extend", action="store_true", help="Дополнить PostgreSQL, сохраняя существующие записи и ID")
    args = parser.parse_args()
    if args.extend and args.stage != "postgres":
        parser.error("--extend применяется только к этапу postgres")
    config = {}
    try:
        config = credentials()
        if args.stage == "all":
            from generate_data import main as generate

            generate()
        if args.stage in ("postgres", "all"):
            import psycopg

            data = json.loads((ROOT / "data/dataset.json").read_text(encoding="utf-8"))
            with psycopg.connect(**config["pg"], autocommit=True) as connection:
                if args.stage == "all" and connection.execute(
                    "SELECT to_regnamespace('practice03')"
                ).fetchone()[0] is None:
                    connection.execute((ROOT / "schema.sql").read_text(encoding="utf-8"), prepare=False)
                connection.execute(build_sql(data, extend=args.extend or args.stage == "all"), prepare=False)
            print("PostgreSQL заполнен.")
        if args.stage in ("others", "all"):
            data = read_postgres(config["pg"])
            projections = build_projections(data)
            selected = (args.only,) if args.only else TARGETS
            writers = {
                "redis": sync_redis,
                "mongodb": sync_mongo,
                "neo4j": sync_neo,
                "elasticsearch": sync_es,
            }
            with ExitStack() as stack:
                clients = connect_targets(stack, selected, config)
                for name in selected:
                    result = writers[name](clients[name], projections)
                    print(name, json.dumps(result, ensure_ascii=False))
    except Exception as error:
        message = str(error)
        for section in config.values():
            if section.get("password"):
                message = message.replace(section["password"], "[скрыто]").replace(
                    quote_plus(section["password"]), "[скрыто]"
                )
        print(message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
