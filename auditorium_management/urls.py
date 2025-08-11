from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from django.contrib.auth.views import LogoutView

urlpatterns = [
    # Auth
    path('login/', auth_views.LoginView.as_view(template_name='auth/login.html'), name='login'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
    path('signup/', views.signup, name='signup'),
    
    # Password reset
    path('password-reset/', 
         auth_views.PasswordResetView.as_view(template_name='auth/password_reset.html'),
         name='password_reset'),
    path('password-reset/done/',
         auth_views.PasswordResetDoneView.as_view(template_name='auth/password_reset_done.html'),
         name='password_reset_done'),
    path('password-reset-confirm/<uidb64>/<token>/',
         auth_views.PasswordResetConfirmView.as_view(template_name='auth/password_reset_confirm.html'),
         name='password_reset_confirm'),
    path('password-reset-complete/',
         auth_views.PasswordResetCompleteView.as_view(template_name='auth/password_reset_complete.html'),
         name='password_reset_complete'),
    
    # Dashboard
    path('', views.dashboard, name='dashboard'),
    
    # Shows
    path('shows/', views.show_list, name='show_list'),
    path('shows/new/', views.show_create, name='show_create'),
    path('shows/<int:pk>/', views.show_detail, name='show_detail'),
    path('shows/<int:pk>/dates/new/', views.show_date_create, name='show_date_create'),
    path('show-dates/<int:pk>/times/new/', views.show_time_create, name='show_time_create'),
    path('shows/<int:pk>/report/', views.show_report, name='show_report'),
    
    # Bookings
    path('show-times/<int:show_time_id>/bookings/new/', views.booking_create, name='booking_create'),
    path('bookings/<int:booking_id>/', views.booking_detail, name='booking_detail'),
    path('bookings/', views.booking_list, name='booking_list'),
    
    # Expenses
    path('shows/<int:show_id>/expenses/new/', views.expense_create, name='expense_create'),
    
    # Reports
    path('reports/', views.report_list, name='report_list'),
    path('reports/export/', views.export_reports, name='export_reports'),
]