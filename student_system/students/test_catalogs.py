from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .forms import StudentForm
from teachers.forms import TeacherForm
from .models import Course, Students
from teachers.models import Teachers
from .tests import jmm_student_data
from teachers.test_helpers import jmm_teacher_data


class JMMCatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user('catalogadmin', is_staff=True, is_superuser=True)
        cls.student = Students.objects.create(**jmm_student_data())
        cls.teacher = Teachers.objects.create(**jmm_teacher_data())

    def setUp(self):
        self.client.force_login(self.admin)

    def test_added_course_is_selectable_and_saved_with_student(self):
        response = self.client.post(reverse('course_create'), {
            'jmm_code': ' bsed ', 'jmm_name': 'Bachelor of Secondary Education',
        })
        self.assertRedirects(response, reverse('course_list'))
        self.assertEqual(Course.objects.get(jmm_code='BSED').jmm_name, 'Bachelor of Secondary Education')
        self.assertIn('BSED', dict(StudentForm().fields['jmm_course'].choices))
        response = self.client.post(reverse('student_create'), jmm_student_data(2, jmm_course='BSED'))
        self.assertRedirects(response, reverse('student_list'))
        student = Students.objects.get(jmm_email='student2@example.com')
        self.assertEqual(student.jmm_course, 'BSED')
        self.assertContains(self.client.get(reverse('student_detail', args=[student.pk])), 'BSED')

    def test_student_course_is_required_and_must_be_registered(self):
        for course in ('', 'UNREGISTERED'):
            with self.subTest(course=course):
                form = StudentForm(data=jmm_student_data(2, jmm_course=course))
                self.assertFalse(form.is_valid())
                self.assertIn('jmm_course', form.errors)

    def test_student_can_keep_legacy_course_on_edit(self):
        self.student.jmm_course = 'LEGACY'
        self.student.save(update_fields=['jmm_course'])
        form = StudentForm(data=jmm_student_data(jmm_course='LEGACY'), instance=self.student)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().jmm_course, 'LEGACY')

    def test_teacher_form_without_subject_creates_contact_and_department_details(self):
        self.assertNotIn('jmm_subject', TeacherForm().fields)
        self.assertIn('jmm_address', TeacherForm().fields)
        form_page = self.client.get(reverse('teacher_create'))
        self.assertNotContains(form_page, 'id_jmm_subject')
        response = self.client.post(reverse('teacher_create'), jmm_teacher_data(
            2, jmm_first_name='  Maria ', jmm_middle_name=' Ana ', jmm_last_name=' Santos ',
            jmm_address='456 Campus Ave, Manila', jmm_name='Ignored Full Name',
        ))
        self.assertRedirects(response, reverse('teacher_list'))
        teacher = Teachers.objects.get(jmm_email='teacher2@example.com')
        self.assertEqual(teacher.jmm_full_name, 'Maria Ana Santos')
        self.assertFalse(hasattr(teacher, 'jmm_subject'))
        self.assertEqual(teacher.jmm_address, '456 Campus Ave, Manila')
        self.assertEqual((teacher.jmm_first_name, teacher.jmm_middle_name, teacher.jmm_last_name), ('Maria', 'Ana', 'Santos'))
        response = self.client.get(reverse('teacher_list'))
        self.assertContains(response, 'Full Name</th>')
        self.assertContains(response, 'Maria Ana Santos')
        self.assertNotContains(response, '>Subject</th>')
        detail = self.client.get(reverse('teacher_detail', args=[teacher.pk]))
        self.assertContains(detail, '456 Campus Ave, Manila')
        self.assertNotContains(detail, '<dt>Subject</dt>')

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
        self.assertEqual(saved.jmm_full_name, 'Juan Reyes')
        self.assertEqual(saved.jmm_teacher_id, 'T-SC-0001')

    def test_new_records_reject_blank_teacher_fields(self):
        for form in (
            TeacherForm(data=jmm_teacher_data(2, jmm_address='   ')),
            TeacherForm(data=jmm_teacher_data(2, jmm_department='   ')),
        ):
            self.assertFalse(form.is_valid())
        self.assertEqual(Students.objects.count(), 1)
        self.assertEqual(Teachers.objects.count(), 1)

    def test_duplicate_catalog_names_are_case_insensitive(self):
        response = self.client.post(reverse('course_create'), {'jmm_code': 'bsit'})
        self.assertContains(response, 'This course code is already registered.')

    def test_catalog_management_is_public_and_requires_csrf(self):
        self.client.logout()
        for kind in ('course',):
            self.assertEqual(self.client.get(reverse(f'{kind}_list')).status_code, 200)
            self.assertEqual(self.client.get(reverse(f'{kind}_create')).status_code, 200)
            self.assertEqual(self.client.post(reverse(f'{kind}_create'), {}).status_code, 200)
        client = Client(enforce_csrf_checks=True)
        for kind in ('course',):
            self.assertEqual(client.post(reverse(f'{kind}_create'), {}).status_code, 403)

    def test_admin_catalog_rename_updates_existing_students(self):
        course = Course.objects.get(jmm_code='BSIT')
        response = self.client.post(reverse('admin:students_course_change', args=[course.pk]), {
            'jmm_code': 'BSIT-NEW', 'jmm_name': 'Information Technology', '_save': 'Save',
        })
        self.assertEqual(response.status_code, 302)
        self.student.refresh_from_db()
        self.assertEqual(self.student.jmm_course, 'BSIT-NEW')
        self.assertTrue(Course.objects.filter(jmm_code='BSIT-NEW').exists())
