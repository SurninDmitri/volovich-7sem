MATCH (c:Practice03:Course)-[:HAS_LESSON]->(l:Practice03:Lecture)
      <-[:FOR_LECTURE]-(p:Practice03:Schedule)<-[:HAS_SCHEDULE]-(g:Practice03:Group)
WHERE c.academic_year_start = $academic_year AND c.semester = $semester
  AND l.requires_equipment AND p.status <> 'cancelled'
OPTIONAL MATCH (s:Practice03:Student)-[:MEMBER_OF]->(g)
WHERE s.status = 'active' AND s.enrollment_date <= p.scheduled_date
RETURN c.id AS course_id, l.id AS lecture_id,
       p.scheduled_date AS scheduled_date, p.starts_at AS starts_at, p.ends_at AS ends_at,
       p.classroom AS classroom, p.teacher_name AS teacher_name,
       count(DISTINCT s.id) AS listener_count
