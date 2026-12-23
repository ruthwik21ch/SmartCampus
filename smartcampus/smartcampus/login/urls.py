from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register_student, name="register_student"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("attendance/", views.attendance, name="attendance"),
    path("assignments/", views.assignments, name="assignments"),
    path("timetable/", views.timetable, name="timetable"),
    path("campus-notices/", views.campus_notices, name="campus_notices"),
    path("add-student/", views.add_student, name="add_student"),
    path("student-list/", views.student_list, name="student_list"),
    path("delete-student/<int:student_id>/", views.delete_student, name="delete_student"),
    path("logout/", views.logout_view, name="logout"),
]
