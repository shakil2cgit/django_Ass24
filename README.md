# Hospital Appointment Management System API

This is a REST API for a **Hospital Appointment Management System** built using **Django** and **Django REST Framework (DRF)**. It supports JWT-based user authentication (Registration, Login, Token Refresh, Password Reset), Profile Management, Doctor CRUD, Appointment Scheduling (with role-based access control and validations), automated Billing, and a Dashboard Summary.

---

## Required Packages

The project uses the following dependencies:
- **Django (>= 5.0, < 7.0)**
- **djangorestframework (>= 3.14.0)**
- **djangorestframework-simplejwt (>= 5.3.1)**

These are defined in [requirements.txt](file:///f:/ostad%20djhango/batch%209/mod25/requirements.txt).

---

## Project Setup & How to Run

Follow these instructions to set up and run the application locally:

### 1. Install Dependencies
Ensure you have Python installed, then run:
```bash
pip install -r requirements.txt
```

### 2. Run Database Migrations
Create the SQLite database schema:
```bash
python manage.py makemigrations api
python manage.py migrate
```

### 3. Seed Database with Dummy Data
Populate the database with pre-configured Users (Admin, Doctors, Patients), Appointments, and Bills:
```bash
python seed.py
```

### 4. Run the Development Server
Start the Django dev server:
```bash
python manage.py runserver
```
The server will start at `http://127.0.0.1:8000/`.

---

## Seed Accounts for Testing

The `seed.py` script generates the following credentials (all passwords are user-friendly):

| Role | Email | Password | Details |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@hospital.com` | `adminpassword` | Full permission |
| **Doctor 1** | `doctor1@hospital.com` | `doctorpassword` | Dr. John Smith (Cardiology) |
| **Doctor 2** | `doctor2@hospital.com` | `doctorpassword` | Dr. Sarah Connor (Neurology) |
| **Patient 1** | `patient1@hospital.com` | `patientpassword` | Alice Cooper |
| **Patient 2** | `patient2@hospital.com` | `patientpassword` | Bob Marley |

---

## API Endpoints List

All endpoints require the header `Authorization: Bearer <your_jwt_token>` (except registration, login, token refresh, and password recovery).

### 1. Authentication (JWT)

| Method | Endpoint | Authorization | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/register/` | Public | Register a new patient. |
| `POST` | `/api/login/` | Public | Login with email & password, returns access and refresh JWT. |
| `POST` | `/api/token/refresh/` | Public | Refresh an expired access token using the refresh token. |
| `POST` | `/api/forgot-password/` | Public | Generates and returns a password reset token (mocks email delivery). |
| `POST` | `/api/reset-password/` | Public | Reset password using the email, token, and new password. |

### 2. Profile Management

| Method | Endpoint | Authorization | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/profile/` | Authenticated | Retrieve the logged-in user's profile details. |
| `PUT` | `/api/profile/` | Authenticated | Update the logged-in user's profile fully. |
| `PATCH` | `/api/profile/` | Authenticated | Update the logged-in user's profile partially. |

### 3. Doctor Management

| Method | Endpoint | Authorization | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/doctors/` | Authenticated | View all doctors. Supports **Filtering**, **Searching**, and **Ordering** (see below). |
| `POST` | `/api/doctors/` | Admin Only | Create a new Doctor record (automatically spawns a doctor user profile). |
| `GET` | `/api/doctors/<id>/` | Authenticated | View details of a specific doctor. |
| `PUT` | `/api/doctors/<id>/` | Admin Only | Update doctor details fully. |
| `PATCH` | `/api/doctors/<id>/` | Admin Only | Update doctor details partially. |
| `DELETE` | `/api/doctors/<id>/` | Admin Only | Delete a Doctor. |

**Query Parameters (Doctors)**:
- **Filter**: `?department=Cardiology` (case-insensitive department search)
- **Search**: `?search=John` (matches doctor's full name)
- **Ordering**: `?ordering=visiting_fee` or `?ordering=-visiting_fee` (sort ascending/descending)
- **Pagination**: `?page=2` (10 records per page)

### 4. Appointment Management

| Method | Endpoint | Authorization | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/appointments/` | Role-filtered | View appointments. Admins see all; Doctors see assigned; Patients see own. |
| `POST` | `/api/appointments/` | Patient Only | Book an appointment with a doctor. |
| `GET` | `/api/appointments/<id>/` | Role-filtered | View details of a specific appointment. |
| `PUT` | `/api/appointments/<id>/` | Admin Only | Update appointment details fully. |
| `PATCH` | `/api/appointments/<id>/` | Admin Only | Update appointment details or status (e.g. mark `Completed`). |
| `DELETE` | `/api/appointments/<id>/` | Role-filtered | Cancel/Delete appointment. Patients can cancel their own. |

**Query Parameters (Appointments)**:
- **Filter**: `?status=Completed` or `?doctor=2`
- **Search**: `?search=John` (matches patient name or doctor name)
- **Ordering**: `?ordering=appointment_date` or `?ordering=-appointment_date`
- **Pagination**: `?page=3` (10 records per page)

### 5. Billing

| Method | Endpoint | Authorization | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/bills/` | Role-filtered | View all bills. Admins see all; Doctors see assigned; Patients see own. |
| `POST` | `/api/bills/` | Admin Only | Create a bill manually. |
| `GET` | `/api/bills/<id>/` | Role-filtered | View details of a specific bill. |
| `PUT` | `/api/bills/<id>/` | Admin Only | Update a bill fully. |
| `PATCH` | `/api/bills/<id>/` | Admin Only | Update bill details (e.g., apply a discount). |
| `DELETE` | `/api/bills/<id>/` | Admin Only | Delete a bill. |

> [!NOTE]
> **Automatic Bill Generation**: When an Appointment is marked as `Completed` (via a PATCH request to `/api/appointments/<id>/`), a Bill is **automatically** created with the consultation fee set to the Doctor's visiting fee, 0.00 discount, and matching total amount.

### 6. Dashboard Summary

| Method | Endpoint | Authorization | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/dashboard/` | Authenticated | Returns statistical counts: `Total Patients`, `Total Doctors`, `Total Appointments`, `Pending Appointments`, and `Completed Appointments`. |

---

## Custom Validations

1. **Email Uniqueness**: Enforced on registrations and updates.
2. **Phone Number Uniqueness**: Enforced on registrations and updates.
3. **Visiting Fee Constraints**: A doctor's `visiting_fee` cannot be negative.
4. **Appointment Date Constraints**: An appointment cannot be booked in the past.
5. **Discount Limit Constraints**: A bill's `discount` cannot exceed the `consultation_fee`.

---

## Custom Middleware

The project registers a custom request-logging middleware: `api.middleware.RequestLoggingMiddleware`.
It outputs real-time log details in the terminal for every incoming request:
```
[Request] GET /api/doctors/?department=Cardiology - Status: 200 - Duration: 0.0034s
```

---

## Testing

To run automated unit tests:
```bash
python manage.py test
```

## Postman Collection File
Import the provided Postman collection file to start testing immediately:
- [Hospital_Appointment_Management_System_API.postman_collection.json](file:///f:/ostad%20djhango/batch%209/mod25/Hospital_Appointment_Management_System_API.postman_collection.json)
