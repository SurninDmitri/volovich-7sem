# architecture-labs

[Подробное руководство по архитектуре, генератору, API Gateway и ЛР1–5](РАЗБОР_ЛАБОРАТОРНЫХ.md) — последовательный разбор текущего кода с запросами, примерами JSON и полными цепочками обработки.

Лабораторные работы 1-5 используют учебные данные ПР3 и хранилища из ПР1. PostgreSQL хранит исходные записи. ЛР1-3 читают PostgreSQL и специализированные проекции. После первоначальной загрузки проекции отчётов обновляются через CDC.

## ПР1. Запуск хранилищ

Нужны Docker Compose, Python 3.12 или новее и OpenSSL. Выполняйте команды из корня проекта.

Скопируйте `.env.example` в `.env` при первом запуске. Замените значения `change_me` отдельными локальными паролями. Пароль Neo4j должен содержать не менее восьми символов. Для интерфейсов из профиля `tools` заполните `PGADMIN_PASSWORD` и `MONGO_EXPRESS_PASSWORD`.

```bash
docker compose --env-file .env -f practice01-databases/all-in-one/docker-compose.yml up -d --wait
docker compose --env-file .env -f practice01-databases/all-in-one/docker-compose.yml ps
```

Compose создаёт сеть `architecture-labs_default` и отдельные тома хранилищ. У Neo4j отдельный том логов. Логи контейнеров доступны через `docker compose --env-file .env -f practice01-databases/all-in-one/docker-compose.yml logs`. Опубликованные порты ограничены адресом `127.0.0.1`.

| СУБД | Порт на хосте | Служба в сети Compose |
|---|---:|---|
| PostgreSQL | 5433 | `postgres:5432` |
| Redis | 6379 | `redis:6379` |
| MongoDB | 27017 | `mongodb:27017` |
| Neo4j | 7687, 7474 | `neo4j:7687`, `neo4j:7474` |
| Elasticsearch | 9200 | `elasticsearch:9200` |

При необходимости запускайте служебные интерфейсы выборочно. Redis Commander доступен на порту 8081, Mongo Express на 8082, pgAdmin на 8084 и Kibana на 5601.

```bash
docker compose --env-file .env -f practice01-databases/all-in-one/docker-compose.yml up -d pgadmin
```

[Отчёт ПР1](practice01-databases/report.md).

## ПР2. CRUD

Каждый скрипт создаёт учебное хранилище, добавляет данные, читает и изменяет запись, затем удаляет запись и хранилище. ПР2 использует Redis DB 1, базу MongoDB `practice02`, отдельные метки Neo4j, отдельный индекс Elasticsearch и схему PostgreSQL `practice02`. В сценарии ПР2 граф связывает студента с выбранным курсом.

```bash
python3 -m venv practice02-crud/.venv
practice02-crud/.venv/bin/python -m pip install -r practice02-crud/requirements.txt
(
  set -a
  . ./.env
  set +a
  for script in practice02-crud/*_crud.py; do
    practice02-crud/.venv/bin/python "$script" || exit 1
  done
)
```

[Отчёт ПР2](practice02-crud/report.md).

## ПР3. Генерация и первичная загрузка

Команда создаёт учебный набор и файлы материалов, заполняет PostgreSQL и загружает проекции. Используйте её до подключения CDC.

```bash
docker compose --env-file .env -f practice01-databases/all-in-one/docker-compose.yml run --rm --build data-init
practice02-crud/.venv/bin/python cdc/scripts/verify_projections.py
```

PostgreSQL назначает целочисленные ID. В `schedule` одна запись назначает занятие группе. В `attendance` ключ включает неделю, назначение и студента. Такой ключ обеспечивает уникальность отметки и позволяет использовать недельные партиции. Тексты хранятся в файлах, путь задаёт `lecture_materials.metadata.file_path`. Elasticsearch индексирует заголовки и тексты с анализатором `russian`. Redis возвращает карточку Hash по номеру зачётки. Neo4j связывает студента с курсом через группу, расписание и тему. MongoDB хранит организационную структуру университета (институты, кафедры, направления подготовки и учебные группы) в коллекции universities.

[Схемы хранения](practice03-storage/diagrams.md) и [отчёт ПР3](practice03-storage/report/report.pdf).

## ЛР1-3. API отчётов

Скопируйте `gateway/.env.example` в `gateway/.env` при первом запуске. Задайте локального пользователя, пароль и случайный секрет JWT длиной от 32 байт. Для секрета подойдёт вывод `openssl rand -hex 32`. Один раз сгенерируйте пару ключей RSA для сервисных JWT. Непривилегированному пользователю контейнера шлюза нужен доступ на чтение примонтированного закрытого ключа. Каталог ключей ограничивает доступ с хоста.

```bash
mkdir -p gateway/keys
chmod 700 gateway/keys
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out gateway/keys/service-private.pem
openssl pkey -in gateway/keys/service-private.pem -pubout -out gateway/keys/service-public.pem
chmod 644 gateway/keys/service-{private,public}.pem

for lab in lab01-attendance lab02-classrooms lab03-hours; do
  docker compose --env-file .env -f "$lab/compose.yml" up -d --build --wait || exit 1
done
docker compose -f gateway/compose.yml up -d --build --wait

practice02-crud/.venv/bin/python cdc/scripts/verify_reports.py
```

[Swagger UI](http://127.0.0.1:8000/docs) принимает учётные данные через `POST /token`. Для запросов отчётов используется заголовок `Authorization: Bearer <access_token>`. Шлюз проверяет пользовательский JWT, а сервисы проверяют отдельный сервисный JWT.

| API | Отчёт |
|---|---|
| `GET /reports/attendance` | 10 студентов с минимальной посещаемостью по фразе и периоду. Поиск только в `title` и `content_text`. |
| `GET /reports/classrooms` | По `course_id`, учебному году и семестру возвращает организационную принадлежность курса (`university`, `institute`, `department`, `specialty`) и плоский список проведений занятий с оборудованием и числом активных слушателей. |
| `GET /reports/hours` | Плановые и посещённые часы курсов выпускающей кафедры у студентов группы. |

[Архитектура ЛР1-3](diagrams/combined.md), отчёты [ЛР1](<lab01-attendance/report/ЛР1 Сурнин Д.С. БСБО-16-23.pdf>), [ЛР2](<lab02-classrooms/report/ЛР2 Сурнин Д.С. БСБО-16-23.pdf>) и [ЛР3](<lab03-hours/report/ЛР3 Сурнин Д.С. БСБО-16-23.pdf>).

## ЛР4-5. CDC

Публикация `pub` ограничена схемой `practice03`. Debezium читает один слот с `pgoutput` и отдаёт события одному брокеру Kafka. Kafka Connect и адаптер обновляют проекции из ПР3, которые читают ЛР1-3.

[Запуск и проверка CDC](cdc/README.md), [руководство по защите](cdc/DEFENSE_GUIDE.md), [архитектура CDC](diagrams/cdc-diagrams.md) и [протокол проверок](results/verification.json).

## Локальная актуализация

Версия обновлена по `1dober1/volovich`, коммит `ac30ff726e2322e91f4d01e09e0640bda0203921` от 20.12.2026. Автор отчётов: Сурнин Дмитрий Сергеевич, БСБО-16-23. Результаты локального запуска находятся в `results/local-verification.json`, полные ответы API — в `results/local-labs.json`.

Отчёты ЛР1–3 и ПР3 сохранены в каталогах соответствующих работ. Отчёты ЛР4–5 в DOCX/PDF находятся в `cdc/reports/`.

Отчёты: [ЛР4 PDF](<cdc/reports/ЛР4 Сурнин Д.С. БСБО-16-23.pdf>), [ЛР4 DOCX](<cdc/reports/ЛР4 Сурнин Д.С. БСБО-16-23.docx>), [ЛР5 PDF](<cdc/reports/ЛР5 Сурнин Д.С. БСБО-16-23.pdf>), [ЛР5 DOCX](<cdc/reports/ЛР5 Сурнин Д.С. БСБО-16-23.docx>).
