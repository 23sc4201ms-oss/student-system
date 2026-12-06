from django.contrib import admin

from .forms import CourseForm, StudentForm, TeacherForm
from .models import Course, Students, Teachers


@admin.register(Course)
class JMMCourseAdmin(admin.ModelAdmin):
    form = CourseForm
    list_display = ('jmm_code', 'jmm_name')
    search_fields = ('jmm_code', 'jmm_name')

@admin.register(Students)
class JMMStudentsAdmin(admin.ModelAdmin):
    form = StudentForm
    list_display = ('jmm_student_id', 'jmm_full_name', 'jmm_age', 'jmm_email', 'jmm_year_level')
    search_fields = ('jmm_student_id', 'jmm_first_name', 'jmm_middle_name', 'jmm_last_name', 'jmm_email')
    readonly_fields = ('jmm_student_id',)
    list_filter = ('jmm_year_level',)
    list_per_page = 10


@admin.register(Teachers)
class JMMTeachersAdmin(admin.ModelAdmin):
    form = TeacherForm
    list_display = ('jmm_teacher_id', 'jmm_full_name', 'jmm_age', 'jmm_email', 'jmm_department', 'jmm_address')
    search_fields = ('jmm_teacher_id', 'jmm_first_name', 'jmm_middle_name', 'jmm_last_name', 'jmm_email', 'jmm_address')
    readonly_fields = ('jmm_teacher_id',)
    list_filter = ('jmm_department',)
    list_per_page = 10
