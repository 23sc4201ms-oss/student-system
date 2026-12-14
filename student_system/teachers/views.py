from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods, require_safe

from common.views import jmm_record_delete, jmm_record_form, jmm_search_records
from .forms import TeacherFilterForm, TeacherForm
from .models import Teachers


@require_safe
def teacher_list(request):
    jmm_records = Teachers.objects.all()
    jmm_query = request.GET.get('q', '').strip()
    jmm_department = request.GET.get('department', '').strip()
    if jmm_query:
        jmm_records = jmm_search_records(jmm_records, jmm_query, 'jmm_teacher_id')
    if jmm_department:
        jmm_records = jmm_records.filter(jmm_department__iexact=jmm_department)
    jmm_page = Paginator(jmm_records, 10).get_page(request.GET.get('page'))
    department_options = list(
        Teachers.objects.order_by('jmm_department').values_list('jmm_department', flat=True).distinct()
    )
    selected_department = next(
        (department for department in department_options if department.casefold() == jmm_department.casefold()),
        jmm_department,
    )
    filter_form = TeacherFilterForm(
        data={'q': jmm_query, 'department': selected_department}, department_options=department_options,
    )
    return render(request, 'teachers/teacher_list.html', {
        'section': 'teachers', 'kind': 'teacher', 'page_obj': jmm_page,
        'q': jmm_query, 'selected_department': jmm_department,
        'filter_form': filter_form,
        'total_count': Teachers.objects.count(), 'list_url': 'teacher_list', 'create_url': 'teacher_create',
    })


@require_http_methods(['GET', 'POST', 'HEAD'])
def teacher_create(request):
    return jmm_record_form(request, Teachers, TeacherForm, 'teacher', template_name='teachers/teacher_form.html')


@require_http_methods(['GET', 'POST', 'HEAD'])
def teacher_update(request, pk):
    return jmm_record_form(request, Teachers, TeacherForm, 'teacher', pk, template_name='teachers/teacher_form.html')


@require_http_methods(['GET', 'POST', 'HEAD'])
def teacher_delete(request, pk):
    return jmm_record_delete(request, Teachers, 'teacher', pk, template_name='teachers/teacher_confirm_delete.html')


@require_safe
def teacher_detail(request, pk):
    jmm_record = get_object_or_404(Teachers, pk=pk)
    return render(request, 'students/record_detail.html', {
        'section': 'teachers',
        'base_template': 'teachers/base.html',
        'kind': 'teacher', 'record': jmm_record, 'can_edit_record': True,
        'list_url': 'teacher_list', 'update_url': 'teacher_update', 'delete_url': 'teacher_delete',
    })
