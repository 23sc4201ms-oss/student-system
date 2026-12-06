from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from .models import Students, Teachers
from .tests import jmm_student_data, jmm_teacher_data


class JMMFieldRenameMigrationTests(TransactionTestCase):
    model_names = ('Course', 'Subject', 'StudentIDSequence', 'TeacherIDSequence', 'Students', 'Teachers')

    def snapshot(self, apps):
        return {
            name: [
                {key.replace('jcr_', 'jmm_', 1): value for key, value in row.items()}
                for row in apps.get_model('students', name).objects.order_by('pk').values()
            ]
            for name in self.model_names
        }

    def test_rename_and_reverse_preserve_records_relationships_and_id_counters(self):
        before = [('students', '0010_teacher_subject')]
        after = [('students', '0011_jmm_field_names')]
        try:
            executor = MigrationExecutor(connection)
            executor.migrate(before)
            old = executor.loader.project_state(before).apps
            User = old.get_model('auth', 'User')
            student_user = User.objects.create(username='preserved_student')
            teacher_user = User.objects.create(username='preserved_teacher')
            old.get_model('students', 'Course').objects.create(jcr_code='MIGRATION', jcr_name='Preserved course')
            old.get_model('students', 'Subject').objects.create(jcr_name='Preserved subject')
            old.get_model('students', 'StudentIDSequence').objects.create(jcr_prefix='26-SC', jcr_last_number=42)
            old.get_model('students', 'TeacherIDSequence').objects.create(jcr_prefix='T-SC', jcr_last_number=84)
            student = old.get_model('students', 'Students').objects.create(
                jcr_student_id='26-SC-0042', jcr_first_name='Maria', jcr_middle_name='Ana',
                jcr_last_name='Santos', jcr_name='Maria Ana Santos', jcr_address='Preserved student address',
                jcr_age=21, jcr_course='MIGRATION', jcr_email='preserved.student@example.com',
                jcr_year_level=3, jcr_user=student_user,
            )
            teacher = old.get_model('students', 'Teachers').objects.create(
                jcr_teacher_id='T-SC-0084', jcr_first_name='Juan', jcr_middle_name='',
                jcr_last_name='Reyes', jcr_name='Juan Reyes', jcr_age=40,
                jcr_email='preserved.teacher@example.com', jcr_department='Preserved department',
                jcr_subject='Preserved subject', jcr_address='Preserved teacher address', jcr_user=teacher_user,
            )
            original = self.snapshot(old)
            executor = MigrationExecutor(connection)
            executor.migrate(after)
            current = executor.loader.project_state(after).apps
            self.assertEqual(self.snapshot(current), original)
            self.assertEqual(get_user_model().objects.get(pk=student_user.pk).jmm_student.pk, student.pk)
            self.assertEqual(get_user_model().objects.get(pk=teacher_user.pk).jmm_teacher.pk, teacher.pk)
            tables = [current.get_model('students', name)._meta.db_table for name in self.model_names]
            with connection.cursor() as cursor:
                for table in tables:
                    columns = connection.introspection.get_table_description(cursor, table)
                    self.assertFalse(any('jcr_' in column.name for column in columns), table)
                    self.assertTrue(any(column.name.startswith('jmm_') for column in columns), table)
                if connection.vendor == 'postgresql':
                    cursor.execute(
                        "SELECT indexname FROM pg_indexes WHERE schemaname='public' "
                        "AND tablename=ANY(%s) AND position('jcr_' in indexname)>0", [tables],
                    )
                    self.assertEqual(cursor.fetchall(), [])
                    cursor.execute(
                        "SELECT c.conname FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid "
                        "JOIN pg_namespace n ON n.oid=t.relnamespace WHERE n.nspname='public' "
                        "AND t.relname=ANY(%s) AND position('jcr_' in c.conname)>0", [tables],
                    )
                    self.assertEqual(cursor.fetchall(), [])
            with self.assertRaises(IntegrityError), transaction.atomic():
                Students.objects.create(**jmm_student_data(90, jmm_email='PRESERVED.STUDENT@EXAMPLE.COM'))
            data = jmm_student_data(91)
            data.pop('jmm_student_id')
            with patch('students.models.timezone.localdate', return_value=date(2026, 12, 6)):
                self.assertEqual(Students.objects.create(**data).jmm_student_id, '26-SC-0043')
            data = jmm_teacher_data(91)
            data.pop('jmm_teacher_id')
            self.assertEqual(Teachers.objects.create(**data).jmm_teacher_id, 'T-SC-0085')
            after_inserts = self.snapshot(current)
            executor = MigrationExecutor(connection)
            executor.migrate(before)
            reverted = executor.loader.project_state(before).apps
            self.assertEqual(self.snapshot(reverted), after_inserts)
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(executor.loader.graph.leaf_nodes())
