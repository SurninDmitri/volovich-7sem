## 1. Размещение данных по СУБД

```plantuml
@startuml
!theme plain
skinparam dpi 130
skinparam linetype polyline
left to right direction

database "PostgreSQL\nСтруктурированные данные и связи\nРасписание и посещаемость\nНедельные партиции attendance" as PG
database "Redis\nКарточки студентов\nHash по номеру зачётной книжки" as Redis
database "MongoDB\nuniversities: организационная структура\nинституты, кафедры, направления, группы" as Mongo
database "Neo4j\nУчебные связи и расписание\nПоложительные посещения ATTENDED" as Neo
database "Elasticsearch\nПолные тексты и метаданные\nПоиск по названию и содержимому" as ES
file "data/materials/*.txt\nПолные тексты" as Texts

PG --> Redis : карточки студентов
PG --> Mongo : документные представления
PG --> Neo : узлы и связи
PG --> ES : id, lecture_id, title, material_type
Texts --> ES : content_text
@enduml
```

## 2. Модель данных PostgreSQL

```plantuml
@startuml
!theme plain
skinparam dpi 130
skinparam linetype ortho
skinparam nodesep 45
skinparam ranksep 65
hide circle
top to bottom direction

entity universities {
  * id : integer <<PK>>
  --
  * code : varchar(32) <<UK>>
  * name : text
  short_name : text
  address : text
  website : text
}
entity institutes {
  * id : integer <<PK>>
  --
  * university_id : integer <<FK>>
  * code : varchar(32)
  * name : text
}
entity departments {
  * id : integer <<PK>>
  --
  * institute_id : integer <<FK>>
  * code : varchar(32)
  * name : text
}
entity specialties {
  * id : integer <<PK>>
  --
  * code : varchar(20) <<UK>>
  * name : text
  * degree_level : varchar(12)
  * duration_years : smallint
}
entity department_specialties {
  * department_id : integer <<PK,FK>>
  * specialty_id : integer <<PK,FK>>
  --
  * is_primary : boolean
}
entity study_groups {
  * id : integer <<PK>>
  --
  * specialty_id : integer <<FK>>
  * department_id : integer <<FK>>
  * code : varchar(32) <<UK>>
  * training_profile : text
  * enrollment_year : smallint
  curator_name : text
  group_leader_student_id : integer <<FK,UK>>
}
entity students {
  * id : integer <<PK>>
  --
  * group_id : integer <<FK>>
  * record_book : varchar(20) <<UK>>
  * last_name : text
  * first_name : text
  patronymic : text
  email : text
  phone : varchar(32)
  * enrollment_date : date
  * status : varchar(16)
}
entity courses {
  * id : integer <<PK>>
  --
  * specialty_id : integer <<FK>>
  * department_id : integer <<FK>>
  * code : varchar(64)
  * title : text
  * description : text
  * academic_year_start : smallint
  * semester : smallint
  * is_elective : boolean
}
entity lectures {
  * id : integer <<PK>>
  --
  * course_id : integer <<FK>>
  * title : text
  * annotation : text
  * lesson_type : varchar(8)
  * order_number : smallint
  * academic_hours : smallint
  * tags : text[]
  * requires_equipment : boolean
}
entity lecture_materials {
  * id : integer <<PK>>
  --
  * lecture_id : integer <<FK>>
  * material_type : varchar(16)
  * title : text
  * position : smallint
  * metadata : jsonb
}
entity schedule {
  * id : integer <<PK>>
  --
  * lecture_id : integer <<FK>>
  * group_id : integer <<FK>>
  * scheduled_date : date
  * week_start_date : date
  * starts_at : time
  * ends_at : time
  * classroom : varchar(50)
  * teacher_name : text
  * status : varchar(12)
}
entity attendance {
  * week_start_date : date <<PK,FK>>
  * schedule_id : integer <<PK,FK>>
  * student_id : integer <<PK,FK>>
  --
  * is_present : boolean
  * recorded_at : timestamptz
  marked_by : text
  note : text
}

universities ||--o{ institutes
institutes ||--o{ departments
departments ||--o{ department_specialties
specialties ||--o{ department_specialties
department_specialties ||--o{ study_groups
study_groups ||--o{ students
study_groups |o--o| students
department_specialties ||--o{ courses
courses ||--o{ lectures
lectures ||--o{ lecture_materials
study_groups ||--o{ schedule
lectures ||--o{ schedule
schedule ||--o{ attendance
students ||--o{ attendance
@enduml
```

## 3. Модель данных Redis

```plantuml
@startuml
!theme plain
skinparam dpi 130
skinparam linetype polyline
left to right direction

database "Redis\nDB 3" as Redis
rectangle "record_book\nключ" as Key
rectangle "Hash\nid\ngroup_id\nrecord_book\nlast_name\nfirst_name\npatronymic\nemail\nphone\nenrollment_date\nstatus" as Card
rectangle "TTL = -1" as TTL

Redis --> Key
Key --> Card : HGETALL
Key --> TTL
@enduml
```

## 4. Модель данных MongoDB

```plantuml
@startuml
!theme plain
skinparam dpi 130
skinparam linetype polyline
top to bottom direction

rectangle "universities\n_id\nid\ncode\nname\nshort_name\naddress\nwebsite" as U
rectangle "institutes[]\nid\ncode\nname" as I
rectangle "departments[]\nid\ncode\nname" as D
rectangle "specialties[]\nid\ncode\nname\ndegree_level\nduration_years\nis_primary" as S
rectangle "groups[]\nid\ncode\ntraining_profile\nenrollment_year\ncurator_name\ngroup_leader_student_id" as G

U --> I
I --> D
D --> S
S --> G
@enduml
```

## 5. Модель данных Neo4j

```plantuml
@startuml
!theme plain
skinparam dpi 130
skinparam linetype polyline
skinparam nodesep 45
skinparam ranksep 60
top to bottom direction

rectangle "Department\nid" as Department
rectangle "Specialty\nid" as Specialty
rectangle "Course\nid\nspecialty_id\ndepartment_id\ncode\ntitle\ndescription\nacademic_year_start\nsemester\nis_elective" as Course
rectangle "Lecture\nid\ncourse_id\ntitle\nannotation\nlesson_type\norder_number\nacademic_hours\ntags\nrequires_equipment" as Lecture
rectangle "Student\nid\nrecord_book\nstatus" as Student
rectangle "Group\nid\nspecialty_id\ndepartment_id\ncode\ntraining_profile\nenrollment_year\ncurator_name\ngroup_leader_student_id" as Group
rectangle "Schedule\nid\nscheduled_date\nweek_start_date\nstarts_at\nends_at\nclassroom\nteacher_name\nstatus" as Schedule

Department --> Specialty : TRAINS_FOR\n{is_primary}
Department --> Course : TEACHES
Course --> Specialty : IN_SPECIALTY
Course -right-> Lecture : HAS_LESSON
Student --> Group : MEMBER_OF
Student --> Schedule : ATTENDED
Group -up-> Specialty : STUDIES_SPECIALTY
Group --> Schedule : HAS_SCHEDULE
Schedule --> Lecture : FOR_LECTURE
@enduml
```

## 6. Модель индекса Elasticsearch

```plantuml
@startuml
!theme plain
skinparam dpi 130
skinparam linetype polyline
top to bottom direction

database "Elasticsearch" as ES
rectangle "practice03_materials\n_id = lecture_materials.id\nid: long\nlecture_id: long\ntitle: text\ncontent_text: text\nmaterial_type: keyword" as Index
rectangle "analyzer: russian\ntitle + content_text" as Analyzer

ES --> Index
Index --> Analyzer
@enduml
```
