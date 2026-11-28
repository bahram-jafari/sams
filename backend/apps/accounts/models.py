from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError('E-mail is required.')
        user = self.model(email=email.strip().lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN'
        TEACHER = 'TEACHER'
        STUDENT = 'STUDENT'

    email = models.EmailField(max_length=254, unique=True)
    password = models.CharField(max_length=255, db_column='password_hash')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True, default='')
    role = models.CharField(max_length=10, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    must_change_password = models.BooleanField(default=True)
    failed_login_count = models.SmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    email_notifications = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(role__in=['ADMIN', 'TEACHER', 'STUDENT']), name='ck_user_role')]

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()


class Student(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.PROTECT, related_name='student')
    student_number = models.CharField(max_length=20, unique=True)
    program = models.CharField(max_length=100)
    admission_year = models.SmallIntegerField()

    def __str__(self):
        return f'{self.student_number} {self.user.full_name}'


class Teacher(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.PROTECT, related_name='teacher')
    employee_number = models.CharField(max_length=20, unique=True)
    department = models.CharField(max_length=100)

    def __str__(self):
        return f'{self.employee_number} {self.user.full_name}'


class PasswordResetToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reset_tokens')
    token_hash = models.CharField(max_length=128, unique=True)   # the raw token is never stored
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
