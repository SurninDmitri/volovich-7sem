## C4 L1 - контекст системы (ЛР1)

```plantuml
@startuml
!include <C4/C4_Context>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L1 - контекст системы аналитики учебного процесса (ЛР1)
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
left to right direction
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Готовит данные о студентах, занятиях и посещениях")
System(system, "Система аналитики учебного процесса", "Выявляет десять студентов с минимальной посещаемостью лекций по термину или фразе за заданный период")
Rel(user, system, "Запрашивает отчёт о посещаемости")
Rel(generator, system, "Предоставляет учебные данные")
SHOW_LEGEND()
@enduml
```

## C4 L2 - контейнеры (ЛР1)

```plantuml
@startuml
!include <C4/C4_Container>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L2 - контейнеры системы аналитики учебного процесса (ЛР1)
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Генерирует учебный набор и загружает его в хранилища")
System_Boundary(system, "Система аналитики учебного процесса") {
  Container(gateway, "API Gateway", "Python, FastAPI, PyJWT, httpx", "Выдаёт и проверяет пользовательский JWT. Направляет запросы сервисам")
  Container(lab1, "Сервис ЛР1", "Python, FastAPI", "Находит десять студентов с наименьшей посещаемостью")
  ContainerDb(pg, "PostgreSQL", "PostgreSQL", "Исходные учебные данные\nи журнал посещаемости")
  ContainerDb(es, "Elasticsearch", "Elasticsearch", "Индекс practice03_materials")
  ContainerDb(neo, "Neo4j", "Neo4j", "Курсы, группы, расписание\nи связи посещений")
  ContainerDb(redis, "Redis", "Redis", "Карточки студентов\nпо номерам зачёток")
}
Rel_D(user, gateway, "Входит и запрашивает отчёты", "HTTP / JSON, Bearer JWT")
Rel_D(gateway, lab1, "Запрашивает отчёт\nтермин или фраза и период", "HTTP / JSON, сервисный JWT RS256")
Rel_D(lab1, pg, "Считает посещаемость", "PostgreSQL wire protocol / SQL")
Rel_D(lab1, es, "Ищет по title и content_text", "HTTP / JSON")
Rel_D(lab1, neo, "Читает ожидаемые посещения", "Bolt / Cypher")
Rel_D(lab1, redis, "Читает карточки пакетом", "RESP / HGETALL")
Rel_U(generator, pg, "Загружает данные\nи читает снимок", "PostgreSQL wire protocol / SQL")
Rel_U(generator, es, "Индексирует материалы", "HTTP / JSON")
Rel_U(generator, neo, "Загружает граф", "Bolt / Cypher")
Rel_U(generator, redis, "Записывает карточки", "RESP / TCP")
Lay_R(pg, es)
Lay_R(es, neo)
Lay_R(neo, redis)
SHOW_LEGEND()
@enduml
```

## C4 L3 - компоненты API Gateway (ЛР1)

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L3 - компоненты API Gateway (ЛР1)
SHOW_ELEMENT_TYPE($hidePersonType="false")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
Container(lab1, "Сервис ЛР1", "Python, FastAPI", "Находит десять студентов с наименьшей посещаемостью")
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
SHOW_LEGEND()
@enduml
```

## C4 L3 - компоненты сервиса ЛР1

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L3 - компоненты сервиса ЛР1
SHOW_ELEMENT_TYPE($hidePersonType="false")
Container(gateway, "API Gateway", "Python, FastAPI, PyJWT, httpx", "Выдаёт и проверяет пользовательский JWT. Направляет запросы сервисам")
ContainerDb(pg, "PostgreSQL", "PostgreSQL", "Исходные учебные данные\nи журнал посещаемости")
ContainerDb(es, "Elasticsearch", "Elasticsearch", "Индекс practice03_materials")
ContainerDb(neo, "Neo4j", "Neo4j", "Курсы, группы, расписание\nи связи посещений")
ContainerDb(redis, "Redis", "Redis", "Карточки студентов\nпо номерам зачёток")
Container_Boundary(lab1, "Сервис ЛР1") {
  Component(api, "API отчёта", "Python, FastAPI", "Проверяет параметры и формирует HTTP-ответ. Термин или фраза и период")
  Component(auth, "Проверка сервисного JWT", "Python, PyJWT", "Проверяет RS256 открытым ключом и получателя lab01. authenticated_service()")
  Component(report, "Отчёт посещаемости", "Python", "Координирует выборку и объединяет проценты с карточками. run_report()")
  Component(search, "Поиск материалов", "Python, elasticsearch-py", "Возвращает lecture_id всех совпадений по фразе. search_materials()")
  Component(expected, "Ожидаемые посещения", "Python, драйвер Neo4j", "Находит пары студентов и занятий. expected_students(), expected.cypher")
  Component(attendance, "Расчёт посещаемости", "Python, psycopg", "Считает процент и выбирает десять студентов. select_attendance(), attendance.sql")
  Component(profile, "Карточки студентов", "Python, redis-py", "Пакет HGETALL по зачёткам. enrich_students()")
}
Rel_D(gateway, api, "Запрашивает отчёт", "HTTP / JSON, сервисный JWT RS256")
Rel_R(api, auth, "Поручает проверку JWT")
Rel_D(api, report, "Передаёт параметры")
Rel_D(report, search, "Запрашивает ID лекций")
Rel_D(search, es, "Ищет по title и content_text", "HTTP / JSON")
Rel_D(report, expected, "Запрашивает ожидаемые пары")
Rel_D(expected, neo, "Читает расписание и состав групп", "Bolt / Cypher")
Rel_D(report, attendance, "Запрашивает рейтинг")
Rel_D(attendance, pg, "Агрегирует отметки", "PostgreSQL wire protocol / SQL")
Rel_D(report, profile, "Запрашивает карточки")
Rel_D(profile, redis, "Читает карточки пакетом", "RESP / HGETALL")
SHOW_LEGEND()
@enduml
```

## DFD Йордана-Кода: уровень 0

```dot
digraph DFD0 {
  graph [rankdir=LR, bgcolor="white", ranksep=0.6];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  system [shape=circle, label="0\nСформировать\nотчёт"];
  user -> system [label="Логин, пароль / JWT,\nтермин, период"];
  system -> user [label="JWT, отчёт / ошибка"];
}
```

## DFD Йордана-Кода: уровень 1

```dot
digraph DFD1 {
  graph [rankdir=TB, bgcolor="white", nodesep=0.35, ranksep=0.6];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  p1 [shape=circle, label="1.0\nПроверить\nдоступ"];
  p2 [shape=circle, label="2.0\nНайти\nматериалы"];
  p3 [shape=circle, label="3.0\nОпределить\nслушателей"];
  p4 [shape=circle, label="4.0\nРассчитать\nпосещаемость"];
  p5 [shape=circle, label="5.0\nСформировать\nотчёт"];
  keys [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 - Учётные данные</TD></TR></TABLE>>];
  es [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 - Elasticsearch</TD></TR></TABLE>>];
  neo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 - Neo4j</TD></TR></TABLE>>];
  pg [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D4 - PostgreSQL</TD></TR></TABLE>>];
  redis [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D5 - Redis</TD></TR></TABLE>>];

  user -> p1 [label="Логин, пароль / JWT,\nтермин, период"];
  keys -> p1 [label="Учётная запись,\nключи", constraint=false];
  p1 -> user [label="JWT, отчёт\nили ошибка", constraint=false];
  p1 -> p2 [label="Термин, период"];
  p2 -> es [label="Термин"];
  es -> p2 [label="ID лекций", constraint=false];
  p2 -> p3 [label="ID лекций, период"];
  p3 -> neo [label="ID лекций, период"];
  neo -> p3 [label="Занятия,\nстуденты", constraint=false];
  p3 -> p4 [label="Занятия,\nстуденты, период"];
  p4 -> pg [label="Занятия,\nстуденты, недели"];
  pg -> p4 [label="Рейтинг", constraint=false];
  p4 -> p5 [label="Зачётки, проценты"];
  p5 -> redis [label="Пакет зачёток"];
  redis -> p5 [label="Карточки", constraint=false];
  p5 -> p1 [label="Отчёт / ошибка", constraint=false];
}
```
