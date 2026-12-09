from django import forms
from django.apps import apps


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
        for app_label, model_name in (('students', 'Students'), ('teachers', 'Teachers')):
            jmm_model = apps.get_model(app_label, model_name)
            jmm_existing = jmm_model.objects.filter(jmm_email__iexact=jmm_email)
            if self.instance.pk and isinstance(self.instance, jmm_model):
                jmm_existing = jmm_existing.exclude(pk=self.instance.pk)
            if jmm_existing.exists():
                raise forms.ValidationError('This email address is already registered. Use a different email.')
        return jmm_email
