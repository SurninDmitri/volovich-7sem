## C4: контекст

```plantuml
@startuml
!include <C4/C4_Context>
Person(user, "Пользователь")
System(system, "Расчёт вместимости", "Количество слушателей занятий")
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
  Container(lab, "lab02-classrooms", "FastAPI", "Расчёт вместимости")
  ContainerDb(pg, "PostgreSQL\npractice01-postgres", "", "Курсы и занятия")
  ContainerDb(neo, "Neo4j\npractice01-neo4j", "", "Группы, занятия, слушатели")
  ContainerDb(mongo, "MongoDB\npractice01-mongodb", "", "Курсы и занятия")
}
Rel(user, setup, "Запуск")
Rel(setup, pg, "Загрузка", "PostgreSQL")
Rel(setup, neo, "Запись связей", "Bolt")
Rel(setup, mongo, "Запись программы", "MongoDB")
Rel(user, gateway, "Год, семестр", "HTTP + JWT пользователя")
Rel(gateway, lab, "Запрос отчёта", "HTTP + JWT сервиса")
Rel(lab, neo, "Подсчёт слушателей", "Bolt")
Rel(lab, mongo, "Курсы и занятия", "MongoDB")
Rel(lab, pg, "Описание при отсутствии", "PostgreSQL")
@enduml
```

## C4: компоненты сервиса ЛР2

```plantuml
@startuml
!include <C4/C4_Component>
Container(gateway, "api-gateway", "FastAPI")
Container_Boundary(lab, "lab02-classrooms") {
  Component(api, "HTTP API", "api.py")
  Component(auth, "Проверка сервисного JWT", "api.py")
  Component(report, "Расчёт вместимости", "report.py")
}
ContainerDb(pg, "PostgreSQL", "", "Курсы и занятия")
ContainerDb(neo, "Neo4j", "", "Группы, занятия, слушатели")
ContainerDb(mongo, "MongoDB", "", "Курсы и занятия")
Rel(gateway, api, "Год, семестр", "HTTP + JWT сервиса")
Rel(api, auth, "Проверка доступа")
Rel(api, report, "Выборка")
Rel(report, neo, "Подсчёт слушателей", "Bolt")
Rel(report, mongo, "Курсы и занятия", "MongoDB")
Rel(report, pg, "Описание при отсутствии", "PostgreSQL")
@enduml
```

## DFD Йордана–Кода: уровень 0

```dot
digraph DFD0 {
  graph [rankdir=LR];
  node [fontname="Arial", fontsize=11];
  edge [fontname="Arial", fontsize=10];
  user [shape=box, label="Пользователь"];
  report [shape=circle, label="0\nРассчитать\nвместимость"];
  user -> report [label="Логин, пароль / JWT,\nгод, семестр"];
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
  p2 [shape=circle, label="2.0\nРассчитать\nвместимость"];
  p3 [shape=circle, label="3.0\nСформировать\nотчёт"];
  keys [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D1 · Учётные данные</TD></TR></TABLE>>];
  pg [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D2 · PostgreSQL</TD></TR></TABLE>>];
  neo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D3 · Neo4j</TD></TR></TABLE>>];
  mongo [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="0"><TR><TD BORDER="1" SIDES="TB">D4 · MongoDB</TD></TR></TABLE>>];
  user -> p1 [label="Логин, пароль / JWT,\nгод, семестр"];
  keys -> p1 [label="Учётная запись, ключи"];
  p1 -> user [label="JWT, отчёт / ошибка", constraint=false];
  p1 -> p2 [label="Год, семестр"];
  p2 -> neo [label="Год, семестр"];
  neo -> p2 [label="Занятия, число слушателей", constraint=false];
  p2 -> p3 [label="ID курсов и занятий, слушатели"];
  p3 -> mongo [label="ID занятий"];
  mongo -> p3 [label="Курсы и занятия", constraint=false];
  p3 -> pg [label="ID отсутствующих описаний"];
  pg -> p3 [label="Курсы и занятия", constraint=false];
  p3 -> p1 [label="Отчёт", constraint=false];
}
```
