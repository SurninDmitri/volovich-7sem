SELECT st.student_id, e.course_id,
       count(*) * 2 AS planned_hours,
       count(*) FILTER (WHERE e.status = 'completed' AND a.is_present) * 2 AS attended_hours
FROM jsonb_to_recordset(%(events)s::jsonb) AS e(
    schedule_id integer, course_id integer, week_start_date date, status text, student_ids integer[]
)
CROSS JOIN LATERAL unnest(e.student_ids) AS st(student_id)
LEFT JOIN practice03.attendance a
  ON a.schedule_id = e.schedule_id AND a.week_start_date = e.week_start_date AND a.student_id = st.student_id
GROUP BY st.student_id, e.course_id
ORDER BY st.student_id, e.course_id;
