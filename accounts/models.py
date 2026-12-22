from django.db import models
from django.core.files.storage import default_storage


class Users(models.Model):
    user_id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100)
    username = models.CharField(unique=True, max_length=30)
    email = models.CharField(unique=True, max_length=50)
    password_hash = models.CharField(max_length=255)
    bio = models.CharField(max_length=255, blank=True, null=True)
    photo_path = models.CharField(max_length=255, blank=True, null=True)
    joined_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "users"

    @property
    def photo_url(self):
        if not self.photo_path:
            return ""
        return default_storage.url(self.photo_path)

    def __str__(self):
        return self.username


class Groups(models.Model):
    group_id = models.AutoField(primary_key=True)
    group_name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(
        Users,
        on_delete=models.PROTECT,
        db_column="created_by"
    )
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "groups"

    def __str__(self):
        return self.group_name


class Posts(models.Model):
    post_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        db_column="user_id"
    )
    group = models.ForeignKey(
        Groups,
        on_delete=models.CASCADE,
        db_column="group_id",
        blank=True,
        null=True
    )
    content = models.TextField()
    image_path = models.CharField(max_length=255, blank=True, null=True)
    visibility = models.CharField(
        max_length=20,
        choices=[
            ("Public", "Public"),
            ("Friends Only", "Friends Only"),
        ],
        default="Public"
    )
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "posts"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Post {self.post_id}"


class Comments(models.Model):
    comment_id = models.AutoField(primary_key=True)
    post = models.ForeignKey(
        Posts,
        on_delete=models.CASCADE,
        db_column="post_id"
    )
    user = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        db_column="user_id"
    )
    content = models.TextField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "comments"
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment {self.comment_id}"


class Reactions(models.Model):
    pk = models.CompositePrimaryKey("user", "post")
    user = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        db_column="user_id"
    )
    post = models.ForeignKey(
        Posts,
        on_delete=models.CASCADE,
        db_column="post_id"
    )
    reaction_type = models.CharField(
        max_length=10,
        choices=[
            ("Like", "Like"),
            ("Love", "Love"),
            ("Insightful", "Insightful"),
        ]
    )
    reacted_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "reactions"


class Friendships(models.Model):
    pk = models.CompositePrimaryKey("requester", "receiver")

    requester = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        db_column="requester_id",
        related_name="sent_friend_requests"
    )

    receiver = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        db_column="receiver_id",
        related_name="received_friend_requests"
    )

    status = models.CharField(
        max_length=10,
        choices=[
            ("Pending", "Pending"),
            ("Accepted", "Accepted"),
            ("Declined", "Declined"),
        ]
    )

    requested_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "friendships"

    def __str__(self):
        return f"{self.requester.username} -> {self.receiver.username} ({self.status})"

class PostImages(models.Model):
    image_id = models.AutoField(primary_key=True)
    post = models.ForeignKey(
        Posts,
        on_delete=models.CASCADE,
        db_column="post_id",
        related_name="post_images",
    )
    image_path = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "post_images"
        ordering = ["image_id"]

    @property
    def image_url(self):
        if not self.image_path:
            return ""
        if self.image_path.startswith(("http://", "https://")):
            return self.image_path
        return default_storage.url(self.image_path)

    def __str__(self):
        return f"Image {self.image_id} for Post {self.post_id}"


class GroupMembers(models.Model):
    pk = models.CompositePrimaryKey("group", "user")
    group = models.ForeignKey(Groups, on_delete=models.CASCADE, db_column="group_id", related_name="memberships")
    user = models.ForeignKey(Users, on_delete=models.CASCADE, db_column="user_id", related_name="group_memberships")
    role = models.CharField(max_length=10, choices=[("Admin", "Admin"), ("Member", "Member")], default="Member")
    joined_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "group_members"
