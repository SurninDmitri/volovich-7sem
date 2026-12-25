## C4 L1 - контекст системы (ЛР3)

```plantuml
@startuml
!include <C4/C4_Context>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L1 - контекст системы аналитики учебного процесса (ЛР3)
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
left to right direction
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Готовит данные о студентах, занятиях и посещениях")
System(system, "Система аналитики учебного процесса", "Считает плановые и посещённые часы по студентам группы и курсам её выпускающей кафедры")
Rel(user, system, "Запрашивает отчёт о лекционных часах")
Rel(generator, system, "Предоставляет учебные данные")
SHOW_LEGEND()
@enduml
```

## C4 L2 - контейнеры (ЛР3)

```plantuml
@startuml
!include <C4/C4_Container>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L2 - контейнеры системы аналитики учебного процесса (ЛР3)
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Генерирует учебный набор и загружает его в хранилища")
System_Boundary(system, "Система аналитики учебного процесса") {
  Container(gateway, "API Gateway", "Python, FastAPI, PyJWT, httpx", "Выдаёт и проверяет пользовательский JWT. Направляет запросы сервисам")
  Container(lab3, "Сервис ЛР3", "Python, FastAPI", "Считает плановые и посещённые часы")
  ContainerDb(neo, "Neo4j", "Neo4j", "Курсы, группы, расписание\nи связи посещений")
  ContainerDb(redis, "Redis", "Redis", "Карточки студентов\nпо номерам зачёток")
}
Rel_D(user, gateway, "Входит и запрашивает отчёты", "HTTP / JSON, Bearer JWT")
Rel_D(gateway, lab3, "Запрашивает отчёт\nкод группы", "HTTP / JSON, сервисный JWT RS256")
Rel_D(lab3, neo, "Отбирает курсы кафедры группы\nи считает лекционные часы", "Bolt / Cypher")
Rel_D(lab3, redis, "Читает карточки пакетом", "RESP / HGETALL")
Rel_U(generator, neo, "Загружает граф", "Bolt / Cypher")
Rel_U(generator, redis, "Записывает карточки", "RESP / TCP")
Lay_R(neo, redis)
SHOW_LEGEND()
@enduml
```

## C4 L3 - компоненты API Gateway (ЛР3)

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L3 - компоненты API Gateway (ЛР3)
SHOW_ELEMENT_TYPE($hidePersonType="false")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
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
Rel_D(forward, lab3, "Запрашивает отчёт\naud=lab03", "HTTP / JSON, сервисный JWT RS256")
SHOW_LEGEND()
@enduml
```

## C4 L3 - компоненты сервиса ЛР3

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L3 - компоненты сервиса ЛР3
SHOW_ELEMENT_TYPE($hidePersonType="false")
Container(gateway, "API Gateway", "Python, FastAPI, PyJWT, httpx", "Выдаёт и проверяет пользовательский JWT. Направляет запросы сервисам")
ContainerDb(neo, "Neo4j", "Neo4j", "Курсы, группы, расписание\nи связи посещений")
ContainerDb(redis, "Redis", "Redis", "Карточки студентов\nпо номерам зачёток")
Container_Boundary(lab3, "Сервис ЛР3") {
  Component(api, "API отчёта", "Python, FastAPI", "Проверяет параметры и формирует HTTP-ответ. Код группы")
  Component(auth, "Проверка сервисного JWT", "Python, PyJWT", "Проверяет RS256 открытым ключом и получателя lab03. authenticated_service()")
  Component(report, "Отчёт по лекционным часам", "Python", "Объединяет часы, группу, курсы и карточки студентов. Сортирует отчёт. run_report()")
  Component(hours, "Специальные курсы и часы", "Python, драйвер Neo4j", "Сравнивает c.department_id = g.department_id, считает план 2 * count(*) и факт 2 * count(visit). read_hours(), hours.cypher")
  Component(profile, "Карточки студентов", "Python, redis-py", "Пакет HGETALL по уникальным зачёткам. read_students()")
}
Rel_D(gateway, api, "Запрашивает отчёт", "HTTP / JSON, сервисный JWT RS256")
Rel_R(api, auth, "Поручает проверку JWT")
Rel_D(api, report, "Передаёт параметры")
Rel_D(report, hours, "Запрашивает курсы и часы")
Rel_D(hours, neo, "Отбирает курсы и считает часы", "Bolt / Cypher")
Rel_D(report, profile, "Запрашивает карточки")
Rel_D(profile, redis, "Читает карточки пакетом", "RESP / HGETALL")
SHOW_LEGEND()
@enduml
```

## DFD Йордана-Кода: уровень 0

```dot
digraph DFD0 {
  graph [rankdir=LR];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  report [shape=circle, label="0\nПодсчитать\nчасы"];
  user -> report [label="Логин, пароль / JWT,\nкод группы"];
  report -> user [label="JWT, отчёт / ошибка"];
}
```

## DFD Йордана-Кода: уровень 1

```dot
digraph DFD1 {
  graph [rankdir=TB];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  p1 [shape=circle, label="1.0\nПроверить\nдоступ"];
  p2 [shape=circle, label="2.0\nПодсчитать\nчасы"];
  p3 [shape=circle, label="3.0\nСформировать\nотчёт"];
  keys [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 - Учётные данные</TD></TR></TABLE>>];
  neo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 - Neo4j</TD></TR></TABLE>>];
  redis [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 - Redis</TD></TR></TABLE>>];
  user -> p1 [label="Логин, пароль / JWT,\nкод группы"];
  keys -> p1 [label="Учётная запись, ключи"];
  p1 -> user [label="JWT, отчёт / ошибка", constraint=false];
  p1 -> p2 [label="Код группы"];
  p2 -> neo [label="Код группы"];
  neo -> p2 [label="Группа, курсы, зачётки, часы", constraint=false];
  p3 -> redis [label="Пакет зачёток"];
  redis -> p3 [label="Карточки", constraint=false];
  p2 -> p3 [label="Группа, курсы, часы,\nномера зачёток"];
  p3 -> p1 [label="Отчёт", constraint=false];
}
```
