-- Run in pgAdmin while connected to jmm_db.
-- Student columns in the requested display order.
SELECT jmm_student_id AS "Student ID", jmm_name AS "Full Name",
       jmm_age AS "Age", jmm_email AS "Email", jmm_course AS "Course",
       jmm_year_level AS "Year Level"
FROM public.students
ORDER BY jmm_student_id, id;

-- Teacher records.
SELECT jmm_teacher_id AS "Teacher ID", jmm_name AS "Full Name",
       jmm_age AS "Age", jmm_email AS "Email",
       jmm_department AS "Department", jmm_subject AS "Subject", jmm_address AS "Address"
FROM public.teachers
ORDER BY jmm_teacher_id, id;

-- Equivalent to the first directory page (10 records).
SELECT * FROM public.students ORDER BY jmm_student_id, id LIMIT 10 OFFSET 0;
SELECT * FROM public.teachers ORDER BY jmm_teacher_id, id LIMIT 10 OFFSET 0;

-- Counts and migration history.
SELECT COUNT(*) AS student_count FROM public.students;
SELECT COUNT(*) AS teacher_count FROM public.teachers;
SELECT app, name, applied FROM django_migrations
WHERE app = 'students' ORDER BY name;
