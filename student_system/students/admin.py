from django.contrib import admin

from .forms import CourseForm, StudentForm, SubjectForm, TeacherForm
from .models import Course, Students, Subject, Teachers


@admin.register(Course)
class JMMCourseAdmin(admin.ModelAdmin):
    form = CourseForm
    list_display = ('jmm_code', 'jmm_name')
    search_fields = ('jmm_code', 'jmm_name')

    def save_model(self, request, obj, form, change):
        old_code = Course.objects.get(pk=obj.pk).jmm_code if change else None
        super().save_model(request, obj, form, change)
        if old_code and old_code != obj.jmm_code:
            Students.objects.filter(jmm_course__iexact=old_code).update(jmm_course=obj.jmm_code)


@admin.register(Subject)
class JMMSubjectAdmin(admin.ModelAdmin):
    form = SubjectForm
    list_display = ('jmm_name',)
    search_fields = ('jmm_name',)


@admin.register(Students)
class JMMStudentsAdmin(admin.ModelAdmin):
    form = StudentForm
    list_display = ('jmm_student_id', 'jmm_name', 'jmm_age', 'jmm_email', 'jmm_course', 'jmm_year_level')
    search_fields = ('jmm_student_id', 'jmm_name', 'jmm_email')
    readonly_fields = ('jmm_student_id',)
    list_filter = ('jmm_course', 'jmm_year_level')
    list_per_page = 10


@admin.register(Teachers)
class JMMTeachersAdmin(admin.ModelAdmin):
    form = TeacherForm
    list_display = ('jmm_teacher_id', 'jmm_name', 'jmm_age', 'jmm_email', 'jmm_department', 'jmm_subject', 'jmm_address')
    search_fields = ('jmm_teacher_id', 'jmm_name', 'jmm_email', 'jmm_subject', 'jmm_address')
    readonly_fields = ('jmm_teacher_id',)
    list_filter = ('jmm_department', 'jmm_subject')
    list_per_page = 10
