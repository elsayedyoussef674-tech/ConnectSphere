from functools import wraps
from django.shortcuts import redirect
from .models import Users


def login_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        user_id = request.session.get("user_id")

        if not user_id:
            return redirect("login")

        try:
            user = Users.objects.get(user_id=user_id)
        except Users.DoesNotExist:
            request.session.flush()
            return redirect("login")

        request.current_user = user

        return view_func(request, *args, **kwargs)

    return wrapper
