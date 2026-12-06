from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from .forms import StudentForm, TeacherForm
from .models import Course, Students, Subject, Teachers


def jmm_student_data(index=1, **changes):
    data = {
        'jmm_student_id': f'STU-{index:04d}',
        'jmm_first_name': 'Sample', 'jmm_middle_name': '', 'jmm_last_name': f'Student {index}',
        'jmm_address': '123 Sample Street, Manila',
        'jmm_age': 20, 'jmm_email': f'student{index}@example.com',
        'jmm_course': 'BSIT', 'jmm_year_level': 1,
    }
    data.update(changes)
    return data


def jmm_teacher_data(index=1, **changes):
    data = {
        'jmm_teacher_id': f'T-SC-{index:04d}',
        'jmm_first_name': 'Sample', 'jmm_middle_name': '', 'jmm_last_name': f'Teacher {index}',
        'jmm_age': 35, 'jmm_email': f'teacher{index}@example.com',
        'jmm_department': 'Information Technology',
        'jmm_address': '123 Faculty Street, Manila',
    }
    data.update(changes)
    return data


class JMMCrudMixin:
    def setUp(self):
        self.admin_user = get_user_model().objects.create_user(username='testadmin', is_staff=True)
        self.client.force_login(self.admin_user)
        Subject.objects.get_or_create(jmm_name='Web Development')

    def test_create_and_read_record(self):
        response = self.client.post(reverse(f'{self.kind}_create'), self.data())
        self.assertRedirects(response, reverse(f'{self.kind}_list'))
        record = self.model.objects.get()
        response = self.client.get(reverse(f'{self.kind}_detail', args=[record.pk]))
        self.assertContains(response, record.jmm_full_name)
        self.assertContains(response, record.jmm_email)

    def test_update_can_keep_own_id_and_email(self):
        record = self.model.objects.create(**self.data())
        data = self.data(jmm_first_name='Updated', jmm_last_name='Person')
        data.update(jmm_first_name='Updated', jmm_middle_name='', jmm_last_name='Person')
        response = self.client.post(reverse(f'{self.kind}_update', args=[record.pk]), data)
        self.assertRedirects(response, reverse(f'{self.kind}_list'))
        record.refresh_from_db()
        self.assertEqual(record.jmm_full_name, 'Updated Person')
        self.assertEqual(self.model.objects.count(), 1)

    def test_delete_requires_confirmation_then_post(self):
        record = self.model.objects.create(**self.data())
        url = reverse(f'{self.kind}_delete', args=[record.pk])
        response = self.client.get(url)
        self.assertTemplateUsed(response, f'{self.kind}_confirm_delete.html')
        self.assertContains(response, 'Confirm delete')
        self.assertContains(response, 'Cancel, keep record')
        self.assertTrue(self.model.objects.filter(pk=record.pk).exists())
        response = self.client.post(url)
        self.assertRedirects(response, reverse(f'{self.kind}_list'))
        self.assertFalse(self.model.objects.filter(pk=record.pk).exists())

    def test_required_fields_render_errors_without_saving(self):
        response = self.client.post(reverse(f'{self.kind}_create'), {})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'This field is required.')
        self.assertContains(response, 'Your record has not been saved.')
        self.assertEqual(self.model.objects.count(), 0)

    def test_invalid_email_is_rejected(self):
        response = self.client.post(reverse(f'{self.kind}_create'), self.data(jmm_email='not-an-email'))
        self.assertContains(response, 'Enter a valid email address.')
        self.assertEqual(self.model.objects.count(), 0)

    def test_duplicate_email_ignores_case(self):
        self.model.objects.create(**self.data())
        data = self.data(2)
        data[self.id_field] = self.data()[self.id_field].lower()
        data['jmm_email'] = self.data()['jmm_email'].upper()
        form = self.form_class(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn('jmm_email', form.errors)

    def test_age_limits_and_required_age(self):
        for value in ('', 0, -1, 121, 'twenty', '20.5'):
            with self.subTest(age=value):
                form = self.form_class(data=self.data(jmm_age=value))
                self.assertFalse(form.is_valid())
                self.assertIn('jmm_age', form.errors)

    def test_id_format_and_empty_name(self):
        name_field = 'jmm_first_name'
        checks = [(name_field, '   '), (name_field, '12345')]
        for field, value in checks:
            with self.subTest(field=field, value=value):
                form = self.form_class(data=self.data(**{field: value}))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_form_uses_crispy_and_requires_email_without_a_default(self):
        response = self.client.get(reverse(f'{self.kind}_create'))
        self.assertNotContains(response, 'example@email.com')
        self.assertNotContains(response, 'prefilled')
        self.assertContains(response, 'csrfmiddlewaretoken')
        self.assertContains(response, 'class="asteriskField"')
        self.assertContains(response, 'form-control')
        self.assertIn(response.context['form']['jmm_email'].value(), ('', None))
        form = self.form_class(data=self.data(jmm_email=''))
        self.assertFalse(form.is_valid())
        self.assertIn('jmm_email', form.errors)
        self.assertTemplateUsed(response, f'{self.kind}_form.html')
        self.assertTemplateUsed(response, 'base.html')

    def test_post_without_csrf_cannot_create_or_delete(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin_user)
        self.assertEqual(client.post(reverse(f'{self.kind}_create'), self.data()).status_code, 403)
        record = self.model.objects.create(**self.data())
        self.assertEqual(client.post(reverse(f'{self.kind}_delete', args=[record.pk])).status_code, 403)
        self.assertTrue(self.model.objects.filter(pk=record.pk).exists())

    def test_missing_records_return_404(self):
        for operation in ('detail', 'update', 'delete'):
            self.assertEqual(self.client.get(reverse(f'{self.kind}_{operation}', args=[99999])).status_code, 404)

    def test_normalizes_values(self):
        data = self.data(jmm_email='PERSON@EXAMPLE.COM')
        data[self.id_field] = data[self.id_field].lower()
        data.update(jmm_first_name='  Sample  ', jmm_middle_name='', jmm_last_name=' Person  ')
        form = self.form_class(data=data)
        self.assertTrue(form.is_valid(), form.errors)
        record = form.save()
        self.assertEqual(record.jmm_full_name, 'Sample Person')
        self.assertEqual(record.jmm_email, 'person@example.com')
        if self.kind == 'teacher':
            self.assertEqual(getattr(record, self.id_field), data[self.id_field].upper())
        else:
            self.assertRegex(record.jmm_student_id, r'^\d{2}-SC-\d{4,}$')

    def test_concurrent_duplicate_does_not_crash(self):
        with patch.object(self.form_class, 'save', side_effect=IntegrityError('duplicate')):
            response = self.client.post(reverse(f'{self.kind}_create'), self.data())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'was just registered')
        self.assertEqual(self.model.objects.count(), 0)


class JMMStudentCrudTests(JMMCrudMixin, TestCase):
    model = Students
    form_class = StudentForm
    kind = 'student'
    id_field = 'jmm_student_id'
    data = staticmethod(jmm_student_data)

    def test_only_year_levels_1_through_4(self):
        for year in (0, 5, -1, 'abc', '1.5', ''):
            with self.subTest(year=year):
                form = StudentForm(data=self.data(jmm_year_level=year))
                self.assertFalse(form.is_valid())
                self.assertIn('jmm_year_level', form.errors)
        for year in range(1, 5):
            form = StudentForm(data=self.data(jmm_year_level=year))
            self.assertTrue(form.is_valid(), form.errors)

    def test_email_cannot_be_shared_with_teacher(self):
        Teachers.objects.create(**jmm_teacher_data())
        form = StudentForm(data=self.data(jmm_email='TEACHER1@EXAMPLE.COM'))
        self.assertFalse(form.is_valid())
        self.assertIn('jmm_email', form.errors)

    def test_database_enforces_year_and_case_insensitive_uniqueness(self):
        Students.objects.create(**self.data())
        for changes in (
            {'jmm_student_id': 'stu-0001'}, {'jmm_email': 'STUDENT1@EXAMPLE.COM'},
            {'jmm_year_level': 5}, {'jmm_year_level': 0}, {'jmm_age': 121},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Students.objects.create(**self.data(2, **changes))


class JMMTeacherCrudTests(JMMCrudMixin, TestCase):
    model = Teachers
    form_class = TeacherForm
    kind = 'teacher'
    id_field = 'jmm_teacher_id'
    data = staticmethod(jmm_teacher_data)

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


class JMMDirectoryTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username='directoryadmin', is_staff=True))

    @classmethod
    def setUpTestData(cls):
        Students.objects.bulk_create([
            Students(**jmm_student_data(i, jmm_course='BSIT' if i <= 12 else 'BSA', jmm_year_level=2 if i <= 11 else 4))
            for i in range(1, 14)
        ])
        Teachers.objects.bulk_create([
            Teachers(**jmm_teacher_data(
                i,
                jmm_department='IT' if i <= 11 else 'Business',
                jmm_address='Quezon City' if i <= 11 else 'Makati City',
            ))
            for i in range(1, 14)
        ])

    def test_both_directories_have_ten_records_per_page(self):
        for kind in ('student', 'teacher'):
            with self.subTest(kind=kind):
                first = self.client.get(reverse(f'{kind}_list'))
                second = self.client.get(reverse(f'{kind}_list'), {'page': 2})
                self.assertEqual(len(first.context['page_obj']), 10)
                self.assertEqual(len(second.context['page_obj']), 3)
                first_ids = {record.pk for record in first.context['page_obj']}
                second_ids = {record.pk for record in second.context['page_obj']}
                self.assertFalse(first_ids & second_ids)
                self.assertEqual(first.context['page_obj'].paginator.count, 13)

    def test_student_combined_filters_and_pagination_keep_query(self):
        response = self.client.get(reverse('student_list'), {'q': 'Sample', 'course': 'BSIT', 'year_level': 2})
        self.assertEqual(response.context['page_obj'].paginator.count, 11)
        self.assertEqual(len(response.context['page_obj']), 10)
        self.assertContains(response, 'q=Sample&amp;course=BSIT&amp;year_level=2&amp;page=2')
        response = self.client.get(reverse('student_list'), {'q': 'Sample', 'course': 'BSIT', 'year_level': 2, 'page': 2})
        self.assertEqual(len(response.context['page_obj']), 1)

    def test_teacher_combined_filters_and_pagination_keep_query(self):
        response = self.client.get(reverse('teacher_list'), {'q': 'Sample', 'department': 'IT'})
        self.assertEqual(response.context['page_obj'].paginator.count, 11)
        self.assertContains(response, 'department=IT&amp;page=2')
        self.assertNotContains(response, '>Subject</th>')
        self.assertContains(response, '>Address</th>')
        response = self.client.get(reverse('teacher_list'), {'q': 'Sample', 'department': 'IT', 'page': 2})
        self.assertEqual(len(response.context['page_obj']), 1)

    def test_course_filter_ignores_case_and_intersects_search_and_year(self):
        response = self.client.get(reverse('student_list'), {'course': 'bsit'})
        self.assertEqual(response.context['page_obj'].paginator.count, 12)
        self.assertContains(response, '<option value="BSIT" selected>BSIT</option>')
        self.assertContains(response, 'course=bsit&amp;page=2')
        response = self.client.get(reverse('student_list'), {'course': 'BSA', 'q': 'Student 13', 'year_level': 4})
        self.assertEqual(response.context['page_obj'].paginator.count, 1)
        response = self.client.get(reverse('student_list'), {'course': 'BSIT', 'q': 'Student 13', 'year_level': 4})
        self.assertEqual(response.context['page_obj'].paginator.count, 0)
        self.assertContains(response, 'No student records found.')

    def test_search_by_id_name_and_email(self):
        for kind, query in (('student', 'STU-0013'), ('teacher', 'T-SC-0013'), ('student', 'student13@example.com'), ('teacher', 'teacher13@example.com'), ('student', 'Student 13'), ('teacher', 'Teacher 13')):
            with self.subTest(kind=kind, query=query):
                response = self.client.get(reverse(f'{kind}_list'), {'q': query})
                self.assertEqual(response.context['page_obj'].paginator.count, 1)

    def test_invalid_page_parameters_do_not_crash(self):
        for kind in ('student', 'teacher'):
            for page in ('abc', 0, -1, 999):
                response = self.client.get(reverse(f'{kind}_list'), {'page': page})
                self.assertEqual(response.status_code, 200)
                self.assertLessEqual(len(response.context['page_obj']), 10)

    def test_empty_filters_and_invalid_year(self):
        for kind in ('student', 'teacher'):
            response = self.client.get(reverse(f'{kind}_list'), {'q': 'no-matching-record'})
            self.assertContains(response, f'No {kind} records found.')
            self.assertEqual(len(response.context['page_obj']), 0)
        response = self.client.get(reverse('student_list'), {'year_level': 'invalid'})
        self.assertEqual(len(response.context['page_obj']), 0)

    def test_student_column_order_matches_requirement(self):
        response = self.client.get(reverse('student_list'))
        html = response.content.decode()
        positions = [html.index(f'>{label}</th>') for label in ('Student ID', 'Full Name', 'Age', 'Email', 'Course', 'Year Level', 'Address', 'Actions')]
        self.assertEqual(positions, sorted(positions))

    def test_navigation_header_and_footer_on_all_main_pages(self):
        for page in ('home', 'student_list', 'teacher_list', 'about'):
            response = self.client.get(reverse(page))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'aria-label="Main navigation"')
            self.assertContains(response, 'id="main-navigation"')
            self.assertNotContains(response, 'id="sidebar"')
            self.assertContains(response, '<header class="topbar">')
            self.assertContains(response, '<footer class="site-footer">')
            for target in ('home', 'student_list', 'teacher_list', 'about'):
                self.assertContains(response, f'href="{reverse(target)}"')

    def test_dashboard_statistics_use_database_counts(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.context['student_count'], 13)
        self.assertEqual(response.context['teacher_count'], 13)
        self.assertEqual(response.context['course_count'], Course.objects.count())
        self.assertEqual(len(response.context['recent_students']), 5)

    def test_teacher_seed_uses_names_and_is_idempotent(self):
        output = StringIO()
        call_command('seed_teachers', email_domain='email.com', stdout=output)
        count = Teachers.objects.count()
        call_command('seed_teachers', email_domain='email.com', stdout=output)
        self.assertEqual(Teachers.objects.count(), count)
        maria = Teachers.objects.get(jmm_first_name='Maria', jmm_last_name='Santos')
        self.assertEqual(maria.jmm_email, 'mariasantos@email.com')
        self.assertRegex(maria.jmm_teacher_id, r'^T-SC-[0-9]{4,}$')
        self.assertFalse(Teachers.objects.filter(jmm_teacher_id__startswith='DEMO-').exists())
