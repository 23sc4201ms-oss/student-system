from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, router, transaction
from django.db.models.functions import Lower


jmm_age_validators = [MinValueValidator(1), MaxValueValidator(120)]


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
    jmm_teacher_id = models.CharField('teacher ID', max_length=20, unique=True, editable=False, blank=True)
    jmm_first_name = models.CharField('first name', max_length=100, default='')
    jmm_middle_name = models.CharField('middle name', max_length=100, blank=True, default='')
    jmm_last_name = models.CharField('last name', max_length=100, default='')
    jmm_age = models.PositiveSmallIntegerField('age', validators=jmm_age_validators)
    jmm_email = models.EmailField('email', unique=True)
    jmm_department = models.CharField('department', max_length=80)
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
        return self.jmm_full_name

    @property
    def jmm_full_name(self):
        return ' '.join(part.strip() for part in (
            self.jmm_first_name, self.jmm_middle_name, self.jmm_last_name,
        ) if part.strip())

    def save(self, *args, **kwargs):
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
