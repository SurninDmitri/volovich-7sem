# Диаграммы лабораторной №1

Схемы записаны на Mermaid. В PyCharm откройте Markdown Preview: **Editor and Preview** или **Preview** в правом верхнем углу редактора.

Если вместо схем виден код, включите поддержку Mermaid: **Settings → Plugins → Marketplace → Mermaid** (плагин JetBrains), затем перезапустите IDE, если она предложит это сделать. В некоторых версиях настройка находится в **Settings → Languages & Frameworks → Markdown → Markdown Extensions → Mermaid**.

Справка: [диаграммы в Markdown PyCharm](https://www.jetbrains.com/help/pycharm/markdown.html#diagrams).

## C4: контекст

```mermaid
flowchart LR
    USER["Пользователь<br/>Готовит данные и запрашивает отчёт"]
    SYSTEM["Система учёта посещаемости<br/>Вход пользователя и отчёт<br/>по термину и периоду"]

    USER -->|"Логин, пароль; термин, период"| SYSTEM
    SYSTEM -->|"Пользовательский JWT; отчёт или ошибка"| USER

    classDef person fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    classDef system fill:#dbeafe,stroke:#1d4ed8,color:#172554
    class USER person
    class SYSTEM system
```

## C4: контейнеры

Схема показывает обработку запроса первой лабораторной: два приложения и четыре используемых хранилища. Подготовка данных практики №3 выполняется отдельно.

```mermaid
flowchart LR
    USER["Пользователь<br/>Браузер / Swagger"]

    subgraph APP["Система лабораторных работ"]
        GATEWAY["api-gateway<br/>Python / FastAPI<br/>Вход, проверка пользовательского JWT,<br/>выдача сервисного JWT"]
        LAB["lab01<br/>Python / FastAPI<br/>Проверка сервисного JWT,<br/>построение отчёта"]
    end

    subgraph DATA["Хранилища практической работы №3"]
        ES[("Elasticsearch<br/>practice03_materials<br/>Тексты, названия материалов, lecture_id")]
        NEO[("Neo4j<br/>Учебный граф<br/>Типы занятий, расписание и участники")]
        PG[("PostgreSQL<br/>practice03<br/>Расписание, студенты, отметки")]
        REDIS[("Redis DB 3<br/>Hash по record_book<br/>Полные карточки студентов")]
    end

    USER -->|"HTTP :8000<br/>Логин и пароль; запрос с JWT HS256"| GATEWAY
    GATEWAY -->|"HTTP lab01:8000<br/>Параметры и сервисный JWT RS256"| LAB
    LAB -->|"HTTP :9200<br/>Поиск материалов и ID тем"| ES
    LAB -->|"Bolt :7687<br/>Проведённые лекции и ожидаемые студенты"| NEO
    LAB -->|"PostgreSQL :5432<br/>SELECT: агрегация, сортировка, первые 10"| PG
    LAB -->|"RESP :6379<br/>HGETALL: до 10 карточек одним пакетом"| REDIS

    classDef person fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    classDef app fill:#dbeafe,stroke:#1d4ed8,color:#172554
    classDef database fill:#f1f5f9,stroke:#475569,color:#0f172a
    class USER person
    class GATEWAY,LAB app
    class ES,NEO,PG,REDIS database
```

Gateway и `lab01` связаны сетью `volovich-labs`. Лабораторная также подключена к `all-in-one_default`. HTTP-порт лабораторной на компьютер не опубликован.

Пользовательский JWT подписывается HS256 с `JWT_SECRET`; сервисный — RS256 закрытым RSA-ключом Gateway. Лабораторная проверяет его открытым ключом. Сроки действия — 30 минут и 60 секунд соответственно.

PostgreSQL выполняет читающий SQL-запрос, но отдельный режим транзакции `READ ONLY` и специальная роль только для чтения здесь не устанавливаются. MongoDB и генератор на этой схеме отсутствуют, поскольку они не участвуют в обработке отчёта первой лабораторной.

## C4: компоненты сервиса ЛР1

Внутри `lab01` показаны логические компоненты, реализованные функциями двух Python-модулей. Это не отдельные сервисы и не классы репозиториев.

```mermaid
flowchart LR
    GATEWAY["api-gateway<br/>Python / FastAPI"]

    subgraph LAB["Контейнер lab01"]
        API["HTTP API<br/>main.py: attendance<br/>Параметры и JSON-ответ"]
        AUTH["Сервисная аутентификация<br/>main.py: authenticated_service<br/>RS256; iss, aud, sub; iat и exp"]
        REPORT["Построение отчёта<br/>service.py: build_attendance_report<br/>Координация выборок и сборка JSON"]
        SEARCH["Поиск материалов<br/>service.py: search_materials<br/>multi_match, scan, уникальные lecture_id"]
        GRAPH["Выборка расписания и участников<br/>service.py: expected_students<br/>queries/expected.cypher"]
        ATTENDANCE["Посещаемость и рейтинг<br/>service.py: calculate_attendance<br/>queries/attendance.sql;<br/>проверка total_expected"]
        CARDS["Полные карточки студентов<br/>service.py: enrich_students<br/>Pipeline HGETALL и проверка идентичности"]
    end

    ES[("Elasticsearch<br/>Материалы")]
    NEO[("Neo4j<br/>Расписание и ожидаемые участники")]
    PG[("PostgreSQL<br/>Отметки, ID и зачётки")]
    REDIS[("Redis DB 3<br/>Карточки студентов")]

    GATEWAY -->|"Термин, период;<br/>сервисный JWT"| API
    API -->|"Зависимость Depends"| AUTH
    API -->|"После проверки доступа и параметров"| REPORT
    REPORT -->|"Поисковая строка"| SEARCH
    SEARCH -->|"Поиск title и content_text"| ES
    REPORT -->|"lecture_id и период"| GRAPH
    GRAPH -->|"Cypher: лекции, completed, даты, зачисление"| NEO
    REPORT -->|"События и границы недель"| ATTENDANCE
    ATTENDANCE -->|"SQL: процент, сортировка по доле и ID, LIMIT 10"| PG
    REPORT -->|"Выбранные строки"| CARDS
    CARDS -->|"Пакет HGETALL по зачёткам"| REDIS

    classDef app fill:#dbeafe,stroke:#1d4ed8,color:#172554
    classDef component fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef database fill:#f1f5f9,stroke:#475569,color:#0f172a
    class GATEWAY app
    class API,AUTH,REPORT,SEARCH,GRAPH,ATTENDANCE,CARDS component
    class ES,NEO,PG,REDIS database
```

`build_attendance_report()` последовательно вызывает `search_materials()`, `expected_students()`, `calculate_attendance()`, `enrich_students()`.

Процент, сортировка и `LIMIT 10` выполняются в PostgreSQL внутри `attendance.sql`. Отдельного Python-компонента сортировки по ФИО нет. `calculate_attendance()` дополнительно проверяет общее число ожидаемых участий и исключает строки без процента. Сервисная проверка находится в `main.py`; поля `scope` в текущем JWT нет.

## DFD Йордана–Кода: уровень 0

```mermaid
flowchart LR
    USER["Пользователь"]
    PROCESS(("0<br/>Сформировать<br/>отчёт"))

    USER -->|"Логин, пароль / пользовательский JWT;<br/>термин, период"| PROCESS
    PROCESS -->|"JWT, отчёт или ошибка"| USER

    classDef entity fill:#ffffff,stroke:#334155,color:#0f172a
    classDef process fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    class USER entity
    class PROCESS process
```

## DFD Йордана–Кода: уровень 1

Показаны девять процессов, внешний пользователь и пять логических хранилищ. Для компактного изображения схема разделена на три горизонтальных блока. Прямоугольник обозначает внешнюю сущность, круг — процесс, две горизонтальные линии — хранилище. Для Mermaid линии хранилищ воспроизведены текстом без внешней рамки. Шестиугольники A, B и C обозначают продолжения потоков между блоками, а не дополнительные процессы.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 40, "diagramPadding": 20, "padding": 12}}}%%
flowchart TB
    %% Одинаковые буквы A, B и C обозначают продолжение потока между блоками.
    %% Две копии D5 показывают разные части одних локальных настроек и ключей.
    subgraph GW["Gateway — вход пользователя и вызов lab01"]
        direction LR
        U["Пользователь"]
        P1(("1.0<br/>Вход и выдача<br/>JWT HS256"))
        P2(("2.0<br/>Проверка JWT<br/>и параметров"))
        P3(("3.0<br/>Сервисный JWT<br/>и вызов lab01"))
        DG["──────────────────<br/>D5 · Настройки Gateway<br/>.env и закрытый RSA-ключ<br/>──────────────────"]
        AOUT{{"A · Вход lab01"}}
        CIN{{"C · Ответ lab01"}}
        U -->|"Логин, пароль"| P1
        DG -->|"Логин, пароль;<br/>JWT_SECRET"| P1
        P1 -->|"JWT HS256<br/>или ошибка"| U
        U -->|"JWT, термин, даты"| P2
        DG -->|"JWT_SECRET"| P2
        P2 -->|"Ошибка доступа<br/>или параметров"| U
        P2 -->|"Проверенные параметры"| P3
        DG -->|"Закрытый RSA-ключ"| P3
        P3 -->|"Параметры, JWT RS256;<br/>aud=lab01"| AOUT
        CIN -->|"JSON или ошибка"| P3
        P3 -->|"Отчёт или ошибка"| U
    end
    subgraph SELECT["lab01 — проверка доступа и выборка расписания"]
        direction LR
        AIN{{"A · Вход lab01"}}
        P4(("4.0<br/>Проверка JWT<br/>и параметров"))
        P5(("5.0<br/>Поиск<br/>материалов"))
        P6(("6.0<br/>Лекции и ожидаемые<br/>студенты"))
        DP["──────────────────<br/>D5 · Ключ lab01<br/>Открытый RSA-ключ<br/>──────────────────"]
        D1["──────────────────<br/>D1 · Elasticsearch<br/>practice03_materials<br/>──────────────────"]
        D2["──────────────────<br/>D2 · Neo4j<br/>Расписание и участники<br/>──────────────────"]
        BOUT{{"B · События и период"}}
        CERR{{"C · Ответ lab01"}}
        AIN -->|"Параметры, JWT RS256"| P4
        DP -->|"Открытый RSA-ключ"| P4
        P4 -->|"Ошибка JWT<br/>или параметров"| CERR
        P4 -->|"Термин и период"| P5
        P5 -->|"multi_match:<br/>title, content_text"| D1
        D1 -->|"lecture_id"| P5
        P5 -->|"Уникальные lecture_id;<br/>период"| P6
        P6 -->|"ID тем, даты;<br/>lecture, completed,<br/>дата зачисления"| D2
        D2 -->|"События, группы;<br/>student_ids"| P6
        P6 -->|"События со student_ids;<br/>период"| BOUT
    end
    subgraph REPORT["lab01 — расчёт, проверка и формирование отчёта"]
        direction LR
        BIN{{"B · События и период"}}
        P7(("7.0<br/>Процент и выбор<br/>первых десяти"))
        P8(("8.0<br/>Проверка<br/>результата"))
        P9(("9.0<br/>Карточки<br/>и сборка отчёта"))
        D3["──────────────────<br/>D3 · PostgreSQL<br/>Расписание, студенты, отметки<br/>──────────────────"]
        D4["──────────────────<br/>D4 · Redis DB 3<br/>Карточки студентов<br/>──────────────────"]
        COUT{{"C · Ответ lab01"}}
        BIN -->|"События и период"| P7
        BIN -->|"student_ids для проверки<br/>количества участий"| P8
        P7 -->|"JSON событий;<br/>границы недель"| D3
        D3 -->|"До 10 строк с процентами;<br/>total_expected"| P7
        P7 -->|"Строки рейтинга;<br/>total_expected"| P8
        P8 -->|"Ошибка согласованности"| COUT
        P8 -->|"Проверенные строки<br/>с процентами"| P9
        P9 -->|"Пакет HGETALL<br/>по зачёткам"| D4
        D4 -->|"Полные карточки"| P9
        P9 -->|"JSON: parameters, students;<br/>либо ошибка обработки"| COUT
    end
    %% Невидимые связи задают порядок блоков и не являются потоками данных.
    GW ~~~ SELECT
    SELECT ~~~ REPORT
    classDef entity fill:#ffffff,stroke:#111111,color:#111111,stroke-width:1.5px
    classDef process fill:#ffffff,stroke:#111111,color:#111111,stroke-width:1.5px
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
    class U entity
    class P1,P2,P3,P4,P5,P6,P7,P8,P9 process
    class DG,DP,D1,D2,D3,D4 store
    class AOUT,AIN,BOUT,BIN,CIN,CERR,COUT connector
```

Процессы 1.0–3.0 относятся к Gateway; 4.0–9.0 — к `lab01`. Процесс 3.0 также передаёт ответ лабораторной пользователю. Разделение логическое: оно описывает потоки данных, а не девять отдельных функций или контейнеров.

### Уточнения к потокам

- **D5:** пароль пользователя и `JWT_SECRET` берутся из `gateway/.env`; закрытый RSA-ключ доступен Gateway, открытый — `lab01`. Пользовательской RSA-пары и хеша пароля в этой реализации нет. Настройки передаются контейнерам как переменные окружения, ключи подключаются файлами.
- **5.0:** поиск выполняется по `title` и `content_text` через `multi_match`; из всех страниц собираются уникальные ID тем.
- **6.0:** граф оставляет только лекции `lecture` со статусом `completed`, в заданном периоде включительно и не раньше даты зачисления студента.
- **7.0:** один SQL-запрос считает процент по существующим отметкам, сортирует по точной доле посещений, затем по `student_id`, и применяет `LIMIT 10`. PostgreSQL возвращает уже выбранные строки, а не ФИО для последующей сортировки в Python.
- **8.0:** `calculate_attendance()` сравнивает `total_expected` с количеством ожидаемых участий графа и исключает строки с `attendance_percent = NULL`. Это проверка и фильтрация, а не дополнительная сортировка.
- **9.0:** `enrich_students()` получает карточки одним Redis pipeline, проверяет обязательные поля и совпадение ID, группы и зачётки. `build_attendance_report()` формирует `parameters` и `students`, где у каждой строки есть `student` и `attendance_percent`.

Три блока показывают этапы работы, а не три отдельных контейнера: первый относится к Gateway, второй и третий — к одному сервису `lab01`.

Одинаковые буквы обозначают продолжение одного потока: **A** — параметры и сервисный JWT из Gateway в `lab01`; **B** — события со списками `student_ids` и период для расчёта и проверки; **C** — JSON-ответ или ошибка из `lab01` обратно в Gateway. Физическая связь HTTP между Gateway и `lab01` остаётся той же.

D5 показано в двух местах для ясности доступа: настройки пользователя, `JWT_SECRET` и закрытый RSA-ключ доступны Gateway; открытый RSA-ключ — `lab01`. Это две части одного логического хранилища настроек и ключей. Невидимые связи между рамками служат только для раскладки Mermaid и не обозначают потоки данных.

Стрелки ответов хранилищ являются потоками данных, а не отдельными HTTP-вызовами пользователя. Ошибки лабораторной возвращаются через Gateway.
