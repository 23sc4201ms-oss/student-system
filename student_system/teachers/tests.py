from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import resolve, reverse

from students.models import Students
from students.tests import JMMCrudMixin, jmm_student_data
from .forms import TeacherForm
from .models import Teachers
from .test_helpers import jmm_teacher_data


class JMMTeacherCrudTests(JMMCrudMixin, TestCase):
    model = Teachers
    form_class = TeacherForm
    kind = 'teacher'
    id_field = 'jmm_teacher_id'
    data = staticmethod(jmm_teacher_data)

    def test_existing_routes_render_templates_from_the_teacher_app(self):
        record = Teachers.objects.create(**self.data())
        for action, template in (
            ('list', 'teacher_list'), ('create', 'teacher_form'),
            ('detail', 'teacher_detail'), ('update', 'teacher_form'),
            ('delete', 'teacher_confirm_delete'),
        ):
            with self.subTest(action=action):
                args = [record.pk] if action in {'detail', 'update', 'delete'} else []
                url = reverse(f'teacher_{action}', args=args)
                self.assertTrue(url.startswith('/students/teachers/'))
                self.assertEqual(resolve(url).func.__module__, 'teachers.views')
                self.assertTemplateUsed(self.client.get(url), f'teachers/{template}.html')

    def test_email_cannot_be_shared_with_student(self):
        Students.objects.create(**jmm_student_data())
        form = TeacherForm(data=self.data(jmm_email='STUDENT1@EXAMPLE.COM'))
        self.assertFalse(form.is_valid())
        self.assertIn('jmm_email', form.errors)

    def test_database_enforces_unique_teacher_id_and_email(self):
        Teachers.objects.create(**self.data())
        for changes in ({'jmm_teacher_id': 't-sc-0001'}, {'jmm_email': 'TEACHER1@EXAMPLE.COM'}):
            with self.subTest(changes=changes):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Teachers.objects.create(**self.data(2, **changes))
