import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import psycopg
import redis

from common import ROOT, gateway_get, gateway_token, load_env, wait_until

MATERIALS_DIR = ROOT / "practice03-storage/data/materials"


def es_get(es_url, path):
    try:
        with urllib.request.urlopen(f"{es_url}{path}", timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def es_search(es_url, index, query):
    req = urllib.request.Request(
        f"{es_url}/{index}/_search",
        data=json.dumps(query).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    env = {**load_env(ROOT / ".env"), **load_env(ROOT / "cdc/.env"), **os.environ}
    gw_env = load_env(ROOT / "gateway/.env")

    pg_host = env.get("PG_HOST_LOCAL", "127.0.0.1")
    pg_port = int(env.get("PG_PORT_LOCAL", env.get("PRACTICE03_PG_PORT", "5433")))
    es_url = f"http://{env.get('ES_HOST_LOCAL', '127.0.0.1')}:{env.get('PRACTICE03_ES_PORT', '9200')}"
    redis_host = env.get("REDIS_HOST_LOCAL", "127.0.0.1")
    redis_port = int(env.get("PRACTICE03_REDIS_PORT", "6379"))
    gw_url = env.get("GATEWAY_URL", "http://127.0.0.1:8000")

    conn = psycopg.connect(
        host=pg_host,
        port=pg_port,
        dbname=env["PG_DATABASE"],
        user=env["PG_USER"],
        password=env["PG_PASSWORD"],
        autocommit=True,
    )
    rcache = redis.Redis(
        host=redis_host,
        port=redis_port,
        password=env["REDIS_PASSWORD"],
        db=int(env["REDIS_DB"]),
        decode_responses=True,
    )

    token = gateway_token(gw_url, gw_env)

    def lab1_students(term):
        params = {"term": term, "date_from": "2026-09-07", "date_to": "2026-10-29"}
        return gateway_get(gw_url, token, "/reports/attendance", params)["students"]

    test_files = []
    student_id = None
    mat_id = None
    missing_mat_id = None
    att_key = None
    delete_attendance = (
        "DELETE FROM practice03.attendance WHERE week_start_date = %s AND schedule_id = %s AND student_id = %s"
    )

    try:
        slot = conn.execute(
            """
            SELECT plugin, slot_type, active FROM pg_replication_slots
            WHERE slot_name = 'architecture_labs_cdc_slot' AND database = current_database()
            """
        ).fetchone()
        assert slot == ("pgoutput", "logical", True), f"Unexpected replication slot: {slot}"
        print("[PASS] PostgreSQL: architecture_labs_cdc_slot, pgoutput, logical, active")

        print("1. Student INSERT / UPDATE (NULL + record_book rename) / DELETE")
        group_id = conn.execute("SELECT id FROM practice03.study_groups ORDER BY id LIMIT 1").fetchone()[0]
        rb1 = "99Т0001"
        rb2 = "99Т0002"
        student_id = conn.execute(
            """
            INSERT INTO practice03.students
              (group_id, record_book, last_name, first_name, patronymic, email, phone, enrollment_date, status)
            VALUES (%s, %s, 'Тестов', 'Иван', 'Петрович', 'test.cdc.lab4@edu.mirea.ru',
                    '+79001112233', '2026-09-01', 'active')
            RETURNING id
            """,
            (group_id, rb1),
        ).fetchone()[0]
        es_doc_id = urllib.parse.quote(json.dumps({"id": student_id}, separators=(",", ":")))
        student_path = f"/cdc.practice03.students/_doc/{es_doc_id}"

        card = wait_until(lambda: rcache.hgetall(rb1), label="Redis INSERT student card")
        assert rcache.type(rb1) == "hash"
        assert card["last_name"] == "Тестов"
        assert card["phone"] == "+79001112233"
        assert card["enrollment_date"] == "2026-09-01"
        wait_until(lambda: es_get(es_url, student_path)[0] == 200, label="ES INSERT student")
        print(f"  [PASS] INSERT student id={student_id}, rb={rb1} -> Redis Hash & ES synced")

        conn.execute(
            "UPDATE practice03.students SET last_name = 'Обновлённый', phone = NULL, record_book = %s WHERE id = %s",
            (rb2, student_id),
        )
        card2 = wait_until(lambda: rcache.hgetall(rb2), label="Redis UPDATE renamed student card")
        wait_until(lambda: not rcache.exists(rb1), label="Redis old record_book deleted")
        assert card2["last_name"] == "Обновлённый"
        assert card2["phone"] == ""
        wait_until(
            lambda: es_get(es_url, student_path)[1].get("_source", {}).get("last_name") == "Обновлённый",
            label="ES UPDATE student",
        )
        print(f"  [PASS] UPDATE student rb {rb1}->{rb2}, phone->NULL -> Redis & ES synced")

        conn.execute("DELETE FROM practice03.students WHERE id = %s", (student_id,))
        student_id = None
        wait_until(lambda: not rcache.exists(rb2), label="Redis DELETE student card")
        wait_until(lambda: es_get(es_url, student_path)[0] == 404, label="ES DELETE student")
        print("  [PASS] DELETE student -> removed from Redis and ES")

        print("2. Material files: INSERT / UPDATE content / Missing-file retry / DELETE + Lab 1")
        lecture_id = conn.execute(
            """
            SELECT l.id FROM practice03.lectures l
            JOIN practice03.schedule s ON s.lecture_id = l.id
            WHERE l.lesson_type = 'lecture' AND s.status = 'completed'
              AND s.scheduled_date BETWEEN '2026-09-07' AND '2026-10-29'
            ORDER BY l.id LIMIT 1
            """
        ).fetchone()[0]

        f1 = MATERIALS_DIR / "material_cdc_test_v1.txt"
        f2 = MATERIALS_DIR / "material_cdc_test_v2.txt"
        f_missing = MATERIALS_DIR / "material_cdc_test_delayed.txt"
        test_files.extend([f1, f2, f_missing])

        f1.write_text("# Тест ЛР4\nУникальный термин квантосинхронизация первого варианта.", encoding="utf-8")
        mat_id = conn.execute(
            """
            INSERT INTO practice03.lecture_materials (lecture_id, material_type, title, position, metadata)
            VALUES (%s, 'text', 'Тестовый материал ЛР4', 99,
                    '{"file_path":"material_cdc_test_v1.txt","version":1}'::jsonb)
            RETURNING id
            """,
            (lecture_id,),
        ).fetchone()[0]

        def material_matches(mid, title, file):
            code, doc = es_get(es_url, f"/practice03_materials/_doc/{mid}")
            return code == 200 and doc["_source"] == {
                "id": mid,
                "lecture_id": lecture_id,
                "material_type": "text",
                "title": title,
                "content_text": file.read_text(encoding="utf-8"),
            }

        wait_until(lambda: material_matches(mat_id, "Тестовый материал ЛР4", f1), label="ES INSERT material")
        students = wait_until(lambda: lab1_students("квантосинхронизация"), label="Lab 1 material search")
        print(f"  [PASS] INSERT material id={mat_id} -> Lab 1 found {len(students)} students")

        conn.execute(
            "UPDATE practice03.lecture_materials SET title = 'Тестовый материал ЛР4 v2' WHERE id = %s",
            (mat_id,),
        )
        wait_until(lambda: material_matches(mat_id, "Тестовый материал ЛР4 v2", f1), label="ES title UPDATE")
        print("  [PASS] UPDATE title with unchanged JSONB metadata")

        f2.write_text("# Тест ЛР4 v2\nОбновлённый термин гиперрепликация второго варианта.", encoding="utf-8")
        conn.execute(
            """
            UPDATE practice03.lecture_materials
            SET metadata = '{"file_path":"material_cdc_test_v2.txt","version":2}'::jsonb
            WHERE id = %s
            """,
            (mat_id,),
        )
        wait_until(lambda: material_matches(mat_id, "Тестовый материал ЛР4 v2", f2), label="ES JSONB UPDATE")
        students = wait_until(lambda: lab1_students("гиперрепликация"), label="Lab 1 updated material search")
        assert not lab1_students("квантосинхронизация")
        print(f"  [PASS] UPDATE metadata with unchanged title -> Lab 1 found {len(students)} students")

        if f_missing.exists():
            f_missing.unlink()
        missing_mat_id = conn.execute(
            """
            INSERT INTO practice03.lecture_materials (lecture_id, material_type, title, position, metadata)
            VALUES (%s, 'text', 'Отложенный файл ЛР4', 98,
                    '{"file_path":"material_cdc_test_delayed.txt","version":1}'::jsonb)
            RETURNING id
            """,
            (lecture_id,),
        ).fetchone()[0]
        time.sleep(3)
        code_before, _ = es_get(es_url, f"/practice03_materials/_doc/{missing_mat_id}")
        assert code_before == 404, "Missing file should not be indexed prematurely"
        f_missing.write_text("# Восстановленный файл\nТермин отказоустойчивость подтверждён.", encoding="utf-8")
        wait_until(
            lambda: material_matches(missing_mat_id, "Отложенный файл ЛР4", f_missing), label="ES delayed file retry"
        )
        print(f"  [PASS] Missing file retry succeeded after file creation (id={missing_mat_id})")

        for tf in test_files:
            if tf.exists():
                tf.unlink()
        conn.execute("DELETE FROM practice03.lecture_materials WHERE id IN (%s, %s)", (mat_id, missing_mat_id))
        for mid in (mat_id, missing_mat_id):
            wait_until(lambda: es_get(es_url, f"/practice03_materials/_doc/{mid}")[0] == 404, label="ES DELETE")
        mat_id = None
        missing_mat_id = None
        wait_until(
            lambda: es_get(es_url, "/practice03_materials/_count")[1]["count"] == 1824,
            label="ES DELETE test materials",
        )
        print("  [PASS] DELETE materials (with files already removed) -> removed from ES (count back to 1824)")

        print("3. Partitioned table attendance (composite PK) INSERT / UPDATE / DELETE")
        pair = conn.execute(
            """
            SELECT s.week_start_date, s.id, st.id
            FROM practice03.schedule s
            JOIN practice03.students st ON st.group_id = s.group_id
            WHERE s.week_start_date = '2026-11-02'
              AND NOT EXISTS (
                SELECT 1 FROM practice03.attendance a
                WHERE a.week_start_date = s.week_start_date AND a.schedule_id = s.id AND a.student_id = st.id
              )
            LIMIT 1
            """
        ).fetchone()
        ws, sched_id, st_id = pair
        conn.execute(
            "INSERT INTO practice03.attendance (week_start_date, schedule_id, student_id, is_present, marked_by) "
            "VALUES (%s, %s, %s, false, 'CDC Test')",
            pair,
        )
        att_key = pair

        def attendance_hits():
            filters = [{"term": {"schedule_id": sched_id}}, {"term": {"student_id": st_id}}]
            query = {"query": {"bool": {"filter": filters}}}
            return es_search(es_url, "cdc.practice03.attendance", query)["hits"]["hits"]

        hits = wait_until(attendance_hits, label="ES INSERT partitioned attendance")
        assert len(hits) == 1 and hits[0]["_source"]["is_present"] is False
        conn.execute(
            "UPDATE practice03.attendance SET is_present = true "
            "WHERE week_start_date = %s AND schedule_id = %s AND student_id = %s",
            pair,
        )
        wait_until(
            lambda: any(hit["_source"]["is_present"] is True for hit in attendance_hits()),
            label="ES UPDATE partitioned attendance",
        )
        updated = attendance_hits()
        assert len(updated) == 1 and updated[0]["_id"] == hits[0]["_id"]
        assert updated[0]["_source"]["marked_by"] == "CDC Test"
        conn.execute(delete_attendance, pair)
        att_key = None
        wait_until(lambda: not attendance_hits(), label="ES DELETE partitioned attendance")
        print(f"  [PASS] Attendance (week={ws}, schedule={sched_id}, student={st_id}) INSERT/UPDATE/DELETE")

        print("\nALL LAB 4 CHECKS PASSED!")
    finally:
        if att_key is not None:
            conn.execute(delete_attendance, att_key)
        if student_id is not None:
            conn.execute("DELETE FROM practice03.students WHERE id = %s", (student_id,))
        for mid in (mat_id, missing_mat_id):
            if mid is not None:
                conn.execute("DELETE FROM practice03.lecture_materials WHERE id = %s", (mid,))
        for tf in test_files:
            if tf.exists():
                tf.unlink()
        conn.close()
        rcache.close()


if __name__ == "__main__":
    main()
