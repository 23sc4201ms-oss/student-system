from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext

from .models import TeacherIDSequence, Teachers
from .test_helpers import jmm_teacher_data


BEFORE = ('students', '0004_order_record_columns')
AFTER = ('teachers', '0001_initial')


class TeacherAppMigrationTests(TransactionTestCase):
    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate([BEFORE])
        self.old_apps = executor.loader.project_state([BEFORE]).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        ContentType.objects.clear_cache()
        super().tearDown()

    def migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.migrate([target])
        ContentType.objects.clear_cache()
        return executor.loader.project_state([target]).apps

    def test_move_preserves_records_tables_counters_and_permissions(self):
        old_teachers = self.old_apps.get_model('students', 'Teachers')
        record = old_teachers.objects.create(**jmm_teacher_data(42))
        old_counter = self.old_apps.get_model('students', 'TeacherIDSequence')
        old_counter.objects.update_or_create(jmm_prefix='T-SC', defaults={'jmm_last_number': 42})
        original = {field.attname: getattr(record, field.attname) for field in record._meta.fields}
        content_type, _ = ContentType.objects.get_or_create(app_label='students', model='teachers')
        permission, _ = Permission.objects.get_or_create(
            content_type=content_type, codename='change_teachers', defaults={'name': 'Can change teacher'},
        )
        user = get_user_model().objects.create_user(username='preserved-teacher-permission')
        user.user_permissions.add(permission)
        with connection.cursor() as cursor:
            cursor.execute("SELECT 'teachers'::regclass::oid, 'teacher_id_sequences'::regclass::oid")
            table_ids = cursor.fetchone()
        with CaptureQueriesContext(connection) as queries:
            apps = self.migrate(AFTER)
        self.assertFalse(any('CREATE TABLE' in q['sql'].upper() or 'DROP TABLE' in q['sql'].upper() for q in queries))
        self.assertEqual(apps.get_model('teachers', 'Teachers').objects.get(pk=record.pk).jmm_email, record.jmm_email)
        with self.assertRaises(LookupError):
            apps.get_model('students', 'Teachers')
        moved = Teachers.objects.get(pk=record.pk)
        self.assertEqual({key: getattr(moved, key) for key in original}, original)
        self.assertEqual(TeacherIDSequence.objects.get(pk='T-SC').jmm_last_number, 42)
        with connection.cursor() as cursor:
            cursor.execute("SELECT 'teachers'::regclass::oid, 'teacher_id_sequences'::regclass::oid")
            self.assertEqual(cursor.fetchone(), table_ids)
        content_type.refresh_from_db()
        self.assertEqual(content_type.app_label, 'teachers')
        self.assertTrue(user.user_permissions.filter(pk=permission.pk, content_type_id=content_type.pk).exists())
        data = jmm_teacher_data(43)
        data.pop('jmm_teacher_id')
        self.assertEqual(Teachers.objects.create(**data).jmm_teacher_id, 'T-SC-0043')

    def test_move_can_be_reversed_without_losing_teacher_records(self):
        original = self.old_apps.get_model('students', 'Teachers').objects.create(**jmm_teacher_data())
        self.migrate(AFTER)
        old_apps = self.migrate(BEFORE)
        restored = old_apps.get_model('students', 'Teachers').objects.get(pk=original.pk)
        self.assertEqual(restored.jmm_teacher_id, original.jmm_teacher_id)
        self.assertEqual(restored.jmm_email, original.jmm_email)
        self.migrate(AFTER)
        self.assertEqual(Teachers.objects.get(pk=original.pk).jmm_email, original.jmm_email)

    def test_teacher_app_can_be_migrated_on_its_own(self):
        original = self.old_apps.get_model('students', 'Teachers').objects.create(**jmm_teacher_data())
        content_type, _ = ContentType.objects.get_or_create(app_label='students', model='teachers')
        call_command('migrate', 'teachers', verbosity=0)
        content_type.refresh_from_db()
        self.assertEqual(content_type.app_label, 'teachers')
        self.assertFalse(ContentType.objects.filter(app_label='students', model='teachers').exists())
        self.assertEqual(Teachers.objects.get(pk=original.pk).jmm_email, original.jmm_email)
