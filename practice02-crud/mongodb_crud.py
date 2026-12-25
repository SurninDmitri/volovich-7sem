import os

from pymongo import MongoClient

from generate_data import GROUP, STUDENTS

DB_NAME = "practice02"
COLLECTION_NAME = "groups"


def connect():
    client = MongoClient(
        username=os.environ["PRACTICE03_MONGO_USER"],
        password=os.environ["PRACTICE03_MONGO_PASSWORD"],
        authSource="admin",
    )

    client.admin.command("ping")
    print("Подключение к MongoDB успешно.")

    return client


def create_storage(client):
    print("\nCREATE STORAGE")

    client.drop_database(DB_NAME)

    db = client[DB_NAME]
    db.create_collection(COLLECTION_NAME)

    print(f"Создана база: {DB_NAME}")
    print(f"Создана коллекция: {COLLECTION_NAME}")

    return db[COLLECTION_NAME]


def create_group(collection):
    print("\nCREATE")

    group_document = {
        "_id": GROUP["code"],
        "specialty": GROUP["specialty"],
        "enrollment_year": GROUP["enrollment_year"],
        "students": STUDENTS,
    }

    collection.insert_one(group_document)

    print(f"Добавлена группа: {GROUP['code']}")
    print(f"Количество студентов: {len(STUDENTS)}")


def read_group(collection, group_code):
    print("\nREAD")

    group = collection.find_one({"_id": group_code})

    print(f"Группа: {group['_id']}")
    print(f"Специальность: {group['specialty']}")
    print(f"Студентов: {len(group['students'])}")

    return group


def update_group(collection, group_code):
    print("\nUPDATE")

    record_book = STUDENTS[0]["record_book"]

    result = collection.update_one(
        {
            "_id": group_code,
            "students.record_book": record_book,
        },
        {
            "$set": {
                "students.$.email": "new_email@example.com",
            }
        },
    )

    print(f"Изменено документов: {result.modified_count}")

    group = collection.find_one({"_id": group_code})

    student = next(
        student
        for student in group["students"]
        if student["record_book"] == record_book
    )

    print(f"Новый email студента {record_book}: " f"{student['email']}")


def delete_group(collection, group_code):
    print("\nDELETE")

    result = collection.delete_one({"_id": group_code})

    print(f"Удалено документов: {result.deleted_count}")

    group = collection.find_one({"_id": group_code})

    print(f"Документ после удаления: {group}")


def delete_storage(client):
    print("\nDELETE STORAGE")

    client.drop_database(DB_NAME)

    print(f"База {DB_NAME} удалена.")


def main():
    client = connect()

    collection = create_storage(client)

    create_group(collection)
    read_group(collection, GROUP["code"])
    update_group(collection, GROUP["code"])
    delete_group(collection, GROUP["code"])

    delete_storage(client)

    client.close()


if __name__ == "__main__":
    main()
