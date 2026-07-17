from rest_framework import generics, viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.db import models
from django.shortcuts import get_object_or_404
from .models import Doctor, Appointment, Bill
from .serializers import (
    UserRegistrationSerializer,
    UserSerializer,
    DoctorSerializer,
    AppointmentSerializer,
    BillSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer
)
from .permissions import IsAdmin, AppointmentPermission, BillPermission

User = get_user_model()

class UserRegistrationView(generics.CreateAPIView):
    """
    POST /api/register/ - Register a new patient
    """
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

class UserProfileView(generics.RetrieveUpdateAPIView):
    """
    GET /api/profile/ - View logged-in user's profile
    PUT /api/profile/ - Update complete profile
    PATCH /api/profile/ - Update profile partially
    """
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

class DoctorViewSet(viewsets.ModelViewSet):
    """
    GET /api/doctors/ - View all doctors (Authenticated users)
    POST /api/doctors/ - Create doctor (Admin only)
    GET /api/doctors/<id>/ - View single doctor (Authenticated users)
    PUT /api/doctors/<id>/ - Update doctor (Admin only)
    PATCH /api/doctors/<id>/ - Partial update doctor (Admin only)
    DELETE /api/doctors/<id>/ - Delete doctor (Admin only)
    """
    serializer_class = DoctorSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        return [IsAdmin()]

    def get_queryset(self):
        queryset = Doctor.objects.all().select_related('user')
        
        # Filter by department
        department = self.request.query_params.get('department')
        if department:
            queryset = queryset.filter(department__iexact=department)
        
        # Search by doctor name (user full_name)
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(user__full_name__icontains=search)
            
        # Ordering
        ordering = self.request.query_params.get('ordering')
        if ordering:
            if ordering in ['visiting_fee', '-visiting_fee']:
                queryset = queryset.order_by(ordering)
                
        return queryset

class AppointmentViewSet(viewsets.ModelViewSet):
    """
    GET /api/appointments/ - View appointments (Role filtered)
    POST /api/appointments/ - Book appointment (Patients only)
    GET /api/appointments/<id>/ - View appointment (Role filtered)
    PUT /api/appointments/<id>/ - Update appointment (Admin only)
    PATCH /api/appointments/<id>/ - Update appointment status/details (Admin only)
    DELETE /api/appointments/<id>/ - Cancel/Delete appointment (Role filtered)
    """
    serializer_class = AppointmentSerializer
    permission_classes = [AppointmentPermission]

    def get_queryset(self):
        user = self.request.user
        
        # Admin can view all appointments
        if user.role == User.Role.ADMIN or user.is_staff or user.is_superuser:
            queryset = Appointment.objects.all()
        # Doctor can view only their own assigned appointments
        elif user.role == User.Role.DOCTOR:
            queryset = Appointment.objects.filter(doctor__user=user)
        # Patient can view only their own appointments
        else:
            queryset = Appointment.objects.filter(patient=user)

        # Filter by status
        status_param = self.request.query_params.get('status')
        if status_param:
            queryset = queryset.filter(status=status_param)

        # Filter by doctor id
        doctor_param = self.request.query_params.get('doctor')
        if doctor_param:
            queryset = queryset.filter(doctor_id=doctor_param)

        # Search by patient name or doctor name
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                models.Q(patient__full_name__icontains=search) |
                models.Q(doctor__user__full_name__icontains=search)
            )

        # Ordering by appointment date
        ordering = self.request.query_params.get('ordering')
        if ordering:
            if ordering in ['appointment_date', '-appointment_date']:
                queryset = queryset.order_by(ordering)

        return queryset.select_related('patient', 'doctor__user')

    def destroy(self, request, *args, **kwargs):
        # Allow patient to delete (cancel) their own appointment, or doctor/admin to delete
        instance = self.get_object()
        
        # Check permission for patients
        if request.user.role == User.Role.PATIENT and instance.patient != request.user:
            return Response({"detail": "You do not have permission to delete this appointment."}, status=status.HTTP_403_FORBIDDEN)
            
        self.perform_destroy(instance)
        return Response({"detail": "Appointment cancelled/deleted successfully."}, status=status.HTTP_204_NO_CONTENT)

class BillViewSet(viewsets.ModelViewSet):
    """
    GET /api/bills/ - View all bills (Role filtered)
    POST /api/bills/ - Create bill (Admin only)
    GET /api/bills/<id>/ - View bill (Role filtered)
    PUT /api/bills/<id>/ - Update bill (Admin only)
    PATCH /api/bills/<id>/ - Partial update (Admin only)
    DELETE /api/bills/<id>/ - Delete bill (Admin only)
    """
    serializer_class = BillSerializer
    permission_classes = [BillPermission]

    def get_queryset(self):
        user = self.request.user
        
        # Admin can view all bills
        if user.role == User.Role.ADMIN or user.is_staff or user.is_superuser:
            return Bill.objects.all().select_related('patient', 'doctor__user', 'appointment')
        # Doctor can view bills related to their own appointments
        elif user.role == User.Role.DOCTOR:
            return Bill.objects.filter(doctor__user=user).select_related('patient', 'doctor__user', 'appointment')
        # Patient can view their own bills
        else:
            return Bill.objects.filter(patient=user).select_related('patient', 'doctor__user', 'appointment')

class ForgotPasswordView(APIView):
    """
    POST /api/forgot-password/ - Request password reset
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            user = User.objects.get(email=email)
            # Generate the django token
            token = default_token_generator.make_token(user)
            # Return token in the response for local testing/postman validation
            return Response({
                "message": "Password reset token generated.",
                "email": email,
                "token": token
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ResetPasswordView(APIView):
    """
    POST /api/reset-password/ - Reset password using token
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            token = serializer.validated_data['token']
            new_password = serializer.validated_data['new_password']
            
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                return Response({"detail": "User with this email does not exist."}, status=status.HTTP_400_BAD_REQUEST)
                
            # Verify the token
            if default_token_generator.check_token(user, token):
                user.set_password(new_password)
                user.save()
                return Response({"message": "Password has been reset successfully."}, status=status.HTTP_200_OK)
            else:
                return Response({"token": ["Invalid or expired password reset token."]}, status=status.HTTP_400_BAD_REQUEST)
                
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class DashboardView(APIView):
    """
    GET /api/dashboard/ - Dashboard summary statistics
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        total_patients = User.objects.filter(role=User.Role.PATIENT).count()
        total_doctors = Doctor.objects.count()
        total_appointments = Appointment.objects.count()
        pending_appointments = Appointment.objects.filter(status=Appointment.Status.PENDING).count()
        completed_appointments = Appointment.objects.filter(status=Appointment.Status.COMPLETED).count()

        return Response({
            "Total Patients": total_patients,
            "Total Doctors": total_doctors,
            "Total Appointments": total_appointments,
            "Pending Appointments": pending_appointments,
            "Completed Appointments": completed_appointments
        }, status=status.HTTP_200_OK)
