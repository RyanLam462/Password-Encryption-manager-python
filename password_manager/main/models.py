from django.db import models
from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.db import models

class PasswordEntry(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    website = models.TextField(max_length=256)
    username_or_email = models.TextField(max_length=256)
    encrypted_password = models.TextField(max_length=256)
    note = models.TextField()

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    encryption_key = models.BinaryField()

    def __str__(self):
        return f"{self.website} ({self.user.username})"

def encrypt(plain_text, key):
    return Fernet(key).encrypt(plain_text.encode()).decode()

def decrypt(cipher_text, key):
    return Fernet(key).decrypt(cipher_text.encode()).decode()