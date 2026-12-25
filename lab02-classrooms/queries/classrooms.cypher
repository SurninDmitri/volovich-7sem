MATCH (c:Practice03:Course {id: $course_id})-[:HAS_LESSON]->(l:Practice03:Lecture)
      <-[:FOR_LECTURE]-(p:Practice03:Schedule)
      <-[:HAS_SCHEDULE]-(g:Practice03:Group)
      <-[:MEMBER_OF]-(s:Practice03:Student)
WHERE c.academic_year_start = $academic_year
  AND c.semester = $semester
  AND l.requires_equipment
  AND p.status <> 'cancelled'
  AND s.status = 'active'
RETURN
  l.id AS lecture_id,
  l.title AS lecture_title,
  p.scheduled_date AS scheduled_date,
  p.starts_at AS starts_at,
  p.ends_at AS ends_at,
  p.classroom AS classroom,
  p.teacher_name AS teacher_name,
  c.department_id AS department_id,
  c.specialty_id AS specialty_id,
  count(DISTINCT s) AS listener_count
ORDER BY lecture_id, scheduled_date, starts_at, classroom
