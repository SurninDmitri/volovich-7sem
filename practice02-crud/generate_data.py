import random
from datetime import date, timedelta

GROUP = {
    "code": "БСБО-16-23",
    "specialty": "09.03.04 Программная инженерия",
    "enrollment_year": 2023,
}


STUDENTS = [
    {
        "record_book": "230001",
        "first_name": "Александр",
        "last_name": "Иванов",
        "email": "ivanov@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230002",
        "first_name": "Максим",
        "last_name": "Петров",
        "email": "petrov@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230003",
        "first_name": "Дмитрий",
        "last_name": "Смирнов",
        "email": "smirnov@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230004",
        "first_name": "Илья",
        "last_name": "Кузнецов",
        "email": "kuznetsov@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230005",
        "first_name": "Артём",
        "last_name": "Соколов",
        "email": "sokolov@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230006",
        "first_name": "Анна",
        "last_name": "Морозова",
        "email": "morozova@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230007",
        "first_name": "Мария",
        "last_name": "Волкова",
        "email": "volkova@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230008",
        "first_name": "Екатерина",
        "last_name": "Лебедева",
        "email": "lebedeva@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230009",
        "first_name": "Никита",
        "last_name": "Новиков",
        "email": "novikov@example.com",
        "group": GROUP["code"],
    },
    {
        "record_book": "230010",
        "first_name": "София",
        "last_name": "Фёдорова",
        "email": "fedorova@example.com",
        "group": GROUP["code"],
    },
]


COURSES = [
    {
        "id": "software_architecture",
        "name": "Проектирование архитектуры ПО",
        "description": (
            "Проектирование архитектуры программных систем, "
            "выбор хранилищ данных и архитектурных решений."
        ),
        "semester": 7,
        "elective": False,
    },
    {
        "id": "databases",
        "name": "Базы данных",
        "description": (
            "Реляционные и нереляционные базы данных, "
            "SQL, проектирование схем и работа с СУБД."
        ),
        "semester": 7,
        "elective": False,
    },
    {
        "id": "mobile_development",
        "name": "Разработка мобильных приложений",
        "description": (
            "Разработка мобильных приложений, пользовательских "
            "интерфейсов и взаимодействие компонентов приложения."
        ),
        "semester": 7,
        "elective": False,
    },
    {
        "id": "machine_learning",
        "name": "Машинное обучение",
        "description": (
            "Методы машинного обучения, построение моделей, "
            "подготовка данных и оценка качества."
        ),
        "semester": 7,
        "elective": True,
    },
    {
        "id": "data_analysis",
        "name": "Анализ данных",
        "description": (
            "Методы обработки, исследования и визуализации данных "
            "с использованием программных средств."
        ),
        "semester": 7,
        "elective": True,
    },
]


def generate_enrollments():
    """
    Формирует связи студент -> курс.

    Обязательные курсы получают все студенты.
    Из двух курсов по выбору каждому студенту назначается один.
    """
    enrollments = []

    mandatory_courses = [
        course for course in COURSES if not course["elective"]
    ]

    elective_courses = [course for course in COURSES if course["elective"]]

    for index, student in enumerate(STUDENTS):
        for course in mandatory_courses:
            enrollments.append(
                {
                    "record_book": student["record_book"],
                    "course_id": course["id"],
                }
            )

        elective_course = elective_courses[index % len(elective_courses)]

        enrollments.append(
            {
                "record_book": student["record_book"],
                "course_id": elective_course["id"],
            }
        )

    return enrollments


def generate_schedule(num_weeks=4):
    """
    Создаёт по одному занятию каждого курса в неделю.
    """
    schedule = []

    first_week = date(2026, 9, 7)
    lesson_id = 1

    for week_number in range(num_weeks):
        week_start = first_week + timedelta(weeks=week_number)

        for course_number, course in enumerate(COURSES):
            lesson_date = week_start + timedelta(days=course_number)

            schedule.append(
                {
                    "lesson_id": lesson_id,
                    "course_id": course["id"],
                    "group": GROUP["code"],
                    "lesson_date": lesson_date,
                    "week_start": week_start,
                }
            )

            lesson_id += 1

    return schedule


def generate_attendance(schedule, seed=42):
    """
    Случайно формирует посещаемость студентов.

    seed фиксирован, чтобы при каждом запуске получать
    одинаковый результат.
    """
    random.seed(seed)

    enrollments = generate_enrollments()

    enrolled_pairs = {
        (item["record_book"], item["course_id"]) for item in enrollments
    }

    attendance = []

    for lesson in schedule:
        for student in STUDENTS:
            pair = (
                student["record_book"],
                lesson["course_id"],
            )

            if pair not in enrolled_pairs:
                continue

            attendance.append(
                {
                    "lesson_id": lesson["lesson_id"],
                    "record_book": student["record_book"],
                    "week_start": lesson["week_start"],
                    "is_present": random.random() < 0.8,
                }
            )

    return attendance


ENROLLMENTS = generate_enrollments()
SCHEDULE = generate_schedule()
ATTENDANCE = generate_attendance(SCHEDULE)


if __name__ == "__main__":
    print(f"Группа: {GROUP['code']}")
    print(f"Студентов: {len(STUDENTS)}")
    print(f"Курсов: {len(COURSES)}")
    print(f"Связей студент-курс: {len(ENROLLMENTS)}")
    print(f"Занятий: {len(SCHEDULE)}")
    print(f"Записей посещаемости: {len(ATTENDANCE)}")
