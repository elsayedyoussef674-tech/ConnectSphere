from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", views.login, name="login"),
    path("logout/", views.logout, name="logout"),
    path("feed/", views.feed, name="feed"),
    path("groups/", views.groups_list, name="groups_list"),
    path("groups/create/", views.create_group, name="create_group"),
    path("groups/<int:group_id>/", views.group_detail, name="group_detail"),
    path("groups/<int:group_id>/join/", views.join_group, name="join_group"),
    path("groups/<int:group_id>/leave/", views.leave_group, name="leave_group"),
    path("groups/<int:group_id>/post/", views.create_group_post, name="create_group_post"),
    path("groups/<int:group_id>/post/<int:post_id>/edit/", views.edit_group_post, name="edit_group_post"),
    path("groups/<int:group_id>/post/<int:post_id>/delete/", views.delete_group_post, name="delete_group_post"),
    path("find-people/", views.find_people, name="find_people"),
    path("friend-requests/", views.friend_requests, name="friend_requests"),
    path("friends/", views.friends_list, name="friends_list"),
    path(
        "friend-request/<int:user_id>/accept/",
        views.accept_friend_request,
        name="accept_friend_request",
    ),
    path(
        "friend-request/<int:user_id>/decline/",
        views.decline_friend_request,
        name="decline_friend_request",
    ),
    path("people/search/", views.user_search_suggestions, name="user_search_suggestions"),
    path("create-post/", views.create_post, name="create_post"),
    path("post/<int:post_id>/react/", views.toggle_reaction, name="toggle_reaction"),
    path("post/<int:post_id>/comment/", views.create_comment, name="create_comment"),
    path("post/<int:post_id>/edit/", views.edit_post, name="edit_post"),
    path("post/<int:post_id>/delete/", views.delete_post, name="delete_post"),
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
