from django import forms

from common.forms import JMM_ADDRESS_WIDGET_ATTRS, JMMRecordForm
from .models import Teachers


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
