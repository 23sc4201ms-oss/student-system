from datetime import date
from importlib import import_module
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext

from .models import Course, StudentIDSequence, Students, TeacherIDSequence, Teachers
from .tests import jmm_student_data, jmm_teacher_data


BASELINE = ('students', '0001_jmm_initial')
CURRENT = ('students', '0003_restore_student_course')


class JMMMigrationTests(TransactionTestCase):
    def migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.migrate([target])
        if target[1] is not None:
            return executor.loader.project_state([target]).apps

    def tearDown(self):
        MigrationExecutor(connection).migrate([CURRENT])
        super().tearDown()

    def assert_record_columns(self):
        expected = {
            'students': ['id', 'jmm_student__id', 'jmm_first_name', 'jmm_middle_name',
                         'jmm_last_name', 'jmm_age', 'jmm_email', 'jmm_course', 'jmm_year_level', 'jmm_address'],
            'teachers': ['id', 'teacher_id', 'jmm_first_name', 'jmm_middle_name',
                         'jmm_last_name', 'jmm_age', 'jmm_email', 'jmm_department', 'jmm_address'],
        }
        with connection.cursor() as cursor:
            for table, columns in expected.items():
                actual = connection.introspection.get_table_description(cursor, table)
                self.assertEqual({field.name for field in actual}, set(columns))

    def test_fresh_database_has_requested_columns_courses_and_working_ids(self):
        self.migrate(('students', None))
        self.migrate(CURRENT)
        self.assert_record_columns()
        self.assertEqual(set(Course.objects.values_list('jmm_code', flat=True)),
                         {'BSIT', 'BSCS', 'BSIS', 'BSOA', 'BSBA', 'BSA', 'BSHM'})
        student_data = jmm_student_data()
        student_data.pop('jmm_student_id')
        with patch('students.models.timezone.localdate', return_value=date(2026, 12, 7)):
            student = Students.objects.create(**student_data)
        teacher_data = jmm_teacher_data()
        teacher_data.pop('jmm_teacher_id')
        teacher = Teachers.objects.create(**teacher_data)
        self.assertEqual(student.jmm_student_id, '26-SC-0001')
        self.assertEqual(teacher.jmm_teacher_id, 'T-SC-0001')
        self.assertEqual(student.jmm_full_name, 'Sample Student 1')
        self.assertFalse(hasattr(student, 'jmm_name'))
        self.assertFalse(hasattr(teacher, 'jmm_user'))

    def test_restoring_course_keeps_rows_and_accepts_older_inserts(self):
        apps = self.migrate(('students', '0002_simplify_record_columns'))
        old_students = apps.get_model('students', 'Students')
        data = jmm_student_data()
        data.pop('jmm_course')
        record = old_students.objects.create(**data)
        before = old_students.objects.get(pk=record.pk)
        original = {field.attname: getattr(before, field.attname) for field in old_students._meta.fields}
        self.migrate(CURRENT)
        current = Students.objects.get(pk=record.pk)
        self.assertEqual({key: getattr(current, key) for key in original}, original)
        self.assertEqual(current.jmm_course, '')
        data = jmm_student_data(2)
        data.pop('jmm_course')
        inserted = old_students.objects.create(**data)
        self.assertEqual(Students.objects.get(pk=inserted.pk).jmm_course, '')

    def test_existing_history_preserves_ids_names_contacts_counters_and_accounts(self):
        apps = self.migrate(BASELINE)
        user = get_user_model().objects.create_user('preserved-account')
        student = apps.get_model('students', 'Students').objects.create(
            id=42, jmm_student_id='26-SC-0042', jmm_first_name='Maria',
            jmm_middle_name='Ana', jmm_last_name='Santos', jmm_name='Maria Ana Santos',
            jmm_age=21, jmm_email='preserved.student@example.com', jmm_course='BSIT',
            jmm_year_level=3, jmm_address='Preserved student address', jmm_user_id=user.pk,
        )
        teacher = apps.get_model('students', 'Teachers').objects.create(
            id=84, jmm_teacher_id='T-SC-0084', jmm_name='Juan Reyes',
            jmm_age=40, jmm_email='preserved.teacher@example.com',
            jmm_department='Preserved department', jmm_subject='Old subject',
            jmm_address='Preserved teacher address',
        )
        StudentIDSequence.objects.update_or_create(jmm_prefix='26-SC', defaults={'jmm_last_number': 42})
        TeacherIDSequence.objects.update_or_create(jmm_prefix='T-SC', defaults={'jmm_last_number': 84})

        # Simulate the complete history on the deployed database, before squashing.
        replacement = import_module('students.migrations.0001_jmm_initial').Migration
        recorder = MigrationRecorder(connection)
        for key in replacement.replaces:
            recorder.record_applied(*key)
        recorder.record_unapplied(*BASELINE)
        executor = MigrationExecutor(connection)
        self.assertEqual([migration.name for migration, backwards in executor.migration_plan([CURRENT])],
                         ['0002_simplify_record_columns', CURRENT[1]])
        with CaptureQueriesContext(connection) as queries:
            executor.migrate([CURRENT])
        self.assertFalse(any('CREATE TABLE' in query['sql'].upper() for query in queries))
        self.assertIn(BASELINE, recorder.applied_migrations())
        self.assert_record_columns()

        current_student = Students.objects.get(pk=student.pk)
        current_teacher = Teachers.objects.get(pk=teacher.pk)
        self.assertEqual(current_student.jmm_student_id, '26-SC-0042')
        self.assertEqual(current_teacher.jmm_teacher_id, 'T-SC-0084')
        self.assertEqual(current_student.jmm_full_name, 'Maria Ana Santos')
        self.assertEqual(current_teacher.jmm_full_name, 'Juan Reyes')
        self.assertEqual(current_student.jmm_email, 'preserved.student@example.com')
        self.assertEqual(current_student.jmm_year_level, 3)
        self.assertEqual(current_student.jmm_age, 21)
        self.assertEqual(current_teacher.jmm_department, 'Preserved department')
        self.assertEqual(current_teacher.jmm_age, 40)
        self.assertEqual(current_student.jmm_address, 'Preserved student address')
        self.assertEqual(current_teacher.jmm_address, 'Preserved teacher address')
        self.assertTrue(get_user_model().objects.filter(pk=user.pk).exists())
        self.assertEqual(StudentIDSequence.objects.get(pk='26-SC').jmm_last_number, 42)
        self.assertEqual(TeacherIDSequence.objects.get(pk='T-SC').jmm_last_number, 84)
