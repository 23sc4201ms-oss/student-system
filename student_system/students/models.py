from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, router, transaction
from django.db.models.functions import Lower
from django.utils import timezone


jmm_age_validators = [MinValueValidator(1), MaxValueValidator(120)]


class Course(models.Model):
    jmm_code = models.CharField('course code', max_length=80, unique=True)
    jmm_name = models.CharField('course name', max_length=150, blank=True)

    class Meta:
        ordering = ['jmm_code']
        constraints = [models.UniqueConstraint(Lower('jmm_code'), name='jmm_course_code_ci_unique')]

    def __str__(self):
        return f'{self.jmm_code} - {self.jmm_name}' if self.jmm_name else self.jmm_code


class Subject(models.Model):
    jmm_name = models.CharField('subject name', max_length=100, unique=True)

    class Meta:
        ordering = ['jmm_name']
        constraints = [models.UniqueConstraint(Lower('jmm_name'), name='jmm_subject_name_ci_unique')]

    def __str__(self):
        return self.jmm_name


class StudentIDSequence(models.Model):
    """A locked counter prevents concurrent student registrations sharing an ID."""

    jmm_prefix = models.CharField(max_length=5, primary_key=True)
    jmm_last_number = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'student_id_sequences'

    @classmethod
    def next_id(cls, using):
        jmm_prefix = f'{timezone.localdate():%y}-SC'
        # The caller's transaction covers both this counter and the new student.
        cls.objects.using(using).get_or_create(jmm_prefix=jmm_prefix)
        jmm_counter = cls.objects.using(using).select_for_update().get(pk=jmm_prefix)
        jmm_counter.jmm_last_number += 1
        jmm_counter.save(using=using, update_fields=['jmm_last_number'])
        return f'{jmm_prefix}-{jmm_counter.jmm_last_number:04d}'


class Students(models.Model):
    class YearLevel(models.IntegerChoices):
        FIRST = 1, '1st year'
        SECOND = 2, '2nd year'
        THIRD = 3, '3rd year'
        FOURTH = 4, '4th year'

    id = models.BigAutoField(primary_key=True)
    jmm_student_id = models.CharField('student ID', max_length=20, unique=True, editable=False, blank=True)
    jmm_first_name = models.CharField('first name', max_length=100, default='')
    jmm_middle_name = models.CharField('middle name', max_length=100, blank=True, default='')
    jmm_last_name = models.CharField('last name', max_length=100, default='')
    jmm_name = models.CharField('full name', max_length=302, editable=False, blank=True)
    jmm_address = models.TextField('address', max_length=500, default='')
    jmm_user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='jmm_student', verbose_name='sign-in account',
    )
    # Legacy records may lack an age; the record form requires it on create/edit.
    jmm_age = models.PositiveSmallIntegerField('age', null=True, blank=True, validators=jmm_age_validators)
    jmm_course = models.CharField('course', max_length=80)
    jmm_email = models.EmailField('email', unique=True)
    jmm_year_level = models.PositiveSmallIntegerField(
        'year level', choices=YearLevel.choices, default=1,
        validators=[MinValueValidator(1), MaxValueValidator(4)],
    )

    class Meta:
        db_table = 'students'
        ordering = ['jmm_student_id', 'id']
        verbose_name = 'student'
        verbose_name_plural = 'students'
        constraints = [
            models.UniqueConstraint(Lower('jmm_email'), name='jmm_student_email_ci_unique'),
            models.UniqueConstraint(Lower('jmm_student_id'), name='jmm_student_id_ci_unique'),
            models.CheckConstraint(condition=models.Q(jmm_year_level__gte=1, jmm_year_level__lte=4), name='jmm_student_year_1_to_4'),
            models.CheckConstraint(condition=models.Q(jmm_age__isnull=True) | models.Q(jmm_age__gte=1, jmm_age__lte=120), name='jmm_student_age_valid'),
        ]

    def __str__(self):
        return self.jmm_name

    def save(self, *args, **kwargs):
        if self.jmm_first_name or self.jmm_last_name:
            self.jmm_name = ' '.join(
                jmm_part.strip() for jmm_part in
                (self.jmm_first_name, self.jmm_middle_name, self.jmm_last_name) if jmm_part.strip()
            )
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'jmm_name'}
        if not self.jmm_student_id:
            jmm_database = kwargs.get('using') or router.db_for_write(type(self), instance=self)
            with transaction.atomic(using=jmm_database):
                self.jmm_student_id = StudentIDSequence.next_id(jmm_database)
                try:
                    return super().save(*args, **kwargs)
                except Exception:
                    # A rolled-back insert must not retain an unreserved ID.
                    self.jmm_student_id = ''
                    raise
        return super().save(*args, **kwargs)


class TeacherIDSequence(models.Model):
    """Reserve teacher numbers in the same transaction as the new record."""

    jmm_prefix = models.CharField(max_length=4, primary_key=True, default='T-SC')
    jmm_last_number = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'teacher_id_sequences'

    @classmethod
    def next_id(cls, using):
        cls.objects.using(using).get_or_create(jmm_prefix='T-SC')
        counter = cls.objects.using(using).select_for_update().get(pk='T-SC')
        while True:
            counter.jmm_last_number += 1
            teacher_id = f'T-SC-{counter.jmm_last_number:04d}'
            if not Teachers.objects.using(using).filter(jmm_teacher_id__iexact=teacher_id).exists():
                break
        counter.save(using=using, update_fields=['jmm_last_number'])
        return teacher_id


class Teachers(models.Model):
    id = models.BigAutoField(primary_key=True)
    jmm_user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='jmm_teacher', verbose_name='sign-in account',
    )
    jmm_teacher_id = models.CharField('teacher ID', max_length=20, unique=True, editable=False, blank=True)
    jmm_first_name = models.CharField('first name', max_length=100, default='')
    jmm_middle_name = models.CharField('middle name', max_length=100, blank=True, default='')
    jmm_last_name = models.CharField('last name', max_length=100, default='')
    jmm_name = models.CharField('full name', max_length=302, editable=False, blank=True)
    jmm_age = models.PositiveSmallIntegerField('age', validators=jmm_age_validators)
    jmm_email = models.EmailField('email', unique=True)
    jmm_department = models.CharField('department', max_length=80)
    jmm_subject = models.CharField('subject', max_length=100, default='')
    jmm_address = models.TextField('address', max_length=500, default='')

    class Meta:
        db_table = 'teachers'
        ordering = ['jmm_teacher_id', 'id']
        verbose_name = 'teacher'
        verbose_name_plural = 'teachers'
        constraints = [
            models.UniqueConstraint(Lower('jmm_email'), name='jmm_teacher_email_ci_unique'),
            models.UniqueConstraint(Lower('jmm_teacher_id'), name='jmm_teacher_id_ci_unique'),
            models.CheckConstraint(condition=models.Q(jmm_age__gte=1, jmm_age__lte=120), name='jmm_teacher_age_valid'),
        ]

    def __str__(self):
        return self.jmm_name

    def save(self, *args, **kwargs):
        if self.jmm_first_name or self.jmm_last_name:
            self.jmm_name = ' '.join(
                part.strip() for part in
                (self.jmm_first_name, self.jmm_middle_name, self.jmm_last_name) if part.strip()
            )
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'jmm_name'}
        if not self.jmm_teacher_id:
            database = kwargs.get('using') or router.db_for_write(type(self), instance=self)
            with transaction.atomic(using=database):
                self.jmm_teacher_id = TeacherIDSequence.next_id(database)
                try:
                    return super().save(*args, **kwargs)
                except Exception:
                    self.jmm_teacher_id = ''
                    raise
        return super().save(*args, **kwargs)
