WITH statistics AS (
    SELECT st.id AS student_id, st.record_book, st.group_id,
           count(*) AS expected_count,
           count(a.is_present) AS marked_count,
           count(*) FILTER (WHERE a.is_present) AS present_count
    FROM jsonb_to_recordset(%(events)s::jsonb) AS g(
        schedule_id integer, group_id integer, lecture_id integer, student_ids integer[]
    )
    JOIN practice03.schedule p
      ON p.id = g.schedule_id AND p.group_id = g.group_id AND p.lecture_id = g.lecture_id
    JOIN practice03.students st ON st.id = ANY(g.student_ids) AND st.group_id = p.group_id
    LEFT JOIN practice03.attendance a
      ON a.schedule_id = p.id AND a.student_id = st.id AND a.week_start_date = p.week_start_date
     AND a.week_start_date >= %(week_from)s AND a.week_start_date < %(week_after)s
    GROUP BY st.id, st.record_book, st.group_id
)
SELECT student_id, record_book, group_id,
       round(100.0 * present_count / nullif(marked_count, 0), 2)::double precision AS attendance_percent,
       sum(expected_count) OVER () AS total_expected
FROM statistics
ORDER BY present_count::numeric / nullif(marked_count, 0), student_id
LIMIT 10;
