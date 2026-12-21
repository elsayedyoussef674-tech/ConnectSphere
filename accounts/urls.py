from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", views.login, name="login"),
    path("logout/", views.logout, name="logout"),
    path("feed/", views.feed, name="feed"),
    path("create-post/", views.create_post, name="create_post"),
]
