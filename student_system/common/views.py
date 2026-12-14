from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone


def jmm_search_records(records, query, id_field):
    for term in query.split():
        records = records.filter(
            Q(**{f'{id_field}__icontains': term})
            | Q(jmm_first_name__icontains=term) | Q(jmm_middle_name__icontains=term)
            | Q(jmm_last_name__icontains=term) | Q(jmm_email__icontains=term)
        )
    return records


def jmm_record_form(request, jmm_model, jmm_form_class, jmm_kind, pk=None, *, template_name=None):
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
    return render(request, template_name or 'student_form.html', {
        'section': f'{jmm_kind}s', 'kind': jmm_kind, 'form': jmm_form,
        'title': f'{"Edit" if jmm_record else "Add"} {jmm_kind}',
        'record': jmm_record, 'list_url': f'{jmm_kind}_list',
        'student_id_example': f'{timezone.localdate():%y}-SC-0001',
        'teacher_id_format': 'T-SC-0001',
    })


def jmm_record_delete(request, jmm_model, jmm_kind, pk, *, template_name=None, form_class=None):
    jmm_record = get_object_or_404(jmm_model, pk=pk)
    jmm_form = form_class(request.POST if request.method == 'POST' else None) if form_class else None
    if request.method == 'POST' and (jmm_form is None or jmm_form.is_valid()):
        jmm_record.delete()
        messages.success(request, f'{jmm_kind.title()} record deleted successfully.')
        return redirect(f'{jmm_kind}_list')
    return render(request, template_name or 'student_confirm_delete.html', {
        'section': f'{jmm_kind}s', 'kind': jmm_kind, 'record': jmm_record, 'list_url': f'{jmm_kind}_list',
        'form': jmm_form,
    })
