from django.db import migrations


class Migration(migrations.Migration):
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
