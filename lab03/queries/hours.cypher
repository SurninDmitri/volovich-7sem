MATCH (student:Practice03:Student)-[:MEMBER_OF]->(cohort:Practice03:Group)
      -[:HAS_SCHEDULE]->(event:Practice03:Schedule)-[:FOR_LECTURE]->(lesson:Practice03:Lecture)
WHERE cohort.code = $group_code AND event.status <> 'cancelled'
  AND lesson.lesson_type = 'lecture' AND student.enrollment_date <= event.scheduled_date
OPTIONAL MATCH (student)-[mark:ATTENDANCE]->(event)
WHERE mark.week_start_date = event.week_start_date
RETURN event.id AS schedule_id, cohort.id AS group_id, lesson.id AS lecture_id, lesson.course_id AS course_id,
       event.week_start_date AS week_start_date, event.status AS status,
       cohort { .id, .specialty_id, .department_id, .code, .training_profile,
           .enrollment_year, .curator_name, .group_leader_student_id } AS study_group,
       collect(DISTINCT student { .id, .record_book, is_present: coalesce(mark.is_present, false) }) AS students
