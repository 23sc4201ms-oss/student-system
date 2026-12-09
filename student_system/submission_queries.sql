-- Run in pgAdmin while connected to jmm_db.
-- Student columns in the requested display order.
SELECT id, jmm_student__id, jmm_first_name, jmm_middle_name, jmm_last_name,
       jmm_age, jmm_email, jmm_year_level, jmm_course, jmm_address
FROM public.students
ORDER BY jmm_student__id, id;

-- Teacher records.
SELECT id, jmm_teacher_id, jmm_first_name, jmm_middle_name, jmm_last_name,
       jmm_age, jmm_email, jmm_department, jmm_address
FROM public.teachers
ORDER BY jmm_teacher_id, id;

-- Equivalent to the first directory page (10 records).
SELECT * FROM public.students ORDER BY jmm_student__id, id LIMIT 10 OFFSET 0;
SELECT * FROM public.teachers ORDER BY jmm_teacher_id, id LIMIT 10 OFFSET 0;

-- Counts and migration history.
SELECT COUNT(*) AS student_count FROM public.students;
SELECT COUNT(*) AS teacher_count FROM public.teachers;
SELECT app, name, applied FROM django_migrations
WHERE app = 'students' ORDER BY name;
