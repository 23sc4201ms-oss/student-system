from django import forms

from common.forms import JMM_ADDRESS_WIDGET_ATTRS, JMMRecordForm

from .models import Course, Students


class StudentFilterForm(forms.Form):
    q = forms.CharField(
        label='Search', required=False,
        widget=forms.SearchInput(attrs={'id': 'record-search', 'placeholder': 'Search by ID, name, or email'}),
    )
    course = forms.ChoiceField(
        label='Course', required=False,
        widget=forms.Select(attrs={'id': 'course-filter'}),
    )
    year_level = forms.ChoiceField(
        label='Year level', required=False,
        choices=[('', 'All year levels'), *Students.YearLevel.choices],
        widget=forms.Select(attrs={'id': 'year-filter'}),
    )

    def __init__(self, *args, course_options=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['course'].choices = [('', 'All courses')] + [(code, code) for code in course_options]


class StudentForm(JMMRecordForm):
    jmm_course = forms.ChoiceField(label='Course')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['jmm_course'].choices = [('', 'Select a course')] + [
            (course.jmm_code, str(course)) for course in Course.objects.all()
        ]
        current = self.instance.jmm_course
        if current and current not in dict(self.fields['jmm_course'].choices):
            self.fields['jmm_course'].choices.append((current, current))

    class Meta:
        model = Students
        fields = ['jmm_first_name', 'jmm_middle_name', 'jmm_last_name', 'jmm_age', 'jmm_email', 'jmm_course', 'jmm_year_level', 'jmm_address']
        widgets = {
            'jmm_address': forms.Textarea(attrs=JMM_ADDRESS_WIDGET_ATTRS),
        }

    def clean_jmm_course(self):
        return ' '.join(self.cleaned_data['jmm_course'].split()).upper()

    def clean_jmm_year_level(self):
        jmm_year = self.cleaned_data['jmm_year_level']
        if jmm_year not in range(1, 5):
            raise forms.ValidationError('Year level must be between 1 and 4.')
        return jmm_year


class StudentDeleteForm(forms.Form):
    confirm = forms.BooleanField(
        label='I confirm that I want to delete this student.',
        error_messages={'required': 'Please confirm that you want to delete this student.'},
    )


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ['jmm_code', 'jmm_name']

    def clean_jmm_code(self):
        code = ' '.join(self.cleaned_data['jmm_code'].split()).upper()
        existing = Course.objects.filter(jmm_code__iexact=code)
        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise forms.ValidationError('This course code is already registered.')
        return code

    def clean_jmm_name(self):
        return ' '.join(self.cleaned_data['jmm_name'].split())
