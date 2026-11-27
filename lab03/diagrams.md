# Диаграммы лабораторной №3

Три схемы C4 и две DFD записаны на Mermaid. Файлы TXT предназначены для вставки в Mermaid Live; PNG сохранены рядом в папке `Схемы C4`. Markdown Preview PyCharm требует поддержки Mermaid.

## C4: контекст

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    USER["Пользователь<br/>Браузер / Swagger"]
    SYSTEM["Учёт лекционных часов<br/>Плановые и посещённые часы<br/>по студентам и курсам группы"]
    USER -->|"Вход; код группы"| SYSTEM
    SYSTEM -->|"JWT; отчёт или ошибка"| USER
    class USER,SYSTEM plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Один отчёт охватывает все сохранённые учебные периоды группы. Включаются только лекции с тегом special_discipline; каждое проведение считается за 2 академических часа.

## C4: контейнеры

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    USER["Пользователь<br/>Браузер / Swagger"]
    subgraph APP["Система лабораторных работ"]
        GW["api-gateway<br/>Python / FastAPI<br/>Проверка пользователя<br/>и маршрутизация"]
        LAB["lab03<br/>Python / FastAPI<br/>Проверка сервисного JWT<br/>и расчёт часов"]
    end
    subgraph DATA["Хранилища отчёта"]
        NEO[("Neo4j<br/>Группа, студенты, расписание;<br/>связи ATTENDANCE")]
        REDIS[("Redis DB 3<br/>Hash по record_book<br/>Полные карточки студентов")]
        MONGO[("MongoDB<br/>practice03.universities<br/>Теги тем и полные курсы")]
    end
    USER -->|"HTTP :8000<br/>Код группы; JWT HS256"| GW
    GW -->|"HTTP lab03:8000<br/>Код группы; JWT RS256, aud=lab03"| LAB
    LAB -->|"Bolt :7687<br/>Лекции, участники и отметки"| NEO
    LAB -->|"RESP :6379<br/>Пакет HGETALL"| REDIS
    LAB -->|"MongoDB :27017<br/>special_discipline и курсы"| MONGO
    class USER,GW,LAB,NEO,REDIS,MONGO plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Показана обработка HTTP-запроса: Gateway, lab03 и три СУБД. Загрузчик практики №3 отдельно создаёт в Neo4j копию отметок из PostgreSQL. Во время формирования отчёта PostgreSQL не вызывается. Сети: volovich-labs для Gateway и лабораторной; all-in-one_default для лабораторной и БД.

## C4: компоненты сервиса lab03

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    GW["api-gateway<br/>Python / FastAPI"]
    subgraph LAB["lab03 — логические компоненты"]
        API["HTTP API<br/>main.py: hours<br/>group_code"]
        AUTH["Сервисная аутентификация<br/>main.py: authenticated_service<br/>RS256; aud=lab03"]
        REPORT["Построение отчёта<br/>service.py: build_hours_report<br/>Координация выборок и возврат JSON"]
        GRAPH["Лекции, участники и отметки<br/>Этап build_hours_report<br/>queries/hours.cypher"]
        CARDS["Карточки студентов<br/>service.py: load_student_cards<br/>Пакет HGETALL; проверка ID"]
        PROGRAM["Специальные дисциплины и курсы<br/>Этап build_hours_report<br/>Агрегация MongoDB"]
        TOTALS["Подсчёт часов и сортировка<br/>Этап build_hours_report<br/>2 часа за проведение;<br/>parameters и students"]
    end
    NEO[("Neo4j<br/>Расписание и ATTENDANCE")]
    REDIS[("Redis DB 3<br/>Карточки студентов")]
    MONGO[("MongoDB<br/>Курсы и теги тем")]
    GW -->|"Код группы;<br/>сервисный JWT"| API
    API -->|"Depends"| AUTH
    API -->|"После проверки доступа"| REPORT
    REPORT -->|"1. Код группы"| GRAPH
    GRAPH -->|"Cypher; отметки по неделе"| NEO
    REPORT -->|"2. Зачётки и ожидаемые ID"| CARDS
    CARDS -->|"Pipeline HGETALL"| REDIS
    REPORT -->|"3. lecture_id выбранных лекций"| PROGRAM
    PROGRAM -->|"unwind, match, project"| MONGO
    REPORT -->|"4. События, карточки и курсы"| TOTALS
    class GW,API,AUTH,REPORT,GRAPH,CARDS,PROGRAM,TOTALS,NEO,REDIS,MONGO plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

GRAPH, PROGRAM и TOTALS — логические этапы build_hours_report(), а не отдельные функции или контейнеры. load_student_cards() проверяет поля карточки, student.id, group_id и record_book. При нарушении согласованности возвращается HTTP 409; записи и восстановления карточек в отчёте нет.

## DFD Йордана–Кода: уровень 0

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    USER["Пользователь"]
    REPORT(("0<br/>Сформировать отчёт<br/>о лекционных часах"))
    USER -->|"Логин и пароль / JWT;<br/>код группы"| REPORT
    REPORT -->|"JWT; отчёт или ошибка"| USER
    class USER,REPORT plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Выходные данные — полные сведения о группе, студенте и курсе, planned_hours и attended_hours. Каждая строка соответствует паре «студент × курс».

## DFD Йордана–Кода: уровень 1

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart TB
    %% A, B и C обозначают продолжения потоков между рамками.
    subgraph ACCESS["Доступ через Gateway и lab03"]
        direction LR
        USER["Пользователь"]
        P1(("1.0<br/>Вход, проверка<br/>пользователя<br/>и вызов lab03"))
        P2(("2.0<br/>Проверка JWT<br/>и кода группы"))
        KEYS["──────────────────<br/>D0 · Настройки и ключи<br/>.env и сервисная RSA-пара<br/>──────────────────"]
        AOUT{{"A · Код группы"}}
        CIN{{"C · Ответ lab03"}}
        USER -->|"Логин, пароль / JWT;<br/>код группы"| P1
        KEYS -->|"Учётные данные,<br/>JWT_SECRET, закрытый ключ"| P1
        P1 -->|"JWT; отчёт или ошибка"| USER
        P1 -->|"Код группы;<br/>JWT RS256, aud=lab03"| P2
        KEYS -->|"Открытый RSA-ключ"| P2
        P2 -->|"Ошибка доступа<br/>или параметров"| P1
        P2 -->|"Проверенный код группы"| AOUT
        CIN -->|"JSON или ошибка"| P1
    end
    subgraph LOOKUP["lab03 — расписание, отметки и карточки"]
        direction LR
        AIN{{"A · Код группы"}}
        P3(("3.0<br/>Выборка лекций<br/>и отметок"))
        P4(("4.0<br/>Чтение и проверка<br/>карточек"))
        NEO["──────────────────<br/>D1 · Neo4j<br/>Расписание и ATTENDANCE<br/>──────────────────"]
        REDIS["──────────────────<br/>D2 · Redis DB 3<br/>Карточки студентов<br/>──────────────────"]
        BOUT{{"B · Данные для расчёта"}}
        CERR{{"C · Ответ lab03"}}
        AIN -->|"Код группы"| P3
        P3 -->|"Фильтры"| NEO
        NEO -->|"События<br/>и отметки"| P3
        P3 -->|"Группа, события;<br/>ID студентов и зачётки"| P4
        P3 -->|"Ошибка Neo4j"| CERR
        P4 -->|"HGETALL<br/>по зачёткам"| REDIS
        REDIS -->|"Полные<br/>карточки"| P4
        P4 -->|"Ошибка карточки<br/>или доступа"| CERR
        P4 -->|"Группа, события,<br/>отметки и карточки"| BOUT
    end
    subgraph CALCULATE["lab03 — отбор специальных дисциплин и подсчёт часов"]
        direction LR
        BIN{{"B · Данные для расчёта"}}
        P5(("5.0<br/>Отбор тем<br/>и чтение курсов"))
        P6(("6.0<br/>Подсчёт часов,<br/>сортировка и JSON"))
        MONGO["──────────────────<br/>D3 · MongoDB<br/>practice03.universities<br/>──────────────────"]
        COUT{{"C · Ответ lab03"}}
        BIN -->|"События и карточки"| P5
        P5 -->|"ID тем;<br/>special_discipline"| MONGO
        MONGO -->|"Темы<br/>и курсы"| P5
        P5 -->|"Отобранные темы;<br/>события, курсы и карточки"| P6
        P5 -->|"Ошибка MongoDB"| COUT
        P6 -->|"parameters, students;<br/>planned_hours, attended_hours"| COUT
    end
    %% Невидимые связи управляют раскладкой и не являются потоками данных.
    ACCESS ~~~ LOOKUP
    LOOKUP ~~~ CALCULATE
    class USER,P1,P2,P3,P4,P5,P6 plain
    class KEYS,NEO,REDIS,MONGO store
    class AOUT,AIN,BOUT,BIN,CIN,CERR,COUT connector
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Процесс 1.0 относится к Gateway, 2.0–6.0 — к lab03. Рамки показывают этапы, а не дополнительные контейнеры. A — проверенный код группы; B — события и карточки; C — ответ или ошибка обратно в Gateway. План: 2 часа за подходящее неотменённое проведение для каждого зачисленного студента. Посещение: ещё проверяются completed и is_present=true. Неделя отметки должна совпадать с неделей занятия. MongoDB определяет лекции с тегом special_discipline. Карточки читаются из Redis без записи; часы суммируются в Python по студенту и курсу.
