from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import *

# Custom User Admin
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'is_manager', 'is_salesperson', 'is_accounts_clerk', 'is_staff')
    list_filter = ('is_manager', 'is_salesperson', 'is_accounts_clerk')
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'email', 'phone')}),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'is_manager', 'is_salesperson', 'is_accounts_clerk', 'groups', 'user_permissions'),
        }),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )

# Show Admin
class ShowDateInline(admin.TabularInline):
    model = ShowDate
    extra = 1

class ShowAdmin(admin.ModelAdmin):
    list_display = ('name', 'total_dates', 'total_bookings', 'total_revenue')
    search_fields = ('name', 'description')
    inlines = [ShowDateInline]
    
    def total_dates(self, obj):
        return obj.show_dates.count()
    total_dates.short_description = 'Dates'
    
    def total_bookings(self, obj):
        return Booking.objects.filter(show_time__show_date__show=obj).count()
    total_bookings.short_description = 'Bookings'
    
    def total_revenue(self, obj):
        total = 0
        for booking in Booking.objects.filter(show_time__show_date__show=obj, is_cancelled=False):
            if booking.seat.seat_type == 'B':
                total += booking.seat.show_time.balcony_seat_price
            else:
                total += booking.seat.show_time.ordinary_seat_price
        return f"{total} Rs"
    total_revenue.short_description = 'Revenue'

# Show Date Admin
class ShowTimeInline(admin.TabularInline):
    model = ShowTime
    extra = 1

class ShowDateAdmin(admin.ModelAdmin):
    list_display = ('show', 'date', 'num_shows', 'total_seats', 'booked_seats')
    list_filter = ('show', 'date')
    inlines = [ShowTimeInline]
    
    def total_seats(self, obj):
        return sum(time.balcony_seats_available + time.ordinary_seats_available for time in obj.show_times.all())
    total_seats.short_description = 'Total Seats'
    
    def booked_seats(self, obj):
        booked = 0
        for time in obj.show_times.all():
            booked += time.seats.filter(is_booked=True).count()
        return f"{booked}/{self.total_seats(obj)}"
    booked_seats.short_description = 'Booked'

# Show Time Admin
class SeatInline(admin.TabularInline):
    model = Seat
    extra = 0
    readonly_fields = ('is_booked',)
    can_delete = False

class ShowTimeAdmin(admin.ModelAdmin):
    list_display = ('show_date', 'time', 'availability', 'total_bookings', 'revenue')
    list_filter = ('show_date__show', 'show_date__date')
    inlines = [SeatInline]
    
    def availability(self, obj):
        booked = obj.seats.filter(is_booked=True).count()
        total = obj.balcony_seats_available + obj.ordinary_seats_available
        return f"{booked}/{total} ({booked/total*100:.1f}%)"
    availability.short_description = 'Availability'
    
    def total_bookings(self, obj):
        return obj.bookings.count()
    total_bookings.short_description = 'Bookings'
    
    def revenue(self, obj):
        total = 0
        for booking in obj.bookings.filter(is_cancelled=False):
            if booking.seat.seat_type == 'B':
                total += obj.balcony_seat_price
            else:
                total += obj.ordinary_seat_price
        return f"{total} Rs"
    revenue.short_description = 'Revenue'

# Booking Admin
class BookingAdmin(admin.ModelAdmin):
    list_display = ('show_time_info', 'customer_name', 'seat_info', 'salesperson', 'booking_date', 'is_cancelled')
    list_filter = ('is_cancelled', 'show_time__show_date__show', 'salesperson')
    search_fields = ('customer_name', 'customer_email', 'customer_phone')
    readonly_fields = ('booking_date', 'cancellation_date', 'refund_amount')
    
    def show_time_info(self, obj):
        return f"{obj.show_time.show_date.show.name} - {obj.show_time.show_date.date} {obj.show_time.time}"
    show_time_info.short_description = 'Show'
    
    def seat_info(self, obj):
        return f"{obj.seat.seat_number} ({obj.seat.get_seat_type_display()})"
    seat_info.short_description = 'Seat'

# Expense Admin
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('show', 'expense_type', 'amount', 'date', 'entered_by')
    list_filter = ('expense_type', 'show', 'date')
    search_fields = ('description',)
    
    def save_model(self, request, obj, form, change):
        if not obj.entered_by:
            obj.entered_by = request.user
        super().save_model(request, obj, form, change)

# Commission Admin
class CommissionAdmin(admin.ModelAdmin):
    list_display = ('salesperson', 'booking_info', 'commission_amount', 'date')
    list_filter = ('salesperson', 'date')
    
    def booking_info(self, obj):
        return f"Booking #{obj.booking.id} - {obj.booking.show_time.show_date.show.name}"
    booking_info.short_description = 'Booking'

# Register models
admin.site.register(User, CustomUserAdmin)
admin.site.register(Show, ShowAdmin)
admin.site.register(ShowDate, ShowDateAdmin)
admin.site.register(ShowTime, ShowTimeAdmin)
admin.site.register(Seat)
admin.site.register(Booking, BookingAdmin)
admin.site.register(Expense, ExpenseAdmin)
admin.site.register(SalespersonCommission, CommissionAdmin)

# Admin site customization
admin.site.site_header = "Auditorium Management System Admin"
admin.site.site_title = "AMS Admin Portal"
admin.site.index_title = "Welcome to Auditorium Management System"
