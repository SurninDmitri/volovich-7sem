MATCH (course:Practice03:Course)-[:HAS_LESSON]->(lesson:Practice03:Lecture)
      <-[:FOR_LECTURE]-(event:Practice03:Schedule)<-[:HAS_SCHEDULE]-(cohort:Practice03:Group)
WHERE course.academic_year_start = $academic_year AND course.semester = $semester
  AND lesson.requires_equipment AND event.status <> 'cancelled'
OPTIONAL MATCH (student:Practice03:Student)-[:MEMBER_OF]->(cohort)
WHERE student.status = 'active' AND student.enrollment_date <= event.scheduled_date
WITH course, lesson, event.scheduled_date AS scheduled_date,
       event.starts_at AS starts_at, event.ends_at AS ends_at,
       event.classroom AS classroom, event.teacher_name AS teacher_name,
       count(DISTINCT student.id) AS listener_count
RETURN course { .id, .code, .title, .description, .academic_year_start,
                .semester, .is_elective, .department_id, .specialty_id } AS course,
       lesson { .id, .course_id, .title, .annotation, .lesson_type,
                .order_number, .academic_hours, .tags, .requires_equipment } AS lecture,
       scheduled_date, starts_at, ends_at, classroom, teacher_name, listener_count
