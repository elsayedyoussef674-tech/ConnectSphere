from django.db import models


class Users(models.Model):
    user_id = models.AutoField(primary_key=True)
    username = models.CharField(unique=True, max_length=30)
    email = models.CharField(unique=True, max_length=50)
    password_hash = models.CharField(max_length=255)
    bio = models.CharField(max_length=255, blank=True, null=True)
    photo_path = models.CharField(max_length=255, blank=True, null=True)
    joined_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "users"
