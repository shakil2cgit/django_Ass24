import os
import django
from decimal import Decimal
from django.utils import timezone

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hospital_management.settings')
django.setup()

from django.contrib.auth import get_user_model
from api.models import Doctor, Appointment, Bill

User = get_user_model()

def seed():
    # 1. Clear existing data
    print("Clearing database...")
    Bill.objects.all().delete()
    Appointment.objects.all().delete()
    Doctor.objects.all().delete()
    User.objects.all().delete()

    # 2. Create Admin
    print("Creating Admin...")
    admin = User.objects.create_superuser(
        email='admin@hospital.com',
        username='admin@hospital.com',
        password='adminpassword',
        full_name='System Admin',
        phone_number='1234567890',
        address='Admin HQ',
        role=User.Role.ADMIN
    )

    # 3. Create Doctor 1
    print("Creating Doctors...")
    doc1_user = User.objects.create_user(
        email='doctor1@hospital.com',
        username='doctor1@hospital.com',
        password='doctorpassword',
        full_name='Dr. John Smith',
        phone_number='9876543210',
        address='Cardiology Dept, Floor 3',
        role=User.Role.DOCTOR
    )
    doc1 = Doctor.objects.create(
        user=doc1_user,
        department='Cardiology',
        specialization='Heart Surgeon',
        visiting_fee=Decimal('250.00')
    )

    # Create Doctor 2
    doc2_user = User.objects.create_user(
        email='doctor2@hospital.com',
        username='doctor2@hospital.com',
        password='doctorpassword',
        full_name='Dr. Sarah Connor',
        phone_number='9876543211',
        address='Neurology Dept, Floor 4',
        role=User.Role.DOCTOR
    )
    doc2 = Doctor.objects.create(
        user=doc2_user,
        department='Neurology',
        specialization='Brain Specialist',
        visiting_fee=Decimal('350.00')
    )

    # 4. Create Patients
    print("Creating Patients...")
    pat1 = User.objects.create_user(
        email='patient1@hospital.com',
        username='patient1@hospital.com',
        password='patientpassword',
        full_name='Alice Cooper',
        phone_number='5551234567',
        address='123 Maple St',
        role=User.Role.PATIENT
    )

    pat2 = User.objects.create_user(
        email='patient2@hospital.com',
        username='patient2@hospital.com',
        password='patientpassword',
        full_name='Bob Marley',
        phone_number='5557654321',
        address='456 Reggae Way',
        role=User.Role.PATIENT
    )

    # 5. Create Appointments
    print("Creating Appointments...")
    # Pending appointment
    app1 = Appointment.objects.create(
        patient=pat1,
        doctor=doc1,
        appointment_date=timezone.now().date() + timezone.timedelta(days=1),
        appointment_time=timezone.now().time(),
        status=Appointment.Status.PENDING
    )

    # Completed appointment (should auto-generate a Bill!)
    app2 = Appointment.objects.create(
        patient=pat1,
        doctor=doc2,
        appointment_date=timezone.now().date() + timezone.timedelta(days=2),
        appointment_time=timezone.now().time(),
        status=Appointment.Status.COMPLETED
    )

    # Check if bill was created automatically
    bills = Bill.objects.filter(appointment=app2)
    if bills.exists():
        print(f"Success! Auto-generated bill total amount: {bills.first().total_amount}")
    else:
        print("Warning: Bill was not auto-generated!")

    print("Database seeding completed successfully.")

if __name__ == '__main__':
    seed()
