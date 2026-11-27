## C4: контекст

```plantuml
@startuml
!include <C4/C4_Context>
Person(user, "Пользователь")
System(system, "Учёт лекционных часов", "План и посещение лекций")
Rel(user, system, "Запрашивает отчёт")
@enduml
```

## C4: контейнеры

```plantuml
@startuml
!include <C4/C4_Container>
Person(user, "Пользователь")
System_Boundary(system, "Учебная аналитика") {
  Container(setup, "practice03-data-init", "Python", "Подготовка данных")
  Container(gateway, "api-gateway", "FastAPI", "Вход и маршрутизация")
  Container(lab, "lab03-hours", "FastAPI", "Учёт лекционных часов")
  ContainerDb(pg, "PostgreSQL\npractice01-postgres", "", "Посещаемость и резерв карточек")
  ContainerDb(neo, "Neo4j\npractice01-neo4j", "", "Группы, занятия, слушатели")
  ContainerDb(mongo, "MongoDB\npractice01-mongodb", "", "Курсы и теги лекций")
  ContainerDb(redis, "Redis\npractice01-redis", "", "Карточки студентов")
}
Rel(user, setup, "Запуск")
Rel(setup, pg, "Загрузка", "PostgreSQL")
Rel(setup, neo, "Запись связей", "Bolt")
Rel(setup, mongo, "Запись программы", "MongoDB")
Rel(setup, redis, "Запись карточек", "RESP")
Rel(user, gateway, "Код группы", "HTTP + JWT пользователя")
Rel(gateway, lab, "Запрос отчёта", "HTTP + JWT сервиса")
Rel(lab, neo, "Занятия и слушатели", "Bolt")
Rel(lab, mongo, "Курсы и теги", "MongoDB")
Rel(lab, redis, "Карточки", "RESP")
Rel(lab, pg, "Посещаемость / промах кэша", "PostgreSQL")
@enduml
```

## C4: компоненты сервиса ЛР3

```plantuml
@startuml
!include <C4/C4_Component>
Container(gateway, "api-gateway", "FastAPI")
Container_Boundary(lab, "lab03-hours") {
  Component(api, "HTTP API", "api.py")
  Component(auth, "Проверка сервисного JWT", "api.py")
  Component(report, "Учёт лекционных часов", "report.py")
}
ContainerDb(pg, "PostgreSQL", "", "Посещаемость и резерв карточек")
ContainerDb(neo, "Neo4j", "", "Группы, занятия, слушатели")
ContainerDb(mongo, "MongoDB", "", "Курсы и теги лекций")
ContainerDb(redis, "Redis", "", "Карточки студентов")
Rel(gateway, api, "Код группы", "HTTP + JWT сервиса")
Rel(api, auth, "Проверка доступа")
Rel(api, report, "Выборка")
Rel(report, neo, "Занятия и слушатели", "Bolt")
Rel(report, mongo, "Курсы и теги", "MongoDB")
Rel(report, redis, "Карточки", "RESP")
Rel(report, pg, "Посещаемость / промах кэша", "PostgreSQL")
@enduml
```

## DFD Йордана–Кода: уровень 0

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

## DFD Йордана–Кода: уровень 1

```dot
digraph DFD1 {
  graph [rankdir=LR];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  p1 [shape=circle, label="1.0\nПроверить\nдоступ"];
  p2 [shape=circle, label="2.0\nПодсчитать\nчасы"];
  p3 [shape=circle, label="3.0\nСформировать\nотчёт"];
  keys [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 · Учётные данные</TD></TR></TABLE>>];
  pg [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 · PostgreSQL</TD></TR></TABLE>>];
  neo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 · Neo4j</TD></TR></TABLE>>];
  mongo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D4 · MongoDB</TD></TR></TABLE>>];
  redis [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D5 · Redis</TD></TR></TABLE>>];
  user -> p1 [label="Логин, пароль / JWT,\nкод группы"];
  keys -> p1 [label="Учётная запись, ключи"];
  p1 -> user [label="JWT, отчёт / ошибка", constraint=false];
  p1 -> p2 [label="Код группы"];
  p2 -> neo [label="Код группы"];
  neo -> p2 [label="Занятия и слушатели", constraint=false];
  p2 -> mongo [label="ID лекций"];
  mongo -> p2 [label="Курсы, лекции с тегом", constraint=false];
  p2 -> redis [label="Зачётки"];
  redis -> p2 [label="Карточки", constraint=false];
  p2 -> redis [label="Восстановленные карточки"];
  p2 -> pg [label="Занятия / промахи кэша"];
  pg -> p2 [label="Часы / карточки", constraint=false];
  p2 -> p3 [label="Результат выборки"];
  p3 -> p1 [label="Отчёт", constraint=false];
}
```
