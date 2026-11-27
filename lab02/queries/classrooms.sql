SELECT to_jsonb(course) AS course, to_jsonb(lesson) AS lecture,
       class_event.scheduled_date, class_event.starts_at, class_event.ends_at, class_event.classroom, class_event.teacher_name, class_event.listener_count
FROM jsonb_to_recordset(%(classes)s::jsonb) AS class_event(
    course_id integer, lecture_id integer, scheduled_date date, starts_at time, ends_at time,
    classroom text, teacher_name text, listener_count bigint
)
JOIN practice03.courses course ON course.id = class_event.course_id
JOIN practice03.lectures lesson ON lesson.id = class_event.lecture_id AND lesson.course_id = course.id
ORDER BY course.id, lesson.order_number, class_event.scheduled_date, class_event.starts_at, class_event.classroom;
