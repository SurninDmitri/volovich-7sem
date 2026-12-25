import os

import redis

from generate_data import STUDENTS

REDIS_HOST = "localhost"
REDIS_PORT = 6379
REDIS_PASSWORD = os.environ["PRACTICE03_REDIS_PASSWORD"]
REDIS_DB = 1


def connect():
    client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        db=REDIS_DB,
        decode_responses=True,
    )

    client.ping()
    print("Подключение к Redis успешно.")

    return client


def create_students(client):
    print("\nCREATE")

    for student in STUDENTS:
        record_book = student["record_book"]

        client.hset(
            record_book,
            mapping={
                "first_name": student["first_name"],
                "last_name": student["last_name"],
                "email": student["email"],
                "group": student["group"],
            },
        )

    print(f"Добавлено студентов: {len(STUDENTS)}")


def read_student(client, record_book):
    print("\nREAD")

    student = client.hgetall(record_book)

    print(f"Ключ: {record_book}")
    print(student)

    return student


def update_student(client, record_book):
    print("\nUPDATE")

    client.hset(
        record_book,
        mapping={
            "email": "new_email@example.com",
        },
    )

    print(f"Студент {record_book} обновлён:")
    print(client.hgetall(record_book))


def delete_student(client, record_book):
    print("\nDELETE")

    deleted = client.delete(record_book)

    print(f"Удалено ключей: {deleted}")
    print(f"Существует после удаления: {client.exists(record_book)}")


def delete_storage(client):
    print("\nDELETE STORAGE")

    client.flushdb()

    print(f"Количество ключей после FLUSHDB: {client.dbsize()}")


def main():
    client = connect()

    client.flushdb()

    create_students(client)

    test_record_book = STUDENTS[0]["record_book"]

    read_student(client, test_record_book)
    update_student(client, test_record_book)
    delete_student(client, test_record_book)

    delete_storage(client)


if __name__ == "__main__":
    main()
