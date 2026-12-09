from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import connections
from django.test import TestCase, TransactionTestCase

from .forms import TeacherForm
from .models import TeacherIDSequence, Teachers
from .test_helpers import jmm_teacher_data


class JMMAutomaticTeacherTests(TestCase):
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
