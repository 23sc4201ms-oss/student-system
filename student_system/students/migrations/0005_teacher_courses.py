from django.db import migrations


class Migration(migrations.Migration):
    replaces = [
        ('students', '0005_move_teachers_to_own_app'),
    ]

    dependencies = [
        ('students', '0004_order_record_columns'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.DeleteModel(name='Teachers'),
                migrations.DeleteModel(name='TeacherIDSequence'),
            ],
        ),
    ]
