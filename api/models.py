from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.utils import timezone

class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        DOCTOR = 'doctor', 'Doctor'
        PATIENT = 'patient', 'Patient'

    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20, unique=True)
    address = models.TextField()
    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PATIENT)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'full_name']

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = self.email
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.full_name} ({self.role})"

class Doctor(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='doctor_profile')
    department = models.CharField(max_length=100)
    specialization = models.CharField(max_length=100)
    visiting_fee = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])

    def __str__(self):
        return f"Dr. {self.user.full_name} ({self.department})"

class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        CONFIRMED = 'Confirmed', 'Confirmed'
        COMPLETED = 'Completed', 'Completed'
        CANCELLED = 'Cancelled', 'Cancelled'

    patient = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='patient_appointments')
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='doctor_appointments')
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)

    def clean(self):
        if self.appointment_date and self.appointment_date < timezone.now().date():
            raise ValidationError("Appointment date cannot be in the past.")

    def save(self, *args, **kwargs):
        self.full_clean()
        is_completed = (self.status == self.Status.COMPLETED)
        super().save(*args, **kwargs)
        if is_completed:
            if not Bill.objects.filter(appointment=self).exists():
                Bill.objects.create(
                    patient=self.patient,
                    doctor=self.doctor,
                    appointment=self,
                    consultation_fee=self.doctor.visiting_fee,
                    discount=Decimal('0.00'),
                    total_amount=self.doctor.visiting_fee
                )

    def __str__(self):
        return f"Appointment: {self.patient.full_name} with {self.doctor.user.full_name} on {self.appointment_date}"

class Bill(models.Model):
    patient = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='bills')
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='bills')
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='bill')
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(Decimal('0.00'))])
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)

    def clean(self):
        if self.discount and self.consultation_fee and self.discount > self.consultation_fee:
            raise ValidationError("Discount cannot be greater than consultation fee.")

    def save(self, *args, **kwargs):
        if self.consultation_fee is not None:
            disc = self.discount if self.discount is not None else Decimal('0.00')
            self.total_amount = self.consultation_fee - disc
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Bill for {self.patient.full_name} - Amount: {self.total_amount}"
