MATCH (course:Practice03:Course)-[:HAS_LESSON]->(lesson:Practice03:Lecture)
      <-[:FOR_LECTURE]-(event:Practice03:Schedule)<-[:HAS_SCHEDULE]-(cohort:Practice03:Group)
WHERE course.academic_year_start = $academic_year AND course.semester = $semester
  AND lesson.requires_equipment AND event.status <> 'cancelled'
OPTIONAL MATCH (student:Practice03:Student)-[:MEMBER_OF]->(cohort)
WHERE student.status = 'active' AND student.enrollment_date <= event.scheduled_date
RETURN course.id AS course_id, lesson.id AS lecture_id,
       event.scheduled_date AS scheduled_date, event.starts_at AS starts_at, event.ends_at AS ends_at,
       event.classroom AS classroom, event.teacher_name AS teacher_name,
       count(DISTINCT student.id) AS listener_count
