from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from . import services
from .models import (
    Area,
    Department,
    Membership,
    Section,
    validate_membership_scope,
)

User = get_user_model()


def _validate_new_password(password, user=None):
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages))
    return password


# ---------------------------------------------------------------------------
# Organización
# ---------------------------------------------------------------------------
class AreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Area
        fields = ["id", "name", "slug", "is_external"]


class DepartmentSerializer(serializers.ModelSerializer):
    areas = AreaSerializer(many=True, read_only=True)

    class Meta:
        model = Department
        fields = ["id", "name", "slug", "areas"]


class SectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Section
        fields = ["id", "name", "slug", "kind"]


# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------
class MembershipSerializer(serializers.ModelSerializer):
    role_label = serializers.CharField(source="get_role_display", read_only=True)
    section_name = serializers.CharField(source="section.name", read_only=True, default=None)
    area_name = serializers.CharField(source="area.name", read_only=True, default=None)
    department_name = serializers.SerializerMethodField()
    section = serializers.PrimaryKeyRelatedField(
        queryset=Section.objects.all(), required=False, allow_null=True
    )
    area = serializers.PrimaryKeyRelatedField(
        queryset=Area.objects.all(), required=False, allow_null=True
    )
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Membership
        fields = [
            "id",
            "role",
            "role_label",
            "section",
            "section_name",
            "area",
            "area_name",
            "department",
            "department_name",
            "started_at",
            "ended_at",
        ]
        read_only_fields = ["id", "started_at", "ended_at"]

    def get_department_name(self, obj):
        if obj.department_id:
            return obj.department.name
        if obj.area_id:
            return obj.area.department.name
        return None

    def validate(self, attrs):
        try:
            validate_membership_scope(
                attrs.get("role"),
                attrs.get("section"),
                attrs.get("area"),
                attrs.get("department"),
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return attrs


# ---------------------------------------------------------------------------
# Usuarios
# ---------------------------------------------------------------------------
class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    memberships = serializers.SerializerMethodField()
    past_memberships = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "instrument",
            "is_active",
            "date_joined",
            "last_login",
            "deactivated_at",
            "memberships",
            "past_memberships",
        ]
        read_only_fields = fields

    def _split(self, obj):
        # Usa .all() para aprovechar prefetch_related en los listados.
        items = list(obj.memberships.all())
        return (
            [m for m in items if m.ended_at is None],
            [m for m in items if m.ended_at is not None],
        )

    def get_memberships(self, obj):
        return MembershipSerializer(self._split(obj)[0], many=True).data

    def get_past_memberships(self, obj):
        return MembershipSerializer(self._split(obj)[1], many=True).data


class UserCreateSerializer(serializers.ModelSerializer):
    memberships = MembershipSerializer(many=True, required=False)

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "phone", "instrument", "memberships"]
        extra_kwargs = {"first_name": {"required": True}, "last_name": {"required": True}}

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Ya existe un usuario con ese email.")
        return value

    def create(self, validated_data):
        memberships = validated_data.pop("memberships", [])
        return services.create_user(
            actor=self.context["request"].user, memberships=memberships, **validated_data
        )


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "phone", "instrument"]

    def validate_email(self, value):
        value = value.strip().lower()
        qs = User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ya existe un usuario con ese email.")
        return value


class MeUpdateSerializer(serializers.ModelSerializer):
    """Lo que una persona puede cambiar de sí misma."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone"]


# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------
class LoginSerializer(TokenObtainPairSerializer):
    """El campo de acceso es `email` (USERNAME_FIELD). Devuelve tokens y perfil."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("La contraseña actual no es correcta.")
        return value

    def validate_new_password(self, value):
        return _validate_new_password(value, self.context["request"].user)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(attrs["uid"])))
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            user = None
        if (
            user is None
            or not user.is_active
            or not default_token_generator.check_token(user, attrs["token"])
        ):
            raise serializers.ValidationError(
                {"token": "El enlace no es válido o ha caducado."}
            )
        _validate_new_password(attrs["new_password"], user)
        attrs["user"] = user
        return attrs
