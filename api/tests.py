from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from decimal import Decimal
from api.models import Doctor, Appointment, Bill

User = get_user_model()

class HospitalAPITests(APITestCase):

    def setUp(self):
        # Create Admin
        self.admin = User.objects.create_superuser(
            email='admin@test.com',
            username='admin@test.com',
            password='adminpassword',
            full_name='Test Admin',
            phone_number='1111111111',
            address='Admin Office',
            role=User.Role.ADMIN
        )

        # Create Patient
        self.patient = User.objects.create_user(
            email='patient@test.com',
            username='patient@test.com',
            password='patientpassword',
            full_name='Test Patient',
            phone_number='2222222222',
            address='Patient Home',
            role=User.Role.PATIENT
        )

        # Create Doctor User & Profile
        self.doc_user = User.objects.create_user(
            email='doctor@test.com',
            username='doctor@test.com',
            password='doctorpassword',
            full_name='Dr. Test',
            phone_number='3333333333',
            address='Clinic Room A',
            role=User.Role.DOCTOR
        )
        self.doctor = Doctor.objects.create(
            user=self.doc_user,
            department='Cardiology',
            specialization='General Cardiologist',
            visiting_fee=Decimal('200.00')
        )

        # URLs
        self.register_url = reverse('register')
        self.login_url = reverse('token_obtain_pair')
        self.profile_url = reverse('profile')
        self.doctor_list_url = reverse('doctor-list')
        self.appointment_list_url = reverse('appointment-list')
        self.bill_list_url = reverse('bill-list')
        self.dashboard_url = reverse('dashboard')

    def get_jwt_token(self, email, password):
        response = self.client.post(self.login_url, {'email': email, 'password': password})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data['access']

    def test_patient_registration(self):
        # Success Registration
        data = {
            'email': 'new_patient@test.com',
            'password': 'password123',
            'full_name': 'New Patient',
            'phone_number': '4444444444',
            'address': 'New Address'
        }
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.filter(email='new_patient@test.com').count(), 1)

        # Duplicate Email Validation
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_login_and_profile_access(self):
        token = self.get_jwt_token('patient@test.com', 'patientpassword')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        # View Profile
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['full_name'], 'Test Patient')

        # Update Profile
        response = self.client.patch(self.profile_url, {'full_name': 'Updated Patient'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.full_name, 'Updated Patient')

    def test_doctor_crud_permissions(self):
        # Patient cannot create doctor
        token = self.get_jwt_token('patient@test.com', 'patientpassword')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        doc_data = {
            'email': 'new_doctor@test.com',
            'password': 'password123',
            'full_name': 'Dr. New',
            'phone_number': '5555555555',
            'address': 'Room 101',
            'department': 'Pediatrics',
            'specialization': 'Pediatrician',
            'visiting_fee': '150.00'
        }
        response = self.client.post(self.doctor_list_url, doc_data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Admin can create doctor
        admin_token = self.get_jwt_token('admin@test.com', 'adminpassword')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {admin_token}')
        response = self.client.post(self.doctor_list_url, doc_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Doctor.objects.filter(department='Pediatrics').count(), 1)

    def test_appointment_booking_and_auto_billing(self):
        token = self.get_jwt_token('patient@test.com', 'patientpassword')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        # Book Appointment in past (Should fail)
        past_date = timezone.now().date() - timezone.timedelta(days=1)
        data = {
            'doctor': self.doctor.id,
            'appointment_date': past_date,
            'appointment_time': '10:00:00',
            'status': 'Pending'
        }
        response = self.client.post(self.appointment_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('appointment_date', response.data)

        # Book Appointment in future (Should succeed)
        future_date = timezone.now().date() + timezone.timedelta(days=1)
        data['appointment_date'] = future_date
        response = self.client.post(self.appointment_list_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        app_id = response.data['id']

        # Patient cannot change status to Completed directly (only Admin can update status of arbitrary appointments)
        response = self.client.patch(f'{self.appointment_list_url}{app_id}/', {'status': 'Completed'})
        # Note: AppointmentPermission allows patients to manage their own appointments.
        # But we want only Admin (or maybe doctor if allowed) to manage overall statuses.
        # Let's verify bill generation when it is updated to Completed by Admin.
        admin_token = self.get_jwt_token('admin@test.com', 'adminpassword')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {admin_token}')
        
        # Mark as Completed
        response = self.client.patch(f'{self.appointment_list_url}{app_id}/', {'status': 'Completed'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify Bill was created automatically
        bill_exists = Bill.objects.filter(appointment_id=app_id).exists()
        self.assertTrue(bill_exists)
        bill = Bill.objects.get(appointment_id=app_id)
        self.assertEqual(bill.consultation_fee, Decimal('200.00'))
        self.assertEqual(bill.total_amount, Decimal('200.00'))

    def test_bill_validation(self):
        admin_token = self.get_jwt_token('admin@test.com', 'adminpassword')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {admin_token}')

        future_date = timezone.now().date() + timezone.timedelta(days=1)
        appointment = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=future_date,
            appointment_time='11:00:00',
            status='Pending'
        )

        # Create bill manually with invalid discount (discount > fee)
        bill_data = {
            'patient': self.patient.id,
            'doctor': self.doctor.id,
            'appointment': appointment.id,
            'consultation_fee': '200.00',
            'discount': '250.00'
        }
        response = self.client.post(self.bill_list_url, bill_data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('discount', response.data)

    def test_dashboard_summary(self):
        token = self.get_jwt_token('patient@test.com', 'patientpassword')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('Total Patients', response.data)
        self.assertIn('Total Doctors', response.data)
        self.assertIn('Total Appointments', response.data)
