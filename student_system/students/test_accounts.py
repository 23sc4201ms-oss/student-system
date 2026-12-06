from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from .forms import StudentForm, TeacherForm
from .models import StudentIDSequence, Students, Subject, TeacherIDSequence, Teachers
from .tests import jmm_student_data, jmm_teacher_data


def jmm_auto_student_data(index=1, **changes):
    data = jmm_student_data(index, **changes)
    data.pop('jmm_student_id', None)
    return data


class JMMAutomaticStudentTests(TestCase):
    def test_ids_increment_and_are_not_reused_after_delete(self):
        with patch('students.models.timezone.localdate', return_value=date(2026, 12, 2)):
            first = Students.objects.create(**jmm_auto_student_data(1))
            second = Students.objects.create(**jmm_auto_student_data(2))
            self.assertEqual(first.jmm_student_id, '26-SC-0001')
            self.assertEqual(second.jmm_student_id, '26-SC-0002')
            second.delete()
            third = Students.objects.create(**jmm_auto_student_data(3))
            self.assertEqual(third.jmm_student_id, '26-SC-0003')

    def test_id_does_not_change_when_editing_and_posted_id_is_ignored(self):
        form = StudentForm(data=jmm_auto_student_data())
        self.assertTrue(form.is_valid(), form.errors)
        record = form.save()
        old_id = record.jmm_student_id
        form = StudentForm(data=jmm_student_data(jmm_student_id='FAKE-9999', jmm_first_name='Edited'), instance=record)
        self.assertNotIn('jmm_student_id', form.fields)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        record.refresh_from_db()
        self.assertEqual(record.jmm_student_id, old_id)
        self.assertEqual(record.jmm_name, 'Edited Student 1')

    def test_middle_name_optional_and_full_name_combined(self):
        self.assertFalse(StudentForm().fields['jmm_middle_name'].required)
        self.assertFalse(TeacherForm().fields['jmm_middle_name'].required)
        self.assertEqual(StudentForm().fields['jmm_middle_name'].widget.attrs.get('placeholder'), 'Middle name')
        self.assertEqual(TeacherForm().fields['jmm_middle_name'].widget.attrs.get('placeholder'), 'Middle name')
        for middle, expected in (('', 'Maria Santos'), ('  Ana  ', 'Maria Ana Santos')):
            form = StudentForm(data=jmm_auto_student_data(jmm_first_name='  Maria ', jmm_middle_name=middle, jmm_last_name=' Santos '))
            self.assertTrue(form.is_valid(), form.errors)
            record = form.save(commit=False)
            record.save()
            self.assertEqual(record.jmm_name, expected)
            record.delete()

    def test_required_name_address_email_and_course(self):
        for field in ('jmm_first_name', 'jmm_last_name', 'jmm_address', 'jmm_email', 'jmm_course'):
            with self.subTest(field=field):
                form = StudentForm(data=jmm_auto_student_data(**{field: '   '}))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)
        self.assertEqual(StudentIDSequence.objects.count(), 0)

    def test_year_prefix_changes_each_year(self):
        with patch('students.models.timezone.localdate', return_value=date(2026, 12, 31)):
            first = Students.objects.create(**jmm_auto_student_data(1))
        with patch('students.models.timezone.localdate', return_value=date(2027, 1, 1)):
            second = Students.objects.create(**jmm_auto_student_data(2))
        self.assertEqual(first.jmm_student_id, '26-SC-0001')
        self.assertEqual(second.jmm_student_id, '27-SC-0001')


class JMMStudentIDConcurrencyTests(TransactionTestCase):
    def test_simultaneous_registrations_get_different_sequential_ids(self):
        barrier = Barrier(2)

        def register(index):
            try:
                barrier.wait(timeout=10)
                return Students.objects.create(**jmm_auto_student_data(index)).jmm_student_id
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            ids = list(executor.map(register, (1, 2)))
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual(sorted(value.rsplit('-', 1)[1] for value in ids), ['0001', '0002'])


class JMMAutomaticTeacherTests(TestCase):
    def setUp(self):
        Subject.objects.get_or_create(jmm_name='Web Development')

    def test_ids_increment_and_deleted_numbers_are_not_reused(self):
        records = []
        for index in (1, 2):
            data = jmm_teacher_data(index)
            data.pop('jmm_teacher_id')
            records.append(Teachers.objects.create(**data))
        self.assertEqual([record.jmm_teacher_id for record in records], ['T-SC-0001', 'T-SC-0002'])
        records[1].delete()
        form = TeacherForm(data=jmm_teacher_data(3, jmm_teacher_id='FAKE-ID'))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertNotIn('jmm_teacher_id', form.fields)
        self.assertEqual(form.save().jmm_teacher_id, 'T-SC-0003')

    def test_edit_preserves_id_and_invalid_forms_do_not_reserve_numbers(self):
        invalid = TeacherForm(data=jmm_teacher_data(jmm_email=''))
        self.assertFalse(invalid.is_valid())
        self.assertEqual(TeacherIDSequence.objects.get(pk='T-SC').jmm_last_number, 0)
        form = TeacherForm(data=jmm_teacher_data())
        self.assertTrue(form.is_valid(), form.errors)
        record = form.save()
        form = TeacherForm(data=jmm_teacher_data(jmm_teacher_id='T-SC-9999', jmm_first_name='Edited', jmm_last_name='Teacher'), instance=record)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().jmm_teacher_id, 'T-SC-0001')

    def test_failed_insert_rolls_back_counter_and_clears_reserved_id(self):
        existing = Teachers.objects.create(**jmm_teacher_data())
        data = jmm_teacher_data(2, jmm_email=existing.jmm_email)
        data.pop('jmm_teacher_id')
        record = Teachers(**data)
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError), transaction.atomic():
            record.save()
        self.assertEqual(record.jmm_teacher_id, '')
        self.assertEqual(TeacherIDSequence.objects.get(pk='T-SC').jmm_last_number, 0)
        record.jmm_email = 'unique@email.com'
        record.save()
        self.assertEqual(record.jmm_teacher_id, 'T-SC-0002')


class JMMTeacherIDConcurrencyTests(TransactionTestCase):
    def test_simultaneous_registrations_get_different_sequential_ids(self):
        barrier = Barrier(2)

        def register(index):
            try:
                data = jmm_teacher_data(index)
                data.pop('jmm_teacher_id')
                barrier.wait(timeout=10)
                return Teachers.objects.create(**data).jmm_teacher_id
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            ids = list(executor.map(register, (1, 2)))
        self.assertEqual(sorted(ids), ['T-SC-0001', 'T-SC-0002'])


class JMMPublicWorkspaceTests(TestCase):
    def test_pages_open_without_an_account_and_navigation_has_no_auth_actions(self):
        for route in ('home', 'student_list', 'teacher_list', 'course_list', 'about', 'student_create', 'teacher_create'):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 200)
                for removed in ('sign-in/', 'sign-out/', 'password/change/', '/accounts/', 'Log out'):
                    self.assertNotContains(response, removed)

    def test_removed_authentication_routes_return_404(self):
        for path in ('sign-in/', 'sign-out/', 'profile/', 'accounts/', 'accounts/add/', 'password/change/', 'password/changed/'):
            for method in ('get', 'post'):
                with self.subTest(path=path, method=method):
                    response = getattr(self.client, method)('/students/' + path)
                    self.assertEqual(response.status_code, 404)

    def test_visitors_can_create_edit_view_and_delete_both_kinds_of_record(self):
        for kind, model, data in (('student', Students, jmm_auto_student_data), ('teacher', Teachers, jmm_teacher_data)):
            with self.subTest(kind=kind):
                response = self.client.post(reverse(kind + '_create'), data())
                self.assertRedirects(response, reverse(kind + '_list'))
                record = model.objects.get()
                detail = self.client.get(reverse(kind + '_detail', args=[record.pk]))
                self.assertContains(detail, record.jmm_name)
                self.assertContains(detail, reverse(kind + '_update', args=[record.pk]))
                response = self.client.post(reverse(kind + '_update', args=[record.pk]), data(jmm_first_name='Updated'))
                self.assertRedirects(response, reverse(kind + '_list'))
                record.refresh_from_db()
                self.assertEqual(record.jmm_first_name, 'Updated')
                # Visiting a delete confirmation must never delete a record.
                response = self.client.get(reverse(kind + '_delete', args=[record.pk]))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(model.objects.filter(pk=record.pk).exists())
                response = self.client.post(reverse(kind + '_delete', args=[record.pk]))
                self.assertRedirects(response, reverse(kind + '_list'))
                self.assertFalse(model.objects.exists())

    def test_public_mutations_still_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        for kind, model, data in (('student', Students, jmm_auto_student_data), ('teacher', Teachers, jmm_teacher_data)):
            record = model.objects.create(**data())
            for name, args in ((kind + '_create', []), (kind + '_update', [record.pk]), (kind + '_delete', [record.pk])):
                with self.subTest(route=name):
                    self.assertEqual(client.post(reverse(name, args=args), data()).status_code, 403)
            self.assertTrue(model.objects.filter(pk=record.pk).exists())
        for kind in ('course',):
            self.assertEqual(client.post(reverse(kind + '_create'), {}).status_code, 403)

    def test_successful_browser_form_post_with_csrf(self):
        client = Client(enforce_csrf_checks=True)
        response = client.get(reverse('student_create'))
        self.assertEqual(response.status_code, 200)
        token = client.cookies['csrftoken'].value
        response = client.post(reverse('student_create'), {**jmm_auto_student_data(), 'csrfmiddlewaretoken': token})
        self.assertRedirects(response, reverse('student_list'))

    def test_new_student_is_in_recent_records_and_totals(self):
        self.client.post(reverse('student_create'), jmm_auto_student_data())
        response = self.client.get(reverse('home'))
        self.assertEqual(response.context['student_count'], 1)
        self.assertEqual(len(response.context['recent_students']), 1)
        self.assertEqual(response.context['teacher_count'], 0)
        self.assertContains(response, 'Sample Student 1')

    def test_subject_pages_and_controls_are_removed(self):
        for path in ('/students/subjects/', '/students/subjects/add/'):
            for method in ('get', 'post'):
                with self.subTest(path=path, method=method):
                    self.assertEqual(getattr(self.client, method)(path).status_code, 404)
        for route in ('home', 'student_list', 'teacher_list', 'teacher_create', 'course_list', 'about'):
            response = self.client.get(reverse(route))
            self.assertNotContains(response, '/students/subjects/')
            self.assertNotContains(response, 'id_jmm_subject')
            self.assertNotContains(response, '>Subject<')
            self.assertNotContains(response, '>Subjects<')
