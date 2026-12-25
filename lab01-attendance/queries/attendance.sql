SELECT
  st.record_book,
  round(100 * avg(a.is_present::int), 2)::double precision AS attendance_percent
FROM jsonb_to_recordset(%(expected)s::jsonb) AS e(
  schedule_id integer, student_id integer, week_start_date date
)
JOIN practice03.students st 
  ON st.id = e.student_id
JOIN practice03.attendance a
  ON a.schedule_id = e.schedule_id
  AND a.student_id = e.student_id
  AND a.week_start_date = e.week_start_date
GROUP BY st.id
ORDER BY attendance_percent, st.id
LIMIT 10;
