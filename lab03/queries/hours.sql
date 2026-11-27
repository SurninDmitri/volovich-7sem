SELECT member.student_id, event.course_id,
       count(*) * 2 AS planned_hours,
       count(*) FILTER (WHERE event.status = 'completed' AND mark.is_present) * 2 AS attended_hours
FROM jsonb_to_recordset(%(events)s::jsonb) AS event(
    schedule_id integer, course_id integer, week_start_date date, status text, student_ids integer[]
)
CROSS JOIN LATERAL unnest(event.student_ids) AS member(student_id)
LEFT JOIN practice03.attendance mark
  ON mark.schedule_id = event.schedule_id AND mark.week_start_date = event.week_start_date AND mark.student_id = member.student_id
GROUP BY member.student_id, event.course_id
ORDER BY member.student_id, event.course_id;
