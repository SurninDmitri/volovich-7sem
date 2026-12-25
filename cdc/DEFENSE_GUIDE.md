# Демонстрация ЛР4 и ЛР5

## 1. Как убедиться, что работает pgoutput

После [запуска](README.md) выполните из корня проекта запросы к работающему PostgreSQL.

```bash
docker exec -i practice01-postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SHOW wal_level;
SHOW max_wal_senders;
SHOW max_replication_slots;
SELECT pubname, puballtables, pubviaroot, nspname
FROM pg_publication p
JOIN pg_publication_namespace pn ON pn.pnpubid = p.oid
JOIN pg_namespace n ON n.oid = pn.pnnspid
WHERE pubname = 'pub';
SELECT slot_name, plugin, slot_type, active
FROM pg_replication_slots WHERE slot_name = 'architecture_labs_cdc_slot';
SELECT relreplident, count(*), array_agg(relname ORDER BY relname) FILTER (WHERE relreplident <> 'd')
FROM pg_class WHERE relnamespace = 'practice03'::regnamespace AND relkind IN ('r','p')
GROUP BY relreplident;
SQL
```

В строке слота должны быть `pgoutput`, `logical` и `active = t`. У публикации `puballtables = f`, `pubviaroot = t` и схема `practice03`. Значение `f` в столбце `relreplident` означает FULL только для `students`. У остальных 43 таблиц и партиций, включая `lectures`, стоит `d` (DEFAULT).

## 2. Где видны события

В [Kafka UI](http://127.0.0.1:8086) откройте Topics и выберите `cdc.practice03.attendance`. Для всех недель используется один топик. В сообщении снимка поле `op` равно `r`. Найдите события изменения данных с `op` равным `c`, `u` и `d` после запуска проверок. Смещения учитывают и удаления, и сообщения с пустым значением, поэтому их нельзя сравнивать с текущим числом строк таблицы.

```bash
docker exec cdc-broker kafka-topics --bootstrap-server broker:29092 --describe
curl -fsS 'http://127.0.0.1:8083/connectors?expand=status' | python3 -m json.tool
curl -fsS http://127.0.0.1:8085/subjects
```

Список схем в Schema Registry может оставаться пустым. Источник передаёт схему в JSON самого сообщения.

## 3. Какие данные читают отчёты

```bash
curl -fsS http://127.0.0.1:9200/practice03_materials/_mapping | python3 -m json.tool
curl -fsS http://127.0.0.1:9200/practice03_materials/_count
curl -fsS http://127.0.0.1:9200/cdc.practice03.attendance/_count
```

ЛР1 ищет фразы только в `title` и `content_text`. Идентификаторы лекций связывают материалы с расписанием Neo4j. PostgreSQL считает долю посещений по имеющимся отметкам. ЛР1 и ЛР3 читают Hash-карточки из Redis DB 3 пакетом `HGETALL`. Две команды записи и удаления Redis исполняют разные коннекторы. Они могут обработать события в разном порядке. Два строковых ключа с префиксом `com.redis.kafka.connect.sink.offset.` содержат позиции чтения коннекторов. Проверка проекций отличает их от карточек Hash.

В ЛР2 одна запись расписания относится к одной группе. Для совместного занятия совпадают курс, занятие, дата, время начала и окончания, аудитория и преподаватель. Запрос объединяет назначения выбранного курса (`course_id`), считает уникальных активных слушателей и возвращает `department_id` и `specialty_id`, по которым MongoDB (`practice03.universities`) добавляет к курсу университет, институт, кафедру и специальность. В ЛР3 один запрос Cypher определяет специальные курсы по совпадению кафедры курса с выпускающей кафедрой группы и считает плановые и посещённые часы; Redis используется для карточек студентов.

## 4. Что показать в тестах

Запустите [проверки](README.md) и сопоставьте вывод с [протоколом](../results/verification.json). Для ЛР4 проследите смену ключа студента, обновление материала в поиске и удаление отметки по составному ключу. Для ЛР5 покажите перевод студента, изменение часов в ответе API и обновление иерархии `practice03.universities` собственным `UniversityHierarchyCdcHandler` (вставка кафедры, связи со специальностью и учебной группы, обновление, перенос группы и удаление).

Для демонстрации восстановления перезапустите контейнер Connect по [инструкции](README.md) и запустите `verify_lab5.py`. Первая запись в PostgreSQL меняет название кафедры курса 17. В ответе `/reports/classrooms` должно измениться только поле `course.department`. Скрипт возвращает исходное название и дожидается совпадения с эталоном.
