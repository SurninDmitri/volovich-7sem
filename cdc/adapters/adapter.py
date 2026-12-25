import json
import logging
import os
import time
from datetime import date, timedelta
from pathlib import Path

from kafka import KafkaConsumer, KafkaProducer
from kafka.structs import OffsetAndMetadata

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("cdc-adapter")

BOOTSTRAP = os.environ["KAFKA_BOOTSTRAP_SERVERS"]
MATERIALS_DIR = Path(os.environ["MATERIALS_DIR"]).resolve()
TOPIC_MATERIALS_SRC = "cdc.practice03.lecture_materials"
TOPIC_MATERIALS_DST = "practice03_materials"
TOPIC_STUDENTS_SRC = "cdc.practice03.students"
TOPIC_STUDENTS_UPSERT = "practice03_student_cards_upsert"
TOPIC_STUDENTS_DELETE = "practice03_student_cards_delete"


def send_and_wait(producer, topic, key, value):
    data = None if value is None else json.dumps(value, ensure_ascii=False).encode()
    producer.send(topic, key=str(key).encode(), value=data).get(timeout=15)


def handle_material_event(producer, payload):
    if payload["op"] == "d":
        send_and_wait(producer, TOPIC_MATERIALS_DST, payload["before"]["id"], None)
        return

    row = payload["after"]
    metadata = json.loads(row["metadata"])
    path = (MATERIALS_DIR / metadata["file_path"]).resolve()
    if not path.is_relative_to(MATERIALS_DIR):
        raise ValueError(f"Файл за пределами каталога материалов: {path}")

    doc = {
        "id": row["id"],
        "lecture_id": row["lecture_id"],
        "title": row["title"],
        "material_type": row["material_type"],
        "content_text": path.read_text(encoding="utf-8"),
    }
    send_and_wait(producer, TOPIC_MATERIALS_DST, row["id"], doc)


def handle_student_event(producer, payload):
    before, after = payload["before"], payload["after"]
    if before and (not after or before["record_book"] != after["record_book"]):
        send_and_wait(producer, TOPIC_STUDENTS_DELETE, before["record_book"], {"deleted": True})
    if after:
        card = {key: "" if value is None else str(value) for key, value in after.items()}
        card["enrollment_date"] = (date(1970, 1, 1) + timedelta(days=after["enrollment_date"])).isoformat()
        send_and_wait(producer, TOPIC_STUDENTS_UPSERT, after["record_book"], card)


def main():
    producer = KafkaProducer(bootstrap_servers=BOOTSTRAP, acks="all", retries=5)
    consumer = KafkaConsumer(
        TOPIC_MATERIALS_SRC,
        TOPIC_STUDENTS_SRC,
        bootstrap_servers=BOOTSTRAP,
        group_id="architecture-labs-cdc-adapter",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        max_poll_records=100,
    )
    log.info("Адаптер читает %s и %s", TOPIC_MATERIALS_SRC, TOPIC_STUDENTS_SRC)

    while True:
        for partition, records in consumer.poll(timeout_ms=1000).items():
            for msg in records:
                if msg.value is not None:
                    payload = json.loads(msg.value)["payload"]
                    if msg.topic == TOPIC_MATERIALS_SRC:
                        while True:
                            try:
                                handle_material_event(producer, payload)
                                break
                            except OSError as exc:
                                log.warning("Ошибка чтения файла, повтор через 5 секунд: %s", exc)
                                time.sleep(5)
                    else:
                        handle_student_event(producer, payload)

                # После ошибки доставки контейнер перезапустится с неподтверждённого события.
                consumer.commit({partition: OffsetAndMetadata(msg.offset + 1, "")})


if __name__ == "__main__":
    main()
