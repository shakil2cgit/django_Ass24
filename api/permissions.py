from rest_framework import permissions

class IsAdmin(permissions.BasePermission):
    """
    Allows access only to admin users.
    """
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            (request.user.role == 'admin' or request.user.is_staff or request.user.is_superuser)
        )

class IsDoctor(permissions.BasePermission):
    """
    Allows access only to doctor users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'doctor'

class IsPatient(permissions.BasePermission):
    """
    Allows access only to patient users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'patient'

class AppointmentPermission(permissions.BasePermission):
    """
    Custom permission for appointments:
    - Admins: Full access (manage all appointments)
    - Patients: Can book (create) and view/manage (update/cancel) their own appointments
    - Doctors: View only (safe methods) for appointments assigned to them
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        # Admin check
        if request.user.role == 'admin' or request.user.is_staff or request.user.is_superuser:
            return True

        # Patient check
        if request.user.role == 'patient':
            return True  # Object filter in queryset restricts to their own

        # Doctor check
        if request.user.role == 'doctor':
            return request.method in permissions.SAFE_METHODS

        return False

class BillPermission(permissions.BasePermission):
    """
    Custom permission for billing:
    - Admins: Full access (CRUD)
    - Patients: Can only view (safe methods) their own bills
    - Doctors: Can only view (safe methods) bills related to their appointments
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        # Admin check
        if request.user.role == 'admin' or request.user.is_staff or request.user.is_superuser:
            return True

        # Patients and Doctors can only view bills
        if request.user.role in ['patient', 'doctor']:
            return request.method in permissions.SAFE_METHODS

        return False
