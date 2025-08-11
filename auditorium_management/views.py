from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.db.models import Count, Sum, Q, Case, When, Value, DecimalField
from django.http import HttpResponse
from django.http import JsonResponse
from django.db.models.functions import Concat
from django.db.models import Value
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
import csv
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, numbers
from django.utils import timezone
from datetime import timedelta
from .models import *
from .forms import *

# Utility functions
def manager_check(user):
    return user.is_authenticated and user.is_manager

def salesperson_check(user):
    return user.is_authenticated and user.is_salesperson

def accounts_check(user):
    return user.is_authenticated and user.is_accounts_clerk

# Auth Views
def signup(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password1'])
            user.save()
            
            # Auto-login after registration
            login(request, user)
            messages.success(request, 'Registration successful!')

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json':
                return JsonResponse({
                    'status': 'success',
                    'message': 'Registration successful',
                    'redirect_url': '/api/'  # Redirect to home page
                })
            
            # For regular web requests
            login(request, user)
            return redirect('/api/')
            
            # Redirect based on user type
            if user.is_manager:
                return redirect('/api/')
            elif user.is_salesperson:
                return redirect('/api/')
            elif user.is_accounts_clerk:
                return redirect('/api/')
            return redirect('/api/')
    else:
        form = UserRegistrationForm()
    return render(request, 'auth/signup.html', {'form': form})

# Custom login view (optional - you can use Django's built-in view as shown in urls.py)
def custom_login(request):
    if request.user.is_authenticated:
        return redirect('/')
        
    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {username}!')
                
                # Redirect based on user type
                if user.is_manager:
                    return redirect('/api/')
                elif user.is_salesperson:
                    return redirect('/api/')
                elif user.is_accounts_clerk:
                    return redirect('/api/')
                return redirect('/api/')
            else:
                messages.error(request, 'Invalid username or password')
        else:
            messages.error(request, 'Invalid form submission')
    else:
        form = UserLoginForm()
    return render(request, 'auth/login.html', {'form': form})

# Dashboard Views
@login_required
def dashboard(request):
    context = {}
    if request.user.is_manager:
        shows = Show.objects.all()
        bookings = Booking.objects.all()[:10]
        context.update({
            'shows': shows,
            'bookings': bookings,
            'is_manager': True
        })
    elif request.user.is_salesperson:
        bookings = Booking.objects.filter(salesperson=request.user)[:10]
        context.update({
            'bookings': bookings,
            'is_salesperson': True
        })
    elif request.user.is_accounts_clerk:
        expenses = Expense.objects.all()[:10]
        context.update({
            'expenses': expenses,
            'is_accounts': True
        })
    return render(request, 'dashboard.html', context)

# Show Management
@login_required
@user_passes_test(manager_check)
def show_list(request):
    shows = Show.objects.all()
    return render(request, 'shows/list.html', {'shows': shows})

@login_required
@user_passes_test(manager_check)
def show_create(request):
    if request.method == 'POST':
        form = ShowForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Show created successfully")
            return redirect('show_list')
    else:
        form = ShowForm()
    return render(request, 'shows/form.html', {'form': form})

@login_required
def show_detail(request, pk):
    show = get_object_or_404(
        Show.objects.prefetch_related(
            'show_dates__show_times__seats',
            'show_dates__show_times__bookings'
        ), 
        pk=pk
    )
    
    # Get show dates ordered chronologically
    show_dates = show.show_dates.annotate(
        num_show_times=Count('show_times'),
        total_seats=Sum('show_times__balcony_seats_available') + Sum('show_times__ordinary_seats_available'),
        booked_seats=Count('show_times__bookings', filter=Q(show_times__bookings__is_cancelled=False))
    ).order_by('date')
    
    # Calculate statistics
    today = timezone.now().date()
    stats = {
        'total_bookings': Booking.objects.filter(show_time__show_date__show=show).count(),
        'active_bookings': Booking.objects.filter(
            show_time__show_date__show=show,
            is_cancelled=False
        ).count(),
        'cancelled_bookings': Booking.objects.filter(
            show_time__show_date__show=show,
            is_cancelled=True
        ).count(),
        'upcoming_shows': ShowTime.objects.filter(
            show_date__show=show,
            show_date__date__gte=today
        ).count(),
        'revenue': Booking.objects.filter(
            show_time__show_date__show=show,
            is_cancelled=False
        ).aggregate(
            total=Sum(
                Case(
                    When(seat__seat_type='B', then=F('show_time__balcony_seat_price')),
                    When(seat__seat_type='O', then=F('show_time__ordinary_seat_price')),
                    default=Value(0),
                    output_field=DecimalField()
                )
            )
        )['total'] or 0
    }
    
    # Prepare show times data for template
    upcoming_dates = []
    for date in show_dates.filter(date__gte=today):
        times = []
        for time in date.show_times.all():
            booked = time.bookings.filter(is_cancelled=False).count()
            available = time.balcony_seats_available + time.ordinary_seats_available
            times.append({
                'id': time.id,
                'time': time.time,
                'balcony_seats': time.balcony_seats_available,
                'ordinary_seats': time.ordinary_seats_available,
                'balcony_price': time.balcony_seat_price,
                'ordinary_price': time.ordinary_seat_price,
                'booked_percentage': (booked / available) * 100 if available > 0 else 0,
                'is_almost_full': booked / available > 0.8 if available > 0 else False
            })
        upcoming_dates.append({
            'date': date.date,
            'times': times,
            'num_show_times': date.num_show_times,
            'total_seats': date.total_seats or 0,
            'booked_seats': date.booked_seats
        })
    
    context = {
        'show': show,
        'upcoming_dates': upcoming_dates,
        'stats': stats,
        'today': today,
        'can_edit': request.user.is_manager or request.user.is_staff,
    }
    
    return render(request, 'shows/detail.html', context)

@login_required
@user_passes_test(manager_check)
def show_date_create(request, pk):
    show = get_object_or_404(Show, pk=pk)
    
    if request.method == 'POST':
        form = ShowDateForm(request.POST)
        if form.is_valid():
            show_date = form.save(commit=False)
            show_date.show = show
            show_date.save()
            messages.success(request, f"Show date {show_date.date} added successfully")
            return redirect('show_detail', pk=show.id)
    else:
        form = ShowDateForm()
    
    return render(request, 'shows/date_form.html', {
        'form': form,
        'show': show,
        'title': f'Add Date for {show.name}'
    })

@login_required
@user_passes_test(manager_check)
def show_time_create(request, pk):
    show_date = get_object_or_404(ShowDate, pk=pk)
    
    if request.method == 'POST':
        form = ShowTimeForm(request.POST)
        if form.is_valid():
            show_time = form.save(commit=False)
            show_time.show_date = show_date
            show_time.save()
            
            # Create seats for this show time
            create_seats_for_show_time(show_time)
            
            messages.success(request, f"Show time {show_time.time} added successfully")
            return redirect('show_detail', pk=show_date.show.id)
    else:
        form = ShowTimeForm()
    
    return render(request, 'shows/time_form.html', {
        'form': form,
        'show_date': show_date,
        'title': f'Add Time for {show_date.show.name} on {show_date.date}'
    })

def create_seats_for_show_time(show_time):
    # Create balcony seats
    for i in range(1, show_time.balcony_seats_available + 1):
        Seat.objects.create(
            show_time=show_time,
            seat_number=f"B-{i}",
            seat_type='B',
            is_booked=False
        )
    
    # Create ordinary seats
    for i in range(1, show_time.ordinary_seats_available + 1):
        Seat.objects.create(
            show_time=show_time,
            seat_number=f"O-{i}",
            seat_type='O',
            is_booked=False
        )

# Booking Views
@login_required
@user_passes_test(salesperson_check)
def booking_create(request, show_time_id):
    show_time = get_object_or_404(ShowTime, id=show_time_id)
    
    if request.method == 'POST':
        form = BookingForm(show_time, request.POST)
        if form.is_valid():
            booking = form.save(commit=False)
            booking.show_time = show_time
            booking.salesperson = request.user
            booking.save()
            
            # Mark seat as booked
            seat = booking.seat
            seat.is_booked = True
            seat.save()
            
            messages.success(request, "Booking created successfully")
            return redirect('booking_detail', booking.id)
    else:
        form = BookingForm(show_time)
    
    return render(request, 'bookings/create.html', {
        'form': form,
        'show_time': show_time
    })

@login_required
def booking_detail(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if not (request.user.is_manager or booking.salesperson == request.user):
        raise PermissionDenied
    
    if request.method == 'POST' and 'cancel' in request.POST:
        # Calculate refund
        show_date = booking.show_time.show_date.date
        today = timezone.now().date()
        days_before = (show_date - today).days
        
        ticket_price = booking.seat.show_time.balcony_seat_price if booking.seat.seat_type == 'B' else booking.seat.show_time.ordinary_seat_price
        
        if days_before > 3:
            refund_amount = ticket_price - 5
        elif days_before >= 1:
            if booking.seat.seat_type == 'B':
                refund_amount = ticket_price - 15
            else:
                refund_amount = ticket_price - 10
        else:
            refund_amount = ticket_price * 0.5
        
        booking.is_cancelled = True
        booking.cancellation_date = timezone.now()
        booking.refund_amount = refund_amount
        booking.save()
        
        # Free up the seat
        booking.seat.is_booked = False
        booking.seat.save()
        
        messages.success(request, f"Booking cancelled. Refund amount: {refund_amount}")
        return redirect('booking_detail', booking.id)
    
    return render(request, 'bookings/detail.html', {'booking': booking})

@login_required
def booking_list(request):
    # Base queryset
    bookings = Booking.objects.select_related(
        'show_time__show_date__show',
        'seat__show_time',
        'salesperson'
    ).annotate(
        show_name=Concat(
            'show_time__show_date__show__name',
            Value(' - '),
            'show_time__show_date__date',
            Value(' '),
            'show_time__time',
            output_field=models.CharField()
        ),
        ticket_price=Case(
            When(seat__seat_type='B', then='show_time__balcony_seat_price'),
            When(seat__seat_type='O', then='show_time__ordinary_seat_price'),
            default=Value(0),
            output_field=DecimalField()
        )
    ).order_by('-booking_date')

    # Filter based on user role
    if not request.user.is_staff:
        bookings = bookings.filter(
            Q(customer_email=request.user.email) |
            Q(salesperson=request.user)
        )

    # Status filter
    status = request.GET.get('status', 'all')
    if status == 'active':
        bookings = bookings.filter(is_cancelled=False)
    elif status == 'cancelled':
        bookings = bookings.filter(is_cancelled=True)

    # Date range filter
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        bookings = bookings.filter(show_time__show_date__date__gte=date_from)
    if date_to:
        bookings = bookings.filter(show_time__show_date__date__lte=date_to)

    # Pagination
    page = request.GET.get('page', 1)
    paginator = Paginator(bookings, 25)  # Show 25 bookings per page
    try:
        bookings_page = paginator.page(page)
    except PageNotAnInteger:
        bookings_page = paginator.page(1)
    except EmptyPage:
        bookings_page = paginator.page(paginator.num_pages)

    context = {
        'bookings': bookings_page,
        'status': status,
        'date_from': date_from,
        'date_to': date_to,
        'is_staff': request.user.is_staff,
    }
    return render(request, 'bookings/list.html', context)

# Expense Views
@login_required
@user_passes_test(accounts_check)
def expense_create(request, show_id):
    show = get_object_or_404(Show, id=show_id)
    
    if request.method == 'POST':
        form = ExpenseForm(request.POST)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.show = show
            expense.entered_by = request.user
            expense.save()
            messages.success(request, "Expense recorded successfully")
            return redirect('show_detail', show.id)
    else:
        form = ExpenseForm()
    
    return render(request, 'expenses/form.html', {
        'form': form,
        'show': show
    })

# Report Views
@login_required
@user_passes_test(manager_check)
def show_report(request, show_id):
    show = get_object_or_404(Show, id=show_id)
    
    # Calculate totals
    bookings = Booking.objects.filter(show_time__show_date__show=show, is_cancelled=False)
    cancelled = Booking.objects.filter(show_time__show_date__show=show, is_cancelled=True)
    expenses = Expense.objects.filter(show=show)
    
    total_income = sum(
        b.seat.show_time.balcony_seat_price if b.seat.seat_type == 'B' else b.seat.show_time.ordinary_seat_price
        for b in bookings
    )
    
    total_refunds = sum(b.refund_amount for b in cancelled) if cancelled else 0
    total_expenses = sum(e.amount for e in expenses) if expenses else 0
    net_profit = total_income - total_refunds - total_expenses
    
    return render(request, 'reports/show.html', {
        'show': show,
        'bookings': bookings,
        'cancelled': cancelled,
        'expenses': expenses,
        'total_income': total_income,
        'total_refunds': total_refunds,
        'total_expenses': total_expenses,
        'net_profit': net_profit
    })

def F():
    raise NotImplementedError

@login_required
@user_passes_test(manager_check)
def report_list(request):
    # Get all shows with their financial summaries
    shows = Show.objects.annotate(
        total_bookings=Count('show_dates__show_times__bookings', distinct=True),
        cancelled_bookings=Count(
            'show_dates__show_times__bookings',
            filter=Q(show_dates__show_times__bookings__is_cancelled=True),
            distinct=True
        ),
        total_income=Sum(
            Case(
                When(show_dates__show_times__bookings__seat__seat_type='B', 
                     then='show_dates__show_times__bookings__seat__show_time__balcony_seat_price'),
                When(show_dates__show_times__bookings__seat__seat_type='O',
                     then='show_dates__show_times__bookings__seat__show_time__ordinary_seat_price'),
                default=Value(0),
                output_field=DecimalField()
            ),
            filter=Q(show_dates__show_times__bookings__is_cancelled=False)
        ),
        total_refunds=Sum('show_dates__show_times__bookings__refund_amount',
                         filter=Q(show_dates__show_times__bookings__is_cancelled=True)),
        total_expenses=Sum('expenses__amount')
    ).order_by('-show_dates__date')

    # Add profit calculation for each show
    for show in shows:
        show.profit = (show.total_income or 0) - (show.total_refunds or 0) - (show.total_expenses or 0)
    
    # Calculate overall totals
    overall_stats = {
        'total_income': sum(show.total_income or 0 for show in shows),
        'total_refunds': sum(show.total_refunds or 0 for show in shows),
        'total_expenses': sum(show.total_expenses or 0 for show in shows),
        'total_shows': shows.count(),
        'total_bookings': sum(show.total_bookings or 0 for show in shows),
        'total_cancelled': sum(show.cancelled_bookings or 0 for show in shows)
    }
    overall_stats['net_profit'] = overall_stats['total_income'] - overall_stats['total_refunds'] - overall_stats['total_expenses']
    
    # Get salesperson performance data
    salespersons = User.objects.filter(is_salesperson=True).annotate(
        total_bookings=Count('booking'),
        total_sales=Sum(
            Case(
                When(booking__seat__seat_type='B', 
                     then='booking__seat__show_time__balcony_seat_price'),
                When(booking__seat__seat_type='O',
                     then='booking__seat__show_time__ordinary_seat_price'),
                default=Value(0),
                output_field=DecimalField()
            ),
            filter=Q(booking__is_cancelled=False)
        ),
        total_commission=Sum('salespersoncommission__commission_amount')
    ).order_by('-total_sales')
    
    context = {
        'shows': shows,
        'overall_stats': overall_stats,
        'salespersons': salespersons,
    }
    
    return render(request, 'reports/list.html', context)
@login_required
@user_passes_test(manager_check)
def export_reports(request):
    format = request.GET.get('format', 'xlsx')
    
    if format == 'xlsx':
        return export_to_excel()
    elif format == 'pdf':
        return export_to_pdf()
    elif format == 'csv':
        return export_to_csv()
    else:
        return HttpResponse("Invalid format", status=400)

def export_to_excel():
    response = HttpResponse(content_type='application/ms-excel')
    response['Content-Disposition'] = 'attachment; filename="auditorium_reports.xls"'
    
    wb = xlwt.Workbook(encoding='utf-8')
    ws = wb.add_sheet('Reports')
    
    # Sheet header, first row
    row_num = 0
    font_style = xlwt.XFStyle()
    font_style.font.bold = True
    
    columns = ['Show', 'Dates', 'Bookings', 'Cancelled', 'Income', 'Expenses', 'Profit']
    
    for col_num in range(len(columns)):
        ws.write(row_num, col_num, columns[col_num], font_style)
    
    # Sheet body, remaining rows
    font_style = xlwt.XFStyle()
    
    shows = Show.objects.annotate(
        total_bookings=Count('show_dates__show_times__bookings'),
        cancelled_bookings=Count(
            'show_dates__show_times__bookings',
            filter=Q(show_dates__show_times__bookings__is_cancelled=True)
        ),
        total_income=Sum(
            Case(
                When(show_dates__show_times__bookings__seat__seat_type='B', 
                     then=F('show_dates__show_times__bookings__seat__show_time__balcony_seat_price')),
                When(show_dates__show_times__bookings__seat__seat_type='O',
                     then=F('show_dates__show_times__bookings__seat__show_time__ordinary_seat_price')),
                default=Value(0),
                output_field=DecimalField()
            ),
            filter=Q(show_dates__show_times__bookings__is_cancelled=False)
        ),
        total_expenses=Sum('expenses__amount')
    ).order_by('-show_dates__date')
    
    for show in shows:
        row_num += 1
        profit = (show.total_income or 0) - (show.total_expenses or 0)
        
        ws.write(row_num, 0, show.name, font_style)
        ws.write(row_num, 1, show.show_dates.count(), font_style)
        ws.write(row_num, 2, show.total_bookings, font_style)
        ws.write(row_num, 3, show.cancelled_bookings, font_style)
        ws.write(row_num, 4, show.total_income or 0, font_style)
        ws.write(row_num, 5, show.total_expenses or 0, font_style)
        ws.write(row_num, 6, profit, font_style)
    
    wb.save(response)
    return response

def export_to_pdf():
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="auditorium_reports.pdf"'
    
    shows = Show.objects.annotate(
        total_bookings=Count('show_dates__show_times__bookings'),
        cancelled_bookings=Count(
            'show_dates__show_times__bookings',
            filter=Q(show_dates__show_times__bookings__is_cancelled=True)
        ),
        total_income=Sum(
            Case(
                When(show_dates__show_times__bookings__seat__seat_type='B', 
                     then=F('show_dates__show_times__bookings__seat__show_time__balcony_seat_price')),
                When(show_dates__show_times__bookings__seat__seat_type='O',
                     then=F('show_dates__show_times__bookings__seat__show_time__ordinary_seat_price')),
                default=Value(0),
                output_field=DecimalField()
            ),
            filter=Q(show_dates__show_times__bookings__is_cancelled=False)
        ),
        total_expenses=Sum('expenses__amount')
    ).order_by('-show_dates__date')
    
    # Create the PDF object
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    
    # Prepare data
    data = [['Show', 'Dates', 'Bookings', 'Income', 'Expenses', 'Profit']]
    
    for show in shows:
        profit = (show.total_income or 0) - (show.total_expenses or 0)
        data.append([
            show.name,
            str(show.show_dates.count()),
            f"{show.total_bookings} ({show.cancelled_bookings} cancelled)",
            f"Rs. {show.total_income or 0:.2f}",
            f"Rs. {show.total_expenses or 0:.2f}",
            f"Rs. {profit:.2f}"
        ])
    
    # Create the table
    table = Table(data)
    style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ])
    table.setStyle(style)
    
    # Build the PDF
    elements = []
    elements.append(table)
    doc.build(elements)
    
    # Get the value of the BytesIO buffer and write it to the response
    pdf = buffer.getvalue()
    buffer.close()
    response.write(pdf)
    return response

def export_to_csv():
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="auditorium_reports.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Show', 'Dates', 'Bookings', 'Cancelled', 'Income', 'Expenses', 'Profit'])
    
    shows = Show.objects.annotate(
        total_bookings=Count('show_dates__show_times__bookings'),
        cancelled_bookings=Count(
            'show_dates__show_times__bookings',
            filter=Q(show_dates__show_times__bookings__is_cancelled=True)
        ),
        total_income=Sum(
            Case(
                When(show_dates__show_times__bookings__seat__seat_type='B', 
                     then=F('show_dates__show_times__bookings__seat__show_time__balcony_seat_price')),
                When(show_dates__show_times__bookings__seat__seat_type='O',
                     then=F('show_dates__show_times__bookings__seat__show_time__ordinary_seat_price')),
                default=Value(0),
                output_field=DecimalField()
            ),
            filter=Q(show_dates__show_times__bookings__is_cancelled=False)
        ),
        total_expenses=Sum('expenses__amount')
    ).order_by('-show_dates__date')
    
    for show in shows:
        profit = (show.total_income or 0) - (show.total_expenses or 0)
        writer.writerow([
            show.name,
            show.show_dates.count(),
            show.total_bookings,
            show.cancelled_bookings,
            show.total_income or 0,
            show.total_expenses or 0,
            profit
        ])
    
    return response