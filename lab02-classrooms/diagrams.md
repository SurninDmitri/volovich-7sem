## C4 L1 - контекст системы (ЛР2)

```plantuml
@startuml
!include <C4/C4_Context>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L1 - контекст системы аналитики учебного процесса (ЛР2)
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
left to right direction
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Готовит данные о студентах, занятиях и посещениях")
System(system, "Система аналитики учебного процесса", "Считает слушателей занятий с техническими средствами выбранного курса за учебный год и семестр")
Rel(user, system, "Запрашивает отчёт о вместимости")
Rel(generator, system, "Предоставляет учебные данные")
SHOW_LEGEND()
@enduml
```

## C4 L2 - контейнеры (ЛР2)

```plantuml
@startuml
!include <C4/C4_Container>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L2 - контейнеры системы аналитики учебного процесса (ЛР2)
SHOW_ELEMENT_TYPE($hidePersonType="false")
UpdateElementStyle("system", $legendText="software system")
UpdateElementStyle("external_system", $legendText="external software system")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
System_Ext(generator, "Генератор учебных данных", "Генерирует учебный набор и загружает его в хранилища")
System_Boundary(system, "Система аналитики учебного процесса") {
  Container(gateway, "API Gateway", "Python, FastAPI, PyJWT, httpx", "Выдаёт и проверяет пользовательский JWT. Направляет запросы сервисам")
  Container(lab2, "Сервис ЛР2", "Python, FastAPI", "Определяет необходимое число мест")
  ContainerDb(neo, "Neo4j", "Neo4j", "Курсы, группы, расписание\nи связи посещений")
  ContainerDb(mongo, "MongoDB", "MongoDB", "Организационная структура\nдо учебных групп")
}
Rel_D(user, gateway, "Входит и запрашивает отчёты", "HTTP / JSON, Bearer JWT")
Rel_D(gateway, lab2, "Запрашивает отчёт\ncourse_id, год и семестр", "HTTP / JSON, сервисный JWT RS256")
Rel_D(lab2, neo, "Считает слушателей\nи возвращает department_id, specialty_id", "Bolt / Cypher")
Rel_D(lab2, mongo, "Читает иерархию курса\nпо department_id и specialty_id", "MongoDB wire protocol / BSON")
Rel_U(generator, neo, "Загружает граф", "Bolt / Cypher")
Rel_U(generator, mongo, "Загружает оргструктуру", "MongoDB wire protocol / BSON")
Lay_R(neo, mongo)
SHOW_LEGEND()
@enduml
```

## C4 L3 - компоненты API Gateway (ЛР2)

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L3 - компоненты API Gateway (ЛР2)
SHOW_ELEMENT_TYPE($hidePersonType="false")
Person(user, "Пользователь отчётов", "Запрашивает отчёты об учебном процессе")
Container(lab2, "Сервис ЛР2", "Python, FastAPI", "Определяет необходимое число мест")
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
Rel_D(forward, lab2, "Запрашивает отчёт\naud=lab02", "HTTP / JSON, сервисный JWT RS256")
SHOW_LEGEND()
@enduml
```

## C4 L3 - компоненты сервиса ЛР2

```plantuml
@startuml
!include <C4/C4_Component>
skinparam dpi 180
skinparam nodesep 28
skinparam ranksep 30
title C4 L3 - компоненты сервиса ЛР2
SHOW_ELEMENT_TYPE($hidePersonType="false")
Container(gateway, "API Gateway", "Python, FastAPI, PyJWT, httpx", "Выдаёт и проверяет пользовательский JWT. Направляет запросы сервисам")
ContainerDb(neo, "Neo4j", "Neo4j", "Курсы, группы, расписание\nи связи посещений")
ContainerDb(mongo, "MongoDB", "MongoDB", "Организационная структура\nдо учебных групп")
Container_Boundary(lab2, "Сервис ЛР2") {
  Component(api, "API отчёта", "Python, FastAPI", "Проверяет параметры и формирует HTTP-ответ. course_id, учебный год и семестр")
  Component(auth, "Проверка сервисного JWT", "Python, PyJWT", "Проверяет RS256 открытым ключом и получателя lab02. authenticated_service()")
  Component(report, "Отчёт вместимости", "Python, драйвер Neo4j", "Отбирает проведения курса с оборудованием, считает count(DISTINCT s) и возвращает department_id, specialty_id. run_report(), classrooms.cypher")
  Component(dept, "Оргструктура курса", "Python, PyMongo", "По department_id и specialty_id читает university, institute, department и specialty из universities. read_organization()")
}
Rel_D(gateway, api, "Запрашивает отчёт", "HTTP / JSON, сервисный JWT RS256")
Rel_R(api, auth, "Поручает проверку JWT")
Rel_D(api, report, "Передаёт параметры")
Rel_D(report, neo, "Считает слушателей и ID оргструктуры", "Bolt / Cypher")
Rel_D(report, dept, "Передаёт department_id, specialty_id")
Rel_D(dept, mongo, "Читает иерархию курса", "MongoDB wire protocol / BSON")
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
  report [shape=circle, label="0\nРассчитать\nвместимость"];
  user -> report [label="Логин, пароль / JWT,\ncourse_id, год, семестр"];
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
  p2 [shape=circle, label="2.0\nРассчитать\nвместимость"];
  p3 [shape=circle, label="3.0\nСформировать\nотчёт"];
  keys [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 - Учётные данные</TD></TR></TABLE>>];
  neo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 - Neo4j</TD></TR></TABLE>>];
  mongo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 - MongoDB</TD></TR></TABLE>>];
  user -> p1 [label="Логин, пароль / JWT,\ncourse_id, год, семестр"];
  keys -> p1 [label="Учётная запись, ключи"];
  p1 -> user [label="JWT, отчёт / ошибка", constraint=false];
  p1 -> p2 [label="course_id, год, семестр"];
  p2 -> neo [label="course_id, год, семестр"];
  neo -> p2 [label="Проведения занятий,\ndepartment_id, specialty_id,\nчисло слушателей", constraint=false];
  p2 -> mongo [label="department_id,\nspecialty_id"];
  mongo -> p2 [label="Университет, институт,\nкафедра, специальность", constraint=false];
  p2 -> p3 [label="Курс с оргструктурой,\nпроведения и число мест"];
  p3 -> p1 [label="Отчёт", constraint=false];
}
```
