from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import HttpResponse
from datetime import date, timedelta
import csv
from .models import Pet, MedicalRecord, Vaccination, Veterinary
from .forms import (  # ADD THESE IMPORTS
    PetForm, VeterinaryForm, MedicalRecordForm, VaccinationForm,
    QuickMedicalForm, QuarantineForm, ReleaseQuarantineForm,
    MedicalRecordFilterForm, PetSearchForm, CSVImportForm
)


def get_user_permission(request):
    if not request.user.is_authenticated:
        return None
    role = request.user.role
    if role == 'Admin':
        return 'full_access'
    elif role in ['Manager', 'Staff']:
        return 'staff_access'
    elif role == 'Vet':
        return 'vet_access'
    return None


def check_vet_medical_permission(request):
    permission = get_user_permission(request)
    if permission in ['full_access', 'staff_access', 'vet_access']:
        return True
    raise PermissionDenied("You don't have permission to access medical records.")


def check_pet_management_permission(request):
    permission = get_user_permission(request)
    if permission in ['full_access', 'staff_access']:
        return True
    raise PermissionDenied("Only staff can manage pets.")


# ==================== PET VIEWS (WITH PetForm & PetSearchForm) ====================

@login_required
def pet_list(request):
    permission = get_user_permission(request)
    if not permission:
        raise PermissionDenied("You don't have permission to view pets.")

    # Use PetSearchForm for filtering
    search_form = PetSearchForm(request.GET)
    pets = Pet.objects.all().order_by('-intake_date')

    if search_form.is_valid():
        name = search_form.cleaned_data.get('name')
        species = search_form.cleaned_data.get('species')
        status = search_form.cleaned_data.get('status')
        size = search_form.cleaned_data.get('size')
        sex = search_form.cleaned_data.get('sex')

        if name:
            pets = pets.filter(name__icontains=name)
        if species:
            pets = pets.filter(species=species)
        if status:
            pets = pets.filter(status=status)
        if size:
            pets = pets.filter(size=size)
        if sex:
            pets = pets.filter(sex=sex)

    is_vet = (permission == 'vet_access')
    return render(request, 'animals/pet_list.html', {
        'pets': pets,
        'is_vet': is_vet,
        'user_role': request.user.role,
        'search_form': search_form,  # Pass form to template
    })


@login_required
def pet_detail(request, pk):
    permission = get_user_permission(request)
    if not permission:
        raise PermissionDenied("You don't have permission to view pet details.")
    pet = get_object_or_404(Pet, pet_id=pk)
    medical_records = pet.medical_records.all().order_by('-visit_date')
    vaccinations = pet.vaccinations.all().order_by('-vaccination_date')
    is_vet = (permission == 'vet_access')
    return render(request, 'animals/pet_detail.html', {
        'pet': pet,
        'medical_records': medical_records,
        'vaccinations': vaccinations,
        'is_vet': is_vet,
        'user_role': request.user.role,
        'today': date.today(),
    })


@login_required
def pet_add(request):
    """Add a new pet - Using PetForm"""
    check_pet_management_permission(request)

    if request.method == 'POST':
        form = PetForm(request.POST, request.FILES)
        if form.is_valid():
            pet = form.save(commit=False)
            pet.created_by = request.session.get('user_name', request.user.username)
            pet.created_by_role = request.user.role
            pet.created_by_session_id = request.session.session_key
            pet.save()
            messages.success(request, f'Pet "{pet.name}" added successfully!')
            return redirect('pet_detail', pk=pet.pet_id)
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = PetForm()

    return render(request, 'animals/pet_form.html', {'form': form})


@login_required
def pet_edit(request, pk):
    """Edit a pet - Using PetForm"""
    check_pet_management_permission(request)
    pet = get_object_or_404(Pet, pet_id=pk)

    if request.method == 'POST':
        form = PetForm(request.POST, request.FILES, instance=pet)
        if form.is_valid():
            pet = form.save()
            messages.success(request, f'Pet "{pet.name}" updated successfully!')
            return redirect('pet_detail', pk=pet.pet_id)
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = PetForm(instance=pet)

    return render(request, 'animals/pet_form.html', {'form': form, 'pet': pet})


@login_required
def pet_delete(request, pk):
    """Delete a pet"""
    check_pet_management_permission(request)
    pet = get_object_or_404(Pet, pet_id=pk)
    if request.method == 'POST':
        pet_name = pet.name
        pet.delete()
        messages.success(request, f'Pet "{pet_name}" deleted successfully!')
        return redirect('pet_list')
    return render(request, 'animals/pet_confirm_delete.html', {'pet': pet})


# ==================== QUICK MEDICAL RECORD (WITH QuickMedicalForm) ====================

@login_required
def add_medical_record_quick(request):
    """Quick add medical record - Using QuickMedicalForm"""
    if request.user.role not in ['Admin', 'Manager', 'Staff', 'Vet']:
        raise PermissionDenied("You don't have permission to access this page.")

    if request.method == 'POST':
        form = QuickMedicalForm(request.POST)
        if form.is_valid():
            pet = form.cleaned_data['pet']
            medical_record = MedicalRecord.objects.create(
                pet=pet,
                vet=form.cleaned_data['vet'],
                visit_date=form.cleaned_data['visit_date'],
                diagnosis=form.cleaned_data['diagnosis'],
                treatment=form.cleaned_data['treatment'],
                weight=form.cleaned_data['weight'],
                notes=form.cleaned_data['notes'],
            )
            messages.success(request, f'Medical record added for {pet.name} successfully!')
            return redirect('pet_detail', pk=pet.pet_id)
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = QuickMedicalForm()

    return render(request, 'animals/quick_medical_form.html', {'form': form})


# ==================== QUARANTINE VIEWS (WITH QuarantineForm & ReleaseQuarantineForm) ====================

@login_required
def quarantine_list(request):
    if request.user.role not in ['Admin', 'Manager', 'Staff', 'Vet']:
        messages.error(request, 'You do not have permission to view quarantine list.')
        return redirect('index')

    quarantined_pets = Pet.objects.filter(status='Quarantine').order_by('quarantine_end_date')
    for pet in quarantined_pets:
        if pet.quarantine_end_date:
            days_left = (pet.quarantine_end_date - date.today()).days
            pet.days_left = max(0, days_left)
        else:
            pet.days_left = 0

    context = {
        'quarantined_pets': quarantined_pets,
        'total_quarantined': quarantined_pets.count(),
    }
    return render(request, 'animals/quarantine_list.html', context)


@login_required
def quarantine_dashboard(request):
    if request.user.role not in ['Admin', 'Manager', 'Staff', 'Vet']:
        messages.error(request, 'You do not have permission to view quarantine dashboard.')
        return redirect('index')

    quarantined_pets = Pet.objects.filter(status='Quarantine')
    total_quarantined = quarantined_pets.count()
    overdue_pets = quarantined_pets.filter(quarantine_end_date__lt=date.today())
    soon_release = quarantined_pets.filter(
        quarantine_end_date__gte=date.today(),
        quarantine_end_date__lte=date.today() + timedelta(days=3)
    )

    reason_counts = {}
    for pet in quarantined_pets:
        if pet.quarantine_reason:
            reason = pet.quarantine_reason[:30]
            reason_counts[reason] = reason_counts.get(reason, 0) + 1

    context = {
        'total_quarantined': total_quarantined,
        'overdue_pets': overdue_pets,
        'soon_release': soon_release,
        'reason_counts': reason_counts,
    }
    return render(request, 'animals/quarantine_dashboard.html', context)


@login_required
def quarantine_pet(request, pk):
    """Place a pet in quarantine - Using QuarantineForm"""
    if request.user.role not in ['Admin', 'Manager', 'Staff', 'Vet']:
        messages.error(request, 'You do not have permission to quarantine pets.')
        return redirect('pet_detail', pk=pk)

    pet = get_object_or_404(Pet, pet_id=pk)

    if request.method == 'POST':
        form = QuarantineForm(request.POST, instance=pet)
        if form.is_valid():
            pet = form.save(commit=False)
            pet.status = 'Quarantine'
            pet.quarantine_start_date = date.today()
            pet.save()
            messages.success(request, f'{pet.name} has been placed under quarantine until {pet.quarantine_end_date}.')
            return redirect('pet_detail', pk=pet.pet_id)
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = QuarantineForm(instance=pet)

    return render(request, 'animals/quarantine_form.html', {'form': form, 'pet': pet})


@login_required
def release_from_quarantine(request, pk):
    """Release from quarantine - Using ReleaseQuarantineForm"""
    if request.user.role not in ['Admin', 'Manager', 'Staff', 'Vet']:
        messages.error(request, 'You do not have permission to release pets from quarantine.')
        return redirect('pet_detail', pk=pk)

    pet = get_object_or_404(Pet, pet_id=pk)

    if request.method == 'POST':
        form = ReleaseQuarantineForm(request.POST)
        if form.is_valid():
            pet.status = form.cleaned_data['new_status']
            pet.save()
            messages.success(request, f'{pet.name} has been released from quarantine and is now {pet.status}.')
            return redirect('pet_detail', pk=pet.pet_id)
    else:
        form = ReleaseQuarantineForm(initial={'new_status': 'Available'})

    return render(request, 'animals/release_quarantine.html', {'form': form, 'pet': pet})


# ==================== MEDICAL RECORD VIEWS (WITH MedicalRecordForm & MedicalRecordFilterForm) ====================

@login_required
def medical_add(request, pet_id):
    """Add medical record - Using MedicalRecordForm"""
    check_vet_medical_permission(request)
    pet = get_object_or_404(Pet, pet_id=pet_id)

    if request.method == 'POST':
        form = MedicalRecordForm(request.POST)
        if form.is_valid():
            medical_record = form.save(commit=False)
            medical_record.pet = pet
            medical_record.save()
            messages.success(request, 'Medical record added successfully!')
            return redirect('pet_detail', pk=pet.pet_id)
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = MedicalRecordForm()

    return render(request, 'animals/medical_form.html', {
        'pet': pet,
        'form': form
    })


@login_required
def medical_delete(request, pk):
    permission = get_user_permission(request)
    if permission not in ['full_access', 'staff_access']:
        raise PermissionDenied("Only staff can delete medical records.")
    record = get_object_or_404(MedicalRecord, medical_id=pk)
    pet_id = record.pet.pet_id
    record.delete()
    messages.success(request, 'Medical record deleted!')
    return redirect('pet_detail', pk=pet_id)


@login_required
def medical_record_list(request):
    """List medical records with filtering - Using MedicalRecordFilterForm"""
    permission = get_user_permission(request)
    if not permission:
        raise PermissionDenied("You don't have permission to view medical records.")

    # Use MedicalRecordFilterForm for filtering
    filter_form = MedicalRecordFilterForm(request.GET)
    records = MedicalRecord.objects.all().order_by('-visit_date')

    if filter_form.is_valid():
        search = filter_form.cleaned_data.get('search')
        diagnosis = filter_form.cleaned_data.get('diagnosis')
        date_range = filter_form.cleaned_data.get('date_range')

        if search:
            records = records.filter(pet__name__icontains=search)
        if diagnosis:
            records = records.filter(diagnosis__icontains=diagnosis)

        today = date.today()
        if date_range == 'week':
            week_ago = today - timedelta(days=7)
            records = records.filter(visit_date__gte=week_ago)
        elif date_range == 'month':
            month_ago = today - timedelta(days=30)
            records = records.filter(visit_date__gte=month_ago)
        elif date_range == 'year':
            year_ago = today - timedelta(days=365)
            records = records.filter(visit_date__gte=year_ago)

    common_diagnoses = MedicalRecord.objects.values('diagnosis').annotate(
        count=Count('diagnosis')
    ).order_by('-count')[:10]
    total_records = MedicalRecord.objects.count()
    today = date.today()
    records_this_month = MedicalRecord.objects.filter(
        visit_date__gte=today.replace(day=1)
    ).count()
    records_this_week = MedicalRecord.objects.filter(
        visit_date__gte=today - timedelta(days=7)
    ).count()
    pets_with_records = Pet.objects.filter(medical_records__isnull=False).distinct().count()

    context = {
        'records': records,
        'filter_form': filter_form,
        'common_diagnoses': common_diagnoses,
        'total_records': total_records,
        'records_this_month': records_this_month,
        'records_this_week': records_this_week,
        'pets_with_records': pets_with_records,
        'is_vet': get_user_permission(request) == 'vet_access',
        'user_role': request.user.role,
    }
    return render(request, 'animals/medical_record_list.html', context)


# ==================== VACCINATION VIEWS (WITH VaccinationForm) ====================

@login_required
def vaccination_add(request, pet_id):
    """Add vaccination - Using VaccinationForm"""
    check_vet_medical_permission(request)
    pet = get_object_or_404(Pet, pet_id=pet_id)

    if request.method == 'POST':
        form = VaccinationForm(request.POST)
        if form.is_valid():
            vaccination = form.save(commit=False)
            vaccination.pet = pet
            vaccination.save()
            pet.vaccination_status = True
            pet.save()
            messages.success(request, 'Vaccination record added successfully!')
            return redirect('pet_detail', pk=pet.pet_id)
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = VaccinationForm()

    return render(request, 'animals/vaccination_form.html', {
        'pet': pet,
        'form': form
    })


@login_required
def vaccination_delete(request, pk):
    permission = get_user_permission(request)
    if permission not in ['full_access', 'staff_access']:
        raise PermissionDenied("Only staff can delete vaccination records.")
    vacc = get_object_or_404(Vaccination, vaccination_id=pk)
    pet_id = vacc.pet.pet_id
    vacc.delete()
    messages.success(request, 'Vaccination record deleted!')
    return redirect('pet_detail', pk=pet_id)


@login_required
def mark_vaccination_completed(request, pk):
    """Mark a vaccination as completed"""
    permission = get_user_permission(request)
    if permission not in ['full_access', 'staff_access', 'vet_access']:
        raise PermissionDenied("You don't have permission to update vaccinations.")

    vaccination = get_object_or_404(Vaccination, vaccination_id=pk)

    if request.method == 'POST':
        vaccination.is_completed = True
        vaccination.save()

        if vaccination.pet.vaccinations.filter(is_completed=False).count() == 0:
            vaccination.pet.vaccination_status = True
            vaccination.pet.save()

        messages.success(request, f'✓ {vaccination.vaccine_name} for {vaccination.pet.name} marked as completed!')
        next_url = request.POST.get('next') or request.GET.get('next') or 'pet_detail'
        return redirect(next_url, pk=vaccination.pet.pet_id)

    return redirect('pet_detail', pk=vaccination.pet.pet_id)


@login_required
def vaccination_reminders(request):
    """View vaccination reminders - Using filters"""
    permission = get_user_permission(request)
    if not permission:
        raise PermissionDenied("You don't have permission to view vaccination reminders.")

    today = date.today()
    next_30_days = today + timedelta(days=30)

    upcoming = Vaccination.objects.filter(
        next_due_date__gte=today,
        next_due_date__lte=next_30_days,
        is_completed=False
    ).select_related('pet', 'vet').order_by('next_due_date')

    overdue = Vaccination.objects.filter(
        next_due_date__lt=today,
        is_completed=False
    ).select_related('pet', 'vet').order_by('next_due_date')

    completed = Vaccination.objects.filter(
        vaccination_date__gte=today - timedelta(days=30),
        is_completed=True
    ).select_related('pet', 'vet').order_by('-vaccination_date')

    context = {
        'upcoming_vaccinations': upcoming,
        'overdue_vaccinations': overdue,
        'completed_vaccinations': completed,
        'upcoming_count': upcoming.count(),
        'overdue_count': overdue.count(),
        'is_vet': permission == 'vet_access',
    }
    return render(request, 'animals/vaccination_reminders.html', context)


# ==================== VETERINARY MANAGEMENT (WITH VeterinaryForm) ====================

@login_required
def vet_list(request):
    permission = get_user_permission(request)
    if not permission:
        raise PermissionDenied("You don't have permission to view veterinarians.")

    vets = Veterinary.objects.all().order_by('full_name')

    return render(request, 'animals/vet_list.html', {
        'vets': vets,
        'user_role': request.user.role
    })


@login_required
def vet_add(request):
    """Add veterinarian - Using VeterinaryForm"""
    permission = get_user_permission(request)
    if permission not in ['full_access', 'staff_access']:
        raise PermissionDenied("Only staff can add veterinarians.")

    if request.method == 'POST':
        form = VeterinaryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Veterinarian added successfully!')
            return redirect('vet_list')
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = VeterinaryForm()

    return render(request, 'animals/vet_form.html', {'form': form})


@login_required
def vet_delete(request, pk):
    permission = get_user_permission(request)
    if permission not in ['full_access', 'staff_access']:
        raise PermissionDenied("Only staff can delete veterinarians.")

    vet = get_object_or_404(Veterinary, vet_id=pk)
    vet.delete()
    messages.success(request, 'Veterinarian deleted!')
    return redirect('vet_list')


# ==================== MEDICAL STATISTICS ====================

@login_required
def medical_statistics(request):
    if request.user.role not in ['Admin', 'Manager', 'Staff', 'Vet']:
        raise PermissionDenied("You don't have permission to view medical statistics.")

    today = date.today()
    next_30_days = today + timedelta(days=30)
    last_30_days = today - timedelta(days=30)

    total_pets = Pet.objects.count()
    pets_with_medical = Pet.objects.filter(medical_notes__isnull=False).exclude(medical_notes='').count()
    under_medical_care = Pet.objects.filter(status='Medical').count()
    unvaccinated_pets = Pet.objects.filter(vaccination_status=False).count()

    upcoming_vaccinations = Vaccination.objects.filter(
        next_due_date__gte=today,
        next_due_date__lte=next_30_days
    )
    upcoming_count = upcoming_vaccinations.count()
    overdue_vaccinations = Vaccination.objects.filter(next_due_date__lt=today)
    overdue_count = overdue_vaccinations.count()
    completed_vaccinations = Vaccination.objects.filter(vaccination_date__lte=today).count()

    recent_medical = MedicalRecord.objects.filter(visit_date__gte=last_30_days).order_by('-visit_date')[:10]
    recent_count = MedicalRecord.objects.filter(visit_date__gte=last_30_days).count()
    total_medical_records = MedicalRecord.objects.count()

    common_diagnoses = MedicalRecord.objects.values('diagnosis').annotate(
        count=Count('diagnosis')
    ).order_by('-count')[:5]

    pets_by_status = {
        'Available': Pet.objects.filter(status='Available').count(),
        'Adopted': Pet.objects.filter(status='Adopted').count(),
        'Medical': Pet.objects.filter(status='Medical').count(),
        'Quarantine': Pet.objects.filter(status='Quarantine').count(),
        'Fostered': Pet.objects.filter(status='Fostered').count(),
    }

    pets_by_species = {
        'Dog': Pet.objects.filter(species='Dog').count(),
        'Cat': Pet.objects.filter(species='Cat').count(),
        'Other': Pet.objects.filter(species__in=['Bird', 'Rabbit', 'Other']).count(),
    }

    upcoming_vaccinations_list = []
    for vacc in upcoming_vaccinations[:10]:
        upcoming_vaccinations_list.append({
            'pet_name': vacc.pet.name,
            'vaccine_name': vacc.vaccine_name,
            'due_date': vacc.next_due_date,
            'days_left': (vacc.next_due_date - today).days,
        })

    overdue_vaccinations_list = []
    for vacc in overdue_vaccinations[:10]:
        overdue_vaccinations_list.append({
            'pet_name': vacc.pet.name,
            'vaccine_name': vacc.vaccine_name,
            'due_date': vacc.next_due_date,
            'days_overdue': (today - vacc.next_due_date).days,
        })

    recent_medical_list = []
    for record in recent_medical:
        recent_medical_list.append({
            'pet_name': record.pet.name,
            'visit_date': record.visit_date,
            'diagnosis': record.diagnosis[:50],
            'treatment': record.treatment[:50],
            'vet_name': record.vet.full_name if record.vet else 'Unknown',
        })

    common_diagnoses_list = []
    for diag in common_diagnoses:
        common_diagnoses_list.append({
            'name': diag['diagnosis'][:40],
            'count': diag['count'],
        })

    context = {
        'user': request.user,
        'is_vet': request.user.role == 'Vet',
        'total_pets': total_pets,
        'pets_with_medical': pets_with_medical,
        'under_medical_care': under_medical_care,
        'unvaccinated_pets': unvaccinated_pets,
        'upcoming_count': upcoming_count,
        'overdue_count': overdue_count,
        'completed_vaccinations': completed_vaccinations,
        'recent_count': recent_count,
        'total_medical_records': total_medical_records,
        'upcoming_vaccinations': upcoming_vaccinations_list,
        'overdue_vaccinations': overdue_vaccinations_list,
        'recent_medical_records': recent_medical_list,
        'common_diagnoses': common_diagnoses_list,
        'pets_by_status': pets_by_status,
        'pets_by_species': pets_by_species,
    }
    return render(request, 'animals/medical_statistics.html', context)


# ==================== BULK IMPORT (WITH CSVImportForm) ====================

@login_required
def bulk_import_pets(request):
    """Bulk import pets from CSV - Using CSVImportForm"""
    if request.user.role not in ['Admin', 'Manager']:
        messages.error(request, 'Only administrators can bulk import pets.')
        return redirect('pet_list')

    if request.method == 'POST':
        form = CSVImportForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = form.cleaned_data['csv_file']
            try:
                decoded_file = csv_file.read().decode('utf-8').splitlines()
                reader = csv.DictReader(decoded_file)
                success_count = 0
                error_count = 0
                for row in reader:
                    try:
                        Pet.objects.create(
                            name=row.get('name'),
                            species=row.get('species'),
                            breed=row.get('breed', ''),
                            age=int(row.get('age', 0)) if row.get('age') else None,
                            sex=row.get('sex'),
                            size=row.get('size'),
                            color=row.get('color'),
                            status=row.get('status', 'Available'),
                        )
                        success_count += 1
                    except Exception as e:
                        error_count += 1
                messages.success(request, f'Successfully imported {success_count} pets. {error_count} errors.')
                return redirect('pet_list')
            except Exception as e:
                messages.error(request, f'Error reading CSV file: {e}')
    else:
        form = CSVImportForm()

    return render(request, 'animals/bulk_import.html', {'form': form})


# ==================== ADDITIONAL FEATURES ====================

@login_required
def pet_medical_summary(request, pk):
    permission = get_user_permission(request)
    if not permission:
        raise PermissionDenied("You don't have permission to view medical summary.")
    pet = get_object_or_404(Pet, pet_id=pk)
    medical_records = pet.medical_records.all().order_by('-visit_date')
    vaccinations = pet.vaccinations.all().order_by('-vaccination_date')
    total_visits = medical_records.count()
    most_common_diagnosis = medical_records.values('diagnosis').annotate(
        count=Count('diagnosis')
    ).order_by('-count').first()
    last_vaccination = vaccinations.filter(is_completed=True).first()
    next_vaccination = vaccinations.filter(is_completed=False, next_due_date__gte=date.today()).order_by(
        'next_due_date').first()
    context = {
        'pet': pet,
        'medical_records': medical_records,
        'vaccinations': vaccinations,
        'total_visits': total_visits,
        'most_common_diagnosis': most_common_diagnosis,
        'last_vaccination': last_vaccination,
        'next_vaccination': next_vaccination,
        'can_be_adopted': pet.can_be_adopted(),
        'eligibility_message': pet.get_adoption_eligibility_message(),
        'is_vet': permission == 'vet_access',
    }
    return render(request, 'animals/pet_medical_summary.html', context)


@login_required
def export_medical_records(request, pk):
    permission = get_user_permission(request)
    if not permission:
        raise PermissionDenied("You don't have permission to export medical records.")
    pet = get_object_or_404(Pet, pet_id=pk)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{pet.name}_medical_records.csv"'
    writer = csv.writer(response)
    writer.writerow(['Date', 'Diagnosis', 'Treatment', 'Weight (kg)', 'Veterinarian', 'Notes'])
    for record in pet.medical_records.all().order_by('-visit_date'):
        writer.writerow([
            record.visit_date,
            record.diagnosis,
            record.treatment,
            record.weight or '',
            record.vet.full_name if record.vet else '',
            record.notes or ''
        ])
    return response