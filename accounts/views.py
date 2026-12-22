from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib import messages
from django.contrib.auth.hashers import make_password, check_password
from django.utils import timezone
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db.models import Q, Count, OuterRef, Subquery, IntegerField, Value, Prefetch
from django.db.models.functions import Coalesce
from django.views.decorators.http import require_POST
from django.core.files.storage import default_storage
from PIL import Image, UnidentifiedImageError

from .models import Users, Posts, PostImages, Comments, Reactions, Friendships, Groups, GroupMembers
from .decorators import login_required


# 1) Register
def register(request):

    if request.method == "POST":

        full_name = request.POST.get("full_name", "").strip()
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        errors = {}

        # Full Name Validation
        if not full_name:
            errors["full_name"] = "Full name is required."
        elif len(full_name) > 100:
            errors["full_name"] = "Full name cannot exceed 100 characters."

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
                {
                    "errors": errors,
                    "full_name": full_name,
                    "username": username,
                    "email": email,
                },
            )

        # Create New User
        Users.objects.create(
            full_name=full_name,
            username=username,
            email=email,
            password_hash=make_password(password),
            joined_at=timezone.now(),
        )

        messages.success(request, "Account created successfully. You can now login.")

        return redirect("login")

    return render(request, "accounts/register.html")


# 2) Login
def login(request):

    if request.method == "POST":

        identifier = request.POST.get("identifier", "").strip()
        password = request.POST.get("password", "")

        # Find user by username or email
        user = Users.objects.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier)
        ).first()

        # Check user credentials
        if user and check_password(password, user.password_hash):

            # Start user session
            request.session.flush()
            request.session["user_id"] = user.user_id

            messages.success(request, f"Welcome back, {user.full_name}.")

            return redirect("feed")

        return render(
            request,
            "accounts/login.html",
            {
                "error": "Invalid username/email or password.",
                "identifier": identifier,
            },
        )

    return render(request, "accounts/login.html")


# 3) Logout
@require_POST
def logout(request):

    # Clear user session
    request.session.flush()

    messages.success(request, "You have logged out successfully.")

    return redirect("login")


# 4) Feed
@login_required
def feed(request):

    current_user = request.current_user

    # Count reactions for each post
    reaction_count_query = (
        Reactions.objects.filter(post_id=OuterRef("pk"))
        .order_by()
        .values("post_id")
        .annotate(total=Count("*"))
        .values("total")[:1]
    )
    like_count_query = (
        Reactions.objects.filter(post_id=OuterRef("pk"), reaction_type="Like")
        .order_by()
        .values("post_id")
        .annotate(total=Count("*"))
        .values("total")[:1]
    )

    love_count_query = (
        Reactions.objects.filter(post_id=OuterRef("pk"), reaction_type="Love")
        .order_by()
        .values("post_id")
        .annotate(total=Count("*"))
        .values("total")[:1]
    )

    insightful_count_query = (
        Reactions.objects.filter(post_id=OuterRef("pk"), reaction_type="Insightful")
        .order_by()
        .values("post_id")
        .annotate(total=Count("*"))
        .values("total")[:1]
    )

    # Count comments for each post
    comment_count_query = (
        Comments.objects.filter(post_id=OuterRef("pk"))
        .order_by()
        .values("post_id")
        .annotate(total=Count("*"))
        .values("total")[:1]
    )

    # Get the current user's reaction for each post
    my_reaction_query = Reactions.objects.filter(
        post_id=OuterRef("pk"), user_id=current_user.user_id
    ).values("reaction_type")[:1]

    accepted_rows = Friendships.objects.filter(
        Q(requester_id=current_user.user_id) | Q(receiver_id=current_user.user_id),
        status="Accepted",
    ).values_list("requester_id", "receiver_id")
    friend_ids = set()
    for requester_id, receiver_id in accepted_rows:
        friend_ids.add(receiver_id if requester_id == current_user.user_id else requester_id)
    member_group_ids = GroupMembers.objects.filter(user_id=current_user.user_id).values_list("group_id", flat=True)
    visible_posts = (
        Q(group__isnull=True) & (
            Q(visibility="Public") | Q(user_id=current_user.user_id)
            | Q(visibility="Friends Only", user_id__in=friend_ids)
        )
    ) | Q(group_id__in=member_group_ids)

    posts = (
        Posts.objects.filter(visible_posts)
        .select_related("user", "group")
        .prefetch_related(
            Prefetch(
                "comments_set",
                queryset=Comments.objects.select_related("user").order_by("created_at"),
                to_attr="feed_comments",
            ),
            Prefetch(
                "post_images",
                queryset=PostImages.objects.order_by("image_id"),
                to_attr="post_images_list",
            ),
        )
        .annotate(
            reaction_count=Coalesce(
                Subquery(reaction_count_query, output_field=IntegerField()),
                Value(0),
            ),
            like_count=Coalesce(
                Subquery(like_count_query, output_field=IntegerField()),
                Value(0),
            ),
            love_count=Coalesce(
                Subquery(love_count_query, output_field=IntegerField()),
                Value(0),
            ),
            insightful_count=Coalesce(
                Subquery(insightful_count_query, output_field=IntegerField()),
                Value(0),
            ),
            comment_count=Coalesce(
                Subquery(comment_count_query, output_field=IntegerField()),
                Value(0),
            ),
            my_reaction=Subquery(my_reaction_query),
        )
        .order_by("-created_at")
    )

    context = {
        "current_user": current_user,
        "posts": posts,
    }

    return render(request, "accounts/feed.html", context)


@login_required
def create_post(request):
    if request.method == "POST":
        content = request.POST.get("content", "").strip()
        visibility = request.POST.get("visibility", "Public")
        uploaded_images = request.FILES.getlist("images")
        error = None

        if not content and not uploaded_images:
            error = "Write something or choose at least one image."
        elif len(uploaded_images) > 10:
            error = "You can upload up to 10 images per post."

        valid_images = []
        if not error:
            for uploaded_image in uploaded_images:
                if uploaded_image.size > 5 * 1024 * 1024:
                    error = "Each image must be 5 MB or smaller."
                    break
                try:
                    image = Image.open(uploaded_image)
                    image_format = image.format
                    image.verify()
                    if image_format not in ["JPEG", "PNG", "WEBP"]:
                        error = "Only JPG, PNG, and WEBP images are supported."
                        break
                    extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image_format]
                    valid_images.append((uploaded_image, extension))
                    uploaded_image.seek(0)
                except (UnidentifiedImageError, OSError, ValueError):
                    error = "One of the selected files is not a valid image."
                    break

        if error:
            return render(
                request,
                "accounts/create_post.html",
                {"content": content, "visibility": visibility, "error": error},
            )

        if visibility not in ["Public", "Friends Only"]:
            visibility = "Public"

        post = Posts.objects.create(
            user_id=request.current_user.user_id,
            content=content,
            visibility=visibility,
            created_at=timezone.now(),
        )

        for index, (uploaded_image, extension) in enumerate(valid_images, start=1):
            saved_path = default_storage.save(
                f"post_images/user_{request.current_user.user_id}/post_{post.post_id}_{index}.{extension}",
                uploaded_image,
            )
            PostImages.objects.create(
                post_id=post.post_id,
                image_path=saved_path,
                uploaded_at=timezone.now(),
            )

        messages.success(request, "Your post has been published.")
        return redirect("feed")

    return render(
        request,
        "accounts/create_post.html",
        {"content": "", "visibility": "Public", "error": None},
    )


@login_required
def edit_post(request, post_id):
    current_user = request.current_user
    post = get_object_or_404(
        Posts,
        post_id=post_id,
        user_id=current_user.user_id,
    )
    existing_images = list(
        PostImages.objects.filter(post_id=post.post_id).order_by("image_id")
    )

    if request.method == "POST":
        content_text = request.POST.get("content", "").strip()
        visibility = request.POST.get("visibility", "Public")
        delete_image_ids = request.POST.getlist("delete_images")
        remove_legacy_image = request.POST.get("remove_legacy_image") == "1"
        uploaded_images = request.FILES.getlist("images")
        error = None

        images_to_delete = [
            image for image in existing_images
            if str(image.image_id) in delete_image_ids
        ]
        remaining_image_count = len(existing_images) - len(images_to_delete)
        legacy_image_remains = bool(post.image_path) and not remove_legacy_image

        if remaining_image_count + int(legacy_image_remains) + len(uploaded_images) > 10:
            error = "A post can contain up to 10 images in total."

        if not content_text and remaining_image_count == 0 and not legacy_image_remains and not uploaded_images:
            error = "A post must contain text or at least one image."

        valid_images = []
        if not error:
            for uploaded_image in uploaded_images:
                if uploaded_image.size > 5 * 1024 * 1024:
                    error = "Each image must be 5 MB or smaller."
                    break
                try:
                    image = Image.open(uploaded_image)
                    image_format = image.format
                    image.verify()
                    if image_format not in ["JPEG", "PNG", "WEBP"]:
                        error = "Only JPG, PNG, and WEBP images are supported."
                        break
                    extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image_format]
                    valid_images.append((uploaded_image, extension))
                    uploaded_image.seek(0)
                except (UnidentifiedImageError, OSError, ValueError):
                    error = "One of the selected files is not a valid image."
                    break

        if error:
            return render(
                request,
                "accounts/edit_post.html",
                {
                    "current_user": current_user,
                    "post": post,
                    "existing_images": existing_images,
                    "error": error,
                },
            )

        if visibility not in ["Public", "Friends Only"]:
            visibility = "Public"

        post.content = content_text
        post.visibility = visibility

        old_legacy_path = post.image_path if remove_legacy_image else None
        if remove_legacy_image:
            post.image_path = None
        post.save(update_fields=["content", "visibility", "image_path"])

        for post_image in images_to_delete:
            image_path = post_image.image_path
            post_image.delete()
            if image_path and not image_path.startswith(("http://", "https://")):
                if default_storage.exists(image_path):
                    default_storage.delete(image_path)

        if old_legacy_path and not old_legacy_path.startswith(("http://", "https://")):
            if default_storage.exists(old_legacy_path):
                default_storage.delete(old_legacy_path)

        for uploaded_image, extension in valid_images:
            saved_path = default_storage.save(
                f"post_images/user_{current_user.user_id}/post_{post.post_id}_{timezone.now().timestamp()}.{extension}",
                uploaded_image,
            )
            PostImages.objects.create(
                post_id=post.post_id,
                image_path=saved_path,
                uploaded_at=timezone.now(),
            )

        messages.success(request, "Your post has been updated.")

        if request.POST.get("next") == "profile":
            return redirect("profile", user_id=current_user.user_id)

        return redirect("feed")

    return render(
        request,
        "accounts/edit_post.html",
        {
            "current_user": current_user,
            "post": post,
            "existing_images": existing_images,
            "error": None,
        },
    )

@login_required
@require_POST
def delete_post(request, post_id):
    current_user = request.current_user

    post = get_object_or_404(
        Posts,
        post_id=post_id,
        user_id=current_user.user_id,
    )

    image_paths = list(
        PostImages.objects.filter(post_id=post.post_id).values_list("image_path", flat=True)
    )
    if post.image_path:
        image_paths.append(post.image_path)

    post.delete()

    for image_path in image_paths:
        if image_path and not image_path.startswith(("http://", "https://")):
            if default_storage.exists(image_path):
                default_storage.delete(image_path)

    messages.success(request, "Your post has been deleted.")

    if request.POST.get("next") == "profile":
        return redirect("profile", user_id=current_user.user_id)

    return redirect("feed")


@login_required
@require_POST
def toggle_reaction(request, post_id):

    current_user = request.current_user
    reaction_type = request.POST.get("reaction_type", "Like")

    allowed_reactions = ["Like", "Love", "Insightful"]

    if reaction_type not in allowed_reactions:
        return redirect("feed")

    post = Posts.objects.filter(post_id=post_id).first()

    if not post or not can_view_post(current_user, post):
        messages.error(request, "You do not have permission to interact with this post.")
        return redirect("feed")

    existing_reaction = Reactions.objects.filter(
        user_id=current_user.user_id, post_id=post_id
    ).first()

    if existing_reaction:

        if existing_reaction.reaction_type == reaction_type:
            existing_reaction.delete()

        else:
            existing_reaction.reaction_type = reaction_type
            existing_reaction.reacted_at = timezone.now()

            existing_reaction.save(update_fields=["reaction_type", "reacted_at"])

    else:

        Reactions.objects.create(
            user_id=current_user.user_id,
            post_id=post_id,
            reaction_type=reaction_type,
            reacted_at=timezone.now(),
        )

    return redirect("feed")


@login_required
@require_POST
def create_comment(request, post_id):

    current_user = request.current_user
    content = request.POST.get("content", "").strip()

    post = Posts.objects.filter(post_id=post_id).first()

    if not post or not can_view_post(current_user, post):
        messages.error(request, "You do not have permission to comment on this post.")
        return redirect("feed")

    if not content:
        return redirect("feed")

    Comments.objects.create(
        post_id=post_id,
        user_id=current_user.user_id,
        content=content,
        created_at=timezone.now(),
    )

    return redirect("feed")


# 7) User Profile
@login_required
def profile(request, user_id):

    current_user = request.current_user

    profile_user = get_object_or_404(Users, user_id=user_id)

    is_own_profile = current_user.user_id == profile_user.user_id

    posts = Posts.objects.filter(user_id=profile_user.user_id)

    if not is_own_profile:
        is_friend = Friendships.objects.filter(
            Q(requester_id=current_user.user_id, receiver_id=profile_user.user_id)
            | Q(requester_id=profile_user.user_id, receiver_id=current_user.user_id),
            status="Accepted",
        ).exists()
        posts = posts.filter(
            Q(group__isnull=True, visibility="Public")
            | (Q(group__isnull=True, visibility="Friends Only") if is_friend else Q(pk__in=[]))
        )

    posts = posts.prefetch_related(
        Prefetch(
            "post_images",
            queryset=PostImages.objects.order_by("image_id"),
            to_attr="post_images_list",
        )
    ).order_by("-created_at")

    # Default friendship state
    friendship_status = "None"

    if not is_own_profile:

        friendship = Friendships.objects.filter(
            Q(requester_id=current_user.user_id, receiver_id=profile_user.user_id)
            | Q(requester_id=profile_user.user_id, receiver_id=current_user.user_id),
            status__in=["Pending", "Accepted"],
        ).first()

        if friendship:

            if friendship.status == "Accepted":
                friendship_status = "Friends"

            elif friendship.requester_id == current_user.user_id:
                friendship_status = "Sent"

            else:
                friendship_status = "Received"

    context = {
        "current_user": current_user,
        "profile_user": profile_user,
        "profile_photo_url": (
            default_storage.url(profile_user.photo_path)
            if profile_user.photo_path else None
        ),
        "posts": posts,
        "is_own_profile": is_own_profile,
        "post_count": posts.count(),
        "friendship_status": friendship_status,
    }

    return render(request, "accounts/profile.html", context)


@login_required
def edit_profile(request):

    current_user = request.current_user
    error = None

    if request.method == "POST":

        if request.POST.get("delete_photo") == "1":
            old_photo_path = current_user.photo_path

            if old_photo_path:
                current_user.photo_path = None
                current_user.save(update_fields=["photo_path"])

                if old_photo_path.startswith(
                    f"profile_photos/user_{current_user.user_id}/"
                ) and default_storage.exists(old_photo_path):
                    default_storage.delete(old_photo_path)

                messages.success(request, "Profile photo deleted successfully.")
            else:
                messages.info(request, "You do not have a profile photo to delete.")

            return redirect("edit_profile")

        full_name = request.POST.get("full_name", "").strip()
        username = request.POST.get("username", "").strip()
        bio = request.POST.get("bio", "").strip()
        profile_photo = request.FILES.get("profile_photo")

        if not full_name:
            error = "Full name is required."

        elif len(full_name) > 100:
            error = "Full name cannot exceed 100 characters."

        elif len(username) <= 5:
            error = "Username must be more than 5 characters."

        elif (
            Users.objects.filter(username=username)
            .exclude(user_id=current_user.user_id)
            .exists()
        ):
            error = "This username is already taken."

        elif profile_photo and profile_photo.size > 5 * 1024 * 1024:
            error = "Profile photo must be 5 MB or smaller."

        elif profile_photo:
            try:
                image = Image.open(profile_photo)
                image_format = image.format
                image.verify()
                if image_format not in ["JPEG", "PNG", "WEBP"]:
                    error = "Please upload a JPG, PNG, or WEBP image."
            except (UnidentifiedImageError, OSError, ValueError):
                error = "The selected file is not a valid image."

        if not error:
            current_user.full_name = full_name
            current_user.username = username
            current_user.bio = bio if bio else None

            update_fields = ["full_name", "username", "bio"]

            if profile_photo:
                profile_photo.seek(0)
                old_photo_path = current_user.photo_path
                safe_extension = {
                    "JPEG": "jpg",
                    "PNG": "png",
                    "WEBP": "webp",
                }[image_format]
                saved_path = default_storage.save(
                    f"profile_photos/user_{current_user.user_id}/profile.{safe_extension}",
                    profile_photo,
                )
                current_user.photo_path = saved_path
                update_fields.append("photo_path")

                if old_photo_path and old_photo_path.startswith(
                    f"profile_photos/user_{current_user.user_id}/"
                ):
                    default_storage.delete(old_photo_path)

            current_user.save(update_fields=update_fields)

            messages.success(request, "Profile updated successfully!")
            return redirect("profile", user_id=current_user.user_id)

    context = {
        "current_user": current_user,
        "error": error,
        "profile_photo_url": (
            default_storage.url(current_user.photo_path)
            if current_user.photo_path else None
        ),
    }

    return render(request, "accounts/edit_profile.html", context)


@login_required
@require_POST
def send_friend_request(request, user_id):

    current_user = request.current_user

    # Get the receiver
    receiver = get_object_or_404(Users, user_id=user_id)

    # Prevent sending request to yourself
    if current_user.user_id == receiver.user_id:
        messages.error(request, "You cannot send a friend request to yourself.")

        return redirect("profile", user_id=user_id)

    # Check if an active friendship already exists
    existing_active = Friendships.objects.filter(
        Q(requester_id=current_user.user_id, receiver_id=receiver.user_id)
        | Q(requester_id=receiver.user_id, receiver_id=current_user.user_id),
        status__in=["Pending", "Accepted"],
    ).exists()

    if existing_active:

        messages.info(request, "A friend request or friendship already exists.")

        return redirect("profile", user_id=user_id)

    # Check if the same request was declined before
    previous_request = Friendships.objects.filter(
        requester_id=current_user.user_id, receiver_id=receiver.user_id
    ).first()

    if previous_request:

        previous_request.status = "Pending"
        previous_request.requested_at = timezone.now()

        previous_request.save(update_fields=["status", "requested_at"])

    else:

        # Create a new friend request
        Friendships.objects.create(
            requester_id=current_user.user_id,
            receiver_id=receiver.user_id,
            status="Pending",
            requested_at=timezone.now(),
        )

    messages.success(request, f"Friend request sent to {receiver.full_name}.")

    return redirect("profile", user_id=user_id)

@login_required
@require_POST
def cancel_friend_request(request, user_id):

    current_user = request.current_user

    receiver = get_object_or_404(
        Users,
        user_id=user_id
    )

    friendship = Friendships.objects.filter(
        requester_id=current_user.user_id,
        receiver_id=receiver.user_id,
        status="Pending"
    ).first()

    if friendship:

        friendship.delete()

        messages.success(
            request,
            f"Friend request to {receiver.full_name} cancelled."
        )

    else:

        messages.error(
            request,
            "No pending friend request found."
        )

    return redirect("profile", user_id=user_id)


# Find People
@login_required
def find_people(request):
    return render(
        request,
        "accounts/find_people.html",
        {"current_user": request.current_user},
    )


@login_required
def user_search_suggestions(request):
    query = request.GET.get("q", "").strip()

    if not query:
        return JsonResponse({"results": []})

    users = (
        Users.objects.filter(
            Q(full_name__icontains=query) | Q(username__icontains=query)
        )
        .exclude(user_id=request.current_user.user_id)
        .order_by("full_name", "username")[:10]
    )

    results = [
        {
            "user_id": user.user_id,
            "full_name": user.full_name,
            "username": user.username,
            "photo_path": user.photo_url,
            "profile_url": f"/profile/{user.user_id}/",
        }
        for user in users
    ]

    return JsonResponse({"results": results})



# Friend Requests
@login_required
def friend_requests(request):
    current_user = request.current_user

    received_requests = (
        Friendships.objects.filter(
            receiver_id=current_user.user_id,
            status="Pending",
        )
        .select_related("requester")
        .order_by("-requested_at")
    )

    sent_requests = (
        Friendships.objects.filter(
            requester_id=current_user.user_id,
            status="Pending",
        )
        .select_related("receiver")
        .order_by("-requested_at")
    )

    return render(
        request,
        "accounts/friend_requests.html",
        {
            "current_user": current_user,
            "received_requests": received_requests,
            "sent_requests": sent_requests,
        },
    )


@login_required
@require_POST
def accept_friend_request(request, user_id):
    current_user = request.current_user

    friendship = Friendships.objects.filter(
        requester_id=user_id,
        receiver_id=current_user.user_id,
        status="Pending",
    ).first()

    if friendship:
        friendship.status = "Accepted"
        friendship.save(update_fields=["status"])
        messages.success(request, "Friend request accepted.")
    else:
        messages.error(request, "This friend request is no longer available.")

    return redirect("friend_requests")


@login_required
@require_POST
def decline_friend_request(request, user_id):
    current_user = request.current_user

    friendship = Friendships.objects.filter(
        requester_id=user_id,
        receiver_id=current_user.user_id,
        status="Pending",
    ).first()

    if friendship:
        friendship.status = "Declined"
        friendship.save(update_fields=["status"])
        messages.success(request, "Friend request declined.")
    else:
        messages.error(request, "This friend request is no longer available.")

    return redirect("friend_requests")


@login_required
def friends_list(request):
    current_user = request.current_user

    friendships = (
        Friendships.objects.filter(
            Q(requester_id=current_user.user_id)
            | Q(receiver_id=current_user.user_id),
            status="Accepted",
        )
        .select_related("requester", "receiver")
        .order_by("-requested_at")
    )

    friends = []
    for friendship in friendships:
        friend_user = (
            friendship.receiver
            if friendship.requester_id == current_user.user_id
            else friendship.requester
        )
        friends.append(friend_user)

    return render(
        request,
        "accounts/friends_list.html",
        {
            "current_user": current_user,
            "friends": friends,
        },
    )


def can_view_post(user, post):
    if post.group_id:
        return GroupMembers.objects.filter(group_id=post.group_id, user_id=user.user_id).exists()
    if post.user_id == user.user_id:
        return True
    if post.visibility == "Public":
        return True
    return Friendships.objects.filter(
        Q(requester_id=user.user_id, receiver_id=post.user_id)
        | Q(requester_id=post.user_id, receiver_id=user.user_id),
        status="Accepted",
    ).exists()


@login_required
def groups_list(request):
    groups = Groups.objects.select_related("created_by").annotate(member_count=Count("memberships")).order_by("-created_at")
    joined_group_ids = set(GroupMembers.objects.filter(user_id=request.current_user.user_id).values_list("group_id", flat=True))
    return render(request, "accounts/groups.html", {"current_user": request.current_user, "groups": groups, "joined_group_ids": joined_group_ids})


@login_required
def create_group(request):
    error = None
    group_name = ""
    description = ""
    if request.method == "POST":
        group_name = request.POST.get("group_name", "").strip()
        description = request.POST.get("description", "").strip()
        if not group_name:
            error = "Group name is required."
        elif len(group_name) > 100:
            error = "Group name cannot exceed 100 characters."
        else:
            group = Groups.objects.create(group_name=group_name, description=description or None, created_by_id=request.current_user.user_id, created_at=timezone.now())
            GroupMembers.objects.create(group_id=group.group_id, user_id=request.current_user.user_id, role="Admin", joined_at=timezone.now())
            messages.success(request, "Your group has been created.")
            return redirect("group_detail", group_id=group.group_id)
    return render(request, "accounts/create_group.html", {"current_user": request.current_user, "error": error, "group_name": group_name, "description": description})


@login_required
def group_detail(request, group_id):
    group = get_object_or_404(Groups.objects.select_related("created_by"), group_id=group_id)
    membership = GroupMembers.objects.filter(group_id=group_id, user_id=request.current_user.user_id).first()
    if not membership:
        return render(request, "accounts/group_detail.html", {"current_user": request.current_user, "group": group, "membership": None, "error": "Join this group to view its members and posts."})
    members = GroupMembers.objects.filter(group_id=group_id).select_related("user").order_by("joined_at")
    posts = Posts.objects.filter(group_id=group_id).select_related("user").prefetch_related(Prefetch("post_images", queryset=PostImages.objects.order_by("image_id"), to_attr="post_images_list")).order_by("-created_at")
    return render(request, "accounts/group_detail.html", {"current_user": request.current_user, "group": group, "membership": membership, "members": members, "posts": posts, "error": None})


@login_required
@require_POST
def join_group(request, group_id):
    get_object_or_404(Groups, group_id=group_id)
    _, created = GroupMembers.objects.get_or_create(group_id=group_id, user_id=request.current_user.user_id, defaults={"role": "Member", "joined_at": timezone.now()})
    messages.success(request, "You joined the group." if created else "You are already a member.")
    return redirect("group_detail", group_id=group_id)


@login_required
@require_POST
def leave_group(request, group_id):
    membership = get_object_or_404(GroupMembers, group_id=group_id, user_id=request.current_user.user_id)
    if membership.role == "Admin" and GroupMembers.objects.filter(group_id=group_id, role="Admin").count() == 1:
        messages.error(request, "The only group admin cannot leave.")
        return redirect("group_detail", group_id=group_id)
    membership.delete()
    messages.success(request, "You left the group.")
    return redirect("groups_list")


def validate_group_uploads(uploaded_images, current_count=0):
    if current_count + len(uploaded_images) > 10:
        return [], "A group post can contain up to 10 images in total."

    valid_images = []
    for uploaded_image in uploaded_images:
        if uploaded_image.size > 5 * 1024 * 1024:
            return [], "Each image must be 5 MB or smaller."
        try:
            image = Image.open(uploaded_image)
            image_format = image.format
            image.verify()
            if image_format not in ["JPEG", "PNG", "WEBP"]:
                return [], "Only JPG, PNG, and WEBP images are supported."
            extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image_format]
            valid_images.append((uploaded_image, extension))
            uploaded_image.seek(0)
        except (UnidentifiedImageError, OSError, ValueError):
            return [], "One of the selected files is not a valid image."
    return valid_images, None


def save_group_post_images(post, user_id, valid_images):
    for index, (uploaded_image, extension) in enumerate(valid_images, start=1):
        saved_path = default_storage.save(
            f"group_post_images/group_{post.group_id}/user_{user_id}/post_{post.post_id}_{timezone.now().timestamp()}_{index}.{extension}",
            uploaded_image,
        )
        PostImages.objects.create(
            post_id=post.post_id,
            image_path=saved_path,
            uploaded_at=timezone.now(),
        )


@login_required
@require_POST
def create_group_post(request, group_id):
    get_object_or_404(Groups, group_id=group_id)
    if not GroupMembers.objects.filter(group_id=group_id, user_id=request.current_user.user_id).exists():
        messages.error(request, "Join the group before publishing a post.")
        return redirect("groups_list")

    content = request.POST.get("content", "").strip()
    uploaded_images = request.FILES.getlist("images")
    valid_images, error = validate_group_uploads(uploaded_images)

    if not error and not content and not uploaded_images:
        error = "Write something or choose at least one image."

    if error:
        messages.error(request, error)
        return redirect("group_detail", group_id=group_id)

    post = Posts.objects.create(
        user_id=request.current_user.user_id,
        group_id=group_id,
        content=content,
        visibility="Public",
        created_at=timezone.now(),
    )
    save_group_post_images(post, request.current_user.user_id, valid_images)
    messages.success(request, "Your group post has been published.")
    return redirect("group_detail", group_id=group_id)


@login_required
def edit_group_post(request, group_id, post_id):
    group = get_object_or_404(Groups, group_id=group_id)
    post = get_object_or_404(
        Posts,
        post_id=post_id,
        group_id=group_id,
        user_id=request.current_user.user_id,
    )
    if not GroupMembers.objects.filter(group_id=group_id, user_id=request.current_user.user_id).exists():
        messages.error(request, "You must be a group member to edit this post.")
        return redirect("groups_list")

    existing_images = list(PostImages.objects.filter(post_id=post_id).order_by("image_id"))
    error = None

    if request.method == "POST":
        content = request.POST.get("content", "").strip()
        delete_ids = set(request.POST.getlist("delete_images"))
        images_to_delete = [img for img in existing_images if str(img.image_id) in delete_ids]
        remaining_count = len(existing_images) - len(images_to_delete)
        uploaded_images = request.FILES.getlist("images")
        valid_images, error = validate_group_uploads(uploaded_images, remaining_count)

        if not error and not content and remaining_count == 0 and not uploaded_images:
            error = "A group post must contain text or at least one image."

        if not error:
            post.content = content
            post.save(update_fields=["content"])

            for post_image in images_to_delete:
                image_path = post_image.image_path
                post_image.delete()
                if image_path and not image_path.startswith(("http://", "https://")) and default_storage.exists(image_path):
                    default_storage.delete(image_path)

            save_group_post_images(post, request.current_user.user_id, valid_images)
            messages.success(request, "Your group post has been updated.")
            return redirect("group_detail", group_id=group_id)

    return render(request, "accounts/edit_group_post.html", {
        "current_user": request.current_user,
        "group": group,
        "post": post,
        "existing_images": existing_images,
        "error": error,
    })


@login_required
@require_POST
def delete_group_post(request, group_id, post_id):
    post = get_object_or_404(
        Posts,
        post_id=post_id,
        group_id=group_id,
        user_id=request.current_user.user_id,
    )
    if not GroupMembers.objects.filter(group_id=group_id, user_id=request.current_user.user_id).exists():
        messages.error(request, "You must be a group member to delete this post.")
        return redirect("groups_list")

    image_paths = list(PostImages.objects.filter(post_id=post_id).values_list("image_path", flat=True))
    if post.image_path:
        image_paths.append(post.image_path)
    post.delete()

    for image_path in image_paths:
        if image_path and not image_path.startswith(("http://", "https://")) and default_storage.exists(image_path):
            default_storage.delete(image_path)

    messages.success(request, "Your group post has been deleted.")
    return redirect("group_detail", group_id=group_id)
