from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Student


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        # Roll numbers are stored in capitals, so accept any letter case.
        if not User.objects.filter(username=username).exists():
            matches = list(User.objects.filter(username__iexact=username)[:2])
            if len(matches) == 1:
                username = matches[0].username
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "Invalid roll number/username or password.")

    return render(request, "login/index.html")


def register_student(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        roll_number = request.POST.get("roll_number", "").strip().upper()
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        phone = request.POST.get("phone", "").strip()
        department = request.POST.get("department", "").strip()
        year = request.POST.get("year", "").strip()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        departments = {"CSE", "ECE", "EEE", "MECH", "CIVIL"}
        errors = []
        if not all([roll_number, name, email, phone, department, year, password]):
            errors.append("Please fill in all fields.")
        if department not in departments:
            errors.append("Please select a valid department.")
        if year not in {"1", "2", "3", "4"}:
            errors.append("Please select a valid academic year.")
        if len(password) < 8:
            errors.append("Password must contain at least 8 characters.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.objects.filter(username__iexact=roll_number).exists() or Student.objects.filter(roll_number__iexact=roll_number).exists():
            errors.append("This roll number is already registered.")
        if User.objects.filter(email__iexact=email).exists():
            errors.append("An account with this email already exists.")

        if errors:
            for error in errors:
                messages.error(request, error)
            return render(request, "login/register.html", {"form_data": request.POST})

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=roll_number,
                    email=email,
                    password=password,
                    first_name=name,
                )
                Student.objects.create(
                    user=user,
                    roll_number=roll_number,
                    name=name,
                    email=email,
                    phone=phone,
                    department=department,
                    year=int(year),
                )
        except IntegrityError:
            messages.error(request, "Registration could not be completed. Check the roll number and email.")
            return render(request, "login/register.html", {"form_data": request.POST})

        messages.success(request, "Registration successful. You can now sign in using your roll number and password.")
        return redirect("home")

    return render(request, "login/register.html")


def staff_required(view_func):
    return login_required(user_passes_test(lambda user: user.is_staff, login_url="dashboard")(view_func), login_url="home")


@login_required(login_url="home")
def dashboard(request):
    student = Student.objects.filter(user=request.user).first()
    context = {
        "student": student,
        "total_students": Student.objects.count() if request.user.is_staff else None,
    }
    return render(request, "login/Dashboard.html", context)


def student_page(view_name, heading, template_name):
    """Render a page available only to logged-in student accounts."""
    @login_required(login_url="home")
    def page(request):
        if request.user.is_staff:
            return redirect("dashboard")
        student = Student.objects.filter(user=request.user).first()
        if student is None:
            messages.error(request, "Your student profile is not linked to this account.")
            return redirect("dashboard")
        return render(request, template_name, {"student": student})
    page.__name__ = view_name
    return page


attendance = student_page("attendance", "Attendance", "login/Attendance.html")
assignments = student_page("assignments", "Assignments", "login/Assignments.html")
timetable = student_page("timetable", "Timetable", "login/Timetable.html")
campus_notices = student_page("campus_notices", "Campus Notices", "login/CampusNotices.html")



@staff_required
def add_student(request):
    if request.method == "POST":
        roll_number = request.POST.get("roll_number", "").strip().upper()
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        phone = request.POST.get("phone", "").strip()
        department = request.POST.get("department", "").strip()
        year = request.POST.get("year", "").strip()

        student = Student(
            roll_number=roll_number, name=name, email=email,
            phone=phone, department=department, year=year,
        )
        try:
            if User.objects.filter(username__iexact=roll_number).exists() or Student.objects.filter(roll_number__iexact=roll_number).exists():
                raise ValidationError("Roll number already exists.")
            if department not in {"CSE", "ECE", "EEE", "MECH", "CIVIL"}:
                raise ValidationError("Please select a valid department.")
            if year not in {"1", "2", "3", "4"}:
                raise ValidationError("Please select a valid academic year.")
            student.full_clean()
            student.save()
        except ValidationError as error:
            for text in error.messages:
                messages.error(request, text)
        else:
            messages.success(request, "Student added successfully.")
            return redirect("student_list")

        return render(request, "login/Addstudent.html", {"form_data": request.POST})

    return render(request, "login/Addstudent.html")


@staff_required
def student_list(request):
    query = request.GET.get("q", "").strip()
    students = Student.objects.all().order_by("roll_number")
    if query:
        students = students.filter(
            Q(roll_number__icontains=query)
            | Q(name__icontains=query)
            | Q(email__icontains=query)
            | Q(department__icontains=query)
        )
    return render(request, "login/Studentlist.html", {"students": students, "query": query})


@staff_required
@require_POST
def delete_student(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    user = student.user
    student.delete()
    # Remove the login too, so the roll number can be registered again.
    if user and not user.is_staff:
        user.delete()
    messages.success(request, "Student deleted successfully.")
    return redirect("student_list")


@login_required(login_url="home")
@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have logged out successfully.")
    return redirect("home")
