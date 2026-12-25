# CDC в едином стенде ЛР1-5

## C4 L2 - публикация и обновление проекций

```plantuml
@startuml
!include <C4/C4_Container>
skinparam dpi 180
skinparam nodesep 35
skinparam ranksep 46
title C4 L2 - обновление данных отчётов ЛР1-3 через CDC
System_Ext(loader, "Подготовка данных", "Генератор и загрузчик ПР3")
System_Boundary(system, "Аналитика учебного процесса") {
  ContainerDb(pg, "PostgreSQL 16", "practice03", "Публикация pub и логический слот")
  ContainerDb(files, "Файлы материалов", "UTF-8", "data/materials/")
  Container(zk, "ZooKeeper", "CP 7.6.1", "Координация Kafka")
  Container(kafka, "Kafka", "CP 7.6.1", "Один брокер, одна партиция на топик")
  Container(sr, "Schema Registry", "CP 7.6.1", "Реестр схем")
  Container(connect, "Kafka Connect", "CP 7.6.1", "Debezium и целевые коннекторы")
  Container(adapter, "Адаптер CDC", "Python 3.12", "Тексты материалов и карточки студентов")
  Container(ui, "Kafka UI", "Provectus", "Топики, схемы и коннекторы")
  ContainerDb(es, "Elasticsearch", "8.16.0", "11 индексов таблиц и practice03_materials для ЛР1")
  ContainerDb(redis, "Redis", "7, DB 3", "Карточки студентов для ЛР1 и ЛР3")
  ContainerDb(neo, "Neo4j", "5 Community", "Граф Practice03 для ЛР1-3")
  ContainerDb(mongo, "MongoDB", "7", "Оргструктура universities для ЛР2 и departments_cdc")
}
Rel_D(loader, pg, "Загружает данные", "SQL")
Rel_D(loader, files, "Сохраняет тексты")
Rel_D(pg, connect, "Снимок и изменения", "SQL / pgoutput")
Rel_D(files, adapter, "Текст по file_path")
BiRel_R(kafka, connect, "События таблиц и проекций", "Kafka / JSON")
BiRel_D(adapter, kafka, "Материалы и студенты", "Kafka / JSON")
Rel_D(kafka, zk, "Метаданные")
Rel_D(ui, kafka, "Читает топики")
Rel_D(ui, connect, "Проверяет статус", "REST")
Rel_D(ui, sr, "Показывает схемы", "REST")
Rel_D(sr, kafka, "Хранит схемы")
Rel_D(connect, es, "Индексирует", "HTTP Bulk")
Rel_D(connect, redis, "HSET и DEL", "RESP")
Rel_D(connect, neo, "Обновляет граф", "Bolt / Cypher")
BiRel_D(connect, mongo, "Читает и обновляет документы", "BSON")
@enduml
```

## C4 L3 - компоненты Kafka Connect

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 30
skinparam ranksep 38
title C4 L3 - Kafka Connect и топики данных ЛР4-5
ContainerDb(pg, "PostgreSQL", "16", "practice03, pub, pgoutput")
Container(kafka, "Kafka", "CP 7.6.1", "12 топиков таблиц и 3 топика адаптера")
ContainerDb(es, "Elasticsearch", "8.16.0", "cdc.practice03.* и practice03_materials")
ContainerDb(redis, "Redis", "7, DB 3", "Hash по record_book")
ContainerDb(neo, "Neo4j", "5", "Граф Practice03")
ContainerDb(mongo, "MongoDB", "7", "departments_cdc и universities")
Container_Boundary(connect, "Kafka Connect") {
  Component(source, "PostgreSQL Source", "Debezium 2.6.2", "Снимок и изменения из WAL")
  Component(tables, "Elasticsearch Tables", "ES Sink 14.1.1", "Извлекает after, учитывает удаление")
  Component(mat, "Elasticsearch Materials", "ES Sink 14.1.1", "Индексирует материалы с текстом")
  Component(upsert, "Redis Upsert", "Redis Sink 0.9.1", "Записывает карточки")
  Component(del, "Redis Delete", "Redis Sink 0.9.1", "Удаляет по старому ключу")
  Component(graph, "Neo4j Graph", "Neo4j Sink 5.6.1", "Выполняет Cypher для 9 таблиц")
  Component(std, "MongoDB Standard", "MongoDB Sink 1.14.1", "PostgresHandler")
  Component(custom, "MongoDB Universities", "MongoDB Sink 1.14.1", "UniversityHierarchyCdcHandler")
}
Rel_D(pg, source, "Публикация pub", "pgoutput")
Rel_D(source, kafka, "cdc.practice03.*", "JSON")
Rel_D(kafka, tables, "11 таблиц")
Rel_D(tables, es, "Ключ строки")
Rel_D(kafka, mat, "practice03_materials")
Rel_D(mat, es, "ID материала")
Rel_D(kafka, upsert, "practice03_student_cards_upsert")
Rel_D(upsert, redis, "HSET")
Rel_D(kafka, del, "practice03_student_cards_delete")
Rel_D(del, redis, "DEL")
Rel_D(kafka, graph, "9 таблиц")
Rel_D(graph, neo, "Узлы и связи")
Rel_D(kafka, std, "departments")
Rel_D(std, mongo, "Кафедры")
Rel_D(kafka, custom, "6 таблиц оргструктуры")
BiRel_D(custom, mongo, "Загрузка и обновление universities")
@enduml
```

## Последовательность ЛР4 - учебные материалы и карточки студентов

```plantuml
@startuml
skinparam dpi 160
title ЛР4 - обновление материала и смена номера зачётной книжки
actor "Оператор" as sql
database "PostgreSQL" as pg
participant "Файлы" as fs
participant "Debezium" as deb
queue "Kafka" as kafka
participant "Адаптер" as adapter
participant "ES Sink" as sink
database "Elasticsearch" as es
participant "Redis Sink\nHSET" as upsert
participant "Redis Sink\nDEL" as del
database "Redis DB 3" as redis
== Обновление материала ==
sql -> fs : Записать новую версию текста
sql -> pg : UPDATE lecture_materials\nс новым metadata.file_path
pg -> deb : pgoutput
deb -> kafka : cdc.practice03.lecture_materials
kafka -> adapter : after
adapter -> fs : Прочитать UTF-8 по file_path
fs --> adapter : Текст
adapter -> kafka : practice03_materials\nid, lecture_id, title, material_type, content_text
kafka --> adapter : Подтверждение записи
adapter -> kafka : Зафиксировать смещение источника
kafka -> sink : Материал
sink -> es : Индексировать по id
== Смена номера зачётки ==
sql -> pg : UPDATE students
pg -> deb : pgoutput, FULL
deb -> kafka : cdc.practice03.students
kafka -> adapter : before, after
adapter -> kafka : practice03_student_cards_delete (старый номер)
adapter -> kafka : practice03_student_cards_upsert (новый номер)
par Независимое удаление
  kafka -> del : Старый номер
  del -> redis : DEL
else Запись карточки
  kafka -> upsert : Новый номер и поля
  upsert -> redis : HSET
else Индекс таблицы
  kafka -> sink : cdc.practice03.students
  sink -> es : Обновить по первичному ключу
end
@enduml
```

## Последовательность ЛР5 - посещаемость, перенос группы и переименование кафедры

```plantuml
@startuml
skinparam dpi 160
title ЛР5 - изменения посещаемости и оргструктуры
actor "Оператор" as sql
database "PostgreSQL" as pg
participant "Debezium" as deb
queue "Kafka" as kafka
participant "Neo4j Sink" as graph
database "Neo4j" as neo
participant "MongoDB Sink\nUniversityHierarchyCdcHandler" as handler
database "MongoDB" as mongo
participant "Сервис ЛР2" as lab2
== Отметка в недельной партиции ==
sql -> pg : INSERT / UPDATE / DELETE attendance
pg -> deb : pub, publish_via_partition_root = true
deb -> kafka : cdc.practice03.attendance
kafka -> graph : Событие отметки
alt is_present = true
  graph -> neo : MERGE ATTENDED по студенту и назначению
else UPDATE на false или DELETE
  graph -> neo : Удалить ATTENDED по after или ключу из before
else INSERT с false
  graph -> graph : Пропустить
end
== Перенос учебной группы ==
sql -> pg : UPDATE study_groups SET department_id = ...
pg -> deb : pgoutput
deb -> kafka : cdc.practice03.study_groups
par Документ universities
  kafka -> handler : after (id, department_id, specialty_id)
  handler -> mongo : ReplaceOneModel для документа университета
  note right of handler
    Иерархия собирается из
    6 таблиц оргструктуры
  end note
else Граф
  kafka -> graph : Событие группы
  graph -> neo : Обновить Practice03Group
end
== Первое изменение после перезапуска контейнера Connect ==
sql -> pg : UPDATE departments SET name = ...
pg -> deb : pgoutput
deb -> kafka : cdc.practice03.departments
kafka -> handler : after (id, institute_id, code, name)
handler -> mongo : Прочитать universities
mongo --> handler : Сохранённая иерархия
handler -> mongo : Заменить документ с новым названием кафедры
lab2 -> neo : Получить занятия и идентификаторы кафедры и специальности
lab2 -> mongo : Прочитать названия из universities
mongo --> lab2 : Новое название для course.department
@enduml
```

## DFD Йордана-Кода - обновление проекций ЛР1-3

```dot
digraph CDC {
  graph [rankdir=LR, bgcolor="white", nodesep=0.5, ranksep=0.8];
  node [fontname="Arial", fontsize=11, shape=plain];
  edge [fontname="Arial", fontsize=10];
  pg [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 - PostgreSQL</TD></TR></TABLE>>];
  files [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 - Файлы</TD></TR></TABLE>>];
  kafka [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 - Топики таблиц</TD></TR></TABLE>>];
  derived [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D4 - Топики адаптера</TD></TR></TABLE>>];
  es [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D5 - Elasticsearch</TD></TR></TABLE>>];
  redis [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D6 - Redis</TD></TR></TABLE>>];
  neo [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D7 - Neo4j</TD></TR></TABLE>>];
  mongo [label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D8 - MongoDB</TD></TR></TABLE>>];
  node [shape=circle];
  src [label="1.0\nПрочитать\nизменения"];
  adapt [label="2.0\nСобрать\nпроекции"];
  index [label="3.0\nОбновить\nиндексы"];
  card [label="4.0\nОбновить\nкарточки"];
  graph_sink [label="5.0\nОбновить\nграф"];
  docs [label="6.0\nСобрать\nдокументы"];
  pg -> src [label="Снимок, WAL"];
  src -> kafka [label="События 12 таблиц"];
  kafka -> adapt [label="Студенты,\nметаданные"];
  files -> adapt [label="Тексты"];
  adapt -> derived [label="Материалы,\nкарточки, ключи"];
  derived -> card [label="Карточки и ключи"];
  card -> redis [label="Hash по зачётке,\nключи удаления"];
  derived -> index [label="Материалы"];
  kafka -> index [label="11 таблиц"];
  index -> es [label="Документы,\nключи удаления"];
  kafka -> graph_sink [label="9 таблиц"];
  graph_sink -> neo [label="Узлы, связи"];
  kafka -> docs [label="6 таблиц оргструктуры"];
  mongo -> docs [label="universities при первом событии"];
  docs -> mongo [label="departments_cdc и\nuniversities"];
}
```
