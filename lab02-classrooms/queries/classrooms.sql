SELECT to_jsonb(c) AS course, to_jsonb(l) AS lecture,
       p.scheduled_date, p.starts_at, p.ends_at, p.classroom, p.teacher_name, p.listener_count
FROM jsonb_to_recordset(%(classes)s::jsonb) AS p(
    course_id integer, lecture_id integer, scheduled_date date, starts_at time, ends_at time,
    classroom text, teacher_name text, listener_count bigint
)
JOIN practice03.courses c ON c.id = p.course_id
JOIN practice03.lectures l ON l.id = p.lecture_id AND l.course_id = c.id
ORDER BY c.id, l.order_number, p.scheduled_date, p.starts_at, p.classroom;
