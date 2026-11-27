WITH attendance_totals AS (
    SELECT student.id AS student_id, student.record_book, student.group_id,
           count(*) AS expected_count,
           count(mark.is_present) AS marked_count,
           count(*) FILTER (WHERE mark.is_present) AS present_count
    FROM jsonb_to_recordset(%(events)s::jsonb) AS event(
        schedule_id integer, group_id integer, lecture_id integer, student_ids integer[]
    )
    JOIN practice03.schedule scheduled
      ON scheduled.id = event.schedule_id AND scheduled.group_id = event.group_id AND scheduled.lecture_id = event.lecture_id
    JOIN practice03.students student ON student.id = ANY(event.student_ids) AND student.group_id = scheduled.group_id
    LEFT JOIN practice03.attendance mark
      ON mark.schedule_id = scheduled.id AND mark.student_id = student.id AND mark.week_start_date = scheduled.week_start_date
     AND mark.week_start_date >= %(week_from)s AND mark.week_start_date < %(week_after)s
    GROUP BY student.id, student.record_book, student.group_id
)
SELECT student_id, record_book, group_id,
       round(100.0 * present_count / nullif(marked_count, 0), 2)::double precision AS attendance_percent,
       sum(expected_count) OVER () AS total_expected
FROM attendance_totals
ORDER BY present_count::numeric / nullif(marked_count, 0), student_id
LIMIT 10;
