import hashlib
import json
from datetime import date, timedelta
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data/source"
OUTPUT = ROOT / "data"
AS_OF = date(2026, 10, 29)
GROUP_CODES = [f"БСБО-{number}-23" for number in range(16, 24)] + [
    f"БСБО-{number:02d}-{year % 100:02d}"
    for year in (2024, 2025, 2026)
    for number in range(1, 12)
]
SLOTS = [
    ("09:00", "10:30"),
    ("10:40", "12:10"),
    ("12:40", "14:10"),
    ("14:20", "15:50"),
    ("16:20", "17:50"),
]


def read(name):
    return json.loads((SOURCE / name).read_text(encoding="utf-8"))


def build_people(program):
    students = []
    for position, source in enumerate(read("students.json"), 1):
        record_book = source.get("record_book") or f"23Б{position:04d}"
        if source["email"] == program["reported_student_code"]["email"]:
            record_book = program["reported_student_code"]["value"]
        students.append(
            dict(
                record_book=record_book,
                last_name=source["last_name"],
                first_name=source["first_name"],
                patronymic=source["patronymic"],
                email=source["email"],
                phone=None,
                enrollment_date="2023-09-01",
                status="active",
                group_code=GROUP_CODES[0],
            )
        )
    surnames = [
        ("Абрамов", "Абрамова"),
        ("Белов", "Белова"),
        ("Волков", "Волкова"),
        ("Громов", "Громова"),
        ("Денисов", "Денисова"),
        ("Егоров", "Егорова"),
        ("Жуков", "Жукова"),
        ("Зайцев", "Зайцева"),
        ("Исаев", "Исаева"),
        ("Ковалёв", "Ковалёва"),
        ("Лебедев", "Лебедева"),
        ("Морозов", "Морозова"),
        ("Никитин", "Никитина"),
        ("Орлов", "Орлова"),
        ("Павлов", "Павлова"),
        ("Романов", "Романова"),
        ("Семёнов", "Семёнова"),
        ("Титов", "Титова"),
        ("Фомин", "Фомина"),
        ("Чернов", "Чернова"),
        ("Шестаков", "Шестакова"),
        ("Щербаков", "Щербакова"),
        ("Юдин", "Юдина"),
        ("Яковлев", "Яковлева"),
        ("Кузнецов", "Кузнецова"),
    ]
    latin = [
        "abramov",
        "belov",
        "volkov",
        "gromov",
        "denisov",
        "egorov",
        "zhukov",
        "zaytsev",
        "isaev",
        "kovalev",
        "lebedev",
        "morozov",
        "nikitin",
        "orlov",
        "pavlov",
        "romanov",
        "semenov",
        "titov",
        "fomin",
        "chernov",
        "shestakov",
        "shcherbakov",
        "yudin",
        "yakovlev",
        "kuznetsov",
    ]
    names = [
        [
            ("Андрей", "Викторович", "a.v"),
            ("Никита", "Олегович", "n.o"),
            ("Денис", "Павлович", "d.p"),
            ("Роман", "Андреевич", "r.a"),
            ("Иван", "Дмитриевич", "i.d"),
            ("Константин", "Сергеевич", "k.s"),
            ("Владимир", "Алексеевич", "v.a"),
            ("Павел", "Игоревич", "p.i"),
            ("Глеб", "Михайлович", "g.m"),
        ],
        [
            ("Анна", "Викторовна", "a.v"),
            ("Екатерина", "Олеговна", "e.o"),
            ("Дарья", "Павловна", "d.p"),
            ("Виктория", "Андреевна", "v.a"),
            ("Елизавета", "Дмитриевна", "e.d"),
            ("Анастасия", "Сергеевна", "a.s"),
            ("Ксения", "Алексеевна", "k.a"),
            ("Вероника", "Игоревна", "v.i"),
            ("Татьяна", "Михайловна", "t.m"),
        ],
    ]
    group_leaders = [program["group"]["leader_email"]]
    for g, group_code in enumerate(GROUP_CODES[1:]):
        group_students = []
        enrollment_year = 2000 + int(group_code.rsplit("-", 1)[1])
        for position in range(25):
            serial = g * 25 + position + 1
            gender = (position + g) % 2
            first, patronymic, initials = names[gender][(position + g * 3) % 9]
            email = f"{latin[position]}{('a' if gender else '')}.{initials}{g + 1}@edu.mirea.ru"
            student = dict(
                record_book=f"{enrollment_year % 100:02d}Б{1000 + serial:04d}",
                last_name=surnames[position][gender],
                first_name=first,
                patronymic=patronymic,
                email=email,
                phone=None,
                enrollment_date=f"{enrollment_year}-09-01",
                status="active",
                group_code=group_code,
            )
            students.append(student)
            group_students.append(student)
        group_leaders.append(group_students[g % len(group_students)]["email"])
    curators = [
        "Баранов Алексей Викторович",
        "Кириллова Ольга Павловна",
        "Андреев Игорь Николаевич",
        "Мартынова Елена Сергеевна",
    ]
    groups = [
        dict(
            code=code,
            specialty_code="09.03.02",
            department_code=program["graduating_department"]["code"],
            training_profile="Безопасность программных решений",
            enrollment_year=2000 + int(code.rsplit("-", 1)[1]),
            curator_name=curators[i % len(curators)],
            leader_email=group_leaders[i],
        )
        for i, code in enumerate(GROUP_CODES)
    ]
    return students, groups


def build():
    program = read("program.json")
    catalog = read("courses.json")
    courses = catalog["courses"] + catalog["elective_courses"]
    students, groups = build_people(program)
    data = {name: [] for name in (
        "universities", "institutes", "departments", "specialties",
        "department_specialties", "study_groups", "students", "courses",
        "lectures", "lecture_materials", "schedule", "attendance"
    )}
    data["universities"] = [dict(
        code="MIREA", name="МИРЭА - Российский технологический университет",
        short_name="РТУ МИРЭА", website="https://www.mirea.ru/", address=None
    )]
    data["institutes"] = [dict(**x, university_code="MIREA")
                          for x in read("institutes.json")["institutes"]]
    data["departments"] = [
        dict(code="КБ-3", institute_code="ИКБ",
             name="Разработка программных решений и системное программирование"),
        dict(code="УИТ", institute_code="ИТУ", name="Управление информационными технологиями")
    ]
    data["specialties"] = [dict(code="09.03.02", name="Информационные системы и технологии",
                                degree_level="bachelor", duration_years=4)]
    data["department_specialties"] = [dict(department_code=code,
        specialty_code="09.03.02", is_primary=code == "КБ-3") for code in ("КБ-3", "УИТ")]
    data["study_groups"] = groups
    data["students"] = students
    teachers = [
        "Баранов Алексей Викторович", "Кириллова Ольга Павловна",
        "Андреев Игорь Николаевич", "Мартынова Елена Сергеевна",
        "Крылов Антон Владимирович", "Воронцова Ирина Алексеевна",
        "Сафонов Дмитрий Олегович", "Беляева Наталья Игоревна",
        "Федотов Павел Андреевич", "Тарасова Светлана Викторовна",
        "Дорофеев Михаил Петрович", "Назарова Елена Игоревна",
        "Соколов Виктор Павлович", "Смирнов Андрей Олегович", "Петрова Анна Ивановна",
        "Соловьёв Илья Сергеевич", "Волкова Мария Петровна", "Белов Денис Андреевич",
        "Орлова Ксения Викторовна"
    ]
    materials = {}
    for course in courses:
        code = course["code"]
        department = "УИТ" if code in ("business_architecture", "it_project_management") else "КБ-3"
        data["courses"].append(dict(
            code=code, department_code=department, specialty_code="09.03.02",
            title=course["name"], description=course["description"],
            academic_year_start=course["academic_year_start"], semester=course["semester"],
            is_elective=not course["is_mandatory"]
        ))
        for week in range(16):
            topic = course["lessons"][week // 4]
            phase = week % 4
            kind = ("lecture", "practice", "lecture", "lab")[phase]
            suffix = ("основные понятия", "разбор задачи", "сравнение решений", "проверка реализации")[phase]
            key = f"{code}:{week + 1:02d}"
            title = f"{topic['title']}: {suffix}"
            tags = [code]
            equipment = topic["equipment"][phase]
            annotation = topic["annotation"] + " " + (equipment or "Оборудование не требуется.")
            data["lectures"].append(dict(
                key=key, course_code=code, title=title, annotation=annotation,
                lesson_type=kind, order_number=week + 1, academic_hours=2,
                tags=tags, requires_equipment=equipment is not None
            ))
            contents = [
                f"# {title}\n\n{annotation}\n\n{course['description']}\n\n"
                f"Рассматриваемая задача: {course['practical_example']}\n"
                "Определите входные данные, ограничения подхода и способ проверки результата.",
                f"# Разбор: {title}\n\n{course['practical_example']}\n\n"
                f"Связь с темой: {annotation}\n"
                "Сравните допустимые решения. Опишите условия применимости и проверьте граничный случай.",
                f"# Вопросы: {title}\n\n{annotation}\n\n"
                f"Как тема применяется к задаче: {course['practical_example']}?\n"
                "Какие ограничения существенны? Какие данные нужны для решения? "
                "Как проверить результат и обнаружить ошибку? Обоснуйте ответы на примере.",
                f"# Термины: {title}\n\n{course['description']}\n\n"
                f"Контекст темы: {annotation}\n"
                "Входные данные - исходные сведения для решения задачи. Ограничение - условие, "
                "которому должно соответствовать решение. Критерий приёмки - проверяемое "
                "требование к результату. Укажите примеры этих понятий для данной темы.",
                f"# Практический случай: {title}\n\n{course['practical_example']}\n\n"
                f"Основание: {annotation}\n"
                "Рассмотрите обычный сценарий, ошибочные входные данные и отказ одного "
                "из компонентов. Для каждого сценария опишите ожидаемый результат, "
                "способ наблюдения и действия при отклонении.",
                f"# Самопроверка: {title}\n\n{annotation}\n\n"
                "Проверьте, что сформулирована цель, перечислены исходные данные, "
                "обоснован выбранный подход, рассмотрены ограничения и приведён "
                f"пример проверки решения задачи: {course['practical_example']}"
            ]
            material_names = ("Конспект", "Разбор", "Вопросы", "Термины", "Практический случай", "Самопроверка")
            for position, content in enumerate(contents, 1):
                material_title = f"{material_names[position - 1]}: {title}"
                file_name = f"material_{len(materials) + 1:04d}.txt"
                data["lecture_materials"].append(dict(
                    lecture_key=key, position=position, title=material_title,
                    material_type="text", metadata={"file_path": file_name, "version": 1}
                ))
                materials[file_name] = content

    occupied = set()
    rooms = [dict(code="А-201", capacity=120)] + [dict(code=f"Л-{i}", capacity=30) for i in range(101,105)]
    extra_surnames = [
        "Алексеев", "Богданов", "Васильев", "Гаврилов", "Давыдов",
        "Елисеев", "Захаров", "Ильин", "Комаров", "Лазарев",
        "Макаров", "Нестеров", "Осипов", "Петров", "Сидоров", "Смирнов",
        "Соловьёв", "Белов", "Орлов",
    ]
    extra_names = [
        "Андрей Викторович", "Николай Олегович", "Денис Павлович",
        "Роман Андреевич", "Иван Дмитриевич", "Константин Сергеевич",
        "Владимир Алексеевич", "Павел Игоревич", "Глеб Михайлович",
    ]
    for group_offset in range(0, len(GROUP_CODES), 4):
        cohort = GROUP_CODES[group_offset:group_offset + 4]
        cohort_number = group_offset // 4
        if cohort_number < 2:
            cohort_rooms = rooms
            cohort_teachers = teachers
        else:
            building = f"К{cohort_number + 1}"
            cohort_rooms = [dict(code=f"{building}-201", capacity=120)] + [
                dict(code=f"{building}-{room}", capacity=30) for room in range(101, 105)
            ]
            cohort_teachers = [
                f"{surname} {extra_names[cohort_number - 2]}" for surname in extra_surnames
            ]
        for week in range(16):
            for ci, course in enumerate(courses):
                code = course["code"]
                if course["is_mandatory"]:
                    participating_groups = cohort
                elif ci == len(catalog["courses"]):
                    participating_groups = [g for i, g in enumerate(cohort) if i in (1, 3)]
                else:
                    participating_groups = cohort[2:3]
                enrollment_year = course["academic_year_start"] - (course["semester"] - 1) // 2
                participating_groups = [
                    group for group in participating_groups if group.endswith(f"-{enrollment_year % 100:02d}")
                ]
                if not participating_groups:
                    continue
                september = date(course["academic_year_start"], 9, 1)
                first_monday = september + timedelta(days=(-september.weekday()) % 7)
                lecture = week % 2 == 0
                batches = [participating_groups] if lecture else [[g] for g in participating_groups]
                for batch in batches:
                    listeners = [s for s in students if s["group_code"] in batch]
                    for day_index, slot in product(range(6), range(len(SLOTS))):
                        day = first_monday + timedelta(weeks=week, days=day_index)
                        resources = [("group", g) for g in batch] + [("teacher", cohort_teachers[ci])]
                        if any((day, slot, kind, value) in occupied for kind, value in resources):
                            continue
                        room = next((
                            r for r in (cohort_rooms[:1] if lecture else cohort_rooms[1:])
                            if r["capacity"] >= len(listeners) and (day, slot, "room", r["code"]) not in occupied
                        ), None)
                        if room:
                            break
                    else:
                        raise ValueError(f"Не удалось разместить {code}, неделя {week + 1}")
                    for kind, value in resources + [("room", room["code"])]:
                        occupied.add((day,slot,kind,value))
                    starts, ends = SLOTS[slot]
                    closed = day <= AS_OF
                    for group in batch:
                        key = f"{code}:w{week + 1:02d}:{group}"
                        # Сохраняем прежний ключ случайности при переименовании группы.
                        seed_group = f"БСБО-{16 + GROUP_CODES.index(group)}-23"
                        seed_key = f"{code}:w{week + 1:02d}:{seed_group}"
                        week_start = (first_monday + timedelta(weeks=week)).isoformat()
                        data["schedule"].append(dict(
                            key=key, lecture_key=f"{code}:{week + 1:02d}", group_code=group,
                            scheduled_date=day.isoformat(), week_start_date=week_start,
                            starts_at=starts, ends_at=ends, classroom=room["code"],
                            teacher_name=cohort_teachers[ci], status="completed" if closed else "scheduled"
                        ))
                        if closed:
                            for student in listeners:
                                if student["group_code"] != group:
                                    continue
                                digest = hashlib.sha256(f"{seed_key}|{student['email']}".encode()).digest()
                                data["attendance"].append(dict(
                                    week_start_date=week_start, schedule_key=key,
                                    student_email=student["email"],
                                    is_present=int.from_bytes(digest[:2], "big") % 100 >= 15,
                                    recorded_at=f"{day.isoformat()}T{ends}:00+03:00",
                                    marked_by=cohort_teachers[ci], note=None
                                ))
    return data, materials


def main():
    data, materials = build()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    materials_dir = OUTPUT / "materials"
    materials_dir.mkdir(parents=True, exist_ok=True)
    for file_name, content in materials.items():
        (materials_dir / file_name).write_text(content, encoding="utf-8")
    (OUTPUT / "dataset.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for table, rows in data.items():
        print(f"{table}: {len(rows)}")
    print(f"Тексты материалов: {len(materials)}")


if __name__ == "__main__":
    main()
