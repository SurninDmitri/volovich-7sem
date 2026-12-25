MATCH (s:Practice03:Student)-[:MEMBER_OF]->(g:Practice03:Group)
      -[:HAS_SCHEDULE]->(p:Practice03:Schedule)
      -[:FOR_LECTURE]->(l:Practice03:Lecture)<-[:HAS_LESSON]-(c:Practice03:Course)
WHERE g.code = $group_code
  AND c.department_id = g.department_id
  AND p.status <> 'cancelled'
  AND l.lesson_type = 'lecture'
OPTIONAL MATCH (s)-[visit:ATTENDED]->(p)
WHERE p.status = 'completed'
RETURN
  s.record_book AS record_book,
  c {.*} AS course,
  g {.*} AS study_group,
  2 * count(*) AS planned_hours,
  2 * count(visit) AS attended_hours
