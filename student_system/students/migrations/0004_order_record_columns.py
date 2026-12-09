from django.db import migrations, models


RECORD_COLUMNS = {
    'students': (
        'id', 'jmm_student__id', 'jmm_first_name', 'jmm_middle_name',
        'jmm_last_name', 'jmm_age', 'jmm_email', 'jmm_year_level',
        'jmm_course', 'jmm_address',
    ),
    'teachers': (
        'id', 'jmm_teacher_id', 'jmm_first_name', 'jmm_middle_name',
        'jmm_last_name', 'jmm_age', 'jmm_email', 'jmm_department', 'jmm_address',
    ),
}


def order_record_columns(apps, schema_editor):
    """Reorder PostgreSQL columns inside each existing table, keeping its OID.

    PostgreSQL appends added columns. Stage typed copies in the requested order,
    copy the values, then replace the old columns within this atomic migration.
    The id column, primary key, identity sequence and table itself stay in place.
    DROP COLUMN uses RESTRICT so unhandled external dependencies roll back the
    migration rather than being deleted.
    """
    connection = schema_editor.connection
    if connection.vendor != 'postgresql':
        raise RuntimeError('Record column ordering requires PostgreSQL.')
    quote = schema_editor.quote_name
    with connection.cursor() as cursor:
        cursor.execute('LOCK TABLE students, teachers IN ACCESS EXCLUSIVE MODE')
        for table, expected in RECORD_COLUMNS.items():
            cursor.execute('''
                SELECT a.attname, format_type(a.atttypid, a.atttypmod),
                       a.attnotnull, pg_get_expr(d.adbin, d.adrelid),
                       col_description(a.attrelid, a.attnum),
                       n.nspname, c.collname
                FROM pg_attribute a
                LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
                LEFT JOIN pg_collation c ON c.oid = a.attcollation
                LEFT JOIN pg_namespace n ON n.oid = c.collnamespace
                WHERE a.attrelid = %s::regclass AND a.attnum > 0 AND NOT a.attisdropped
                ORDER BY a.attnum
            ''', [table])
            columns = cursor.fetchall()
            actual = [column[0] for column in columns]
            if actual == list(expected):
                continue
            if set(actual) != set(expected) or actual[0] != 'id':
                raise RuntimeError(f'Unexpected columns in {table}: {actual}')
            metadata = {column[0]: column for column in columns}
            cursor.execute('''
                SELECT conname, pg_get_constraintdef(oid)
                FROM pg_constraint
                WHERE conrelid = %s::regclass AND contype IN ('c', 'u', 'f', 'x')
                ORDER BY conname
            ''', [table])
            constraints = cursor.fetchall()
            cursor.execute('''
                SELECT i.indexrelid::regclass::text, pg_get_indexdef(i.indexrelid)
                FROM pg_index i
                WHERE i.indrelid = %s::regclass AND NOT i.indisprimary
                  AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conindid = i.indexrelid)
            ''', [table])
            indexes = cursor.fetchall()
            for name, definition in constraints:
                cursor.execute(f'ALTER TABLE {quote(table)} DROP CONSTRAINT {quote(name)}')
            for name, definition in indexes:
                # The catalog supplies a qualified, already quoted identifier.
                cursor.execute(f'DROP INDEX {name}')
            for name in expected[1:]:
                _, data_type, _, _, _, namespace, collation = metadata[name]
                collate = f' COLLATE {quote(namespace)}.{quote(collation)}' if collation else ''
                cursor.execute(
                    f'ALTER TABLE {quote(table)} ADD COLUMN {quote("_jmm_order_" + name)} {data_type}{collate}'
                )
            assignments = ', '.join(
                f'{quote("_jmm_order_" + name)} = {quote(name)}' for name in expected[1:]
            )
            cursor.execute(f'UPDATE {quote(table)} SET {assignments}')
            for name in expected[1:]:
                cursor.execute(f'ALTER TABLE {quote(table)} DROP COLUMN {quote(name)} RESTRICT')
            for name in expected[1:]:
                cursor.execute(
                    f'ALTER TABLE {quote(table)} RENAME COLUMN {quote("_jmm_order_" + name)} TO {quote(name)}'
                )
                _, _, not_null, default, comment, _, _ = metadata[name]
                if default is not None:
                    cursor.execute(f'ALTER TABLE {quote(table)} ALTER COLUMN {quote(name)} SET DEFAULT {default}')
                if not_null:
                    cursor.execute(f'ALTER TABLE {quote(table)} ALTER COLUMN {quote(name)} SET NOT NULL')
                if comment is not None:
                    cursor.execute(f'COMMENT ON COLUMN {quote(table)}.{quote(name)} IS %s', [comment])
            for name, definition in constraints:
                cursor.execute(f'ALTER TABLE {quote(table)} ADD CONSTRAINT {quote(name)} {definition}')
            for name, definition in indexes:
                cursor.execute(definition)


class Migration(migrations.Migration):
    atomic = True

    dependencies = [('students', '0003_restore_student_course')]

    operations = [
        migrations.AlterField(
            model_name='teachers',
            name='jmm_teacher_id',
            field=models.CharField(blank=True, editable=False, max_length=20, unique=True, verbose_name='teacher ID'),
        ),
        # Physical order is cosmetic on reversal; the ID rename still reverses.
        migrations.RunPython(order_record_columns, migrations.RunPython.noop),
    ]
