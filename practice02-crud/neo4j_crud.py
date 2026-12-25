import os

from neo4j import GraphDatabase

from generate_data import GROUP, STUDENTS, COURSES, ENROLLMENTS

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = os.environ["PRACTICE03_NEO4J_PASSWORD"]


def connect():
    driver = GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USER, NEO4J_PASSWORD),
    )

    driver.verify_connectivity()
    print("Подключение к Neo4j успешно.")

    return driver


def create_storage(driver):
    print("\nCREATE STORAGE")

    with driver.session() as session:
        session.run("MATCH (n:Practice02) DETACH DELETE n")

        session.run("""
            CREATE CONSTRAINT practice02_group_code_unique IF NOT EXISTS
            FOR (g:Practice02Group)
            REQUIRE g.code IS UNIQUE
        """)

        session.run("""
            CREATE CONSTRAINT practice02_student_record_book_unique IF NOT EXISTS
            FOR (s:Practice02Student)
            REQUIRE s.record_book IS UNIQUE
        """)

        session.run("""
            CREATE CONSTRAINT practice02_course_id_unique IF NOT EXISTS
            FOR (c:Practice02Course)
            REQUIRE c.id IS UNIQUE
        """)

    print("Граф подготовлен.")


def create_graph(driver):
    print("\nCREATE")

    with driver.session() as session:
        session.run(
            """
            CREATE (g:Practice02:Practice02Group {
                code: $code,
                specialty: $specialty,
                enrollment_year: $enrollment_year
            })
            """,
            **GROUP,
        )

        for student in STUDENTS:
            session.run(
                """
                MATCH (g:Practice02Group {code: $group})

                CREATE (s:Practice02:Practice02Student {
                    record_book: $record_book,
                    first_name: $first_name,
                    last_name: $last_name,
                    email: $email
                })

                CREATE (g)-[:HAS_STUDENT]->(s)
                """,
                **student,
            )

        for course in COURSES:
            session.run(
                """
                CREATE (c:Practice02:Practice02Course {
                    id: $id,
                    name: $name,
                    description: $description,
                    semester: $semester,
                    elective: $elective
                })
                """,
                **course,
            )

        for enrollment in ENROLLMENTS:
            session.run(
                """
                MATCH (s:Practice02Student {record_book: $record_book})
                MATCH (c:Practice02Course {id: $course_id})

                CREATE (s)-[:ENROLLED_IN]->(c)
                """,
                **enrollment,
            )

    print(f"Добавлена группа: {GROUP['code']}")
    print(f"Добавлено студентов: {len(STUDENTS)}")
    print(f"Добавлено курсов: {len(COURSES)}")
    print(f"Добавлено связей студент-курс: {len(ENROLLMENTS)}")


def read_student_courses(driver, record_book):
    print("\nREAD")

    with driver.session() as session:
        result = session.run(
            """
            MATCH (s:Practice02Student)-[:ENROLLED_IN]->(c:Practice02Course)
            WHERE s.record_book = $record_book

            RETURN
                s.first_name AS first_name,
                s.last_name AS last_name,
                c.name AS course,
                c.elective AS elective

            ORDER BY c.name
            """,
            record_book=record_book,
        )

        rows = list(result)

    for row in rows:
        print(
            f"{row['first_name']} {row['last_name']} | "
            f"{row['course']} | elective={row['elective']}"
        )

    return rows


def update_student(driver, record_book):
    print("\nUPDATE")

    new_email = "new_email@example.com"

    with driver.session() as session:
        session.run(
            """
            MATCH (s:Practice02Student {record_book: $record_book})
            SET s.email = $new_email
            """,
            record_book=record_book,
            new_email=new_email,
        )

        result = session.run(
            """
            MATCH (s:Practice02Student {record_book: $record_book})
            RETURN s.email AS email
            """,
            record_book=record_book,
        )

        email = result.single()["email"]

    print(f"Новый email студента {record_book}: {email}")


def delete_student(driver, record_book):
    print("\nDELETE")

    with driver.session() as session:
        session.run(
            """
            MATCH (s:Practice02Student {record_book: $record_book})
            DETACH DELETE s
            """,
            record_book=record_book,
        )

        result = session.run(
            """
            MATCH (s:Practice02Student {record_book: $record_book})
            RETURN count(s) AS count
            """,
            record_book=record_book,
        )

        count = result.single()["count"]

    print(f"Количество найденных студентов после удаления: {count}")


def delete_storage(driver):
    print("\nDELETE STORAGE")

    with driver.session() as session:
        session.run("MATCH (n:Practice02) DETACH DELETE n").consume()
        session.run("DROP CONSTRAINT practice02_group_code_unique IF EXISTS").consume()
        session.run("DROP CONSTRAINT practice02_student_record_book_unique IF EXISTS").consume()
        session.run("DROP CONSTRAINT practice02_course_id_unique IF EXISTS").consume()

        result = session.run("""
            MATCH (n:Practice02)
            RETURN count(n) AS count
            """)

        count = result.single()["count"]

    print(f"Количество узлов после очистки графа: {count}")


def main():
    driver = connect()

    create_storage(driver)
    create_graph(driver)

    test_record_book = STUDENTS[0]["record_book"]

    read_student_courses(driver, test_record_book)
    update_student(driver, test_record_book)
    delete_student(driver, test_record_book)

    delete_storage(driver)

    driver.close()


if __name__ == "__main__":
    main()
