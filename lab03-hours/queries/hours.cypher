MATCH (s:Practice03:Student)-[:MEMBER_OF]->(g:Practice03:Group)
      -[:HAS_SCHEDULE]->(p:Practice03:Schedule)-[:FOR_LECTURE]->(l:Practice03:Lecture)
WHERE g.code = $group_code AND p.status <> 'cancelled'
  AND l.lesson_type = 'lecture' AND s.enrollment_date <= p.scheduled_date
RETURN p.id AS schedule_id, g.id AS group_id, l.id AS lecture_id, l.course_id AS course_id,
       p.week_start_date AS week_start_date, p.status AS status,
       g { .id, .specialty_id, .department_id, .code, .training_profile,
           .enrollment_year, .curator_name, .group_leader_student_id } AS study_group,
       collect(DISTINCT s { .id, .record_book }) AS students
