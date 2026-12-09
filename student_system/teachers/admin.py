from django.contrib import admin

from .forms import TeacherForm
from .models import Teachers


@admin.register(Teachers)
class JMMTeachersAdmin(admin.ModelAdmin):
    form = TeacherForm
    list_display = ('jmm_teacher_id', 'jmm_full_name', 'jmm_age', 'jmm_email', 'jmm_department', 'jmm_address')
    search_fields = ('jmm_teacher_id', 'jmm_first_name', 'jmm_middle_name', 'jmm_last_name', 'jmm_email', 'jmm_address')
    readonly_fields = ('jmm_teacher_id',)
    list_filter = ('jmm_department',)
    list_per_page = 10
