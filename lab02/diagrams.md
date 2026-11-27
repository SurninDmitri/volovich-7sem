# Диаграммы лабораторной №2

Пять схем Mermaid: три представления C4 и две диаграммы потоков данных DFD. Код для Mermaid Live находится в папке `Схемы C4` в файлах `.txt`; рядом сохранены PNG. В PyCharm схемы открываются через Markdown Preview с поддержкой Mermaid.

## C4: контекст

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    USER["Пользователь<br/>Браузер / Swagger"]
    SYSTEM["Система расчёта необходимой вместимости<br/>Занятия, требующие оборудования,<br/>и число ожидаемых слушателей"]
    USER -->|"Вход; учебный год и семестр"| SYSTEM
    SYSTEM -->|"JWT; отчёт или ошибка"| USER
    class USER,SYSTEM plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Пользователь задаёт начальный год учебного периода курса и номер семестра обучения.

## C4: контейнеры

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    USER["Пользователь<br/>Браузер / Swagger"]
    subgraph APP["Система лабораторных работ"]
        GW["api-gateway<br/>Python / FastAPI<br/>Проверка пользователя<br/>и маршрутизация"]
        LAB["lab02<br/>Python / FastAPI<br/>Проверка сервисного JWT<br/>и построение отчёта"]
    end
    subgraph DATA["Хранилища практической работы №3"]
        NEO[("Neo4j<br/>Курсы и темы со всеми полями;<br/>расписание, группы, студенты")]
    end
    USER -->|"HTTP :8000<br/>Год, семестр; JWT HS256"| GW
    GW -->|"HTTP lab02:8000<br/>Параметры; JWT RS256, aud=lab02"| LAB
    LAB -->|"Bolt :7687<br/>Курсы, темы, расписание;<br/>число слушателей"| NEO
    class USER,GW,LAB,NEO plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

В обработке отчёта участвует только Neo4j. Узлы графа содержат полные свойства курсов и тем, а связи используются для выборки расписания и подсчёта слушателей. Подготовка данных практики №3 выполняется отдельно. Gateway и lab02 связаны сетью volovich-labs; lab02 также подключён к all-in-one_default.

## C4: компоненты сервиса lab02

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    GW["api-gateway<br/>Python / FastAPI"]
    subgraph LAB["lab02 — логические компоненты"]
        API["HTTP API<br/>main.py: classrooms<br/>academic_year, semester"]
        AUTH["Проверка сервисного JWT<br/>main.py: authenticated_service<br/>RS256; aud=lab02"]
        REPORT["Построение отчёта<br/>service.py: build_classroom_report<br/>Выборка, сортировка и возврат JSON"]
        GRAPH["Выборка полных данных отчёта<br/>Этап build_classroom_report<br/>queries/classrooms.cypher"]
        ASSEMBLY["Сортировка и сборка ответа<br/>Этап build_classroom_report<br/>Сортировка; parameters и classes"]
    end
    NEO[("Neo4j<br/>Курсы, темы,<br/>расписание и слушатели")]
    GW -->|"Год, семестр;<br/>сервисный JWT"| API
    API -->|"Depends"| AUTH
    API -->|"После проверки доступа"| REPORT
    REPORT -->|"1. Год и семестр"| GRAPH
    GRAPH -->|"Cypher: оборудование;<br/>не cancelled; активные студенты"| NEO
    REPORT -->|"2. Строки отчёта"| ASSEMBLY
    class GW,API,AUTH,REPORT,GRAPH,ASSEMBLY,NEO plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Компоненты внутри service.py — логические этапы одной функции build_classroom_report(), а не отдельные функции, классы или контейнеры. Cypher выбирает занятия с requires_equipment=true, исключает cancelled и считает DISTINCT student.id для активных студентов, зачисленных не позже даты занятия. Полные карточки возвращаются проекциями свойств Course и Lecture. Сортировка выполняется в Python.

## DFD Йордана–Кода: уровень 0

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart LR
    USER["Пользователь"]
    REPORT(("0<br/>Сформировать отчёт<br/>о необходимой вместимости"))
    USER -->|"Логин и пароль / JWT;<br/>учебный год, семестр"| REPORT
    REPORT -->|"JWT; отчёт или ошибка"| USER
    class USER,REPORT plain
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Входные параметры — academic_year и semester. Необходимая вместимость выражается количеством ожидаемых слушателей.

## DFD Йордана–Кода: уровень 1

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial", "fontSize": "16px", "primaryColor": "#ffffff", "primaryTextColor": "#111111", "primaryBorderColor": "#333333", "lineColor": "#333333", "edgeLabelBackground": "#ffffff", "clusterBkg": "#ffffff", "clusterBorder": "#777777"}, "flowchart": {"htmlLabels": true, "curve": "basis", "nodeSpacing": 35, "rankSpacing": 45, "diagramPadding": 20, "padding": 12}}}%%
flowchart TB
    %% Одинаковые A и C обозначают продолжения потоков между блоками.
    subgraph ACCESS["Доступ через Gateway и lab02"]
        direction LR
        USER["Пользователь"]
        P1(("1.0<br/>Вход, проверка<br/>пользователя<br/>и вызов lab02"))
        P2(("2.0<br/>Проверка<br/>сервисного JWT<br/>и параметров"))
        KEYS["──────────────────<br/>D0 · Настройки и ключи<br/>.env и сервисная RSA-пара<br/>──────────────────"]
        AOUT{{"A · Параметры отчёта"}}
        CIN{{"C · Ответ lab02"}}
        USER -->|"Логин, пароль / JWT;<br/>год и семестр"| P1
        KEYS -->|"Учётные данные,<br/>JWT_SECRET, закрытый ключ"| P1
        P1 -->|"JWT; отчёт или ошибка"| USER
        P1 -->|"Год, семестр;<br/>JWT RS256, aud=lab02"| P2
        KEYS -->|"Открытый RSA-ключ"| P2
        P2 -->|"Ошибка доступа<br/>или параметров"| P1
        P2 -->|"Проверенные год и семестр"| AOUT
        CIN -->|"JSON или ошибка"| P1
    end
    subgraph DATAFLOW["lab02 — выборки и формирование результата"]
        direction LR
        AIN{{"A · Параметры отчёта"}}
        P3(("3.0<br/>Курсы, темы,<br/>занятия и слушатели"))
        P4(("4.0<br/>Сортировка<br/>и сборка JSON"))
        NEO["──────────────────<br/>D1 · Neo4j<br/>Связи и свойства узлов<br/>──────────────────"]
        COUT{{"C · Ответ lab02"}}
        AIN -->|"Год и семестр"| P3
        P3 -->|"Фильтры"| NEO
        NEO -->|"Данные<br/>отчёта"| P3
        P3 -->|"Полные строки отчёта"| P4
        P4 -->|"parameters, classes;<br/>либо ошибка"| COUT
    end
    %% Невидимая связь задаёт порядок рамок, а не поток данных.
    ACCESS ~~~ DATAFLOW
    class USER,P1,P2,P3,P4 plain
    class KEYS,NEO store
    class AOUT,AIN,CIN,COUT connector
    classDef plain fill:#ffffff,stroke:#333333,color:#111111
    classDef store fill:transparent,stroke:none,color:#111111
    classDef connector fill:#f3f4f6,stroke:#555555,color:#111111
```

Процесс 1.0 относится к Gateway, процессы 2.0–4.0 — к lab02. Рамки показывают этапы обработки, а не отдельные контейнеры. Одинаковые A и C обозначают продолжение одного потока. Закрытый RSA-ключ доступен только Gateway, открытый — lab02. Единственный запрос к Neo4j возвращает курсы, темы, расписание и listener_count. Совместные проведения разных групп объединяются по курсу, теме, дате, времени, аудитории и преподавателю. Сортировка в Python: ID курса, порядок темы, дата, начало занятия, аудитория. Ошибки доступа к Neo4j возвращаются как HTTP 503.
