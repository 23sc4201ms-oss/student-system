from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe

from .forms import CourseForm, StudentForm, SubjectForm, TeacherForm
from .models import Course, Students, Subject, Teachers


@require_safe
def home(request):
    jmm_courses = list(Students.objects.values('jmm_course').annotate(total=Count('pk')).order_by('-total', 'jmm_course'))
    jmm_total = Students.objects.count()
    for jmm_course in jmm_courses:
        jmm_course['percent'] = round(jmm_course['total'] / jmm_total * 100) if jmm_total else 0
    return render(request, 'students/home.html', {
        'section': 'home', 'student_count': jmm_total,
        'teacher_count': Teachers.objects.count(), 'course_count': Course.objects.count(),
        'subject_count': Subject.objects.count(),
        'recent_teachers': Teachers.objects.order_by('-pk')[:4],
        'courses': jmm_courses, 'recent_students': Students.objects.order_by('-pk')[:5],
        'year_counts': [
            {'label': jmm_label, 'total': Students.objects.filter(jmm_year_level=jmm_year).count()}
            for jmm_year, jmm_label in Students.YearLevel.choices
        ],
    })


@require_safe
def about(request):
    return render(request, 'students/about.html', {'section': 'about'})


@require_safe
def catalog_list(request, kind):
    model = Course if kind == 'course' else Subject
    page = Paginator(model.objects.all(), 10).get_page(request.GET.get('page'))
    return render(request, 'students/catalog_list.html', {
        'section': f'{kind}s', 'kind': kind, 'page_obj': page,
        'list_url': f'{kind}_list', 'create_url': f'{kind}_create',
    })


@require_http_methods(['GET', 'POST', 'HEAD'])
def catalog_create(request, kind):
    form_class = CourseForm if kind == 'course' else SubjectForm
    form = form_class(request.POST if request.method == 'POST' else None)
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
    jmm_course = request.GET.get('course', '').strip()
    jmm_year = request.GET.get('year_level', '').strip()
    if jmm_query:
        jmm_records = jmm_records.filter(
            Q(jmm_student_id__icontains=jmm_query) | Q(jmm_name__icontains=jmm_query) | Q(jmm_email__icontains=jmm_query)
        )
    if jmm_course:
        jmm_records = jmm_records.filter(jmm_course__iexact=jmm_course)
    if jmm_year:
        if jmm_year in ('1', '2', '3', '4'):
            jmm_records = jmm_records.filter(jmm_year_level=int(jmm_year))
        else:
            jmm_records = jmm_records.none()
    jmm_page = Paginator(jmm_records, 10).get_page(request.GET.get('page'))
    return render(request, 'student_list.html', {
        'section': 'students', 'kind': 'student', 'page_obj': jmm_page,
        'jmm_students': jmm_page.object_list, 'q': jmm_query, 'selected_course': jmm_course,
        'selected_year': jmm_year,
        'course_options': Students.objects.order_by('jmm_course').values_list('jmm_course', flat=True).distinct(),
        'year_options': Students.YearLevel.choices, 'total_count': Students.objects.count(),
        'list_url': 'student_list', 'create_url': 'student_create',
    })


@require_safe
def teacher_list(request):
    jmm_records = Teachers.objects.all()
    jmm_query = request.GET.get('q', '').strip()
    jmm_department = request.GET.get('department', '').strip()
    jmm_subject = request.GET.get('subject', '').strip()
    if jmm_query:
        jmm_records = jmm_records.filter(
            Q(jmm_teacher_id__icontains=jmm_query) | Q(jmm_name__icontains=jmm_query) | Q(jmm_email__icontains=jmm_query)
        )
    if jmm_department:
        jmm_records = jmm_records.filter(jmm_department__iexact=jmm_department)
    if jmm_subject:
        jmm_records = jmm_records.filter(jmm_subject__iexact=jmm_subject)
    jmm_page = Paginator(jmm_records, 10).get_page(request.GET.get('page'))
    return render(request, 'students/teacher_list.html', {
        'section': 'teachers', 'kind': 'teacher', 'page_obj': jmm_page,
        'q': jmm_query, 'selected_department': jmm_department, 'selected_subject': jmm_subject,
        'department_options': Teachers.objects.order_by('jmm_department').values_list('jmm_department', flat=True).distinct(),
        'subject_options': Teachers.objects.order_by('jmm_subject').values_list('jmm_subject', flat=True).distinct(),
        'total_count': Teachers.objects.count(), 'list_url': 'teacher_list', 'create_url': 'teacher_create',
    })


def jmm_record_form(request, jmm_model, jmm_form_class, jmm_kind, pk=None):
    jmm_record = get_object_or_404(jmm_model, pk=pk) if pk is not None else None
    jmm_form = jmm_form_class(request.POST if request.method == 'POST' else None, instance=jmm_record)
    if request.method == 'POST' and jmm_form.is_valid():
        try:
            with transaction.atomic():
                jmm_form.save()
        except IntegrityError:
            jmm_form.add_error(None, 'This ID or email was just registered by another request. Please check your entries.')
        else:
            jmm_saved = jmm_form.instance
            jmm_id = jmm_saved.jmm_student_id if jmm_kind == 'student' else jmm_saved.jmm_teacher_id
            messages.success(request, f'{jmm_kind.title()} record {jmm_id} {"updated" if jmm_record else "created"} successfully.')
            return redirect(f'{jmm_kind}_list')
    return render(request, f'{jmm_kind}_form.html', {
        'section': f'{jmm_kind}s', 'kind': jmm_kind, 'form': jmm_form,
        'title': f'{"Edit" if jmm_record else "Add"} {jmm_kind}',
        'record': jmm_record, 'list_url': f'{jmm_kind}_list',
        'student_id_example': f'{timezone.localdate():%y}-SC-0001',
        'teacher_id_format': 'T-SC-0001',
    })


@require_http_methods(['GET', 'POST', 'HEAD'])
def student_create(request):
    return jmm_record_form(request, Students, StudentForm, 'student')


@require_http_methods(['GET', 'POST', 'HEAD'])
def student_update(request, pk):
    return jmm_record_form(request, Students, StudentForm, 'student', pk)


@require_http_methods(['GET', 'POST', 'HEAD'])
def teacher_create(request):
    return jmm_record_form(request, Teachers, TeacherForm, 'teacher')


@require_http_methods(['GET', 'POST', 'HEAD'])
def teacher_update(request, pk):
    return jmm_record_form(request, Teachers, TeacherForm, 'teacher', pk)


def jmm_record_delete(request, jmm_model, jmm_kind, pk):
    jmm_record = get_object_or_404(jmm_model, pk=pk)
    if request.method == 'POST':
        jmm_record.delete()
        messages.success(request, f'{jmm_kind.title()} record deleted successfully.')
        return redirect(f'{jmm_kind}_list')
    return render(request, f'{jmm_kind}_confirm_delete.html', {
        'section': f'{jmm_kind}s', 'kind': jmm_kind, 'record': jmm_record, 'list_url': f'{jmm_kind}_list',
    })


@require_http_methods(['GET', 'POST', 'HEAD'])
def student_delete(request, pk):
    return jmm_record_delete(request, Students, 'student', pk)


@require_http_methods(['GET', 'POST', 'HEAD'])
def teacher_delete(request, pk):
    return jmm_record_delete(request, Teachers, 'teacher', pk)


@require_safe
def student_detail(request, pk):
    jmm_record = get_object_or_404(Students, pk=pk)
    return render(request, 'students/record_detail.html', {
        'section': 'students',
        'kind': 'student', 'record': jmm_record,
        'can_edit_record': True,
        'list_url': 'student_list', 'update_url': 'student_update', 'delete_url': 'student_delete',
    })


@require_safe
def teacher_detail(request, pk):
    jmm_record = get_object_or_404(Teachers, pk=pk)
    return render(request, 'students/record_detail.html', {
        'section': 'teachers',
        'kind': 'teacher', 'record': jmm_record, 'can_edit_record': True,
        'list_url': 'teacher_list', 'update_url': 'teacher_update', 'delete_url': 'teacher_delete',
    })
