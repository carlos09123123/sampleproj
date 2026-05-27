from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import date, timedelta
from .models import Pet, Veterinary, MedicalRecord, Vaccination


class PetForm(forms.ModelForm):
    """Form for creating and editing pets"""

    # Boolean fields with Bootstrap styling
    vaccination_status = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    spay_neuter_status = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

    class Meta:
        model = Pet
        fields = [
            'name', 'species', 'breed', 'age', 'sex',
            'size', 'color', 'vaccination_status', 'spay_neuter_status',
            'medical_notes', 'status'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter pet name'}),
            'species': forms.Select(attrs={'class': 'form-control'}),
            'breed': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Labrador, Persian'}),
            'age': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'placeholder': 'Age in months'}),
            'sex': forms.Select(attrs={'class': 'form-control'}),
            'size': forms.Select(attrs={'class': 'form-control'}),
            'color': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Brown, White, Black'}),
            'medical_notes': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Medical notes...'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

    def clean_name(self):
        name = self.cleaned_data.get('name')
        if name and len(name.strip()) < 2:
            raise ValidationError("Pet name must be at least 2 characters.")
        return name.strip()

    def clean_age(self):
        age = self.cleaned_data.get('age')
        if age is not None and age < 0:
            raise ValidationError("Age cannot be negative.")
        return age


class PetSearchForm(forms.Form):
    """Form for searching/filtering pets"""

    name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Search by name...'})
    )
    species = forms.ChoiceField(
        required=False,
        choices=[('', 'All Species')] + list(Pet.SPECIES_CHOICES),
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    status = forms.ChoiceField(
        required=False,
        choices=[('', 'All Statuses')] + list(Pet.STATUS_CHOICES),
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    size = forms.ChoiceField(
        required=False,
        choices=[('', 'All Sizes')] + list(Pet.SIZE_CHOICES),
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    sex = forms.ChoiceField(
        required=False,
        choices=[('', 'All')] + list(Pet.SEX_CHOICES),
        widget=forms.Select(attrs={'class': 'form-control'})
    )


class VeterinaryForm(forms.ModelForm):
    """Form for creating and editing veterinarians"""

    is_accredited = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

    class Meta:
        model = Veterinary
        fields = ['full_name', 'clinic_name', 'phone', 'email', 'license_no', 'is_accredited']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Dr. John Doe'}),
            'clinic_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Clinic name'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+63 XXX XXX XXXX'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'vet@example.com'}),
            'license_no': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'License number'}),
        }

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            instance = getattr(self, 'instance', None)
            if instance and instance.pk:
                if Veterinary.objects.filter(email=email).exclude(pk=instance.pk).exists():
                    raise ValidationError("A veterinarian with this email already exists.")
            else:
                if Veterinary.objects.filter(email=email).exists():
                    raise ValidationError("A veterinarian with this email already exists.")
        return email

    def clean_license_no(self):
        license_no = self.cleaned_data.get('license_no')
        if license_no:
            instance = getattr(self, 'instance', None)
            if instance and instance.pk:
                if Veterinary.objects.filter(license_no=license_no).exclude(pk=instance.pk).exists():
                    raise ValidationError("A veterinarian with this license number already exists.")
            else:
                if Veterinary.objects.filter(license_no=license_no).exists():
                    raise ValidationError("A veterinarian with this license number already exists.")
        return license_no


class MedicalRecordForm(forms.ModelForm):
    """Form for creating medical records"""

    visit_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    weight = forms.DecimalField(
        required=False,
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Weight in kg'})
    )

    class Meta:
        model = MedicalRecord
        fields = ['vet', 'visit_date', 'diagnosis', 'treatment', 'weight', 'notes']
        widgets = {
            'vet': forms.Select(attrs={'class': 'form-control'}),
            'diagnosis': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Enter diagnosis'}),
            'treatment': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Enter treatment plan'}),
            'notes': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Additional notes (optional)'}),
        }

    def clean_visit_date(self):
        visit_date = self.cleaned_data.get('visit_date')
        if visit_date and visit_date > timezone.now().date():
            raise ValidationError("Visit date cannot be in the future.")
        return visit_date


class QuickMedicalForm(forms.Form):
    """Quick medical record form for veterinarians"""

    pet = forms.ModelChoiceField(
        queryset=Pet.objects.all().order_by('name'),
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Select Pet"
    )
    vet = forms.ModelChoiceField(
        queryset=Veterinary.objects.all(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Veterinarian (optional)"
    )
    visit_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    diagnosis = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Enter diagnosis'})
    )
    treatment = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Enter treatment plan'})
    )
    weight = forms.DecimalField(
        required=False,
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Weight in kg'})
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Additional notes'})
    )

    def clean_visit_date(self):
        visit_date = self.cleaned_data.get('visit_date')
        if visit_date and visit_date > timezone.now().date():
            raise ValidationError("Visit date cannot be in the future.")
        return visit_date


class VaccinationForm(forms.ModelForm):
    """Form for creating vaccinations"""

    vaccination_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    next_due_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )

    class Meta:
        model = Vaccination
        fields = ['vet', 'vaccine_name', 'dose_no', 'vaccination_date', 'next_due_date']
        widgets = {
            'vet': forms.Select(attrs={'class': 'form-control'}),
            'vaccine_name': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g., Rabies, Parvo, Distemper'}),
            'dose_no': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'placeholder': 'Dose number'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        vaccination_date = cleaned_data.get('vaccination_date')
        next_due_date = cleaned_data.get('next_due_date')

        if vaccination_date and next_due_date:
            if next_due_date <= vaccination_date:
                raise ValidationError("Next due date must be after the vaccination date.")

        if vaccination_date and vaccination_date > date.today():
            raise ValidationError("Vaccination date cannot be in the future.")

        return cleaned_data


class QuarantineForm(forms.ModelForm):
    """Form for quarantining a pet"""

    quarantine_end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        help_text="Leave blank for default 14-day quarantine"
    )
    quarantine_reason = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Reason for quarantine'})
    )
    quarantine_location = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Location (e.g., Isolation Room A)'})
    )

    class Meta:
        model = Pet
        fields = ['quarantine_reason', 'quarantine_location', 'quarantine_end_date']

    def clean_quarantine_end_date(self):
        end_date = self.cleaned_data.get('quarantine_end_date')
        if end_date and end_date <= date.today():
            raise ValidationError("Quarantine end date must be in the future.")
        return end_date or date.today() + timedelta(days=14)


class ReleaseQuarantineForm(forms.Form):
    """Form for releasing from quarantine"""

    new_status = forms.ChoiceField(
        choices=[('Available', 'Available'), ('Medical', 'Medical'), ('Fostered', 'Fostered')],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='Available',
        label="Update status to"
    )
    release_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Release notes (optional)'}),
        label="Release notes"
    )


class MedicalRecordFilterForm(forms.Form):
    """Form for filtering medical records"""

    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Search by pet name...'})
    )
    diagnosis = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Filter by diagnosis...'})
    )
    date_range = forms.ChoiceField(
        required=False,
        choices=[
            ('', 'All time'),
            ('week', 'Last 7 days'),
            ('month', 'Last 30 days'),
            ('year', 'Last 365 days'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'})
    )


class CSVImportForm(forms.Form):
    """Form for bulk CSV import"""

    csv_file = forms.FileField(
        label="CSV File",
        help_text="Upload a CSV file with columns: name, species, breed, age, sex, size, color, status",
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.csv'})
    )

    def clean_csv_file(self):
        csv_file = self.cleaned_data.get('csv_file')
        if not csv_file.name.endswith('.csv'):
            raise ValidationError("Please upload a CSV file.")
        return csv_file