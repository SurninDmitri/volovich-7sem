from elasticsearch import Elasticsearch

from generate_data import COURSES

ELASTICSEARCH_URL = "http://localhost:9200"
INDEX_NAME = "practice02_courses"


def connect():
    client = Elasticsearch(ELASTICSEARCH_URL)

    if not client.ping():
        raise ConnectionError("Не удалось подключиться к Elasticsearch.")

    print("Подключение к Elasticsearch успешно.")

    return client


def create_storage(client):
    print("\nCREATE STORAGE")

    client.indices.delete(
        index=INDEX_NAME,
        ignore_unavailable=True,
    )

    client.indices.create(
        index=INDEX_NAME,
        mappings={
            "properties": {
                "name": {
                    "type": "text",
                },
                "description": {
                    "type": "text",
                },
                "semester": {
                    "type": "integer",
                },
                "elective": {
                    "type": "boolean",
                },
            }
        },
    )

    print(f"Создан индекс: {INDEX_NAME}")


def create_courses(client):
    print("\nCREATE")

    for course in COURSES:
        client.index(
            index=INDEX_NAME,
            id=course["id"],
            document={
                "name": course["name"],
                "description": course["description"],
                "semester": course["semester"],
                "elective": course["elective"],
            },
        )

    client.indices.refresh(index=INDEX_NAME)

    print(f"Добавлено курсов: {len(COURSES)}")


def read_course(client, course_id):
    print("\nREAD")

    response = client.get(
        index=INDEX_NAME,
        id=course_id,
    )

    course = response["_source"]

    print(f"ID: {response['_id']}")
    print(f"Название: {course['name']}")
    print(f"Описание: {course['description']}")

    return course


def full_text_search(client, text):
    print("\nFULL-TEXT SEARCH")

    response = client.search(
        index=INDEX_NAME,
        query={
            "multi_match": {
                "query": text,
                "fields": [
                    "name",
                    "description",
                ],
            }
        },
    )

    hits = response["hits"]["hits"]

    print(f"Поисковый запрос: {text}")
    print(f"Найдено документов: {len(hits)}")

    for hit in hits:
        print(f"- {hit['_source']['name']} " f"(score={hit['_score']})")

    return hits


def update_course(client, course_id):
    print("\nUPDATE")

    new_description = (
        "Проектирование современной архитектуры программных систем, "
        "работа с различными типами баз данных и распределением данных."
    )

    client.update(
        index=INDEX_NAME,
        id=course_id,
        doc={
            "description": new_description,
        },
        refresh=True,
    )

    response = client.get(
        index=INDEX_NAME,
        id=course_id,
    )

    print("Новое описание:")
    print(response["_source"]["description"])


def delete_course(client, course_id):
    print("\nDELETE")

    client.delete(
        index=INDEX_NAME,
        id=course_id,
        refresh=True,
    )

    exists = client.exists(
        index=INDEX_NAME,
        id=course_id,
    )

    print(f"Документ существует после удаления: {exists}")


def delete_storage(client):
    print("\nDELETE STORAGE")

    client.indices.delete(
        index=INDEX_NAME,
    )

    exists = client.indices.exists(
        index=INDEX_NAME,
    )

    print(f"Индекс существует после удаления: {exists}")


def main():
    client = connect()

    create_storage(client)
    create_courses(client)

    test_course_id = COURSES[0]["id"]

    read_course(client, test_course_id)

    full_text_search(
        client,
        "архитектура программных систем",
    )

    update_course(client, test_course_id)
    delete_course(client, test_course_id)

    delete_storage(client)


if __name__ == "__main__":
    main()
