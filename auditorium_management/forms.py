from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError
from .models import *

class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=15, required=False)
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'autocomplete': 'new-password',
            'id': 'id_password1'
        }),
        help_text="""
        <ul class="password-requirements">
            <li>At least 8 characters</li>
            <li>Not too common</li>
            <li>Not entirely numeric</li>
        </ul>
        """
    )
    password2 = forms.CharField(
        label="Password confirmation",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'autocomplete': 'new-password',
            'id': 'id_password2'
        }),
        help_text="Enter the same password as before, for verification."
    )
    is_manager = forms.BooleanField(required=False, label='Register as Manager')
    is_salesperson = forms.BooleanField(required=False, label='Register as Salesperson')
    is_accounts_clerk = forms.BooleanField(required=False, label='Register as Accounts Clerk')

    class Meta:
        model = User
        fields = ('username', 'email', 'phone', 'password1', 'password2', 
                 'is_manager', 'is_salesperson', 'is_accounts_clerk')
        
    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username=username).exists():
            raise ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError("This email is already registered.")
        return email

    def clean_password1(self):
        password1 = self.cleaned_data.get('password1')
        if len(password1) < 8:
            raise ValidationError("Password must be at least 8 characters long.")
        if password1.isdigit():
            raise ValidationError("Password cannot be entirely numeric.")
        return password1


    def clean(self):
        cleaned_data = super().clean()
        is_manager = cleaned_data.get('is_manager')
        is_salesperson = cleaned_data.get('is_salesperson')
        is_accounts_clerk = cleaned_data.get('is_accounts_clerk')
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')

        if password1 and password2 and password1 != password2:
            self.add_error('password2', "Passwords don't match")

        # Ensure user selects exactly one role
        selected_roles = [role for role in [is_manager, is_salesperson, is_accounts_clerk] if role]
        if len(selected_roles) != 1:
            raise ValidationError('Please select exactly one role')
        
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.phone = self.cleaned_data['phone']
        
        # Set role based on checkbox selection
        if self.cleaned_data['is_manager']:
            user.is_manager = True
        elif self.cleaned_data['is_salesperson']:
            user.is_salesperson = True
        elif self.cleaned_data['is_accounts_clerk']:
            user.is_accounts_clerk = True
        
        if commit:
            user.save()
        return user

class UserLoginForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'placeholder': 'Username'
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'form-control',
        'placeholder': 'Password'
    }))

    error_messages = {
        'invalid_login': "Invalid username or password",
        'inactive': "This account is inactive.",
    }

class ShowForm(forms.ModelForm):
    class Meta:
        model = Show
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class ShowDateForm(forms.ModelForm):
    class Meta:
        model = ShowDate
        fields = ['date', 'num_shows']
        widgets = {
            'date': forms.DateInput(attrs={
                'class': 'form-control',
                'placeholder': 'YYYY-MM-DD',
                'id': 'id_date'
            }),
            'num_shows': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1
            }),
        }

class ShowTimeForm(forms.ModelForm):
    class Meta:
        model = ShowTime
        fields = ['time', 'balcony_seats_available', 'ordinary_seats_available', 
                 'balcony_seat_price', 'ordinary_seat_price']
        widgets = {
            'time': forms.TimeInput(attrs={
                'class': 'form-control',
                'placeholder': 'HH:MM',
                'id': 'id_time'
            }),
            'balcony_seats_available': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1
            }),
            'ordinary_seats_available': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1
            }),
            'balcony_seat_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'step': 0.01
            }),
            'ordinary_seat_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'step': 0.01
            }),
        }

class BookingForm(forms.ModelForm):
    def __init__(self, show_time, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['seat'].queryset = Seat.objects.filter(
            show_time=show_time,
            is_booked=False,
            is_complimentary=False
        )
    
    class Meta:
        model = Booking
        fields = ['seat', 'customer_name', 'customer_email', 'customer_phone']
        widgets = {
            'seat': forms.Select(attrs={'class': 'form-control'}),
            'customer_name': forms.TextInput(attrs={'class': 'form-control'}),
            'customer_email': forms.EmailInput(attrs={'class': 'form-control'}),
            'customer_phone': forms.TextInput(attrs={'class': 'form-control'}),
        }

class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ['expense_type', 'amount', 'description', 'date']
        widgets = {
            'expense_type': forms.Select(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }