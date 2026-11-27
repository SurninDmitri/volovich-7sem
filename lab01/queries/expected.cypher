MATCH (student:Practice03:Student)-[:MEMBER_OF]->(cohort:Practice03:Group)
      -[:HAS_SCHEDULE]->(event:Practice03:Schedule)
      -[:FOR_LECTURE]->(lesson:Practice03:Lecture)
WHERE lesson.id IN $lecture_ids
  AND lesson.lesson_type = 'lecture'
  AND event.status = 'completed'
  AND event.scheduled_date >= $date_from
  AND event.scheduled_date <= $date_to
  AND student.enrollment_date <= event.scheduled_date
RETURN event.id AS schedule_id, cohort.id AS group_id, lesson.id AS lecture_id,
       collect(DISTINCT student.id) AS student_ids
