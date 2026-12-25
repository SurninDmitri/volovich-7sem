import os
from datetime import timedelta

import psycopg
from psycopg import sql

from generate_data import (
    STUDENTS,
    COURSES,
    SCHEDULE,
    ATTENDANCE,
)

DB_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "dbname": os.environ["PRACTICE03_PG_DATABASE"],
    "user": os.environ["PRACTICE03_PG_USER"],
    "password": os.environ["PRACTICE03_PG_PASSWORD"],
}

SCHEMA_NAME = "practice02"


def connect():
    connection = psycopg.connect(**DB_CONFIG)

    with connection.cursor() as cursor:
        cursor.execute("SELECT version()")
        version = cursor.fetchone()[0]

    print("Подключение к PostgreSQL успешно.")
    print(version)

    return connection


def create_storage(connection):
    print("\nCREATE STORAGE")

    with connection.cursor() as cursor:
        cursor.execute(
            sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(
                sql.Identifier(SCHEMA_NAME)
            )
        )

        cursor.execute(
            sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(SCHEMA_NAME))
        )

        cursor.execute("""
            CREATE TABLE practice02.students (
                record_book VARCHAR(20) PRIMARY KEY,
                first_name VARCHAR(100) NOT NULL,
                last_name VARCHAR(100) NOT NULL,
                email VARCHAR(255),
                group_code VARCHAR(50) NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE practice02.courses (
                id VARCHAR(100) PRIMARY KEY,
                name VARCHAR(500) NOT NULL,
                description TEXT,
                semester INTEGER NOT NULL,
                elective BOOLEAN NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE practice02.schedule (
                lesson_id INTEGER PRIMARY KEY,
                course_id VARCHAR(100) NOT NULL
                    REFERENCES practice02.courses(id),
                group_code VARCHAR(50) NOT NULL,
                lesson_date DATE NOT NULL,
                week_start DATE NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE practice02.attendance (
                lesson_id INTEGER NOT NULL,
                record_book VARCHAR(20) NOT NULL,
                week_start DATE NOT NULL,
                is_present BOOLEAN NOT NULL,

                PRIMARY KEY (
                    lesson_id,
                    record_book,
                    week_start
                )
            )
            PARTITION BY RANGE (week_start)
        """)

        weeks = sorted({lesson["week_start"] for lesson in SCHEDULE})

        for week_start in weeks:
            week_end = week_start + timedelta(days=7)

            partition_name = f"attendance_{week_start:%Y_%m_%d}"

            query = sql.SQL("""
                CREATE TABLE {}
                PARTITION OF practice02.attendance
                FOR VALUES FROM ({}) TO ({})
            """).format(
                sql.Identifier(
                    SCHEMA_NAME,
                    partition_name,
                ),
                sql.Literal(week_start),
                sql.Literal(week_end),
            )

            cursor.execute(query)

    connection.commit()

    print(f"Создана схема: {SCHEMA_NAME}")
    print(f"Создано недельных партиций: {len(weeks)}")


def create_data(connection):
    print("\nCREATE")

    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO practice02.students (
                record_book,
                first_name,
                last_name,
                email,
                group_code
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            [
                (
                    student["record_book"],
                    student["first_name"],
                    student["last_name"],
                    student["email"],
                    student["group"],
                )
                for student in STUDENTS
            ],
        )

        cursor.executemany(
            """
            INSERT INTO practice02.courses (
                id,
                name,
                description,
                semester,
                elective
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            [
                (
                    course["id"],
                    course["name"],
                    course["description"],
                    course["semester"],
                    course["elective"],
                )
                for course in COURSES
            ],
        )

        cursor.executemany(
            """
            INSERT INTO practice02.schedule (
                lesson_id,
                course_id,
                group_code,
                lesson_date,
                week_start
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            [
                (
                    lesson["lesson_id"],
                    lesson["course_id"],
                    lesson["group"],
                    lesson["lesson_date"],
                    lesson["week_start"],
                )
                for lesson in SCHEDULE
            ],
        )

        cursor.executemany(
            """
            INSERT INTO practice02.attendance (
                lesson_id,
                record_book,
                week_start,
                is_present
            )
            VALUES (%s, %s, %s, %s)
            """,
            [
                (
                    attendance["lesson_id"],
                    attendance["record_book"],
                    attendance["week_start"],
                    attendance["is_present"],
                )
                for attendance in ATTENDANCE
            ],
        )

    connection.commit()

    print(f"Добавлено студентов: {len(STUDENTS)}")
    print(f"Добавлено курсов: {len(COURSES)}")
    print(f"Добавлено занятий: {len(SCHEDULE)}")
    print(f"Добавлено записей посещаемости: " f"{len(ATTENDANCE)}")


def read_attendance(connection, record_book):
    print("\nREAD")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                a.record_book,
                s.lesson_date,
                c.name,
                a.is_present,
                a.tableoid::regclass AS partition_name
            FROM practice02.attendance a
            JOIN practice02.schedule s
                ON s.lesson_id = a.lesson_id
            JOIN practice02.courses c
                ON c.id = s.course_id
            WHERE a.record_book = %s
            ORDER BY s.lesson_date
            """,
            (record_book,),
        )

        rows = cursor.fetchall()

    for row in rows:
        print(
            f"{row[0]} | "
            f"{row[1]} | "
            f"{row[2]} | "
            f"present={row[3]} | "
            f"{row[4]}"
        )

    return rows


def update_attendance(connection):
    print("\nUPDATE")

    attendance = ATTENDANCE[0]

    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE practice02.attendance
            SET is_present = NOT is_present
            WHERE lesson_id = %s
              AND record_book = %s
              AND week_start = %s
            RETURNING is_present
            """,
            (
                attendance["lesson_id"],
                attendance["record_book"],
                attendance["week_start"],
            ),
        )

        new_value = cursor.fetchone()[0]

    connection.commit()

    print(
        f"Новая отметка студента "
        f"{attendance['record_book']}: "
        f"is_present={new_value}"
    )


def delete_attendance(connection):
    print("\nDELETE")

    attendance = ATTENDANCE[1]

    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM practice02.attendance
            WHERE lesson_id = %s
              AND record_book = %s
              AND week_start = %s
            """,
            (
                attendance["lesson_id"],
                attendance["record_book"],
                attendance["week_start"],
            ),
        )

        deleted = cursor.rowcount

    connection.commit()

    print(f"Удалено записей посещаемости: {deleted}")


def delete_storage(connection):
    print("\nDELETE STORAGE")

    with connection.cursor() as cursor:
        cursor.execute(
            sql.SQL("DROP SCHEMA {} CASCADE").format(
                sql.Identifier(SCHEMA_NAME)
            )
        )

    connection.commit()

    print(f"Схема {SCHEMA_NAME} удалена.")


def main():
    connection = connect()

    create_storage(connection)
    create_data(connection)

    test_record_book = STUDENTS[0]["record_book"]

    read_attendance(
        connection,
        test_record_book,
    )

    update_attendance(connection)
    delete_attendance(connection)

    delete_storage(connection)

    connection.close()


if __name__ == "__main__":
    main()
