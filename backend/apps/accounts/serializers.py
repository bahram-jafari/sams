from rest_framework import serializers

from .models import User


def user_payload(user):
    """Representation used by /me/, login and user lists."""
    data = {'id': user.id, 'email': user.email, 'first_name': user.first_name, 'last_name': user.last_name,
            'phone': user.phone, 'role': user.role, 'is_active': user.is_active,
            'must_change_password': user.must_change_password, 'email_notifications': user.email_notifications,
            'created_at': user.created_at, 'last_login': user.last_login}
    if user.role == User.Role.STUDENT and hasattr(user, 'student'):
        s = user.student
        data.update(student_number=s.student_number, program=s.program, admission_year=s.admission_year)
    if user.role == User.Role.TEACHER and hasattr(user, 'teacher'):
        t = user.teacher
        data.update(employee_number=t.employee_number, department=t.department)
    return data


class UserOutSerializer(serializers.Serializer):
    def to_representation(self, instance):
        return user_payload(instance)


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=256, trim_whitespace=False)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=254)


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=256)
    new_password = serializers.CharField(max_length=256, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=256, trim_whitespace=False)
    new_password = serializers.CharField(max_length=256, trim_whitespace=False)


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    email_notifications = serializers.BooleanField(required=False)


class UserCreateSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=['STUDENT', 'TEACHER'])
    student_number = serializers.CharField(max_length=20, required=False)
    program = serializers.CharField(max_length=100, required=False)
    admission_year = serializers.IntegerField(min_value=1950, max_value=2100, required=False)
    employee_number = serializers.CharField(max_length=20, required=False)
    department = serializers.CharField(max_length=100, required=False)

    def validate(self, attrs):
        needed = (['student_number', 'program', 'admission_year'] if attrs['role'] == 'STUDENT'
                  else ['employee_number', 'department'])
        missing = {f: ['This field is required.'] for f in needed if not attrs.get(f)}
        if missing:
            raise serializers.ValidationError(missing)
        return attrs


class UserUpdateSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254, required=False)
    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    student_number = serializers.CharField(max_length=20, required=False)
    program = serializers.CharField(max_length=100, required=False)
    admission_year = serializers.IntegerField(min_value=1950, max_value=2100, required=False)
    employee_number = serializers.CharField(max_length=20, required=False)
    department = serializers.CharField(max_length=100, required=False)
