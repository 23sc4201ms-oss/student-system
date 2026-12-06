"""Regression coverage for schemas that existed before the JMM rename."""
from unittest.mock import patch

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from .models import Students, Teachers
from .tests import jmm_student_data, jmm_teacher_data


def legacy_student_data(index=1, **changes):
    data = {key.replace('jmm_', 'jcr_', 1): value for key, value in jmm_student_data(index).items()}
    data.update(changes)
    return data


def legacy_teacher_data(index=1, **changes):
    data = {key.replace('jmm_', 'jcr_', 1): value for key, value in jmm_teacher_data(index).items()}
    data.update(changes)
    return data


class JMMLegacyStudentTeacherMigrationTests(TransactionTestCase):
    def test_legacy_student_ids_continue_after_existing_and_reserved_numbers(self):
        before = [('students', '0006_email_names_without_dots')]
        after = [('students', '0007_legacy_student_ids')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            Student = apps.get_model('students', 'Students')
            Sequence = apps.get_model('students', 'StudentIDSequence')
            User = apps.get_model('auth', 'User')
            user = User.objects.create(username='legacyidstudent')
            first = Student.objects.create(**legacy_student_data(1, jcr_user=user))
            second = Student.objects.create(**legacy_student_data(2))
            existing = Student.objects.create(**legacy_student_data(3, jcr_student_id='26-SC-0009'))
            other_year = Student.objects.create(**legacy_student_data(4, jcr_student_id='25-SC-0001'))
            # Reserve numbers from records that may already have been deleted.
            Sequence.objects.update_or_create(jcr_prefix='26-SC', defaults={'jcr_last_number': 12})
            fields = [field.name for field in Student._meta.concrete_fields if field.name != 'jcr_student_id']
            original_records = list(Student.objects.order_by('pk').values(*fields))
            MigrationExecutor(connection).migrate(after)
            first.refresh_from_db()
            second.refresh_from_db()
            existing.refresh_from_db()
            other_year.refresh_from_db()
            self.assertEqual(first.jcr_student_id, '26-SC-0013')
            self.assertEqual(second.jcr_student_id, '26-SC-0014')
            self.assertEqual(existing.jcr_student_id, '26-SC-0009')
            self.assertEqual(other_year.jcr_student_id, '25-SC-0001')
            self.assertEqual(list(Student.objects.order_by('pk').values(*fields)), original_records)
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
            data = jmm_student_data(5)
            data.pop('jmm_student_id')
            from datetime import date
            with patch('students.models.timezone.localdate', return_value=date(2026, 12, 2)):
                self.assertEqual(Students.objects.create(**data).jmm_student_id, '26-SC-0015')
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())

    def test_legacy_student_ids_skip_existing_numbers_without_a_counter(self):
        before = [('students', '0006_email_names_without_dots')]
        after = [('students', '0007_legacy_student_ids')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            Student = apps.get_model('students', 'Students')
            Sequence = apps.get_model('students', 'StudentIDSequence')
            first = Student.objects.create(**legacy_student_data(1))
            second = Student.objects.create(**legacy_student_data(2))
            third = Student.objects.create(**legacy_student_data(3, jcr_student_id='26-SC-0003'))
            MigrationExecutor(connection).migrate(after)
            first.refresh_from_db()
            second.refresh_from_db()
            third.refresh_from_db()
            self.assertEqual(first.jcr_student_id, '26-SC-0004')
            self.assertEqual(second.jcr_student_id, '26-SC-0005')
            self.assertEqual(third.jcr_student_id, '26-SC-0003')
            self.assertEqual(Sequence.objects.get(pk='26-SC').jcr_last_number, 5)
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())

    def test_email_dots_removed_with_collisions_and_account_links_preserved(self):
        before = [('students', '0005_teacher_ids_named_emails')]
        after = [('students', '0006_email_names_without_dots')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            Student = apps.get_model('students', 'Students')
            Teacher = apps.get_model('students', 'Teachers')
            User = apps.get_model('auth', 'User')
            user = User.objects.create(username='nodotteacher', email='ma.ria.santos@email.com')
            student = Student.objects.create(
                jcr_student_id='26-SC-0001', jcr_name='Maria Santos',
                jcr_email='maria.santos@email.com', jcr_course='BSIT',
            )
            unrelated = Student.objects.create(
                jcr_student_id='26-SC-0002', jcr_name='Other Person',
                jcr_email='other.person@school.edu', jcr_course='BSIT',
            )
            Teacher.objects.create(
                jcr_teacher_id='T-SC-0001', jcr_name='Maria Santos', jcr_age=35,
                jcr_email='mariasantos@email.com', jcr_department='IT', jcr_subject='Web',
            )
            teacher = Teacher.objects.create(
                jcr_teacher_id='T-SC-0002', jcr_name='Maria Santos', jcr_age=35,
                jcr_email=user.email, jcr_department='IT', jcr_subject='Web', jcr_user=user,
            )
            MigrationExecutor(connection).migrate(after)
            student.refresh_from_db()
            teacher.refresh_from_db()
            unrelated.refresh_from_db()
            user.refresh_from_db()
            self.assertEqual(student.jcr_email, 'mariasantos2@email.com')
            self.assertEqual(teacher.jcr_email, 'mariasantos3@email.com')
            self.assertEqual(user.email, teacher.jcr_email)
            self.assertEqual(teacher.jcr_user_id, user.pk)
            self.assertEqual(teacher.jcr_teacher_id, 'T-SC-0002')
            self.assertEqual(student.jcr_student_id, '26-SC-0001')
            self.assertEqual(unrelated.jcr_email, 'other.person@school.edu')
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())

    def test_migration_preserves_existing_students(self):
        before = [('students', '0002_student_jcr_email')]
        after = [('students', '0004_student_names_accounts')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            LegacyStudent = executor.loader.project_state(before).apps.get_model('students', 'Students')
            for index in range(1, 3):
                LegacyStudent.objects.create(jcr_name=f'Legacy Student {index}', jcr_age=20, jcr_course='BSIT', jcr_email=f'legacy{index}@example.com')
            records = list(LegacyStudent.objects.order_by('id').values_list('id', 'jcr_name', 'jcr_age', 'jcr_course', 'jcr_email'))
            executor = MigrationExecutor(connection)
            executor.migrate(after)
            MigratedStudent = executor.loader.project_state(after).apps.get_model('students', 'Students')
            self.assertEqual(list(MigratedStudent.objects.order_by('id').values_list('id', 'jcr_name', 'jcr_age', 'jcr_course', 'jcr_email')), records)
            self.assertEqual(MigratedStudent.objects.count(), 2)
            self.assertEqual(len(set(MigratedStudent.objects.values_list('jcr_student_id', flat=True))), 2)
            self.assertTrue(all(student.jcr_year_level == 1 for student in MigratedStudent.objects.all()))
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())

    def test_directory_migration_preserves_accounts_and_real_emails(self):
        before = [('students', '0004_student_names_accounts')]
        after = [('students', '0005_teacher_ids_named_emails')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            Student = apps.get_model('students', 'Students')
            Teacher = apps.get_model('students', 'Teachers')
            User = apps.get_model('auth', 'User')
            user = User.objects.create(username='migrationteacher', email='demo.teacher01@example.com')
            student = Student.objects.create(
                jcr_student_id='26-SC-0021', jcr_name='Maria Santos', jcr_first_name='Maria',
                jcr_last_name='Santos', jcr_age=20, jcr_course='BSIT', jcr_email='student-1@example.com',
            )
            teacher = Teacher.objects.create(
                jcr_teacher_id='DEMO-T-001', jcr_name='Maria Santos', jcr_age=35,
                jcr_email=user.email, jcr_department='IT', jcr_subject='Programming', jcr_user=user,
            )
            preserved = Teacher.objects.create(
                jcr_teacher_id='T-SC-0042', jcr_name='Existing Teacher', jcr_age=35,
                jcr_email='maria.santos@email.com', jcr_department='IT', jcr_subject='Programming',
            )
            executor = MigrationExecutor(connection)
            executor.migrate(after)
            MigratedStudent = executor.loader.project_state(after).apps.get_model('students', 'Students')
            migrated_student = MigratedStudent.objects.get(pk=student.pk)
            migrated_teacher = Teacher.objects.get(pk=teacher.pk)
            self.assertEqual(migrated_student.jcr_email, 'maria.santos.2@email.com')
            self.assertEqual(migrated_student.jcr_student_id, '26-SC-0021')
            self.assertEqual(migrated_teacher.jcr_email, 'maria.santos.3@email.com')
            self.assertEqual(migrated_teacher.jcr_teacher_id, 'T-SC-0043')
            self.assertEqual(migrated_teacher.jcr_user_id, user.pk)
            user.refresh_from_db()
            self.assertEqual(user.email, migrated_teacher.jcr_email)
            kept = Teacher.objects.get(pk=preserved.pk)
            self.assertEqual(kept.jcr_teacher_id, 'T-SC-0042')
            self.assertEqual(kept.jcr_email, 'maria.santos@email.com')
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
            new_data = jmm_teacher_data(99, jmm_email='next.teacher@email.com')
            new_data.pop('jmm_teacher_id')
            self.assertEqual(Teachers.objects.create(**new_data).jmm_teacher_id, 'T-SC-0044')
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())


class JMMLegacyTeacherNameMigrationTests(TransactionTestCase):
    def test_teacher_names_and_existing_catalog_values_are_preserved(self):
        before = [('students', '0007_legacy_student_ids')]
        after = [('students', '0008_teacher_names_courses_subjects')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            Teacher = apps.get_model('students', 'Teachers')
            Student = apps.get_model('students', 'Students')
            User = apps.get_model('auth', 'User')
            user = User.objects.create(username='preservedteacher')
            teacher = Teacher.objects.create(
                jcr_teacher_id='T-SC-0042', jcr_name='Camille Dela Cruz', jcr_age=35,
                jcr_email='camilledelacruz@email.com', jcr_department='IT',
                jcr_subject='Existing Subject', jcr_user=user,
            )
            Student.objects.create(**legacy_student_data(jcr_course='CUSTOM'))
            fields = [field.name for field in Teacher._meta.concrete_fields]
            original = list(Teacher.objects.values(*fields))
            executor = MigrationExecutor(connection)
            executor.migrate(after)
            apps_after = executor.loader.project_state(after).apps
            TeacherAfter = apps_after.get_model('students', 'Teachers')
            SubjectAfter = apps_after.get_model('students', 'Subject')
            CourseAfter = apps_after.get_model('students', 'Course')
            self.assertEqual(list(TeacherAfter.objects.values(*fields)), original)
            record = TeacherAfter.objects.get(pk=teacher.pk)
            self.assertEqual(record.jcr_first_name, 'Camille Dela')
            self.assertEqual(record.jcr_middle_name, '')
            self.assertEqual(record.jcr_last_name, 'Cruz')
            self.assertTrue(SubjectAfter.objects.filter(jcr_name='Existing Subject').exists())
            self.assertTrue(CourseAfter.objects.filter(jcr_code='CUSTOM').exists())
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())

    def test_teacher_address_migration_preserves_existing_teachers(self):
        before = [('students', '0008_teacher_names_courses_subjects')]
        after = [('students', '0009_teacher_address')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            Teacher = apps.get_model('students', 'Teachers')
            teacher = Teacher.objects.create(
                jcr_teacher_id='T-SC-0099', jcr_first_name='Elena', jcr_last_name='Navarro',
                jcr_name='Elena Navarro', jcr_age=39, jcr_email='elenanavarro@email.com',
                jcr_department='General Education', jcr_subject='Communication',
            )
            MigrationExecutor(connection).migrate(after)
            apps_after = MigrationExecutor(connection).loader.project_state(after).apps
            TeacherAfter = apps_after.get_model('students', 'Teachers')
            migrated = TeacherAfter.objects.get(pk=teacher.pk)
            self.assertEqual(migrated.jcr_name, 'Elena Navarro')
            self.assertEqual(migrated.jcr_department, 'General Education')
            self.assertEqual(migrated.jcr_address, '')
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())

    def test_teacher_subject_migration_preserves_existing_teachers(self):
        before = [('students', '0009_teacher_address')]
        after = [('students', '0010_teacher_subject')]
        executor = MigrationExecutor(connection)
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            Teacher = apps.get_model('students', 'Teachers')
            teacher = Teacher.objects.create(
                jcr_teacher_id='T-SC-0100', jcr_first_name='Paolo', jcr_last_name='Garcia',
                jcr_name='Paolo Garcia', jcr_age=38, jcr_email='paologarcia@email.com',
                jcr_department='Information Technology', jcr_address='Taguig City',
            )
            MigrationExecutor(connection).migrate(after)
            TeacherAfter = MigrationExecutor(connection).loader.project_state(after).apps.get_model('students', 'Teachers')
            migrated = TeacherAfter.objects.get(pk=teacher.pk)
            self.assertEqual(migrated.jcr_name, 'Paolo Garcia')
            self.assertEqual(migrated.jcr_address, 'Taguig City')
            self.assertEqual(migrated.jcr_subject, '')
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
