from django.conf import settings
from django.db import migrations, models
from django.db.models.functions import Lower
import django.db.models.deletion


FIELDS = {
    'course': ('code', 'name'),
    'subject': ('name',),
    'studentidsequence': ('prefix', 'last_number'),
    'teacheridsequence': ('prefix', 'last_number'),
    'students': ('student_id', 'first_name', 'middle_name', 'last_name', 'name',
                 'address', 'user', 'age', 'course', 'email', 'year_level'),
    'teachers': ('user', 'teacher_id', 'first_name', 'middle_name', 'last_name',
                 'name', 'age', 'email', 'department', 'subject', 'address'),
}
CONSTRAINTS = {
    'course': ('course_code_ci_unique',),
    'subject': ('subject_name_ci_unique',),
    'students': ('student_email_ci_unique', 'student_id_ci_unique',
                 'student_year_1_to_4', 'student_age_valid'),
    'teachers': ('teacher_email_ci_unique', 'teacher_id_ci_unique', 'teacher_age_valid'),
}
TABLES = ['students_course', 'students_subject', 'student_id_sequences',
          'teacher_id_sequences', 'students', 'teachers']
DECLARED_CONSTRAINT_NAMES = {
    prefix + suffix
    for suffixes in CONSTRAINTS.values()
    for suffix in suffixes
    for prefix in ('jcr_', 'jmm_')
}


def rename_automatic_objects(schema_editor, old_prefix, new_prefix):
    """PostgreSQL retains automatic constraint/index names after a column rename."""
    if schema_editor.connection.vendor != 'postgresql':
        return
    quote = schema_editor.quote_name
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "SELECT relation.relname, constraint_record.conname "
            "FROM pg_constraint constraint_record "
            "JOIN pg_class relation ON relation.oid=constraint_record.conrelid "
            "JOIN pg_namespace namespace ON namespace.oid=relation.relnamespace "
            "WHERE namespace.nspname='public' AND relation.relname=ANY(%s)",
            [TABLES],
        )
        for table, name in cursor.fetchall():
            if old_prefix in name and name not in DECLARED_CONSTRAINT_NAMES:
                schema_editor.execute(
                    f'ALTER TABLE {quote("public")}.{quote(table)} '
                    f'RENAME CONSTRAINT {quote(name)} TO {quote(name.replace(old_prefix, new_prefix))}'
                )
        cursor.execute(
            "SELECT indexname FROM pg_indexes "
            "WHERE schemaname='public' AND tablename=ANY(%s)", [TABLES],
        )
        for (name,) in cursor.fetchall():
            if old_prefix in name and name not in DECLARED_CONSTRAINT_NAMES:
                schema_editor.execute(
                    f'ALTER INDEX {quote("public")}.{quote(name)} '
                    f'RENAME TO {quote(name.replace(old_prefix, new_prefix))}'
                )


def forward_object_names(apps, schema_editor):
    rename_automatic_objects(schema_editor, 'jcr_', 'jmm_')


def reverse_object_names(apps, schema_editor):
    rename_automatic_objects(schema_editor, 'jmm_', 'jcr_')


class Migration(migrations.Migration):
    dependencies = [('students', '0010_teacher_subject')]

    operations = [
        migrations.RemoveConstraint(model_name=model, name='jcr_' + suffix)
        for model, suffixes in CONSTRAINTS.items() for suffix in suffixes
    ] + [
        migrations.RenameField(model_name=model, old_name='jcr_' + field, new_name='jmm_' + field)
        for model, fields in FIELDS.items() for field in fields
    ] + [
        migrations.AlterModelOptions(name='course', options={'ordering': ['jmm_code']}),
        migrations.AlterModelOptions(name='subject', options={'ordering': ['jmm_name']}),
        migrations.AlterModelOptions(name='students', options={
            'ordering': ['jmm_student_id', 'id'], 'verbose_name': 'student', 'verbose_name_plural': 'students',
        }),
        migrations.AlterModelOptions(name='teachers', options={
            'ordering': ['jmm_teacher_id', 'id'], 'verbose_name': 'teacher', 'verbose_name_plural': 'teachers',
        }),
        migrations.AlterField(model_name='students', name='jmm_user', field=models.OneToOneField(
            blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
            related_name='jmm_student', to=settings.AUTH_USER_MODEL, verbose_name='sign-in account',
        )),
        migrations.AlterField(model_name='teachers', name='jmm_user', field=models.OneToOneField(
            blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
            related_name='jmm_teacher', to=settings.AUTH_USER_MODEL, verbose_name='sign-in account',
        )),
        migrations.AddConstraint(model_name='course', constraint=models.UniqueConstraint(
            Lower('jmm_code'), name='jmm_course_code_ci_unique',
        )),
        migrations.AddConstraint(model_name='subject', constraint=models.UniqueConstraint(
            Lower('jmm_name'), name='jmm_subject_name_ci_unique',
        )),
        migrations.AddConstraint(model_name='students', constraint=models.UniqueConstraint(
            Lower('jmm_email'), name='jmm_student_email_ci_unique',
        )),
        migrations.AddConstraint(model_name='students', constraint=models.UniqueConstraint(
            Lower('jmm_student_id'), name='jmm_student_id_ci_unique',
        )),
        migrations.AddConstraint(model_name='students', constraint=models.CheckConstraint(
            condition=models.Q(jmm_year_level__gte=1, jmm_year_level__lte=4), name='jmm_student_year_1_to_4',
        )),
        migrations.AddConstraint(model_name='students', constraint=models.CheckConstraint(
            condition=models.Q(jmm_age__isnull=True) | models.Q(jmm_age__gte=1, jmm_age__lte=120),
            name='jmm_student_age_valid',
        )),
        migrations.AddConstraint(model_name='teachers', constraint=models.UniqueConstraint(
            Lower('jmm_email'), name='jmm_teacher_email_ci_unique',
        )),
        migrations.AddConstraint(model_name='teachers', constraint=models.UniqueConstraint(
            Lower('jmm_teacher_id'), name='jmm_teacher_id_ci_unique',
        )),
        migrations.AddConstraint(model_name='teachers', constraint=models.CheckConstraint(
            condition=models.Q(jmm_age__gte=1, jmm_age__lte=120), name='jmm_teacher_age_valid',
        )),
        migrations.RunPython(forward_object_names, reverse_object_names),
    ]
