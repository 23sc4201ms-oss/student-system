from django import forms
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from .forms import StudentForm, TeacherForm
from .models import Course, Students, Subject, Teachers
from .tests import jmm_student_data, jmm_teacher_data


class JMMCatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user('catalogadmin', is_staff=True, is_superuser=True)
        cls.student_user = User.objects.create_user('catalogstudent')
        cls.teacher_user = User.objects.create_user('catalogteacher')
        cls.student = Students.objects.create(**jmm_student_data(jmm_user=cls.student_user))
        cls.teacher = Teachers.objects.create(**jmm_teacher_data(jmm_user=cls.teacher_user))
        Subject.objects.get_or_create(jmm_name='Web Development')

    def setUp(self):
        self.client.force_login(self.admin)

    def test_added_course_is_selectable_when_creating_a_student(self):
        response = self.client.post(reverse('course_create'), {
            'jmm_code': ' bsed ', 'jmm_name': 'Bachelor of Secondary Education',
        })
        self.assertRedirects(response, reverse('course_list'))
        self.assertEqual(Course.objects.get(jmm_code='BSED').jmm_name, 'Bachelor of Secondary Education')
        self.assertIn('BSED', dict(StudentForm().fields['jmm_course'].choices))
        response = self.client.post(reverse('student_create'), jmm_student_data(2, jmm_course='BSED'))
        self.assertRedirects(response, reverse('student_list'))
        self.assertEqual(Students.objects.get(jmm_email='student2@example.com').jmm_course, 'BSED')

    def test_teacher_form_uses_subject_input_and_address_without_add_subject(self):
        teacher_form = TeacherForm()
        self.assertIn('jmm_subject', teacher_form.fields)
        self.assertIsInstance(teacher_form.fields['jmm_subject'].widget, forms.TextInput)
        self.assertIn('jmm_address', teacher_form.fields)
        form_page = self.client.get(reverse('teacher_create'))
        self.assertNotContains(form_page, 'Add subject')
        self.assertNotContains(form_page, 'Select a subject')
        response = self.client.post(reverse('teacher_create'), jmm_teacher_data(
            2, jmm_first_name='  Maria ', jmm_middle_name=' Ana ', jmm_last_name=' Santos ',
            jmm_subject='  Data   Science ', jmm_address='456 Campus Ave, Manila', jmm_name='Ignored Full Name',
        ))
        self.assertRedirects(response, reverse('teacher_list'))
        teacher = Teachers.objects.get(jmm_email='teacher2@example.com')
        self.assertEqual(teacher.jmm_name, 'Maria Ana Santos')
        self.assertEqual(teacher.jmm_subject, 'Data Science')
        self.assertEqual(teacher.jmm_address, '456 Campus Ave, Manila')
        self.assertEqual((teacher.jmm_first_name, teacher.jmm_middle_name, teacher.jmm_last_name), ('Maria', 'Ana', 'Santos'))
        response = self.client.get(reverse('teacher_list'))
        self.assertContains(response, 'Full Name</th>')
        self.assertContains(response, 'Maria Ana Santos')
        self.assertNotContains(response, 'First name</th>')
        detail = self.client.get(reverse('teacher_detail', args=[teacher.pk]))
        self.assertContains(detail, '456 Campus Ave, Manila')
        self.assertContains(detail, '<dt>Subject</dt>')
        self.assertContains(detail, 'Data Science')

    def test_teacher_names_required_except_middle_and_edit_keeps_id(self):
        for field in ('jmm_first_name', 'jmm_last_name'):
            for value in ('', '12345'):
                with self.subTest(field=field, value=value):
                    form = TeacherForm(data=jmm_teacher_data(2, **{field: value}))
                    self.assertFalse(form.is_valid())
                    self.assertIn(field, form.errors)
        form = TeacherForm(data=jmm_teacher_data(
            jmm_first_name='Juan', jmm_middle_name='', jmm_last_name='Reyes',
        ), instance=self.teacher)
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        self.assertEqual(saved.jmm_name, 'Juan Reyes')
        self.assertEqual(saved.jmm_teacher_id, 'T-SC-0001')

    def test_new_records_reject_unregistered_courses_and_blank_teacher_fields(self):
        for form in (
            StudentForm(data=jmm_student_data(2, jmm_course='UNREGISTERED')),
            TeacherForm(data=jmm_teacher_data(2, jmm_address='   ')),
            TeacherForm(data=jmm_teacher_data(2, jmm_subject='   ')),
        ):
            self.assertFalse(form.is_valid())
        self.assertEqual(Students.objects.count(), 1)
        self.assertEqual(Teachers.objects.count(), 1)

    def test_duplicate_catalog_names_are_case_insensitive(self):
        response = self.client.post(reverse('course_create'), {'jmm_code': 'bsit'})
        self.assertContains(response, 'This course code is already registered.')
        response = self.client.post(reverse('subject_create'), {'jmm_name': 'web development'})
        self.assertContains(response, 'This subject is already registered.')
        self.assertEqual(Subject.objects.filter(jmm_name__iexact='Web Development').count(), 1)

    def test_catalog_management_is_public_and_requires_csrf(self):
        self.client.logout()
        for kind in ('course', 'subject'):
            self.assertEqual(self.client.get(reverse(f'{kind}_list')).status_code, 200)
            self.assertEqual(self.client.get(reverse(f'{kind}_create')).status_code, 200)
            self.assertEqual(self.client.post(reverse(f'{kind}_create'), {}).status_code, 200)
        client = Client(enforce_csrf_checks=True)
        for kind in ('course', 'subject'):
            self.assertEqual(client.post(reverse(f'{kind}_create'), {}).status_code, 403)

    def test_admin_catalog_renames_update_existing_record_selections(self):
        course = Course.objects.get(jmm_code='BSIT')
        response = self.client.post(reverse('admin:students_course_change', args=[course.pk]), {
            'jmm_code': 'BSIT-NEW', 'jmm_name': 'Information Technology', '_save': 'Save',
        })
        self.assertEqual(response.status_code, 302)
        self.student.refresh_from_db()
        self.assertEqual(self.student.jmm_course, 'BSIT-NEW')
