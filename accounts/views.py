from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from . import services
from .models import Department, Membership, Section
from .permissions import UserAdminPermission
from .serializers import (
    DepartmentSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeUpdateSerializer,
    MembershipSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    SectionSerializer,
    UserCreateSerializer,
    UserSerializer,
    UserUpdateSerializer,
)

User = get_user_model()


# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------
class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError:
            pass  # ya caducado o revocado: el resultado es el mismo
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = MeUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        services.change_password(request.user, serializer.validated_data["new_password"])
        # Se cierran el resto de sesiones; esta recibe tokens nuevos.
        refresh = RefreshToken.for_user(request.user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"], is_active=True
        ).first()
        if user:
            services.send_account_email(user, invitation=False)
        # Misma respuesta exista o no la cuenta (no revelar qué emails están dados de alta).
        return Response(
            {"detail": "Si el email está registrado, recibirás un enlace en unos minutos."}
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_password(
            serializer.validated_data["user"], serializer.validated_data["new_password"]
        )
        return Response({"detail": "Contraseña actualizada. Ya puedes iniciar sesión."})


# ---------------------------------------------------------------------------
# Organización (catálogo de departamentos, áreas y secciones)
# ---------------------------------------------------------------------------
class OrganizationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        departments = Department.objects.prefetch_related("areas")
        return Response(
            {
                "departments": DepartmentSerializer(departments, many=True).data,
                "sections": SectionSerializer(Section.objects.all(), many=True).data,
            }
        )


# ---------------------------------------------------------------------------
# Gestión de usuarios: altas, cambios, bajas y roles
# ---------------------------------------------------------------------------
class UserViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """
    GET    /users/                       listado (filtros: is_active, section, area, role, search)
    POST   /users/                       alta (con roles opcionales) + email de invitación
    GET    /users/{id}/                  detalle
    PATCH  /users/{id}/                  cambio de datos
    POST   /users/{id}/deactivate/       baja
    POST   /users/{id}/reactivate/       reingreso
    POST   /users/{id}/resend-invitation/
    POST   /users/{id}/memberships/      asignar rol
    DELETE /users/{id}/memberships/{mid}/ finalizar rol (queda en el historial)
    No existe borrado físico.
    """

    serializer_class = UserSerializer
    permission_classes = [UserAdminPermission]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = User.objects.prefetch_related(
            "memberships__section",
            "memberships__area__department",
            "memberships__department",
        )
        params = self.request.query_params

        is_active = params.get("is_active")
        if is_active in ("true", "false"):
            qs = qs.filter(is_active=(is_active == "true"))

        scope = {}
        if params.get("section"):
            scope["memberships__section_id"] = params["section"]
        if params.get("area"):
            scope["memberships__area_id"] = params["area"]
        if params.get("role"):
            scope["memberships__role"] = params["role"]
        if scope:
            # Un único filter(): las condiciones se cumplen en la misma asignación activa.
            qs = qs.filter(memberships__ended_at__isnull=True, **scope).distinct()

        search = params.get("search")
        if search:
            qs = qs.filter(
                Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )
        return qs

    def create(self, request):
        serializer = UserCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        user = self.get_object()
        serializer = UserUpdateSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = services.update_user(
            actor=request.user, user=user, data=serializer.validated_data
        )
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"], url_path="deactivate", url_name="deactivate")
    def deactivate(self, request, pk=None):
        user = services.deactivate_user(actor=request.user, user=self.get_object())
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"], url_path="reactivate", url_name="reactivate")
    def reactivate(self, request, pk=None):
        user = services.reactivate_user(actor=request.user, user=self.get_object())
        return Response(UserSerializer(user).data)

    @action(
        detail=True,
        methods=["post"],
        url_path="resend-invitation",
        url_name="resend-invitation",
    )
    def resend_invitation(self, request, pk=None):
        services.resend_invitation(actor=request.user, user=self.get_object())
        return Response({"detail": "Invitación reenviada."})

    @action(detail=True, methods=["post"], url_path="memberships", url_name="memberships")
    def add_membership(self, request, pk=None):
        user = self.get_object()
        serializer = MembershipSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = services.add_membership(
            actor=request.user, user=user, **serializer.validated_data
        )
        return Response(MembershipSerializer(membership).data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"memberships/(?P<membership_id>[0-9]+)",
        url_name="membership-detail",
    )
    def remove_membership(self, request, pk=None, membership_id=None):
        user = self.get_object()
        try:
            membership = user.memberships.get(pk=membership_id)
        except Membership.DoesNotExist:
            raise NotFound("Asignación de rol no encontrada.")
        services.end_membership(actor=request.user, membership=membership)
        return Response(MembershipSerializer(membership).data)
