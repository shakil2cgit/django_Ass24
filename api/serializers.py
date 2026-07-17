from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from decimal import Decimal
from .models import Doctor, Appointment, Bill

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'full_name', 'phone_number', 'address', 'role']
        read_only_fields = ['role']

class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['email', 'password', 'full_name', 'phone_number', 'address']

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email must be unique.")
        return value

    def validate_phone_number(self, value):
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("Phone number must be unique.")
        return value

    def create(self, validated_data):
        validated_data['role'] = User.Role.PATIENT
        user = User.objects.create_user(
            email=validated_data['email'],
            username=validated_data['email'],
            password=validated_data['password'],
            full_name=validated_data['full_name'],
            phone_number=validated_data['phone_number'],
            address=validated_data['address'],
            role=User.Role.PATIENT
        )
        return user

class DoctorSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='pk', read_only=True)
    name = serializers.CharField(source='user.full_name', read_only=True)
    email = serializers.EmailField(write_only=True, required=False)
    password = serializers.CharField(write_only=True, required=False)
    full_name = serializers.CharField(write_only=True, required=False)
    phone_number = serializers.CharField(write_only=True, required=False)
    address = serializers.CharField(write_only=True, required=False, style={'base_template': 'textarea.html'})
    
    # Detailed nested user details for read operations
    user_details = UserSerializer(source='user', read_only=True)

    class Meta:
        model = Doctor
        fields = [
            'id', 'name', 'department', 'specialization', 'visiting_fee',
            'email', 'password', 'full_name', 'phone_number', 'address',
            'user_details'
        ]

    def validate_visiting_fee(self, value):
        if value < Decimal('0.00'):
            raise serializers.ValidationError("Visiting fee cannot be negative.")
        return value

    def validate_email(self, value):
        # Only check uniqueness for new creations, skip if matching current doctor
        doctor_id = self.context.get('view').kwargs.get('pk') if self.context.get('view') else None
        existing_user = User.objects.filter(email=value).first()
        if existing_user:
            if not doctor_id or Doctor.objects.get(pk=doctor_id).user != existing_user:
                raise serializers.ValidationError("Email must be unique.")
        return value

    def validate_phone_number(self, value):
        doctor_id = self.context.get('view').kwargs.get('pk') if self.context.get('view') else None
        existing_user = User.objects.filter(phone_number=value).first()
        if existing_user:
            if not doctor_id or Doctor.objects.get(pk=doctor_id).user != existing_user:
                raise serializers.ValidationError("Phone number must be unique.")
        return value

    def create(self, validated_data):
        # Extract user fields
        email = validated_data.pop('email')
        password = validated_data.pop('password')
        full_name = validated_data.pop('full_name')
        phone_number = validated_data.pop('phone_number')
        address = validated_data.pop('address', '')

        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                username=email,
                password=password,
                full_name=full_name,
                phone_number=phone_number,
                address=address,
                role=User.Role.DOCTOR
            )
            doctor = Doctor.objects.create(user=user, **validated_data)
        return doctor

    def update(self, instance, validated_data):
        user = instance.user
        # Extract and update user fields if provided
        email = validated_data.pop('email', None)
        full_name = validated_data.pop('full_name', None)
        phone_number = validated_data.pop('phone_number', None)
        address = validated_data.pop('address', None)
        password = validated_data.pop('password', None)

        with transaction.atomic():
            if email:
                user.email = email
                user.username = email
            if full_name:
                user.full_name = full_name
            if phone_number:
                user.phone_number = phone_number
            if address:
                user.address = address
            if password:
                user.set_password(password)
            user.save()

            # Update doctor fields
            instance.department = validated_data.get('department', instance.department)
            instance.specialization = validated_data.get('specialization', instance.specialization)
            instance.visiting_fee = validated_data.get('visiting_fee', instance.visiting_fee)
            instance.save()

        return instance

class AppointmentSerializer(serializers.ModelSerializer):
    patient_details = UserSerializer(source='patient', read_only=True)
    doctor_details = DoctorSerializer(source='doctor', read_only=True)
    patient = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.PATIENT),
        required=False
    )

    class Meta:
        model = Appointment
        fields = [
            'id', 'patient', 'patient_details', 'doctor', 'doctor_details',
            'appointment_date', 'appointment_time', 'status'
        ]

    def validate_appointment_date(self, value):
        if value < timezone.now().date():
            raise serializers.ValidationError("Appointment date cannot be in the past.")
        return value

    def create(self, validated_data):
        request = self.context.get('request')
        # If user is a Patient, assign themselves as patient automatically
        if request and request.user.role == User.Role.PATIENT:
            validated_data['patient'] = request.user
        elif 'patient' not in validated_data:
            raise serializers.ValidationError({"patient": "Patient field is required."})
        return super().create(validated_data)

class BillSerializer(serializers.ModelSerializer):
    patient_details = UserSerializer(source='patient', read_only=True)
    doctor_details = DoctorSerializer(source='doctor', read_only=True)

    class Meta:
        model = Bill
        fields = [
            'id', 'patient', 'patient_details', 'doctor', 'doctor_details',
            'appointment', 'consultation_fee', 'discount', 'total_amount'
        ]
        read_only_fields = ['total_amount']

    def validate(self, data):
        consultation_fee = data.get('consultation_fee')
        discount = data.get('discount', Decimal('0.00'))

        # Fallback to instance values if not provided in request (on update)
        if self.instance:
            if consultation_fee is None:
                consultation_fee = self.instance.consultation_fee
            if discount is None:
                discount = self.instance.discount

        if consultation_fee is not None and discount is not None:
            if discount > consultation_fee:
                raise serializers.ValidationError({"discount": "Discount cannot be greater than consultation fee."})
        
        if consultation_fee is not None and consultation_fee < Decimal('0.00'):
            raise serializers.ValidationError({"consultation_fee": "Consultation fee cannot be negative."})
        
        if discount is not None and discount < Decimal('0.00'):
            raise serializers.ValidationError({"discount": "Discount cannot be negative."})

        return data

class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        if not User.objects.filter(email=value).exists():
            raise serializers.ValidationError("User with this email address does not exist.")
        return value

class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)

    def validate(self, data):
        # We'll validate the token inside the view where we access django's generator
        return data
