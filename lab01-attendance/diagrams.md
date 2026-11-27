## C4: контекст

```plantuml
@startuml
!include <C4/C4_Context>
Person(user, "Пользователь")
System(system, "Учёт посещаемости", "Отчёт по термину и периоду")
Rel(user, system, "Подготавливает данные и запрашивает отчёт")
@enduml
```

## C4: контейнеры

```plantuml
@startuml
!include <C4/C4_Container>
Person(user, "Пользователь")
System_Boundary(system, "Учёт посещаемости") {
  Container(setup, "practice03-data-init", "Python", "Генератор и загрузчик")
  Container(gateway, "api-gateway", "FastAPI", "Вход и маршрутизация")
  Container(lab, "lab01-attendance", "FastAPI", "Расчёт отчёта")
  ContainerDb(pg, "PostgreSQL\npractice01-postgres", "", "Учебные данные")
  ContainerDb(mongo, "MongoDB\npractice01-mongodb", "", "Программа университета")
  ContainerDb(es, "Elasticsearch\npractice01-elasticsearch", "", "Материалы")
  ContainerDb(neo, "Neo4j\npractice01-neo4j", "", "Учебные связи")
  ContainerDb(redis, "Redis\npractice01-redis", "", "Карточки студентов")
}
Rel(user, setup, "Запуск")
Rel(user, gateway, "Вход / запрос", "HTTP + JWT пользователя")
Rel(gateway, lab, "Запрос отчёта", "HTTP + JWT сервиса")
Rel(setup, pg, "Загрузка и чтение", "PostgreSQL")
Rel(setup, mongo, "Запись программы", "MongoDB")
Rel(setup, es, "Запись материалов", "HTTP")
Rel(setup, neo, "Запись связей", "Bolt")
Rel(setup, redis, "Запись карточек", "RESP")
Rel(lab, es, "Поиск тем", "HTTP")
Rel(lab, neo, "Слушатели", "Bolt")
Rel(lab, pg, "Посещаемость", "PostgreSQL")
Rel(lab, redis, "Карточки", "RESP")
@enduml
```

## C4: компоненты сервиса ЛР1

```plantuml
@startuml
!include <C4/C4_Component>
Container(gateway, "api-gateway", "FastAPI")
Container_Boundary(lab, "lab01-attendance") {
  Component(api, "HTTP API", "api.py")
  Component(auth, "Проверка сервисного JWT", "api.py")
  Component(report, "Расчёт отчёта", "report.py")
}
ContainerDb(es, "Elasticsearch", "", "Материалы")
ContainerDb(neo, "Neo4j", "", "Учебные связи")
ContainerDb(pg, "PostgreSQL", "", "Посещаемость")
ContainerDb(redis, "Redis", "", "Карточки студентов")
Rel(gateway, api, "Термин, период", "HTTP + JWT сервиса")
Rel(api, auth, "Проверка доступа")
Rel(api, report, "Выборка")
Rel(report, es, "Поиск тем", "HTTP")
Rel(report, neo, "Слушатели", "Bolt")
Rel(report, pg, "Рейтинг", "PostgreSQL")
Rel(report, redis, "Карточки", "RESP")
@enduml
```

## DFD Йордана–Кода: уровень 0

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

## DFD Йордана–Кода: уровень 1

```dot
digraph DFD1 {
  graph [rankdir=LR, bgcolor="white", nodesep=0.35, ranksep=0.6];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  p1 [shape=circle, label="1.0\nПроверить\nдоступ"];
  p2 [shape=circle, label="2.0\nНайти\nматериалы"];
  p3 [shape=circle, label="3.0\nОпределить\nслушателей"];
  p4 [shape=circle, label="4.0\nРассчитать\nпосещаемость"];
  p5 [shape=circle, label="5.0\nСформировать\nотчёт"];
  keys [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 · Учётные данные</TD></TR></TABLE>>];
  es [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 · Elasticsearch</TD></TR></TABLE>>];
  neo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 · Neo4j</TD></TR></TABLE>>];
  pg [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D4 · PostgreSQL</TD></TR></TABLE>>];
  redis [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D5 · Redis</TD></TR></TABLE>>];

  user -> p1 [label="Логин, пароль / JWT,\nтермин, период"];
  keys -> p1 [label="Учётная запись,\nключи", constraint=false];
  p1 -> user [label="JWT, отчёт\nили ошибка", constraint=false];
  p1 -> p2 [label="Термин, период"];
  p2 -> es [label="Термин"];
  es -> p2 [label="ID тем", constraint=false];
  p2 -> p3 [label="ID тем, период"];
  p3 -> neo [label="ID тем, период"];
  neo -> p3 [label="Занятия,\nстуденты", constraint=false];
  p3 -> p4 [label="Занятия,\nстуденты, период"];
  p4 -> pg [label="Занятия,\nстуденты, недели"];
  pg -> p4 [label="Рейтинг", constraint=false];
  p4 -> p5 [label="Зачётки, проценты"];
  p5 -> redis [label="Зачётки"];
  redis -> p5 [label="Карточки", constraint=false];
  p5 -> p1 [label="Отчёт / ошибка", constraint=false];
}
```
