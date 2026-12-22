from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", views.login, name="login"),
    path("logout/", views.logout, name="logout"),
    path("feed/", views.feed, name="feed"),
    path("find-people/", views.find_people, name="find_people"),
    path("people/search/", views.user_search_suggestions, name="user_search_suggestions"),
    path("create-post/", views.create_post, name="create_post"),
    path("post/<int:post_id>/react/", views.toggle_reaction, name="toggle_reaction"),
    path("post/<int:post_id>/comment/", views.create_comment, name="create_comment"),
    path("profile/<int:user_id>/", views.profile, name="profile"),
    path("profile/edit/", views.edit_profile, name="edit_profile"),
    path(
        "friend-request/<int:user_id>/send/",
        views.send_friend_request,
        name="send_friend_request",
    ),
    path(
        "friend-request/<int:user_id>/cancel/",
        views.cancel_friend_request,
        name="cancel_friend_request",
    ),
]
