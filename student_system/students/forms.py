from django import forms

from .models import Course, Students, Subject, Teachers


JMM_ADDRESS_WIDGET_ATTRS = {
    'rows': 3,
    'placeholder': 'House / street, barangay, city or municipality, province',
    'autocomplete': 'street-address',
}


class JMMRecordForm(forms.ModelForm):
    """Shared server-side rules for the two record directories."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['jmm_age'].required = True
        self.fields['jmm_email'].widget.attrs.update(placeholder='Enter email address', autocomplete='email')
        self.fields['jmm_email'].help_text = "Enter the person's email address. Each record must have a unique email."
        for field, placeholder, autocomplete in (
            ('jmm_first_name', 'First name', 'given-name'),
            ('jmm_middle_name', 'Middle name', 'additional-name'),
            ('jmm_last_name', 'Last name', 'family-name'),
        ):
            self.fields[field].widget.attrs.update(placeholder=placeholder, autocomplete=autocomplete)
        self.fields['jmm_age'].widget.attrs.update(min=1, max=120, placeholder='e.g. 20')
        for jmm_field in self.fields.values():
            jmm_field.widget.attrs.setdefault('class', 'form-select' if isinstance(jmm_field.widget, forms.Select) else 'form-control')

    def jmm_clean_name_part(self, field):
        value = ' '.join(self.cleaned_data[field].split())
        if value and not any(character.isalpha() for character in value):
            raise forms.ValidationError('Enter a name containing letters.')
        return value

    def clean_jmm_first_name(self):
        return self.jmm_clean_name_part('jmm_first_name')

    def clean_jmm_middle_name(self):
        return self.jmm_clean_name_part('jmm_middle_name')

    def clean_jmm_last_name(self):
        return self.jmm_clean_name_part('jmm_last_name')

    def clean_jmm_email(self):
        jmm_email = self.cleaned_data['jmm_email'].strip().lower()
        # Prevent reuse in either directory, excluding this record on edits.
        for jmm_model in (Students, Teachers):
            jmm_existing = jmm_model.objects.filter(jmm_email__iexact=jmm_email)
            if self.instance.pk and isinstance(self.instance, jmm_model):
                jmm_existing = jmm_existing.exclude(pk=self.instance.pk)
            if jmm_existing.exists():
                raise forms.ValidationError('This email address is already registered. Use a different email.')
        return jmm_email

class StudentForm(JMMRecordForm):
    jmm_course = forms.ChoiceField(label='Course')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['jmm_course'].choices = [('', 'Select a course')] + [
            (course.jmm_code, str(course)) for course in Course.objects.all()
        ]
        current = self.instance.jmm_course
        if current and current not in dict(self.fields['jmm_course'].choices):
            self.fields['jmm_course'].choices += [(current, current)]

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


class TeacherForm(JMMRecordForm):
    class Meta:
        model = Teachers
        fields = ['jmm_first_name', 'jmm_middle_name', 'jmm_last_name', 'jmm_age', 'jmm_email', 'jmm_department', 'jmm_subject', 'jmm_address']
        widgets = {
            'jmm_department': forms.TextInput(attrs={'placeholder': 'e.g. Information Technology'}),
            'jmm_subject': forms.TextInput(attrs={'placeholder': 'e.g. Web Development'}),
            'jmm_address': forms.Textarea(attrs=JMM_ADDRESS_WIDGET_ATTRS),
        }

    def clean_jmm_department(self):
        return ' '.join(self.cleaned_data['jmm_department'].split())

    def clean_jmm_subject(self):
        return ' '.join(self.cleaned_data['jmm_subject'].split())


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


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ['jmm_name']

    def clean_jmm_name(self):
        name = ' '.join(self.cleaned_data['jmm_name'].split())
        existing = Subject.objects.filter(jmm_name__iexact=name)
        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise forms.ValidationError('This subject is already registered.')
        return name
