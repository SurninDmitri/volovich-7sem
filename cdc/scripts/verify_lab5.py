import json
import os
import time
import urllib.request

import psycopg
import redis
from neo4j import GraphDatabase
from pymongo import MongoClient

from common import ROOT, gateway_get, gateway_token, load_env, reports, wait_until


def connect_post(connect_url, path):
    req = urllib.request.Request(f"{connect_url}{path}", method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status


def neo_single(driver, query, **params):
    with driver.session(database="neo4j") as session:
        rec = session.run(query, **params).single()
        return rec.data() if rec else None


def main():
    env = {**load_env(ROOT / ".env"), **load_env(ROOT / "cdc/.env"), **os.environ}
    gw_env = load_env(ROOT / "gateway/.env")

    pg_host = env.get("PG_HOST_LOCAL", "127.0.0.1")
    pg_port = int(env.get("PG_PORT_LOCAL", env.get("PRACTICE03_PG_PORT", "5433")))
    neo_host = env.get("NEO4J_HOST_LOCAL", "127.0.0.1")
    neo_port = int(env.get("PRACTICE03_NEO4J_PORT", "7687"))
    mongo_host = env.get("MONGO_HOST_LOCAL", "127.0.0.1")
    mongo_port = int(env.get("PRACTICE03_MONGO_PORT", "27017"))
    redis_host = env.get("REDIS_HOST_LOCAL", "127.0.0.1")
    redis_port = int(env.get("PRACTICE03_REDIS_PORT", "6379"))
    gw_url = env.get("GATEWAY_URL", "http://127.0.0.1:8000")
    connect_url = env.get("CONNECT_URL_LOCAL", env.get("CONNECT_URL", "http://127.0.0.1:8083"))

    conn = psycopg.connect(
        host=pg_host,
        port=pg_port,
        dbname=env["PG_DATABASE"],
        user=env["PG_USER"],
        password=env["PG_PASSWORD"],
        autocommit=True,
    )
    neo = GraphDatabase.driver(f"bolt://{neo_host}:{neo_port}", auth=(env["NEO4J_USER"], env["NEO4J_PASSWORD"]))
    mongo = MongoClient(
        host=mongo_host,
        port=mongo_port,
        username=env["MONGO_USER"],
        password=env["MONGO_PASSWORD"],
        authSource="admin",
    )
    rcache = redis.Redis(
        host=redis_host,
        port=redis_port,
        password=env["REDIS_PASSWORD"],
        db=int(env["REDIS_DB"]),
        decode_responses=True,
    )
    db = mongo[env["MONGO_DATABASE"]]
    token = gateway_token(gw_url, gw_env)

    def group_count(gid):
        return neo_single(neo, "MATCH (g:Practice03Group {id: $gid}) RETURN count(g) AS cnt", gid=gid)["cnt"]

    def find_mongo_dept(did):
        doc = db.universities.find_one({"institutes.departments.id": did})
        if not doc:
            return None
        for inst in doc["institutes"]:
            for dept in inst["departments"]:
                if dept["id"] == did:
                    return dept
        return None

    def find_mongo_group(gid):
        doc = db.universities.find_one({"institutes.departments.specialties.groups.id": gid})
        if not doc:
            return None
        for inst in doc["institutes"]:
            for dept in inst["departments"]:
                for spec in dept["specialties"]:
                    for grp in spec["groups"]:
                        if grp["id"] == gid:
                            return dept["id"], spec["id"], grp
        return None

    student_id = None
    dept_id = None
    dept_spec_key = None
    test_group_id = None
    att_key = None
    insert_visit = (
        "INSERT INTO practice03.attendance (week_start_date, schedule_id, student_id, is_present, marked_by) "
        "VALUES (%s, %s, %s, %s, 'Lab5Test')"
    )
    visit_key = "week_start_date=%s AND schedule_id=%s AND student_id=%s"
    update_visit = "UPDATE practice03.attendance SET is_present = %s WHERE " + visit_key
    delete_visit = "DELETE FROM practice03.attendance WHERE " + visit_key

    try:
        print("1. Verify Labs 1-3 reports match exact pre-CDC baselines")
        baseline = json.loads((ROOT / "results/labs.json").read_text(encoding="utf-8"))
        assert reports(gw_url, token) == baseline, "Baseline mismatch after CDC"
        print("  [PASS] Lab 1, Lab 2, and Lab 3 match baselines")

        l2_before = baseline["lab02"]
        course = l2_before["course"]
        params = {"course_id": course["id"], **l2_before["parameters"]}

        def classrooms():
            return gateway_get(gw_url, token, "/reports/classrooms", params)

        department_id, original_name = conn.execute(
            "SELECT d.id, d.name FROM practice03.departments d "
            "JOIN practice03.courses c ON c.department_id = d.id WHERE c.id = %s",
            (course["id"],),
        ).fetchone()
        assert original_name == course["department"]
        rename = "UPDATE practice03.departments SET name = %s WHERE id = %s"
        new_name = original_name + " (CDC)"
        renamed = {**l2_before, "course": {**course, "department": new_name}}
        try:
            conn.execute(rename, (new_name, department_id))
            wait_until(lambda: classrooms() == renamed, label="Lab 2 department rename via MongoDB")
        finally:
            conn.execute(rename, (original_name, department_id))
        wait_until(lambda: classrooms() == l2_before, label="Lab 2 department restored")
        print(f"  [PASS] Department id={department_id} renamed in Lab 2 via CDC and restored")

        print("2. Neo4j: Student INSERT, group transfer, Lab 2 capacity & Lab 3 report")
        g1_id, g1_code = conn.execute(
            """
            SELECT g.id, g.code FROM practice03.study_groups g
            JOIN practice03.schedule p ON p.group_id = g.id
            JOIN practice03.lectures l ON l.id = p.lecture_id
            JOIN practice03.courses c ON c.id = l.course_id
            WHERE c.id = 17 AND c.academic_year_start = 2026 AND c.semester = 5
              AND l.requires_equipment AND p.status <> 'cancelled'
            ORDER BY g.id LIMIT 1
            """
        ).fetchone()
        g2_id, g2_code = conn.execute(
            "SELECT id, code FROM practice03.study_groups WHERE code = 'БСБО-16-23'"
        ).fetchone()

        total_listeners_before = sum(c["listener_count"] for c in l2_before["classes"])

        rb_test = "99Л5001"
        student_id = conn.execute(
            """
            INSERT INTO practice03.students
              (group_id, record_book, last_name, first_name, patronymic, email, phone, enrollment_date, status)
            VALUES (%s, %s, 'Графов', 'Пётр', 'Иванович', 'grafov.lab5@edu.mirea.ru', NULL, '2026-09-01', 'active')
            RETURNING id
            """,
            (g1_id, rb_test),
        ).fetchone()[0]

        wait_until(
            lambda: neo_single(
                neo,
                "MATCH (:Practice03:Student {id: $sid})-[:MEMBER_OF]->(g:Practice03:Group {id: $gid}) "
                "RETURN g.code AS code",
                sid=student_id,
                gid=g1_id,
            ),
            label="Neo4j INSERT student + MEMBER_OF",
        )
        wait_until(
            lambda: sum(c["listener_count"] for c in classrooms()["classes"]) > total_listeners_before,
            label="Lab 2 listener_count increased after student INSERT",
        )
        print(f"  [PASS] Student id={student_id} added to {g1_code} -> MEMBER_OF created, listeners increased")

        conn.execute("UPDATE practice03.students SET group_id = %s WHERE id = %s", (g2_id, student_id))
        wait_until(
            lambda: neo_single(
                neo,
                "MATCH (:Practice03:Student {id: $sid})-[:MEMBER_OF]->(g:Practice03:Group) "
                "RETURN collect(g.id) AS gids",
                sid=student_id,
            )["gids"]
            == [g2_id],
            label="Neo4j UPDATE student group transfer",
        )
        wait_until(lambda: rcache.hget(rb_test, "group_id") == str(g2_id), label="Redis group updated")
        l3_with_student = gateway_get(gw_url, token, "/reports/hours", {"group_code": g2_code})
        assert any(r["student"]["record_book"] == rb_test for r in l3_with_student["students"])
        print(f"  [PASS] Student transferred {g1_code}->{g2_code} -> old MEMBER_OF deleted, Lab 3 includes {rb_test}")

        print("3. Neo4j: Attendance rules (INSERT false/true, UPDATE false->true->false, DELETE)")
        sched_row = conn.execute(
            """
            SELECT p.week_start_date, p.id
            FROM practice03.schedule p
            JOIN practice03.lectures l ON l.id = p.lecture_id
            JOIN practice03.courses c ON c.id = l.course_id
            JOIN practice03.study_groups g ON g.id = p.group_id
            WHERE p.group_id = %s AND p.status = 'completed'
              AND l.lesson_type = 'lecture' AND c.department_id = g.department_id
            ORDER BY p.id LIMIT 1
            """,
            (g2_id,),
        ).fetchone()
        ws, sched_id = sched_row
        att_key = (ws, sched_id, student_id)

        def has_attended():
            rec = neo_single(
                neo,
                "MATCH (:Practice03Student {id: $sid})-[r:ATTENDED]->(:Practice03Schedule {id: $pid}) "
                "RETURN count(r) AS cnt",
                sid=student_id,
                pid=sched_id,
            )
            return rec["cnt"]

        conn.execute(insert_visit, (*att_key, False))
        time.sleep(3)
        assert has_attended() == 0, "ATTENDED must not exist when is_present=false"
        print("  [PASS] Attendance INSERT is_present=false -> no ATTENDED edge")

        conn.execute(update_visit, (True, *att_key))
        wait_until(lambda: has_attended() == 1, label="Neo4j ATTENDED created on false->true")
        l3_att = gateway_get(gw_url, token, "/reports/hours", {"group_code": g2_code})
        st_hours = sum(r["attended_hours"] for r in l3_att["students"] if r["student"]["record_book"] == rb_test)
        assert st_hours == 2, f"Expected 2 attended_hours in Lab 3, got {st_hours}"
        print("  [PASS] Attendance UPDATE false->true -> ATTENDED created & Lab 3 attended_hours=2")

        conn.execute(update_visit, (False, *att_key))
        wait_until(lambda: has_attended() == 0, label="Neo4j ATTENDED deleted on true->false")
        print("  [PASS] Attendance UPDATE true->false -> ATTENDED deleted")

        conn.execute(update_visit, (True, *att_key))
        wait_until(lambda: has_attended() == 1, label="Neo4j ATTENDED re-created before DELETE")
        conn.execute(delete_visit, att_key)
        wait_until(lambda: has_attended() == 0, label="Neo4j ATTENDED deleted on SQL DELETE")
        conn.execute(insert_visit, (*att_key, True))
        wait_until(lambda: has_attended() == 1, label="Neo4j ATTENDED created on INSERT true")
        print("  [PASS] Attendance INSERT is_present=true -> ATTENDED created")
        conn.execute(delete_visit, att_key)
        att_key = None
        wait_until(lambda: has_attended() == 0, label="Neo4j ATTENDED deleted after INSERT true")
        print("  [PASS] Attendance DELETE -> ATTENDED deleted")

        conn.execute("DELETE FROM practice03.students WHERE id = %s", (student_id,))
        deleted_sid = student_id
        student_id = None
        wait_until(
            lambda: neo_single(neo, "MATCH (s:Practice03Student {id: $sid}) RETURN s", sid=deleted_sid) is None,
            label="Neo4j student DELETE",
        )
        wait_until(lambda: not rcache.exists(rb_test), label="Redis student DELETE")
        print("  [PASS] Student DELETE -> removed from Neo4j and Redis")

        print("4. MongoDB standard PostgresHandler (INSERT / UPDATE / DELETE)")
        inst_id = conn.execute("SELECT id FROM practice03.institutes ORDER BY id LIMIT 1").fetchone()[0]
        dept_id = conn.execute(
            "INSERT INTO practice03.departments (institute_id, code, name) "
            "VALUES (%s, 'ТЕСТ-CDC', 'Тестовая кафедра CDC') RETURNING id",
            (inst_id,),
        ).fetchone()[0]
        wait_until(lambda: db.departments_cdc.find_one({"_id.id": dept_id}), label="Mongo PostgresHandler INSERT")
        conn.execute("UPDATE practice03.departments SET name = 'Обновлённая кафедра CDC' WHERE id = %s", (dept_id,))
        wait_until(
            lambda: (db.departments_cdc.find_one({"_id.id": dept_id}) or {}).get("name") == "Обновлённая кафедра CDC",
            label="Mongo PostgresHandler UPDATE",
        )
        conn.execute("DELETE FROM practice03.departments WHERE id = %s", (dept_id,))
        deleted_dept_id = dept_id
        dept_id = None
        wait_until(
            lambda: db.departments_cdc.find_one({"_id.id": deleted_dept_id}) is None,
            label="Mongo PostgresHandler DELETE",
        )
        print("  [PASS] MongoDB standard PostgresHandler INSERT/UPDATE/DELETE verified on departments_cdc")

        print("5. MongoDB custom UniversityHierarchyCdcHandler (department + specialty link + embedded study_group)")
        sp_id, existing_dep_id = conn.execute(
            "SELECT specialty_id, department_id FROM practice03.department_specialties ORDER BY department_id LIMIT 1"
        ).fetchone()
        dept_id = conn.execute(
            "INSERT INTO practice03.departments (institute_id, code, name) "
            "VALUES (%s, 'ТЕСТ-УНИВ', 'Тестовая кафедра иерархии') RETURNING id",
            (inst_id,),
        ).fetchone()[0]
        wait_until(lambda: find_mongo_dept(dept_id) is not None, label="Mongo custom CdcHandler department INSERT")
        assert find_mongo_dept(dept_id)["specialties"] == []

        conn.execute(
            "INSERT INTO practice03.department_specialties (department_id, specialty_id, is_primary) "
            "VALUES (%s, %s, false)",
            (dept_id, sp_id),
        )
        dept_spec_key = (dept_id, sp_id)
        wait_until(
            lambda: len((find_mongo_dept(dept_id) or {}).get("specialties", [])) == 1,
            label="Mongo custom CdcHandler department_specialties INSERT",
        )

        test_group_id = conn.execute(
            """
            INSERT INTO practice03.study_groups
              (specialty_id, department_id, code, training_profile, enrollment_year, curator_name)
            VALUES (%s, %s, 'ТЕСТ-01-26', 'Тестовый профиль', 2026, 'Куратор Тест')
            RETURNING id
            """,
            (sp_id, dept_id),
        ).fetchone()[0]
        wait_until(
            lambda: (find_mongo_group(test_group_id) or (None,))[0] == dept_id,
            label="Mongo custom CdcHandler study_group INSERT",
        )

        conn.execute(
            "UPDATE practice03.departments SET name = 'Тестовая кафедра иерархии (обновлена)' WHERE id = %s",
            (dept_id,),
        )
        wait_until(
            lambda: (find_mongo_dept(dept_id) or {}).get("name") == "Тестовая кафедра иерархии (обновлена)",
            label="Mongo custom CdcHandler department UPDATE",
        )
        assert len(find_mongo_dept(dept_id)["specialties"][0]["groups"]) == 1
        print(f"  [PASS] Department UPDATE preserved embedded specialty and group id={test_group_id}")

        conn.execute(
            "UPDATE practice03.study_groups SET curator_name = 'Куратор Обновлённый' WHERE id = %s",
            (test_group_id,),
        )
        wait_until(
            lambda: ((find_mongo_group(test_group_id) or (None, None, {}))[2]).get("curator_name")
            == "Куратор Обновлённый",
            label="Mongo custom CdcHandler study_group UPDATE",
        )
        assert len(find_mongo_dept(dept_id)["specialties"][0]["groups"]) == 1
        print("  [PASS] Study group UPDATE updated embedded object in-place without duplicates")

        conn.execute(
            "UPDATE practice03.study_groups SET department_id = %s WHERE id = %s",
            (existing_dep_id, test_group_id),
        )
        wait_until(
            lambda: (find_mongo_group(test_group_id) or (None,))[0] == existing_dep_id
            and len(find_mongo_dept(dept_id)["specialties"][0]["groups"]) == 0,
            label="Mongo custom CdcHandler study_group move between departments",
        )
        print(f"  [PASS] Study group moved department {dept_id}->{existing_dep_id} in MongoDB universities")

        conn.execute("DELETE FROM practice03.study_groups WHERE id = %s", (test_group_id,))
        deleted_gid = test_group_id
        test_group_id = None
        wait_until(lambda: find_mongo_group(deleted_gid) is None, label="Mongo study_group DELETE")
        wait_until(lambda: group_count(deleted_gid) == 0, label="Neo4j study_group DELETE")

        conn.execute(
            "DELETE FROM practice03.department_specialties WHERE department_id = %s AND specialty_id = %s",
            dept_spec_key,
        )
        dept_spec_key = None
        wait_until(
            lambda: len((find_mongo_dept(dept_id) or {}).get("specialties", [])) == 0,
            label="Mongo department_specialties DELETE",
        )

        conn.execute("DELETE FROM practice03.departments WHERE id = %s", (dept_id,))
        deleted_did = dept_id
        dept_id = None
        wait_until(lambda: find_mongo_dept(deleted_did) is None, label="Mongo department DELETE")
        wait_until(
            lambda: neo_single(neo, "MATCH (d:Practice03Department {id: $did}) RETURN d", did=deleted_did) is None,
            label="Neo4j department DELETE",
        )
        print("  [PASS] Study group, link, and department DELETE verified in MongoDB and Neo4j")

        print("6. Scenario 14: Connector restart & continued WAL streaming")
        for cname in ("debezium-postgres-source", "neo4j-graph-sink", "mongodb-universities-sink"):
            code = connect_post(connect_url, f"/connectors/{cname}/restart?includeTasks=true")
            assert code in (200, 202, 204), f"Restart {cname} returned {code}"
        time.sleep(5)
        test_group_id = conn.execute(
            """
            INSERT INTO practice03.study_groups
              (specialty_id, department_id, code, training_profile, enrollment_year, curator_name)
            VALUES (%s, %s, 'РЕСТ-01-26', 'Проверка рестарта', 2026, 'Куратор Рестарт')
            RETURNING id
            """,
            (sp_id, existing_dep_id),
        ).fetchone()[0]
        wait_until(
            lambda: find_mongo_group(test_group_id) is not None, label="Mongo sync after connector restart"
        )
        wait_until(
            lambda: group_count(test_group_id) == 1,
            label="Neo4j sync after connector restart",
        )
        conn.execute("DELETE FROM practice03.study_groups WHERE id = %s", (test_group_id,))
        deleted_gid2 = test_group_id
        test_group_id = None
        wait_until(lambda: find_mongo_group(deleted_gid2) is None, label="Mongo cleanup after restart test")
        wait_until(
            lambda: group_count(deleted_gid2) == 0,
            label="Neo4j cleanup after restart test",
        )
        print("  [PASS] Connectors restarted cleanly and continued processing new WAL events")

        print("7. Final post-cleanup baseline verification (Labs 1-3)")
        assert reports(gw_url, token) == baseline, "Post-cleanup mismatch"
        print("  [PASS] All three lab reports restored to exact baseline")

        print("\nALL LAB 5 & FULL INTEGRATION CHECKS PASSED!")
    finally:
        if att_key is not None:
            conn.execute(delete_visit, att_key)
        if student_id is not None:
            conn.execute("DELETE FROM practice03.students WHERE id = %s", (student_id,))
        if test_group_id is not None:
            conn.execute("DELETE FROM practice03.study_groups WHERE id = %s", (test_group_id,))
        if dept_spec_key is not None:
            conn.execute(
                "DELETE FROM practice03.department_specialties WHERE department_id = %s AND specialty_id = %s",
                dept_spec_key,
            )
        if dept_id is not None:
            conn.execute("DELETE FROM practice03.departments WHERE id = %s", (dept_id,))
        conn.close()
        neo.close()
        mongo.close()
        rcache.close()


if __name__ == "__main__":
    main()
