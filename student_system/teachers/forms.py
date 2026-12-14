from django import forms

from common.forms import JMM_ADDRESS_WIDGET_ATTRS, JMMRecordForm
from .models import Teachers


class TeacherFilterForm(forms.Form):
    q = forms.CharField(
        label='Search', required=False,
        widget=forms.SearchInput(attrs={'id': 'record-search', 'placeholder': 'Search by ID, name, or email'}),
    )
    department = forms.ChoiceField(
        label='Department', required=False,
        widget=forms.Select(attrs={'id': 'department-filter'}),
    )

    def __init__(self, *args, department_options=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['department'].choices = [('', 'All departments')] + [
            (department, department) for department in department_options if department
        ]


class TeacherForm(JMMRecordForm):
    class Meta:
        model = Teachers
        fields = ['jmm_first_name', 'jmm_middle_name', 'jmm_last_name', 'jmm_age', 'jmm_email', 'jmm_department', 'jmm_address']
        widgets = {
            'jmm_department': forms.TextInput(attrs={'placeholder': 'e.g. Information Technology'}),
            'jmm_address': forms.Textarea(attrs=JMM_ADDRESS_WIDGET_ATTRS),
        }

    def clean_jmm_department(self):
        return ' '.join(self.cleaned_data['jmm_department'].split())
