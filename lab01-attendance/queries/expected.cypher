MATCH (s:Practice03:Student)-[:MEMBER_OF]->(g:Practice03:Group)
      -[:HAS_SCHEDULE]->(p:Practice03:Schedule)
      -[:FOR_LECTURE]->(l:Practice03:Lecture)
WHERE l.id IN $lecture_ids
  AND l.lesson_type = 'lecture'
  AND p.status = 'completed'
  AND p.scheduled_date >= $date_from
  AND p.scheduled_date <= $date_to
RETURN p.id AS schedule_id, s.id AS student_id, p.week_start_date AS week_start_date
