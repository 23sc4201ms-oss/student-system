from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from common.views import jmm_record_delete, jmm_record_form, jmm_search_records
from teachers.models import Teachers

from .forms import CourseForm, StudentDeleteForm, StudentFilterForm, StudentForm
from .models import Course, Students


@require_safe
def home(request):
    return render(request, 'students/home.html', {
        'section': 'home', 'student_count': Students.objects.count(),
        'teacher_count': Teachers.objects.count(), 'course_count': Course.objects.count(),
        'recent_teachers': Teachers.objects.order_by('-pk')[:5],
        'recent_students': Students.objects.order_by('-pk')[:5],
    })


@require_safe
def about(request):
    return render(request, 'students/about.html', {'section': 'about'})


@require_safe
def catalog_list(request):
    kind = 'course'
    page = Paginator(Course.objects.all(), 10).get_page(request.GET.get('page'))
    return render(request, 'students/catalog_list.html', {
        'section': f'{kind}s', 'kind': kind, 'page_obj': page,
        'list_url': f'{kind}_list', 'create_url': f'{kind}_create',
    })


@require_http_methods(['GET', 'POST', 'HEAD'])
def catalog_create(request):
    kind = 'course'
    form = CourseForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                record = form.save()
        except IntegrityError:
            form.add_error(None, f'This {kind} was just registered. Please check the list.')
        else:
            messages.success(request, f'{kind.title()} {record} added successfully.')
            return redirect(f'{kind}_list')
    return render(request, 'students/catalog_form.html', {
        'section': f'{kind}s', 'kind': kind, 'form': form, 'list_url': f'{kind}_list',
    })


@require_safe
def student_list(request):
    jmm_records = Students.objects.all()
    jmm_query = request.GET.get('q', '').strip()
    jmm_course = request.GET.get('course', '').strip().upper()
    jmm_year = request.GET.get('year_level', '').strip()
    if jmm_query:
        jmm_records = jmm_search_records(jmm_records, jmm_query, 'jmm_student_id')
    if jmm_course:
        jmm_records = jmm_records.filter(jmm_course__iexact=jmm_course)
    if jmm_year:
        if jmm_year in ('1', '2', '3', '4'):
            jmm_records = jmm_records.filter(jmm_year_level=int(jmm_year))
        else:
            jmm_records = jmm_records.none()
    jmm_page = Paginator(jmm_records, 10).get_page(request.GET.get('page'))
    course_options = sorted({code.upper() for code in (
        list(Course.objects.values_list('jmm_code', flat=True))
        + list(Students.objects.exclude(jmm_course='').order_by().values_list('jmm_course', flat=True).distinct())
    ) if code})
    filter_form = StudentFilterForm(
        data={'q': jmm_query, 'course': jmm_course, 'year_level': jmm_year},
        course_options=course_options,
    )
    return render(request, 'student_list.html', {
        'section': 'students', 'kind': 'student', 'page_obj': jmm_page,
        'jmm_students': jmm_page.object_list, 'q': jmm_query, 'selected_course': jmm_course,
        'filter_form': filter_form,
        'selected_year': jmm_year,
        'year_options': Students.YearLevel.choices, 'total_count': Students.objects.count(),
        'list_url': 'student_list', 'create_url': 'student_create',
    })


@require_http_methods(['GET', 'POST', 'HEAD'])
def student_create(request):
    return jmm_record_form(request, Students, StudentForm, 'student')


@require_http_methods(['GET', 'POST', 'HEAD'])
def student_update(request, pk):
    return jmm_record_form(request, Students, StudentForm, 'student', pk)


@require_http_methods(['GET', 'POST', 'HEAD'])
def student_delete(request, pk):
    return jmm_record_delete(request, Students, 'student', pk, form_class=StudentDeleteForm)


@require_safe
def student_detail(request, pk):
    jmm_record = get_object_or_404(Students, pk=pk)
    return render(request, 'students/record_detail.html', {
        'section': 'students',
        'kind': 'student', 'record': jmm_record,
        'can_edit_record': True,
        'list_url': 'student_list', 'update_url': 'student_update', 'delete_url': 'student_delete',
    })
