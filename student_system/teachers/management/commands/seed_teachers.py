from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction
from django.utils.text import slugify

from teachers.forms import TeacherForm
from teachers.models import Teachers


class Command(BaseCommand):
    help = 'Add the predefined teacher records with name-based emails. Existing records are never replaced; mailboxes are not created.'

    def add_arguments(self, parser):
        parser.add_argument('--email-domain', required=True, help='Domain for the name-based email addresses.')

    @transaction.atomic
    def handle(self, *args, **options):
        domain = options['email_domain'].strip().lower()
        try:
            validate_email(f'directory@{domain}')
        except ValidationError as error:
            raise CommandError('Enter a valid email domain.') from error
        jmm_samples = [
            ('Maria Santos', 34, 'Information Technology', 'Web Development', 'Quezon City, Metro Manila'),
            ('Juan Reyes', 41, 'Business Administration', 'Business Management', 'Makati City, Metro Manila'),
            ('Ana Cruz', 29, 'Hospitality Management', 'Food and Beverage Service', 'Pasig City, Metro Manila'),
            ('Paolo Garcia', 38, 'Information Technology', 'Database Management', 'Taguig City, Metro Manila'),
            ('Sofia Mendoza', 32, 'General Education', 'Mathematics', 'Manila, Metro Manila'),
            ('Carlo Ramos', 45, 'Accountancy', 'Financial Accounting', 'Mandaluyong City, Metro Manila'),
            ('Isabel Torres', 30, 'Office Administration', 'Office Management', 'San Juan City, Metro Manila'),
            ('Miguel Flores', 36, 'Information Technology', 'Web Development', 'Marikina City, Metro Manila'),
            ('Elena Navarro', 39, 'General Education', 'Communication', 'Paranaque City, Metro Manila'),
            ('Rafael Aquino', 43, 'Business Administration', 'Business Management', 'Las Pinas City, Metro Manila'),
            ('Camille Dela Cruz', 28, 'Hospitality Management', 'Tourism Management', 'Muntinlupa City, Metro Manila'),
            ('Gabriel Lim', 35, 'Information Technology', 'Programming', 'Caloocan City, Metro Manila'),
        ]
        jmm_created = 0
        for jmm_name, jmm_age, jmm_department, jmm_subject, jmm_address in jmm_samples:
            first, _, last = jmm_name.rpartition(' ')
            if Teachers.objects.filter(jmm_first_name__iexact=first, jmm_last_name__iexact=last).exists():
                continue
            email = f'{slugify(jmm_name).replace("-", "")}@{domain}'
            first, _, last = jmm_name.rpartition(' ')
            jmm_form = TeacherForm(data={
                'jmm_first_name': first, 'jmm_middle_name': '', 'jmm_last_name': last, 'jmm_age': jmm_age,
                'jmm_email': email,
                'jmm_department': jmm_department, 'jmm_address': jmm_address,
            })
            if jmm_form.is_valid():
                jmm_form.save()
                jmm_created += 1
            else:
                self.stderr.write(f'Skipped {jmm_name}: {jmm_form.errors.as_text()}')
        self.stdout.write(self.style.SUCCESS(f'Added {jmm_created} teacher records.'))
