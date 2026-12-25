## C4 L1 - контекст системы

```plantuml
@startuml
!include <C4/C4_Context>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L1 - контекст системы аналитики учебного процесса
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
left to right direction
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Готовит данные о студентах, занятиях и посещениях")
System(system, "Система аналитики учебного процесса", "Формирует отчёты о посещаемости, вместимости аудиторий и лекционных часах")
Rel(user, system, "Запрашивает аналитические отчёты")
Rel(generator, system, "Предоставляет учебные данные")
SHOW_LEGEND()
@enduml
```

## C4 L2 - контейнеры

```plantuml
@startuml
!include <C4/C4_Container>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L2 - контейнеры системы аналитики учебного процесса
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Генерирует учебный набор и загружает его в хранилища")
System_Boundary(system, "Система аналитики учебного процесса") {
  Container(gateway, "API Gateway", "Python, FastAPI, PyJWT, httpx", "Выдаёт и проверяет пользовательский JWT. Направляет запросы сервисам")
  Container(lab1, "Сервис ЛР1", "Python, FastAPI", "Находит десять студентов с наименьшей посещаемостью")
  Container(lab2, "Сервис ЛР2", "Python, FastAPI", "Определяет необходимое число мест")
  Container(lab3, "Сервис ЛР3", "Python, FastAPI", "Считает плановые и посещённые часы")
  ContainerDb(pg, "PostgreSQL", "PostgreSQL", "Исходные учебные данные\nи журнал посещаемости")
  ContainerDb(es, "Elasticsearch", "Elasticsearch", "Индекс practice03_materials")
  ContainerDb(neo, "Neo4j", "Neo4j", "Курсы, группы, расписание\nи связи посещений")
  ContainerDb(redis, "Redis", "Redis", "Карточки студентов\nпо номерам зачёток")
  ContainerDb(mongo, "MongoDB", "MongoDB", "Организационная структура\nдо учебных групп")
}
Rel_D(user, gateway, "Входит и запрашивает отчёты", "HTTP / JSON, Bearer JWT")
Rel_D(gateway, lab1, "Запрашивает отчёт\nтермин или фраза и период", "HTTP / JSON, сервисный JWT RS256")
Rel_D(gateway, lab2, "Запрашивает отчёт\ncourse_id, год и семестр", "HTTP / JSON, сервисный JWT RS256")
Rel_D(gateway, lab3, "Запрашивает отчёт\nкод группы", "HTTP / JSON, сервисный JWT RS256")
Rel_D(lab1, pg, "Считает посещаемость", "PostgreSQL wire protocol / SQL")
Rel_D(lab1, es, "Ищет по title и content_text", "HTTP / JSON")
Rel_D(lab1, neo, "Читает ожидаемые посещения", "Bolt / Cypher")
Rel_D(lab1, redis, "Читает карточки пакетом", "RESP / HGETALL")
Rel_D(lab2, neo, "Считает слушателей\nи ID оргструктуры курса", "Bolt / Cypher")
Rel_D(lab2, mongo, "Читает оргструктуру курса", "MongoDB wire protocol / BSON")
Rel_D(lab3, neo, "Считает часы курсов\nвыпускающей кафедры", "Bolt / Cypher")
Rel_D(lab3, redis, "Читает карточки пакетом", "RESP / HGETALL")
Rel_U(generator, pg, "Загружает данные\nи читает снимок", "PostgreSQL wire protocol / SQL")
Rel_U(generator, es, "Индексирует материалы", "HTTP / JSON")
Rel_U(generator, neo, "Загружает граф", "Bolt / Cypher")
Rel_U(generator, redis, "Записывает карточки", "RESP / TCP")
Rel_U(generator, mongo, "Загружает документы", "MongoDB wire protocol / BSON")
Lay_R(pg, es)
Lay_R(es, neo)
Lay_R(neo, redis)
Lay_R(redis, mongo)
Lay_R(lab1, lab2)
Lay_R(lab2, lab3)
SHOW_LEGEND()
@enduml
```

## C4 L3 - компоненты API Gateway

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L3 - компоненты API Gateway
SHOW_ELEMENT_TYPE($hidePersonType="false")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
Container(lab1, "Сервис ЛР1", "Python, FastAPI", "Находит десять студентов с наименьшей посещаемостью")
Container(lab2, "Сервис ЛР2", "Python, FastAPI", "Определяет необходимое число мест")
Container(lab3, "Сервис ЛР3", "Python, FastAPI", "Считает плановые и посещённые часы")
Container_Boundary(gateway, "API Gateway") {
  Component(token, "API выдачи токена", "Python, FastAPI", "Принимает логин и пароль\nи проверяет учётные данные")
  Component(reports, "API отчётов", "Python, FastAPI", "Принимает запросы отчётов\nи проверяет параметры")
  Component(auth, "Аутентификация и\nвыпуск токенов", "Python, PyJWT", "Выпускает и проверяет JWT HS256.\nПодписывает сервисные JWT RS256")
  Component(forward, "HTTP-клиент\nмикросервисов", "Python, httpx", "Передаёт параметры, возвращает статус и JSON, обрабатывает сбои. forward_report()")
}
Rel_D(user, token, "Входит и получает токен", "HTTP: форма / JSON")
Rel_D(user, reports, "Запрашивает отчёт", "HTTP / JSON, Bearer JWT")
Rel_D(token, auth, "Получает JWT HS256")
Rel_D(reports, auth, "Поручает проверку JWT HS256")
Rel_D(reports, forward, "Передаёт маршрут и параметры")
Rel_L(forward, auth, "Получает JWT RS256\nдля нужного получателя")
Rel_D(forward, lab1, "Запрашивает отчёт\naud=lab01", "HTTP / JSON, сервисный JWT RS256")
Rel_D(forward, lab2, "Запрашивает отчёт\naud=lab02", "HTTP / JSON, сервисный JWT RS256")
Rel_D(forward, lab3, "Запрашивает отчёт\naud=lab03", "HTTP / JSON, сервисный JWT RS256")
SHOW_LEGEND()
@enduml
```

## DFD Йордана-Кода: уровень 0 общей системы

```dot
digraph DFD0 {
  graph [rankdir=LR, bgcolor="white", ranksep=0.8];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  generator [shape=box, label="Генератор\nучебных данных"];
  system [shape=circle, label="0\nОбработать\nучебные данные"];
  user -> system [label="Логин, пароль / JWT,\nпараметры отчёта"];
  system -> user [label="JWT, отчёты / ошибки"];
  generator -> system [label="Учебные данные"];
}
```

## DFD Йордана-Кода: уровень 1 общей системы

```dot
digraph DFD1 {
  graph [rankdir=LR, bgcolor="white", nodesep=0.4, ranksep=0.75, splines=polyline, outputorder=edgesfirst];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  generator [shape=box, label="Генератор\nучебных данных"];
  p1 [shape=circle, label="1.0\nПроверить\nдоступ"];
  p2 [shape=circle, label="2.0\nПодготовить\nданные"];
  p3 [shape=circle, label="3.0\nСформировать\nотчёт"];
  keys [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 - Учётные данные</TD></TR></TABLE>>];
  es [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 - Elasticsearch</TD></TR></TABLE>>];
  neo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 - Neo4j</TD></TR></TABLE>>];
  pg [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D4 - PostgreSQL</TD></TR></TABLE>>];
  mongo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D5 - MongoDB</TD></TR></TABLE>>];
  redis [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D6 - Redis</TD></TR></TABLE>>];

  user -> p1 [label="Логин, пароль / JWT,\nпараметры отчёта"];
  keys -> p1 [label="Учётная запись,\nключи", constraint=false];
  p1 -> user [label="JWT / ошибка", constraint=false];
  p1 -> p3 [label="Параметры отчёта"];
  generator -> p2 [label="Учебные данные"];
  p2 -> pg [label="Исходные данные"];
  pg -> p2 [label="Данные для проекций", constraint=false];
  p2 -> es [label="Поисковый индекс"];
  p2 -> neo [label="Узлы и связи"];
  p2 -> mongo [label="Документы"];
  p2 -> redis [label="Карточки"];
  es -> p3 [label="ID лекций"];
  neo -> p3 [label="Занятия, студенты, часы"];
  pg -> p3 [label="Зачётки и проценты"];
  mongo -> p3 [label="Оргструктура курса"];
  redis -> p3 [label="Карточки"];
  p3 -> user [label="Отчёт / ошибка", constraint=false];
}
```
