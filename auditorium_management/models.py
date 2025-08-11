from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.utils import timezone

# Create your models here.
class User(AbstractUser):
    is_manager = models.BooleanField(default=False)
    is_salesperson = models.BooleanField(default=False)
    is_accounts_clerk = models.BooleanField(default=False)
    is_spectator = models.BooleanField(default=False)
    phone = models.CharField(max_length=15, blank=True, null=True)
    
    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return self.username


class Show(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class ShowDate(models.Model):
    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name='show_dates')
    date = models.DateField()
    num_shows = models.PositiveIntegerField(default=1)
    
    class Meta:
        ordering = ['date']
    
    def __str__(self):
        return f"{self.show.name} on {self.date}"

class ShowTime(models.Model):
    show_date = models.ForeignKey(ShowDate, on_delete=models.CASCADE, related_name='show_times')
    time = models.TimeField()
    balcony_seats_available = models.PositiveIntegerField()
    ordinary_seats_available = models.PositiveIntegerField()
    balcony_seat_price = models.DecimalField(max_digits=8, decimal_places=2)
    ordinary_seat_price = models.DecimalField(max_digits=8, decimal_places=2)
    
    class Meta:
        ordering = ['time']
    
    def __str__(self):
        return f"{self.show_date.show.name} at {self.time} on {self.show_date.date}"

class Seat(models.Model):
    SEAT_TYPES = (
        ('B', 'Balcony'),
        ('O', 'Ordinary'),
    )
    
    show_time = models.ForeignKey(ShowTime, on_delete=models.CASCADE, related_name='seats')
    seat_number = models.CharField(max_length=10)
    seat_type = models.CharField(max_length=1, choices=SEAT_TYPES)
    is_booked = models.BooleanField(default=False)
    is_complimentary = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['seat_number']
        unique_together = ('show_time', 'seat_number')
    
    def __str__(self):
        return f"{self.seat_number} ({self.get_seat_type_display()}) for {self.show_time}"

class Booking(models.Model):
    show_time = models.ForeignKey(ShowTime, on_delete=models.CASCADE, related_name='bookings')
    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name='bookings')
    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=15)
    booking_date = models.DateTimeField(auto_now_add=True)
    salesperson = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    is_cancelled = models.BooleanField(default=False)
    cancellation_date = models.DateTimeField(null=True, blank=True)
    refund_amount = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    class Meta:
        ordering = ['-booking_date']
    
    def __str__(self):
        return f"Booking #{self.id} for {self.show_time}"

class Expense(models.Model):
    EXPENSE_TYPES = (
        ('ARTIST', 'Artist Payment'),
        ('MARKETING', 'Marketing'),
        ('STAFF', 'Staff Payment'),
        ('OTHER', 'Other'),
    )
    
    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name='expenses')
    expense_type = models.CharField(max_length=10, choices=EXPENSE_TYPES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField()
    date = models.DateField()
    entered_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    
    class Meta:
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.get_expense_type_display()} - {self.amount} for {self.show}"

class SalespersonCommission(models.Model):
    salesperson = models.ForeignKey(User, on_delete=models.CASCADE)
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    commission_amount = models.DecimalField(max_digits=8, decimal_places=2)
    date = models.DateField(auto_now_add=True)
    
    class Meta:
        ordering = ['-date']
    
    def __str__(self):
        return f"Commission for {self.salesperson.username} on booking #{self.booking.id}"
