from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

from .models import Users


# 1)Register
def register(request):

    if request.method == "POST":

        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        errors = {}

        # Username Validation
        if len(username) <= 5:
            errors["username"] = "Username must be more than 5 characters."

        elif Users.objects.filter(username=username).exists():
            errors["username"] = "Username already exists."

        # Email Validation
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = "Please enter a valid email address."

        if "email" not in errors and Users.objects.filter(email=email).exists():
            errors["email"] = "Email already exists."

        # Password Validation
        if len(password) < 8:
            errors["password"] = "Password must be at least 8 characters."

        # Confirm Password
        if password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        # If There Are Errors
        if errors:
            return render(
                request,
                "accounts/register.html",
                {"errors": errors, "username": username, "email": email},
            )

        # Create New User
        Users.objects.create(
            username=username,
            email=email,
            password_hash=make_password(password),
            joined_at=timezone.now(),
        )

        messages.success(request, "Account created successfully. You can now login.")

        return redirect("register")

    return render(request, "accounts/register.html")
