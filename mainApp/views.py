from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Usuario, Sucursal, Categoria, Producto, Inventario, Proveedor, PreciosProveedor, PuntosPago, Rol, Empleado, HorariosNegocio, HorarioCaja, Cliente, Venta, DetalleVenta, PedidoProveedor, DetallePedidoProveedor, CambioDevolucion, ReintegroVenta, Permiso, RolPermiso, UsuarioPermiso, PagoVenta, TurnoCaja, TurnoCajaMedio, NotificacionNequi, VentaCarritoAudit, ClienteEspecial, AutorizacionDescuentoEspecial, CambioConfiguracionFuncionalidad, ConfiguracionImpresion, MetodoPago, ConceptoEgreso, Egreso, normalizar_nombre_concepto_egreso
from .models import (
    TelegramAccionPendiente,
    TelegramActualizacion,
    TelegramAuditoria,
    TelegramUsuario,
)
from django.db.models import Count, Sum, Exists, OuterRef, Q, F, ExpressionWrapper, DecimalField, Value, IntegerField, Case, When, CharField
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseForbidden, HttpRequest, HttpResponse
from django.contrib.auth import authenticate, login as auth_login
import json
import csv
import re
import secrets
import unicodedata
import hashlib
import hmac
from uuid import uuid4
from urllib.parse import quote
from datetime import date, datetime, time
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth import authenticate
import logging
import ipaddress
from django.utils.dateparse import parse_date, parse_datetime
from django.db import transaction, connection, DatabaseError, IntegrityError
from django.db.models.deletion import ProtectedError
from django.contrib import messages
from zoneinfo import ZoneInfo
from django.core.exceptions import FieldDoesNotExist, ValidationError as DjangoValidationError
from .services.ptm import resumen_ptm, resumen_ptm_json, validar_conteo_ptm
from .services import close_progress, ptm_cash_pool
from .services.pos_request_receipts import protect_sale, protect_business
from django.core import signing
from django.core.signing import BadSignature, SignatureExpired
from django.views.generic import DetailView
from .forms import (
    CategoriaForm,
    ClienteForm,
    EmpleadoCreateForm,
    HorarioCajaForm,
    HorariosNegocioForm,
    SucursalForm,
    ProductoForm,
    ProductoEditarForm,
    ProveedorForm,
    RolForm,
    InventarioForm,
    InventarioFiltroForm,
    PreciosProveedorForm,
    PuntosPagoForm,
    UsuarioForm,
    EditarCategoriaForm,
    EditarClienteForm,
    EditarEmpleadoForm,
    EditarHorarioCajaForm,
    EditarHorariosSucursalForm,
    EditarInventarioForm,
    EditarPreciosProveedorForm,
    EditarProveedorForm,
    PuntosPagoEditarForm,
    RolEditarForm,
    SucursalEditarForm,
    UsuarioEditarForm,
    GenerarVentaForm,
    PedidoProveedorForm,
    EditarPedidoForm,
    RolPermisoAssignForm,
    RolPermisoEditForm,
    DevolucionFormSet,
    PagoMixtoFormSet,
    ReintegroMixtoFormSet,
    InventarioFotosForm,
    InventarioFotosConfirmarForm,
    RegistrarEgresoForm,

)
from dal import autocomplete
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_CEILING, ROUND_FLOOR
from django.urls import reverse, reverse_lazy
from itertools import zip_longest
from django.forms import formset_factory
from django.views          import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from django.views.generic.edit import FormView, UpdateView
from django.views.generic import ListView
from django.utils.decorators import method_decorator
from django.utils.html import escape
from django.db.models import Subquery
from django.core.paginator import Paginator
from django.db.models.functions import Lower, StrIndex, Trim, Coalesce, TruncDate, Cast, ExtractHour, ExtractIsoWeekDay, ExtractDay
import os, io, textwrap, subprocess
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.conf import settings
from datetime import timedelta
import pytz
from typing import List, Dict, Any
from urllib.parse import parse_qsl
from .permissions import (
    WEB_MASTER_ROLE_NAMES,
    assignable_permissions_queryset,
    clear_permission_cache,
    is_permission_admin,
    is_privileged_role_name,
    is_web_master_role,
    normalize_permission_key,
    permission_catalog,
    user_can_access_url_name,
    user_has_permission,
)
from .services.employee_client import EmployeeClientSyncError
from .services.special_discount import (
    SPECIAL_CLIENT_KEY,
    SpecialDiscountError,
    consume_one_time_code,
    generate_one_time_code,
    get_special_client_profile,
    is_special_client,
    lock_one_time_code,
    preview_one_time_code,
)
from .services.feature_flags import (
    NEQUI_API_FEATURE,
    TELEGRAM_BOT_FEATURE,
    TURN_REQUIRED_FEATURE,
    FeatureFlagError,
    feature_rows,
    is_feature_enabled,
    locked_feature_enabled,
    set_feature_enabled,
)
from .services.printing import (
    DEFAULT_PRINT_PROFILE,
    SISTEMA_LINUX,
    SISTEMA_WINDOWS,
    TAMANO_GRANDE,
    TAMANO_PEQUENA,
    clear_print_profile_cache,
    get_print_profile,
    normalize_sistema_operativo,
    normalize_tamano_factura,
    resolve_print_profile,
)
from .services.payment_methods import (
    CASH_PAYMENT_CODE,
    DEFAULT_PAYMENT_METHODS,
    INTERNAL_PAYMENT_CODES,
    NEQUI_PAYMENT_CODE,
    active_payment_method_codes,
    all_payment_method_codes,
    normalize_payment_method_code,
    payment_method_choices,
    payment_method_label,
    payment_method_label_map,
    payment_method_options,
    payment_method_table_ready,
    validate_new_payment_method_code,
)
from .services.operational_expenses import (
    OperationalExpenseError,
    register_operational_expense,
)
from .services.telegram_bot import (
    TelegramApiClient,
    TelegramBotError,
    generate_link_code,
    integration_status as telegram_integration_status,
    normalize_webhook_update,
)

def _round_account_peso(value) -> Decimal:
    try:
        amount = Decimal(str(value if value is not None else "0"))
    except Exception:
        amount = Decimal("0")

    if amount > 0:
        return amount.quantize(Decimal("1"), rounding=ROUND_CEILING)
    if amount < 0:
        return amount.quantize(Decimal("1"), rounding=ROUND_FLOOR)
    return Decimal("0")


def _sale_line_revenue_expr(
    *,
    quantity_field="cantidad",
    price_field="preciounitario",
    subtotal_field=None,
    max_digits=18,
):
    """Ingreso de línea; una venta gratuita aporta unidades, pero no ingresos."""
    output = DecimalField(max_digits=max_digits, decimal_places=2)
    raw_total = (
        F(subtotal_field)
        if subtotal_field
        else ExpressionWrapper(
            F(quantity_field) * F(price_field),
            output_field=output,
        )
    )
    return Case(
        When(
            ventaid__total=Decimal("0.00"),
            then=Value(Decimal("0.00")),
        ),
        default=raw_total,
        output_field=output,
    )


CO_TZ = ZoneInfo("America/Bogota")

def _as_co(value):
    """
    Acepta datetime o date.
    - Si es date, lo convierte a datetime (00:00:00) antes de localtime.
    - Si es datetime naive, lo hace aware en CO_TZ.
    """
    if value is None:
        return None

    # ✅ Si viene un date, convertirlo a datetime
    if isinstance(value, date) and not isinstance(value, datetime):
        value = datetime.combine(value, time(0, 0, 0))

    # ✅ Si viene naive -> hacerlo aware en CO_TZ
    if timezone.is_naive(value):
        value = timezone.make_aware(value, CO_TZ)

    # ✅ Pasar a hora CO
    return timezone.localtime(value, CO_TZ)

def _iso_co(value):
    """
    Devuelve string ISO 'YYYY-MM-DD' en hora CO.
    Acepta datetime o date.
    """
    dt_co = _as_co(value)
    return dt_co.date().isoformat()

def _now_co():
    """
    datetime aware "ahora" pero convertido a Colombia (para asignar si lo necesitas).
    """
    return timezone.now().astimezone(CO_TZ)


logger = logging.getLogger(__name__)

class DenyRolesMixin:
    """
    Bloquea acceso si el usuario tiene alguno de los roles en deny_roles.
    Asume que el user tiene FK user.rolid y rol tiene campo .nombre
    """
    deny_roles = []                 # ej: ["CajeroY"]
    redirect_url = "home"           # o la que quieras
    forbid_instead_of_redirect = False

    def dispatch(self, request, *args, **kwargs):
        user = request.user
        rol_nombre = ""
        try:
            rol_nombre = (getattr(getattr(user, "rolid", None), "nombre", "") or "").strip()
        except Exception:
            rol_nombre = ""

        if rol_nombre in (self.deny_roles or []):
            if self.forbid_instead_of_redirect:
                return HttpResponseForbidden("No tienes permiso para acceder a esta página.")
            messages.error(request, "⛔ No tienes permiso para acceder a esa página.")
            return redirect(self.redirect_url)

        return super().dispatch(request, *args, **kwargs)

# ---------- mixin reutilizable para autocompletados ----------
class PaginatedAutocompleteMixin(LoginRequiredMixin, View):
    """
    Mixin genérico para autocompletados paginados.
    Las sub-clases solo declaran `model`, `text_field`, `id_field` y
    opcionalmente `extra_filter` o `per_page`.
    """
    model        = None         #  ← se define en la sub-clase
    text_field   = "nombre"
    id_field     = "pk"
    extra_filter = None         #  callable(qs, request)  →  qs
    per_page     = 10

    def get(self, request, *args, **kwargs):
        term   = request.GET.get("term", "").strip()
        page   = max(int(request.GET.get("page", 1)), 1)
        start, end = (page - 1) * self.per_page, page * self.per_page

        qs = self.model.objects.all().order_by(self.text_field)
        if self.extra_filter:
            qs = self.extra_filter(qs, request)

        if term:
            qs = qs.filter(**{f"{self.text_field}__icontains": term})

        total = qs.count()
        qs    = qs[start:end]

        results = [
            {"id": getattr(obj, self.id_field), "text": getattr(obj, self.text_field)}
            for obj in qs
        ]
        return JsonResponse({"results": results, "has_more": end < total})

@method_decorator(never_cache, name="dispatch")
class LoginView(View):
    template_name = "login.html"

    def _safe_next_url(self, request):
        next_url = (request.POST.get("next") or request.GET.get("next") or "").strip()
        if next_url and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return next_url
        return ""

    def _render_login(self, request):
        return render(request, self.template_name, {
            "next_url": self._safe_next_url(request),
        })

    def get(self, request):
        if getattr(request.user, "is_authenticated", False):
            return redirect(self._safe_next_url(request) or "home")
        return self._render_login(request)

    def post(self, request):
        u = request.POST.get("nombreusuario")
        p = request.POST.get("contraseña")
        user = authenticate(request, username=u, password=p)
        if user:
            auth_login(request, user)
            return redirect(self._safe_next_url(request) or "home")
        messages.error(request, "Usuario o contraseña incorrectos.")
        return self._render_login(request)


class HomePageView(LoginRequiredMixin, TemplateView):
    template_name = "homePage.html"

    @staticmethod
    def _money(value):
        try:
            amount = Decimal(value or 0)
        except Exception:
            amount = Decimal("0")
        return f"$ {amount:,.0f}".replace(",", ".")

    @staticmethod
    def _can_any_url(user, *url_names):
        return any(user_can_access_url_name(user, url_name) for url_name in url_names)

    def _dashboard_permissions(self, user):
        return {
            "sales_summary": self._can_any_url(
                user,
                "visualizar_ventas",
                "ventas_diarias",
                "metricas_negocio",
            ),
            "sales_products": self._can_any_url(
                user,
                "reporte_ventas_producto",
                "ventas_diarias",
                "metricas_negocio",
            ),
            "cash_turn": self._can_any_url(
                user,
                "turno_caja",
                "turnos_caja_dashboard",
                "generar_venta",
                "nequi_notificaciones",
            ),
            "inventory_alerts": self._can_any_url(
                user,
                "visualizar_inventarios",
                "inventario_masivo",
                "inventario_fotos",
            ),
            "product_quality": self._can_any_url(
                user,
                "visualizar_productos",
                "visualizar_inventarios",
            ),
            "orders": self._can_any_url(
                user,
                "visualizar_pedidos",
                "pedidos_pagados",
            ),
        }

    def _quick_actions(self, *, employee_dashboard=False):
        items = [
            ("generar_venta", "Generar venta", "Caja"),
            ("inventario_fotos", "Inventario por foto", "Inventario"),
            ("visualizar_inventarios", "Ver inventario", "Inventario"),
            ("turno_caja", "Turno de caja", "Caja"),
            ("nequi_notificaciones", "Notificaciones Nequi", "Caja"),
            ("ventas_diarias", "Ventas diarias", "Reportes"),
            ("metricas_negocio", "Metricas del negocio", "Reportes"),
            ("visualizar_pedidos", "Pedidos proveedor", "Compras"),
        ]
        actions = []
        employee_hidden_actions = {
            "nequi_notificaciones",
            "ventas_diarias",
            "metricas_negocio",
        }
        for url_name, label, eyebrow in items:
            if employee_dashboard and url_name in employee_hidden_actions:
                continue
            if not user_can_access_url_name(self.request.user, url_name):
                continue
            try:
                url = reverse(url_name)
            except Exception:
                continue
            actions.append({"url": url, "label": label, "eyebrow": eyebrow})
        return actions

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        user = self.request.user
        empleado = getattr(user, "empleado", None)
        if getattr(settings, "NOVA_INTEGRATED_POS_ENABLED", False):
            from local_pos.request_context import offline_request
            if offline_request():
                # Preserve the original home UI, never compute cloud-wide KPIs
                # from a bounded local copy (missing rows are not zero totals).
                context.update({
                    "dashboard_today": today,
                    "dashboard_user_label": str(empleado or user),
                    "dashboard_turno_label": "Trabajando sin conexión",
                    "dashboard_turno_detail": "Mismo programa · Copia local autorizada",
                    "dashboard_turno_status": "attention",
                    "dashboard_scope_copy": "Puedes seguir navegando. Te avisaremos si una opción necesita internet.",
                    "dashboard_quick_actions": self._quick_actions(employee_dashboard=(
                        not is_web_master_role(user) and not is_permission_admin(user))),
                    "dashboard_offline": True,
                })
                return context
        dashboard_permissions = self._dashboard_permissions(user)
        is_employee_dashboard = (
            not is_web_master_role(user)
            and not is_permission_admin(user)
        )
        turno_caja_requerido = (
            False
            if is_employee_dashboard
            else is_feature_enabled(TURN_REQUIRED_FEATURE)
        )
        show_sales_summary = (
            dashboard_permissions["sales_summary"]
            and not is_employee_dashboard
        )
        dashboard_cards = []

        if show_sales_summary:
            ventas_hoy = Venta.objects.filter(fecha=today).aggregate(
                total=Sum("total"),
                cantidad=Count("ventaid"),
            )
            total_hoy = ventas_hoy.get("total") or Decimal("0")
            cantidad_ventas = ventas_hoy.get("cantidad") or 0
            dashboard_cards.append({
                "label": "Ventas de hoy",
                "value": self._money(total_hoy),
                "detail": f"{cantidad_ventas} venta{'s' if cantidad_ventas != 1 else ''}",
                "tone": "sales",
            })

        if (
            not is_employee_dashboard
            and user_can_access_url_name(user, "nequi_notificaciones")
        ):
            nequi_hoy = NotificacionNequi.objects.filter(
                es_ingreso=True,
                recibido_en__date=today,
            ).aggregate(
                total=Sum("monto"),
                cantidad=Count("notificacionid"),
            )
            dashboard_cards.append({
                "label": "Nequi hoy",
                "value": self._money(nequi_hoy.get("total") or Decimal("0")),
                "detail": f"{nequi_hoy.get('cantidad') or 0} notificacion{'es' if (nequi_hoy.get('cantidad') or 0) != 1 else ''}",
                "tone": "ok",
            })

        turno = None
        if (
            not is_employee_dashboard
            and dashboard_permissions["cash_turn"]
            and turno_caja_requerido
        ):
            turno = (
                TurnoCaja.objects
                .select_related("puntopago", "puntopago__sucursalid")
                .filter(cajero=user, estado__in=["ABIERTO", "CIERRE"])
                .order_by("-inicio")
                .first()
            )

        low_stock_items = []
        if dashboard_permissions["inventory_alerts"]:
            low_stock_qs = (
                Inventario.objects
                .select_related("productoid", "sucursalid")
                .filter(cantidad__lte=5)
                .order_by("cantidad", "productoid__nombre")
            )
            low_stock_count = low_stock_qs.count()
            low_stock_items = low_stock_qs[:6]
            dashboard_cards.append({
                "label": "Stock bajo",
                "value": str(low_stock_count),
                "detail": "productos con 5 unidades o menos",
                "tone": "stock",
            })

        if dashboard_permissions["orders"]:
            pedidos_pendientes = PedidoProveedor.objects.filter(estado="En espera").count()
            dashboard_cards.append({
                "label": "Pedidos pendientes",
                "value": str(pedidos_pendientes),
                "detail": "pedidos en espera",
                "tone": "orders",
            })

        if dashboard_permissions["product_quality"]:
            productos_sin_codigo = Producto.objects.filter(
                Q(codigo_de_barras__isnull=True) | Q(codigo_de_barras__exact="")
            ).count()
            dashboard_cards.append({
                "label": "Sin codigo",
                "value": str(productos_sin_codigo),
                "detail": "productos por completar",
                "tone": "barcode",
            })

        top_productos = []
        show_top_products = (
            dashboard_permissions["sales_products"]
            and not is_employee_dashboard
        )
        if show_top_products:
            top_productos = (
                DetalleVenta.objects
                .filter(ventaid__fecha=today, cantidad__gt=0)
                .values("productoid__nombre")
                .annotate(cantidad_vendida=Sum("cantidad"))
                .order_by("-cantidad_vendida", "productoid__nombre")[:5]
            )

        turno_total = getattr(turno, "ventas_total", None) if turno else None
        turno_label = "Sesion activa"
        turno_detail = "Vista ajustada a los permisos de tu rol."
        turno_status = "neutral"
        if not is_employee_dashboard:
            if dashboard_permissions["cash_turn"] and turno_caja_requerido:
                turno_label = "Sin turno abierto"
                turno_detail = "Inicia o recupera un turno para vender."
                turno_status = "warning"
            elif dashboard_permissions["cash_turn"]:
                turno_label = "Ventas sin turno"
                turno_detail = (
                    "El control de apertura, cierre y cuadre individual está "
                    "desactivado."
                )
                turno_status = "neutral"
            if (
                dashboard_permissions["cash_turn"]
                and turno_caja_requerido
                and turno
            ):
                turno_label = f"Turno {turno.estado.lower()}"
                puntopago = getattr(turno, "puntopago", None)
                sucursal = getattr(puntopago, "sucursalid", None)
                turno_detail = " - ".join(
                    part for part in [
                        getattr(sucursal, "nombre", ""),
                        getattr(puntopago, "nombre", ""),
                    ] if part
                ) or "Caja activa"
                turno_status = "ok" if turno.estado == "ABIERTO" else "attention"
            if dashboard_permissions["cash_turn"]:
                dashboard_cards.insert(1 if show_sales_summary else 0, {
                    "label": "Turno actual",
                    "value": (
                        self._money(turno_total)
                        if turno
                        else (
                            "Pendiente"
                            if turno_caja_requerido
                            else "No requerido"
                        )
                    ),
                    "detail": turno_detail,
                    "tone": turno_status,
                })

        user_label = str(empleado or user)

        context.update({
            "dashboard_today": today,
            "dashboard_user_label": user_label,
            "dashboard_turno": turno,
            "dashboard_turno_label": turno_label,
            "dashboard_turno_detail": turno_detail,
            "dashboard_turno_status": turno_status,
            "dashboard_turno_requerido": turno_caja_requerido,
            "dashboard_cards": dashboard_cards,
            "dashboard_permissions": dashboard_permissions,
            "dashboard_is_employee": is_employee_dashboard,
            "dashboard_show_sales_summary": show_sales_summary,
            "dashboard_low_stock": low_stock_items,
            "dashboard_top_products": top_productos,
            "dashboard_quick_actions": self._quick_actions(
                employee_dashboard=is_employee_dashboard,
            ),
            "dashboard_scope_copy": "Informacion visible segun los permisos asignados a tu rol.",
            "dashboard_show_top_products": show_top_products,
            "dashboard_show_inventory_alerts": dashboard_permissions["inventory_alerts"],
        })
        return context


class SucursalCreateAJAXView(LoginRequiredMixin, FormView):
    template_name = 'agregar_sucursal.html'
    form_class = SucursalForm

    def form_valid(self, form):
        sucursal = form.save()
        # Cuando es AJAX devolvemos JSON
        if self.request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'message': 'Sucursal agregada exitosamente.',
                'sucursal': {
                    'id': sucursal.sucursalid,
                    'nombre': sucursal.nombre
                }
            })
        # En caso normal, redirigir con mensaje
        return redirect('listar_sucursales')  # O la vista deseada

    def form_invalid(self, form):
        errors = form.errors.get_json_data()
        return JsonResponse({'success': False, 'errors': errors}, status=400)


class SucursalListView(LoginRequiredMixin, ListView):
    template_name = "visualizar_sucursales.html"
    model = Sucursal               # => queryset = Sucursal.objects.all()
    context_object_name = "sucursales"

@login_required
def eliminar_sucursal(request, sucursal_id):
    sucursal = get_object_or_404(Sucursal, sucursalid=sucursal_id)
    if request.method == 'POST':
        sucursal.delete()
        messages.success(request, 'La sucursal ha sido eliminada exitosamente.')
        return redirect('visualizar_sucursales')
    return render(request, 'visualizar_sucursales.html', {'sucursales': Sucursal.objects.all()})


class SucursalUpdateAJAXView(LoginRequiredMixin, UpdateView):
    """
    ▸  Edita una sucursal mediante AJAX.
    ▸  Si la petición NO es AJAX, actúa como un UpdateView normal.
    """
    model         = Sucursal
    pk_url_kwarg  = "sucursal_id"       # <int:sucursal_id> en la URL
    form_class    = SucursalEditarForm
    template_name = "editar_sucursal.html"
    success_url   = reverse_lazy("visualizar_sucursales")

    # ------------------------------------------------------------------ AJAX
    def form_valid(self, form):
        self.object = form.save()                 # guarda y conserva instancia
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "message": f'Sucursal “{self.object.nombre}” actualizada.',
                "redirect_url": self.success_url,
            })
        # Petición normal (no-AJAX) → mensaje + redirect
        messages.success(
            self.request,
            f'Sucursal “{self.object.nombre}” actualizada exitosamente.',
        )
        return redirect(self.success_url)

    def form_invalid(self, form):
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400,
            )
        # fallback: renderiza template con errores
        return self.render_to_response(self.get_context_data(form=form))

@login_required
def puntopago_autocomplete_venta(request):
    """
    Autocomplete para Punto de Pago.
    Permite buscar puntos de pago por nombre, filtrando por la sucursal seleccionada.
    Soporta paginación con 'term', 'page' y 'per_page'.
    """
    term = request.GET.get('term', '').strip()
    page_str = request.GET.get('page', '1').strip()
    per_page_str = request.GET.get('per_page', '50').strip()

    try:
        page = int(page_str)
    except ValueError:
        page = 1
    try:
        per_page = int(per_page_str)
    except ValueError:
        per_page = 50

    start = (page - 1) * per_page
    end = start + per_page

    # Si se pasa el id de sucursal, filtramos por ella (opcional)
    sucursal_id = request.GET.get('sucursal_id')
    qs = PuntosPago.objects.all().order_by('nombre')
    if sucursal_id and sucursal_id.isdigit():
        qs = qs.filter(sucursalid__sucursalid=sucursal_id)
    if term:
        qs = qs.filter(nombre__icontains=term)

    total_results = qs.count()
    qs = qs[start:end]
    results = [{'id': pp.puntopagoid, 'text': pp.nombre} for pp in qs]
    has_more = end < total_results
    return JsonResponse({'results': results, 'has_more': has_more})


class CategoriaCreateAJAXView(LoginRequiredMixin, FormView):
    template_name = "agregar_categoria.html"
    form_class    = CategoriaForm
    success_url   = reverse_lazy("visualizar_categorias")   # o la lista que uses

    # ------------- POST -------------
    def form_valid(self, form):
        categoria = form.save()
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success"  : True,
                "message"  : "Categoría agregada exitosamente.",
                "redirect_url": str(self.success_url),
                "categoria": {
                    "id"      : categoria.categoriaid,
                    "nombre"  : categoria.nombre
                }
            })
        return super().form_valid(form)

    def form_invalid(self, form):
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400
            )
        return super().form_invalid(form)


class CategoriaListView(LoginRequiredMixin, ListView):
    """
    Lista todas las categorías ordenadas alfabéticamente para usarse
    con DataTables.  No paginamos en el servidor porque la paginación
    se delega al plugin JS.
    """
    model               = Categoria
    template_name       = "visualizar_categorias.html"
    context_object_name = "categorias"
    ordering            = ["nombre"]

@login_required
def eliminar_categoria(request, categoria_id):
    if request.method == 'POST':
        with transaction.atomic():
            categoria = get_object_or_404(
                Categoria.objects.select_for_update(),
                categoriaid=categoria_id,
            )
            nombre_categoria = categoria.nombre
            normalized_name = unicodedata.normalize("NFKD", nombre_categoria or "")
            normalized_name = "".join(
                character
                for character in normalized_name
                if not unicodedata.combining(character)
            )
            if " ".join(normalized_name.split()).casefold() == "sin categoria":
                messages.error(
                    request,
                    'La categoría "Sin categoría" es obligatoria y no se puede eliminar.',
                )
                return redirect('visualizar_categorias')
            productos_asociados = Producto.objects.filter(categoria=categoria)
            if productos_asociados.exists():
                messages.error(
                    request,
                    (
                        f'No se puede eliminar la categoría "{nombre_categoria}" '
                        "mientras tenga productos asociados. Reasigna primero "
                        "esos productos a otra categoría."
                    ),
                )
                return redirect('visualizar_categorias')

            categoria.delete()
            messages.success(
                request,
                f'La categoría "{nombre_categoria}" ha sido eliminada exitosamente.',
            )
        return redirect('visualizar_categorias')
    return render(request, 'visualizar_categorias.html', {'categorias': Categoria.objects.all()})

class CategoriaUpdateAJAXView(LoginRequiredMixin, UpdateView):
    """
    Edita una categoría mediante AJAX.
    • En caso de éxito devuelve JSON  {success:true, redirect_url:"…"}
    • Si hay errores devuelve        {success:false, errors:{…}}
    """
    model         = Categoria
    form_class    = EditarCategoriaForm
    template_name = "editar_categoria.html"
    pk_url_kwarg  = "categoria_id"        # <int:categoria_id> en la URL
    success_url   = reverse_lazy("visualizar_categorias")

    # ── sobreevaluamos post() para responder siempre JSON a peticiones AJAX ──
    def form_valid(self, form):
        """
        Guardamos, y enviamos ‘flash’ a sessionStorage mediante JS
        => sólo enviamos la URL destino
        """
        self.object = form.save()
        success_msg = f'Categoría «{self.object.nombre}» actualizada correctamente.'

        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success"     : True,
                "redirect_url": str(self.success_url),
                "flash_msg"   : success_msg,          # opcional (por si lo quieres)
            })

        # Fallback (no-AJAX)
        from django.contrib import messages
        messages.success(self.request, success_msg)
        return super().form_valid(form)

    def form_invalid(self, form):
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400,
            )
        return super().form_invalid(form)



class ProductoCreateAJAXView(LoginRequiredMixin, FormView):
    template_name = "agregar_producto.html"
    form_class    = ProductoForm

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx["categorias"] = Categoria.objects.all()   #  para precargar si quieres un select
        return ctx

    #  POST -------------------------------------------------
    def form_valid(self, form):
        producto = form.save()
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "message": "Producto agregado exitosamente.",
                "producto": {
                    "id": producto.productoid,
                    "nombre": producto.nombre,
                }
            })
        #  fallback (no-AJAX)
        return super().form_valid(form)

    def form_invalid(self, form):
        return JsonResponse(
            {"success": False, "errors": form.errors.get_json_data()},
            status=400
        )


# ----------  Autocomplete «Categoría»  ----------
class CategoriaAutocompleteView(PaginatedAutocompleteMixin):
    """Devuelve categorías paginadas para el componente de autocompletado."""
    model      = Categoria            # ← modelo a consultar
    text_field = "nombre"             # ← columna que se muestra
    id_field   = "categoriaid"        # ← valor que se envía al form
    per_page   = 10                   # ← (opcional) página de 10 resultados


class ProductoListView(LoginRequiredMixin, TemplateView):
    template_name = "visualizar_productos.html"
    ordering = "nombre"

    def get_queryset(self):
        return (
            Producto.objects
            .select_related("categoria")
            .order_by(self.ordering or "nombre")
        )


class ProductoDataTableView(LoginRequiredMixin, View):

    def get(self, request, *args, **kwargs):
      draw   = int(request.GET.get("draw", "1"))
      start  = int(request.GET.get("start", "0"))
      length = int(request.GET.get("length", "25"))
      search_value = request.GET.get("search[value]", "").strip()

      base_qs = Producto.objects.all()
      records_total = base_qs.count()

      qs = base_qs

      if search_value:
          if search_value.isdigit() and len(search_value) >= 8:
              qs = qs.filter(codigo_de_barras__iexact=search_value)
          else:
              tokens = search_value.split()
              for token in tokens:
                  qs = qs.filter(
                      Q(nombre__icontains=token) |
                      Q(codigo_de_barras__icontains=token) |
                      Q(categoria__nombre__icontains=token)
                  )

      records_filtered = qs.count()

      order_column_index = request.GET.get("order[0][column]", "1")
      order_dir          = request.GET.get("order[0][dir]", "asc")

      columns = [
          "productoid",           # 0
          "nombre",               # 1
          "descripcion",          # 2
          "precio",               # 3
          "precio_anterior",      # 4 ✅
          "categoria__nombre",    # 5
          "codigo_de_barras",     # 6
          "iva",                  # 7
          "impuesto_consumo",     # 8
          "icui",                 # 9
          "ibua",                 # 10
          "rentabilidad",         # 11
          # 12 = acciones
      ]

      try:
          idx = int(order_column_index)
          order_column = columns[idx]
      except (ValueError, IndexError):
          order_column = "nombre"

      if order_dir == "desc":
          order_column = "-" + order_column

      qs_page = (
          qs.select_related("categoria")
            .order_by(order_column)
            .values(
                "productoid",
                "nombre",
                "descripcion",
                "precio",
                "precio_anterior",     # ✅
                "categoria__nombre",
                "codigo_de_barras",
                "iva",
                "impuesto_consumo",
                "icui",
                "ibua",
                "rentabilidad",
            )[start:start + length]
      )

      data = []
      for p in qs_page:
          precio_anterior = p["precio_anterior"]
          data.append({
              "productoid": p["productoid"],
              "nombre": p["nombre"],
              "descripcion": p["descripcion"] or "—",
              "precio": f"${p['precio']:.2f}",
              "precio_anterior": f"${precio_anterior:.2f}" if precio_anterior is not None else "—",
              "categoria": p["categoria__nombre"] or "—",
              "codigo_de_barras": p["codigo_de_barras"] or "—",
              "iva": f"{p['iva']:.2f}",
              "impuesto_consumo": f"${p['impuesto_consumo']:.2f}",
              "icui": f"${p['icui']:.2f}",
              "ibua": f"${p['ibua']:.2f}",
              "rentabilidad": f"{p['rentabilidad']:.2f}%",
              "acciones": f"""
                <div class="btn-container">
                  <a href="{reverse('editar_producto', args=[p['productoid']])}"
                     class="btn editar" title="Editar {p['nombre']}">
                    <i class="fas fa-edit"></i>
                  </a>
                  <button type="button" class="btn borrar"
                          data-url="{reverse('eliminar_producto', args=[p['productoid']])}"
                          data-nombre="{p['nombre']}"
                          title="Eliminar {p['nombre']}">
                    <i class="fas fa-trash-alt"></i>
                  </button>
                </div>
              """,
          })

      return JsonResponse({
          "draw": draw,
          "recordsTotal": records_total,
          "recordsFiltered": records_filtered,
          "data": data,
      })


@login_required
def eliminar_producto(request, producto_id):
    producto = get_object_or_404(Producto, productoid=producto_id)
    if request.method == 'POST':
        nombre_producto = producto.nombre
        producto.delete()
        messages.success(request, f'El producto "{nombre_producto}" ha sido eliminado exitosamente.')
        return redirect('visualizar_productos')
    productos = Producto.objects.all()
    return render(request, 'visualizar_productos.html', {'productos': productos})


class ProductoUpdateAJAXView(LoginRequiredMixin, UpdateView):
    """
    · Renderiza el formulario de edición con template + JS.
    · Si la petición es AJAX (fetch), responde JSON.
    · Para navegación clásica usa messages y redirect normal.
    """
    model         = Producto
    form_class    = ProductoEditarForm
    template_name = "editar_producto.html"
    pk_url_kwarg  = "producto_id"

    def form_valid(self, form):
        # precio actual en BD (antes del cambio)
        old_obj = self.get_object()
        old_precio = old_obj.precio

        # No guardamos aún para poder inyectar precio_anterior si aplica
        producto = form.save(commit=False)

        # ✅ regla: solo actualiza precio_anterior si cambió el precio
        if producto.precio != old_precio:
            producto.precio_anterior = old_precio

        producto.save()

        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "redirect_url": reverse("visualizar_productos"),
                "nombre": producto.nombre,
            })

        messages.success(self.request, f'Producto «{producto.nombre}» actualizado correctamente.')
        return super().form_valid(form)

    def form_invalid(self, form):
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data(escape_html=True)},
                status=400,
            )
        return super().form_invalid(form)

    def get_success_url(self):
        return reverse_lazy("visualizar_productos")


# ---------- alta de inventario ----------
@method_decorator(transaction.atomic, name="dispatch")
class InventarioCreateAJAXView(LoginRequiredMixin, View):
    """
    · GET  →  renderiza formulario + dataset inicial.
    · POST →  guarda lotes a partir de 'inventarios_temp' (JSON).
              Respuesta JSON {success, errors}
    """
    template_name = "agregar_inventario.html"
    form_class    = InventarioForm
    success_msg   = "Inventario creado exitosamente."

    # ----------  GET ----------
    def get(self, request):
        form = self.form_class(initial={"cantidad": 1})
        sucursales = Sucursal.objects.order_by("nombre")
        available_sucursal_count = sucursales.count()
        product_count = Producto.objects.count()

        ctx = {
            "form": form,
            "sucursales": sucursales,
            "available_sucursal_count": available_sucursal_count,
            "product_count": product_count,
            "has_available_sucursales": available_sucursal_count > 0,
            "has_products": product_count > 0,
        }
        return render(request, self.template_name, ctx)

    # ----------  POST ----------
    def post(self, request):
        form = self.form_class(request.POST)

        # 1) Validación de formulario base
        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors": form.errors.get_json_data(escape_html=True),
            }, status=400)

        # Serializa altas concurrentes sobre la misma sucursal. Esto evita que
        # dos solicitudes creen el mismo producto al mismo tiempo incluso si
        # la base histórica todavía no tiene una restricción UNIQUE compuesta.
        sucursal = Sucursal.objects.select_for_update().get(
            pk=form.cleaned_data["sucursal"].pk
        )
        raw_list = request.POST.get("inventarios_temp", "[]")

        try:
            items = json.loads(raw_list)
        except (TypeError, json.JSONDecodeError):
            items = None

        if not isinstance(items, list) or not items:
            return JsonResponse({
                "success": False,
                "errors": {
                    "inventarios_temp": [{"message": "Debe agregar al menos un producto."}]
                },
            }, status=400)

        if len(items) > 500:
            return JsonResponse({
                "success": False,
                "errors": {
                    "inventarios_temp": [{
                        "message": "Solo se permiten 500 productos por operación."
                    }]
                },
            }, status=400)

        # 2) Normalizar y validar el lote completo. Nunca se guarda un lote
        # parcial: cualquier fila inválida devuelve un error visible.
        normalized = []
        seen_ids = set()
        row_errors = []

        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                row_errors.append(f"La fila {index} no tiene un formato válido.")
                continue

            raw_pid = item.get("productId")
            raw_qty = item.get("cantidad")

            try:
                if isinstance(raw_pid, bool):
                    raise ValueError
                product_id_text = str(raw_pid).strip()
                if not re.fullmatch(r"[0-9]{1,10}", product_id_text):
                    raise ValueError
                product_id = int(product_id_text)
                if product_id <= 0 or product_id > 2147483647:
                    raise ValueError
            except (TypeError, ValueError):
                row_errors.append(f"La fila {index} no tiene un producto válido.")
                continue

            try:
                if isinstance(raw_qty, bool):
                    raise ValueError
                quantity_text = str(raw_qty).strip()
                if not re.fullmatch(r"[0-9]{1,10}", quantity_text):
                    raise ValueError
                quantity = int(quantity_text)
                if quantity < 1 or quantity > 2147483647:
                    raise ValueError
            except (TypeError, ValueError):
                row_errors.append(
                    f"La cantidad de la fila {index} debe ser un entero mayor que cero."
                )
                continue

            if product_id in seen_ids:
                row_errors.append(f"El producto de la fila {index} está repetido.")
                continue

            seen_ids.add(product_id)
            normalized.append((product_id, quantity))

        if row_errors:
            return JsonResponse({
                "success": False,
                "errors": {
                    "inventarios_temp": [{"message": message} for message in row_errors[:8]]
                },
            }, status=400)

        products_by_id = Producto.objects.in_bulk(seen_ids)
        missing_ids = sorted(seen_ids.difference(products_by_id))
        if missing_ids:
            return JsonResponse({
                "success": False,
                "errors": {
                    "inventarios_temp": [{
                        "message": "Uno o más productos ya no existen. Actualiza la lista e inténtalo de nuevo."
                    }]
                },
            }, status=400)

        existing_ids = set(
            Inventario.objects.filter(
                sucursalid=sucursal,
                productoid_id__in=seen_ids,
            ).values_list("productoid_id", flat=True)
        )
        if existing_ids:
            existing_names = [products_by_id[pid].nombre for pid in sorted(existing_ids)]
            preview = ", ".join(existing_names[:3])
            suffix = "…" if len(existing_names) > 3 else ""
            return JsonResponse({
                "success": False,
                "errors": {
                    "inventarios_temp": [{
                        "message": (
                            f"Ya existe inventario para: {preview}{suffix}. "
                            "Retíralos de la lista o actualiza la búsqueda."
                        )
                    }]
                },
            }, status=409)

        batch = [
            Inventario(
                productoid=products_by_id[product_id],
                sucursalid=sucursal,
                cantidad=quantity,
            )
            for product_id, quantity in normalized
        ]

        # 3) Guardar todo el lote de una sola vez. La restricción única de la
        # base cubre también carreras con otros flujos que crean inventario.
        try:
            with transaction.atomic():
                Inventario.objects.bulk_create(batch)
        except IntegrityError:
            return JsonResponse({
                "success": False,
                "errors": {
                    "inventarios_temp": [{
                        "message": (
                            "Otro proceso agregó uno de estos productos mientras trabajabas. "
                            "Actualiza la búsqueda e inténtalo de nuevo."
                        )
                    }]
                },
            }, status=409)

        item_count = len(batch)
        return JsonResponse({
            "success": True,
            "message": (
                f"Se agregaron {item_count} producto"
                f"{'s' if item_count != 1 else ''} al inventario de {sucursal.nombre}."
            ),
            "item_count": item_count,
            "branch_name": sucursal.nombre,
            "redirect_url": reverse("visualizar_inventarios"),
        })


# ---------- autocompletado: todas las sucursales para agregar inventario ----------
@login_required
def sucursal_inventario_agregar_autocomplete(request):
    term = (request.GET.get("term") or "").strip()[:120]
    try:
        page = max(int(request.GET.get("page") or 1), 1)
    except (TypeError, ValueError):
        page = 1

    qs = Sucursal.objects.annotate(
        inventory_items=Count("inventario__productoid", distinct=True)
    )
    if term:
        qs = qs.filter(
            Q(nombre__icontains=term)
            | Q(direccion__icontains=term)
            | Q(telefono__icontains=term)
        )

    paginator = Paginator(qs.order_by("nombre", "sucursalid"), 20)
    page_obj = paginator.get_page(page)
    results = [{
        "id": branch.pk,
        "text": branch.nombre,
        "address": branch.direccion or "",
        "phone": branch.telefono or "",
        "inventory_count": branch.inventory_items,
    } for branch in page_obj.object_list]

    return JsonResponse({
        "results": results,
        "has_more": page_obj.has_next(),
        "total": paginator.count,
    })


# ---------- autocompletado ①: sucursales sin inventario ----------
@method_decorator(login_required, name="dispatch")
class SucursalSinInventarioAutocomplete(PaginatedAutocompleteMixin):
    model = Sucursal

    def get_queryset(self, request):
        term = (request.GET.get("term") or "").strip()

        qs = Sucursal.objects.all()

        # filtro por término (opcional, para que al escribir busque)
        if term:
            qs = qs.filter(
                Q(nombre__icontains=term) |
                Q(direccion__icontains=term)
            )

        # SOLO sucursales SIN inventario
        qs = qs.annotate(
            tiene_inv=Exists(
                Inventario.objects.filter(sucursalid=OuterRef("pk"))
            )
        ).filter(tiene_inv=False)

        return qs.order_by("nombre")


def sucursal_sin_inventario_autocomplete(request):
    term = (request.GET.get("term") or "").strip()
    page = int(request.GET.get("page") or 1)
    page_size = 10

    # ✅ NO depende del related_name. "Sucursal" PK real: sucursalid
    inv_qs = Inventario.objects.filter(sucursalid=OuterRef("pk"))

    qs = (
        Sucursal.objects
        .annotate(_has_inv=Exists(inv_qs))
        .filter(_has_inv=False)
    )

    # ✅ permitir term vacío
    if term:
        qs = qs.filter(
            Q(nombre__icontains=term) |
            Q(direccion__icontains=term)
        )

    # ✅ orden correcto (usa pk o sucursalid)
    qs = qs.order_by("nombre", "sucursalid")

    total = qs.count()
    start = (page - 1) * page_size
    end = start + page_size

    results = []
    for s in qs[start:end]:
        results.append({
            "id": s.pk,          # Django pk = sucursalid en tu caso
            "text": s.nombre
        })

    return JsonResponse({
        "results": results,
        "has_more": end < total
    })

# ---------- autocompletado ②: productos disponibles en la sucursal ----------
class ProductoAutocomplete(LoginRequiredMixin, View):
    page_size = 25

    def get(self, request):
        term = (request.GET.get("term") or "").strip()[:120]
        branch_id = (request.GET.get("sucursal_id") or "").strip()

        try:
            page = max(int(request.GET.get("page") or 1), 1)
        except (TypeError, ValueError):
            page = 1

        if not re.fullmatch(r"[0-9]{1,10}", branch_id):
            return JsonResponse({"results": [], "has_more": False, "total": 0})

        branch_id_value = int(branch_id)
        if branch_id_value < 1 or branch_id_value > 2147483647:
            return JsonResponse({"results": [], "has_more": False, "total": 0})

        if not Sucursal.objects.filter(pk=branch_id_value).exists():
            return JsonResponse({"results": [], "has_more": False, "total": 0})

        excluded_ids = set()
        for value in (request.GET.get("excluded") or "").split(",")[:500]:
            clean_value = value.strip()
            if not re.fullmatch(r"[0-9]{1,10}", clean_value):
                continue
            parsed_value = int(clean_value)
            if 0 < parsed_value <= 2147483647:
                excluded_ids.add(parsed_value)

        # Formato compacto usado por la pantalla nueva: IDs ordenados como
        # deltas en base36 (p. ej. "a.2.1z"). Mantiene la URL muy por debajo
        # de los límites habituales de navegadores y proxies.
        compact_excluded = (request.GET.get("excluded_compact") or "")[:4000]
        running_id = 0
        for value in compact_excluded.split(".")[:500]:
            if not re.fullmatch(r"[0-9a-z]{1,7}", value):
                continue
            running_id += int(value, 36)
            if running_id < 1 or running_id > 2147483647:
                break
            excluded_ids.add(running_id)

        qs = (
            Producto.objects
            .select_related("categoria")
            .exclude(inventario__sucursalid_id=branch_id_value)
        )
        if excluded_ids:
            qs = qs.exclude(productoid__in=excluded_ids)

        for token in term.split():
            token_filter = (
                Q(nombre__icontains=token)
                | Q(codigo_de_barras__icontains=token)
            )
            if re.fullmatch(r"[0-9]{1,10}", token) and int(token) <= 2147483647:
                token_filter |= Q(productoid=int(token))
            qs = qs.filter(token_filter)

        paginator = Paginator(qs.order_by("nombre", "productoid"), self.page_size)
        page_obj = paginator.get_page(page)
        results = [{
            "id": product.productoid,
            "text": product.nombre,
            "barcode": product.codigo_de_barras or "",
            "category": product.categoria.nombre if product.categoria_id else "Sin categoría",
        } for product in page_obj.object_list]

        return JsonResponse({
            "results": results,
            "has_more": page_obj.has_next(),
            "total": paginator.count,
        })

class InventarioListView(LoginRequiredMixin, View):
    """Renderiza y filtra inventarios por sucursal (o modo global)."""

    template_name = "visualizar_inventarios.html"

    def get_context(self, request):
        """Devuelve contexto según el filtro POST (si lo hay)."""
        form         = InventarioFiltroForm(request.POST or None)
        sucursales   = Sucursal.objects.filter(inventario__isnull=False).distinct()
        sucursal_sel = None
        inventarios  = []
        global_mode  = False
        global_data  = []

        if form.is_valid():
            filtro = form.cleaned_data.get("sucursal")
            if filtro == "global":
                global_mode = True
                global_data = (Inventario.objects
                               .values("productoid__nombre")
                               .annotate(total_cantidad=Sum("cantidad"))
                               .order_by("productoid__nombre"))
            elif filtro:
                sucursal_sel = get_object_or_404(Sucursal, pk=int(filtro))
                inventarios  = (Inventario.objects
                                .filter(sucursalid=sucursal_sel)
                                .select_related("productoid"))
        return {
            "form"                : form,
            "sucursales"          : sucursales,
            "inventarios"         : inventarios,
            "inventario_global"   : global_mode,
            "inventario_global_data": global_data,
            "sucursal_seleccionada": sucursal_sel,
        }

    # GET y POST necesitan la misma lógica
    def get(self, request):
        return render(request, self.template_name, self.get_context(request))

    def post(self, request):
        return render(request, self.template_name, self.get_context(request))

class SucursalInventarioAutocompleteView(PaginatedAutocompleteMixin):
    """
    Autocompletado de sucursales que YA tienen inventario.
    En la primera página agrega la opción «Inventario Global».
    """
    model       = Sucursal
    text_field  = "nombre"
    id_field    = "sucursalid"

    # ── se filtra solo a sucursales con inventario ───────────────────────────
    def extra_filter(self, qs, request):
        #  opción A (sin Count) – más simple
        return qs.filter(inventario__isnull=False).distinct()

        #  opción B (con Count) – si prefieres una sola consulta
        # return qs.annotate(n=Count("inventario")).filter(n__gt=0)

    # ── se añade la opción «global» en la página 1 ────────────────────────────
    def get(self, request, *args, **kwargs):
        # llamamos al mixin ⇒ JsonResponse
        base_response = super().get(request, *args, **kwargs)
        data          = json.loads(base_response.content)   # → dict

        if int(request.GET.get("page", "1")) == 1:
            data["results"].insert(0, {"id": "global", "text": "Inventario Global"})

        return JsonResponse(data)


# ─────────────────────────────────────────────────────────────────────────────
# Editar Inventario  (CBV)
# ─────────────────────────────────────────────────────────────────────────────


class EditarInventarioView(LoginRequiredMixin, View):
    """
    GET  → muestra formulario precargado.
    POST →
      - action=add_item (AJAX):
          * si viene add_cantidad => suma atómica (F) a cantidad actual
            - si cantidad actual > 9000: BLOQUEA y pide contar antes
          * si no viene add_cantidad => set exacto (puede ser negativo o 0)
      - submit principal: merge (upsert SOLO lo enviado) SIN borrar faltantes.
    ✅ Permite cantidades negativas o 0.
    """
    template_name = "editar_inventario.html"

    # ---------- GET ----------
    def get(self, request, sucursal_id):
        sucursal = get_object_or_404(Sucursal, pk=sucursal_id)
        inventarios_existentes = (
            Inventario.objects
            .filter(sucursalid=sucursal)
            .select_related("productoid")
            .order_by("productoid__nombre")
        )

        form = EditarInventarioForm(initial={
            "sucursal": sucursal.pk,
            "sucursal_autocomplete": sucursal.nombre,
        })

        return render(request, self.template_name, {
            "form": form,
            "sucursal": sucursal,
            "inventarios": inventarios_existentes,
        })

    # ---------- POST ----------
    @transaction.atomic
    def post(self, request, sucursal_id):
        # ───── AJAX: agregar/actualizar un item ─────
        if request.POST.get("action") == "add_item":
            sucursal = get_object_or_404(Sucursal, pk=sucursal_id)

            productoid   = (request.POST.get("productoid") or "").strip()
            cantidad     = (request.POST.get("cantidad") or "").strip()       # Cantidad exacta
            add_cantidad = (request.POST.get("add_cantidad") or "").strip()   # Añadir cantidad (suma)

            errors = {}

            if not productoid or not productoid.isdigit():
                errors.setdefault("productoid", []).append({"message": "Debe seleccionar un producto válido."})

            def parse_int_nullable(val):
                val = (val or "").strip()
                if val == "":
                    return None
                try:
                    return int(val)  # permite negativos y 0
                except ValueError:
                    return "ERR"

            cantidad_int = parse_int_nullable(cantidad)
            add_int      = parse_int_nullable(add_cantidad)

            # Debe venir exacta o add
            if cantidad_int is None and add_int is None:
                errors.setdefault("cantidad", []).append({"message": "Ingrese Cantidad exacta o Añadir cantidad."})

            if cantidad_int == "ERR":
                errors.setdefault("cantidad", []).append({"message": "Cantidad exacta debe ser un entero (puede ser negativo o 0)."})
            if add_int == "ERR":
                errors.setdefault("add_cantidad", []).append({"message": "Añadir cantidad debe ser un entero (puede ser negativo o 0)."})

            if errors:
                return JsonResponse({"success": False, "errors": json.dumps(errors)}, status=400)

            pid = int(productoid)

            from mainApp.services.business_operations import BusinessOperationError, update_inventory_item
            try:
                result = update_inventory_item(
                    branch_id=sucursal.pk, product_id=pid,
                    quantity=add_int if add_int is not None else cantidad_int,
                    mode="sumar" if add_int is not None else "fijar",
                )
            except BusinessOperationError as exc:
                field = "add_cantidad" if add_int is not None else "cantidad"
                return JsonResponse({"success": False, "errors": json.dumps({
                    field: [{"message": str(exc)}],
                })}, status=400)
            messages.success(request, f"Producto actualizado en «{sucursal.nombre}».")
            return JsonResponse({"success": True, **result})

        # ───── Submit principal: MERGE (no eliminar faltantes) ─────
        form = EditarInventarioForm(request.POST)
        if not form.is_valid():
            errors = {
                fld: [{"message": e["message"]} for e in ferr]
                for fld, ferr in form.errors.get_json_data().items()
            }
            return JsonResponse({"success": False, "errors": json.dumps(errors)}, status=400)

        sucursal_destino = form.cleaned_data["sucursal"]
        raw_json         = form.cleaned_data["inventarios_temp"]

        try:
            payload = json.loads(raw_json or "[]")
        except json.JSONDecodeError:
            return JsonResponse({
                "success": False,
                "errors": json.dumps({
                    "inventarios_temp": [{"message": "Formato JSON inválido."}]
                })
            }, status=400)

        # ✅ Normaliza payload permitiendo 0 y negativos
        upserts = {}
        for item in payload:
            pid = item.get("productId")
            cant = item.get("cantidad")
            if pid is None or cant is None:
                continue
            try:
                pid_int = int(pid)
                cant_int = int(cant)
            except (ValueError, TypeError):
                continue
            upserts[str(pid_int)] = cant_int

        existentes = {
            str(obj.productoid_id): obj
            for obj in (Inventario.objects
                        .select_for_update()
                        .filter(sucursalid=sucursal_destino))
        }

        for pid_str, cant_int in upserts.items():
            if pid_str in existentes:
                inv = existentes[pid_str]
                inv.cantidad = cant_int
                inv.save(update_fields=["cantidad"])
            else:
                Inventario.objects.update_or_create(
                    productoid_id=int(pid_str),
                    sucursalid=sucursal_destino,
                    defaults={"cantidad": cant_int},
                )

        messages.success(
            request,
            f'Inventario de «{sucursal_destino.nombre}» actualizado (merge: sin eliminar productos no listados).'
        )
        return JsonResponse({
            "success": True,
            "redirect_url": reverse("visualizar_inventarios"),
        })

class InventarioItemAjaxView(LoginRequiredMixin, View):
    """
    GET /inventario/<sucursal_id>/item/?productoid=<id>
    Devuelve el inventario de SOLO ese producto en esa sucursal.
    ✅ Si no existe, cantidad = 0 (pero si existe puede ser negativa).
    """
    def get(self, request, sucursal_id):
        sucursal = get_object_or_404(Sucursal, pk=sucursal_id)
        pid = (request.GET.get("productoid") or "").strip()

        if not pid.isdigit():
            return JsonResponse({"success": False, "error": "productoid inválido."}, status=400)

        pid_int = int(pid)
        producto = get_object_or_404(
            Producto._base_manager.only("productoid", "nombre", "codigo_de_barras"),
            pk=pid_int
        )

        inv = (Inventario.objects
               .filter(sucursalid=sucursal, productoid_id=pid_int)
               .select_related("productoid")
               .only("inventarioid", "cantidad", "productoid__nombre")
               .first())

        return JsonResponse({
            "success": True,
            "exists": bool(inv),
            "inventario_id": inv.pk if inv else None,
            "product": {
                "id": producto.pk,
                "nombre": producto.nombre,
                "codigo_de_barras": getattr(producto, "codigo_de_barras", "") or "",
            },
            # ✅ devuelve tal cual, aunque sea 0 o negativa
            "cantidad": inv.cantidad if inv else 0,
        })


# ─────────────────────────────────────────────────────────────────────────────
# Autocomplete de SUCURSALES (modo editar)
# ─────────────────────────────────────────────────────────────────────────────
class SucursalInventarioAutocompleteEditarView(PaginatedAutocompleteMixin):
    model      = Sucursal
    text_field = "nombre"
    id_field   = "sucursalid"
    per_page   = 50

    def extra_filter(self, qs, request):
        current_id = request.GET.get("current_sucursal_id")
        if current_id and current_id.isdigit():
            qs = qs.filter(Q(pk=current_id) | Q(inventario__isnull=True))
        else:
            qs = qs.filter(inventario__isnull=True)
        return qs.distinct()

    # Añadimos el método «global» solo si lo necesitas; aquí NO se agrega.


# ─────────────────────────────────────────────────────────────────────────────
# Autocomplete de PRODUCTOS (excluye IDs ya listados)
# ─────────────────────────────────────────────────────────────────────────────


class _ProductoBaseAutocomplete(LoginRequiredMixin, View):
    page_size = 30

    def base_qs(self):
        return Producto._base_manager.all().only("productoid", "nombre", "codigo_de_barras")

    def paginate(self, qs, page):
        paginator = Paginator(qs, self.page_size)
        page_obj = paginator.get_page(page)
        results = [{
            "id": p.productoid,
            "text": p.nombre,
            "barcode": getattr(p, "codigo_de_barras", "") or "",
        } for p in page_obj.object_list]
        return JsonResponse({
            "results": results,
            "pagination": {"more": page_obj.has_next()}
        })


class ProductoInventarioBuscarNombreView(_ProductoBaseAutocomplete):
    def get(self, request, *args, **kwargs):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        qs = self.base_qs()
        if term:
            qs = qs.filter(nombre__icontains=term)
        qs = qs.order_by("nombre")
        return self.paginate(qs, page)


class ProductoInventarioBuscarBarrasView(_ProductoBaseAutocomplete):
    def get(self, request, *args, **kwargs):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        qs = self.base_qs()
        if term:
            qs = qs.filter(Q(codigo_de_barras__startswith=term) | Q(codigo_de_barras__icontains=term))
        qs = qs.order_by("codigo_de_barras", "nombre")
        return self.paginate(qs, page)


class ProductoInventarioBuscarIdView(_ProductoBaseAutocomplete):
    def get(self, request, *args, **kwargs):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        if not term.isdigit():
            return JsonResponse({"results": [], "pagination": {"more": False}})

        pid = int(term)
        qs = self.base_qs().filter(productoid=pid).order_by("nombre")
        return self.paginate(qs, page)



@login_required
def eliminar_producto_inventario_view(request, inventario_id):
    """Eliminar un registro de inventario vía AJAX."""
    if request.method == "POST":
        inventario = get_object_or_404(Inventario, pk=inventario_id)
        producto_nombre = inventario.productoid.nombre
        inventario.delete()
        return JsonResponse({
            "success": True,
            "message": f'Producto "{producto_nombre}" eliminado exitosamente.'
        })
    return JsonResponse({"success": False, "message": "Método no permitido."}, status=405)


class ProveedorCreateView(LoginRequiredMixin, View):
    """
    Crea un proveedor vía AJAX:
      • GET  → renderiza formulario
      • POST → devuelve JSON {success, message|errors}
    """
    template_name = "agregar_proveedor.html"

    def get(self, request):
        return render(request, self.template_name, {"form": ProveedorForm()})

    @transaction.atomic
    def post(self, request):
        form = ProveedorForm(request.POST)
        if form.is_valid():
            form.save()
            return JsonResponse({
                "success": True,
                "message": "Proveedor agregado exitosamente."
            })
        # form.errors es un ErrorDict → .get_json_data() lista mensajes y códigos
        return JsonResponse({
            "success": False,
            "errors": form.errors.get_json_data()
        }, status=400)


class ProveedorListView(LoginRequiredMixin, ListView):
    """Lista de proveedores (lectura únicamente)."""
    model               = Proveedor
    template_name       = "visualizar_proveedores.html"
    context_object_name = "proveedores"
    paginate_by         = 0          # paginación la maneja DataTables

@login_required
def eliminar_proveedor(request, proveedor_id):
    proveedor = get_object_or_404(Proveedor, proveedorid=proveedor_id)
    if request.method == 'POST':
        proveedor.delete()
        messages.success(request, 'El proveedor ha sido eliminado exitosamente.')
        return redirect('visualizar_proveedores')
    # Si la solicitud no es POST se vuelve a renderizar la página
    return render(request, 'visualizar_proveedores.html', {'proveedores': Proveedor.objects.all()})


class ProveedorUpdateView(LoginRequiredMixin, View):
    """
    Edición de proveedor con soporte AJAX.
    – GET  → renderiza el formulario.
    – POST → valida + responde JSON (success | errors)
    """

    def get(self, request, proveedor_id: int):
        proveedor = get_object_or_404(Proveedor, pk=proveedor_id)
        form      = EditarProveedorForm(instance=proveedor)
        return render(
            request,
            "editar_proveedor.html",
            {"form": form, "proveedor": proveedor},
        )

    def post(self, request, proveedor_id: int):
        proveedor = get_object_or_404(Proveedor, pk=proveedor_id)
        form      = EditarProveedorForm(request.POST, instance=proveedor)

        if form.is_valid():
            form.save()

            # el “flash” se mostrará al volver a la lista
            request.session["flash-prov"] = "Proveedor actualizado exitosamente."

            return JsonResponse(
                {
                    "success": True,
                    "redirect_url": reverse("visualizar_proveedores"),
                }
            )

        # serializamos los errores tal cual los genera Django
        return JsonResponse(
            {
                "success": False,
                "errors": form.errors.get_json_data(),
            }
        )



@method_decorator(transaction.atomic, name="dispatch")
class PreciosProveedorCreateAJAXView(LoginRequiredMixin, View):
    template_name = "agregar_productos_precios_proveedor.html"
    form_class    = PreciosProveedorForm

    # ---------- GET ----------
    def get(self, request):
        form = self.form_class()
        sin_precios = (
            Proveedor.objects
                     .annotate(p_count=Count("preciosproveedor"))
                     .filter(p_count=0)
        )
        if not sin_precios.exists():
            messages.error(request, "Todos los proveedores ya tienen precios cargados.")

        ctx = {"form": form, "proveedores": sin_precios}
        return render(request, self.template_name, ctx)

    # ---------- POST ----------
    def post(self, request):
        form = self.form_class(request.POST)

        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors" : json.dumps(form.errors.get_json_data(escape_html=True))
            })

        proveedor = form.cleaned_data["proveedor"]
        raw_json  = request.POST.get("precios_temp", "[]")

        try:
            items = json.loads(raw_json)
        except json.JSONDecodeError:
            items = []

        if not items:
            return JsonResponse({
                "success": False,
                "errors": json.dumps({
                    "precios_temp": [{"message": "Debe agregar al menos un producto."}]
                })
            })

        batch = []
        for it in items:
            pid   = it.get("productId")
            price = it.get("price")

            # validaciones mínimas
            if not (pid and price):
                continue
            try:
                precio_dec = Decimal(price)
                if precio_dec <= 0:
                    raise ValidationError("Precio no válido")
            except Exception:
                continue

            producto = get_object_or_404(Producto, pk=pid)

            # evitar duplicados
            if PreciosProveedor.objects.filter(
                    productoid=producto, proveedorid=proveedor).exists():
                continue

            batch.append(PreciosProveedor(
                productoid=producto,
                proveedorid=proveedor,
                precio=precio_dec
            ))

        if not batch:
            return JsonResponse({
                "success": False,
                "errors": json.dumps({
                    "__all__": [{"message": "Nada que guardar."}]
                })
            })

        PreciosProveedor.objects.bulk_create(batch)
        return JsonResponse({"success": True})


# ──────────────────────────────────────────────────────────────
# 2. Autocompletados (mismo patrón que inventario)
# ──────────────────────────────────────────────────────────────
class ProveedorSinPreciosAutocomplete(PaginatedAutocompleteMixin):
    """
    • Devuelve todos los proveedores SIN precios
    • + el proveedor indicado en ?current=<id> (aunque tenga precios)
    """
    model = Proveedor    # el mixin usa id_field y text_field por defecto

    def extra_filter(self, qs, request):
        sin_precios = qs.annotate(cnt=Count("preciosproveedor")).filter(cnt=0)

        cur = request.GET.get("current", "").strip()
        if cur.isdigit():
            sin_precios = sin_precios | qs.filter(pk=cur)

        return sin_precios.distinct()


class ProductoExcludingAutocomplete(PaginatedAutocompleteMixin):
    """Productos excluyendo IDs ya listados en el front (query param excluded)."""
    model     = Producto
    id_field  = "productoid"

    def extra_filter(self, qs, request):
        excluded = request.GET.get("excluded", "")
        ids      = [int(x) for x in excluded.split(",") if x.isdigit()]
        return qs.exclude(productoid__in=ids) if ids else qs


class PreciosProveedorListView(LoginRequiredMixin, View):
    template_name = "visualizar_productos_precios_proveedores.html"

    # ---------- GET ----------
    def get(self, request):
        ctx = self._base_context()
        return render(request, self.template_name, ctx)

    # ---------- POST (filtro) ----------
    def post(self, request):
        ctx = self._base_context()
        pid = request.POST.get("proveedor")
        if pid:
            ctx["proveedor_seleccionado"] = prov = get_object_or_404(Proveedor, pk=pid)
            ctx["productos_precios"] = (
                PreciosProveedor.objects.filter(proveedorid=prov)
            )
        return render(request, self.template_name, ctx)

    # ---------- contexto común ----------
    def _base_context(self):
        proveedores = (
            Proveedor.objects.annotate(num=Count("preciosproveedor"))
                             .filter(num__gt=0)
        )
        return {
            "proveedores": proveedores,
            "productos_precios": None,
            "proveedor_seleccionado": None,
        }


class ProveedorConProductosAutocomplete(PaginatedAutocompleteMixin):
    """
    • Devuelve únicamente los proveedores que YA tienen al menos un
      producto en la tabla `PreciosProveedor`.
    • Soporta paginación (`page`, `per_page`) y búsqueda (`term`)
      exactamente igual que los demás autocompletes de la app.
    """
    model       = Proveedor
    text_field  = "nombre"        # lo que verá el usuario
    id_field    = "proveedorid"   # value que se enviará al servidor
    per_page    = 10              # por coherencia con tus otros autocompletes

    # ——— filtro adicional ———
    def extra_filter(self, qs, request):
        """
        · El mixin ya aplica «term» y la paginación.
        · Aquí sólo restringimos a “con productos”.
        """
        return (
            qs.filter(preciosproveedor__isnull=False)   # al menos un registro
              .distinct()
              .order_by("nombre")
        )


@login_required
def eliminar_precio_proveedor_view(request, id):
    if request.method == 'POST':
        precio_proveedor = get_object_or_404(PreciosProveedor, pk=id)
        nombre_producto = precio_proveedor.productoid.nombre
        precio_proveedor.delete()
        return JsonResponse({'success': True, 'message': f'Producto "{nombre_producto}" eliminado correctamente.'})
    return JsonResponse({'success': False, 'message': 'Error al eliminar el producto.'})


@method_decorator(transaction.atomic, name="dispatch")
class PreciosProveedorUpdateAJAXView(LoginRequiredMixin, View):
    """
    · GET  →  muestra el formulario con los productos del proveedor.
    · POST →  guarda los cambios recibidos en `precios_temp` (JSON):
              crea / actualiza / elimina, y si el usuario cambió
              de proveedor, desvincula todos los productos del anterior.
    """
    template_name = "editar_productos_precios_proveedor.html"
    form_class    = EditarPreciosProveedorForm

    # ---------- GET ----------
    def get(self, request, proveedor_id):
        proveedor = get_object_or_404(Proveedor, pk=proveedor_id)

        # --- productos actuales -> JSON que inyectamos al JS ---
        existentes = (
            PreciosProveedor.objects
            .filter(proveedorid=proveedor)
            .select_related("productoid")
        )
        productos_json = json.dumps([
            {
                "productId"  : pp.productoid_id,
                "productName": pp.productoid.nombre,
                "price"      : str(pp.precio),
            } for pp in existentes
        ])

        form = self.form_class(initial={
            "proveedor_autocomplete": proveedor.nombre,
            "proveedor"             : proveedor.pk,
        })

        ctx = {
            "form"                     : form,
            "proveedor"                : proveedor,
            "productos_existentes_json": productos_json,
        }
        return render(request, self.template_name, ctx)

    # ---------- POST ----------
    def post(self, request, proveedor_id):
        old_prov = get_object_or_404(Proveedor, pk=proveedor_id)   # (1) URL
        form     = self.form_class(request.POST)

        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors" : json.dumps(form.errors.get_json_data(escape_html=True))
            })

        new_prov = form.cleaned_data["proveedor"]                  # (2) HIDDEN
        prov_has_changed = old_prov.pk != new_prov.pk              # (3) ¿cambió?

        # ───── si cambió, borramos TODO lo del proveedor anterior ─────
        if prov_has_changed:
            PreciosProveedor.objects.filter(proveedorid=old_prov).delete()

        prov = new_prov  # a partir de aquí siempre trabajamos con 'prov'

        # ---------- 1) JSON entrante ----------
        raw_json = request.POST.get("precios_temp", "[]")
        try:
            nuevos = json.loads(raw_json)
        except json.JSONDecodeError:
            nuevos = []

        # ---------- 2) normalizar ----------
        nuevos_map = {}
        for it in nuevos:
            pid, price = it.get("productId"), it.get("price")
            if not (pid and price):
                continue
            try:
                precio_dec = Decimal(price)
                if precio_dec <= 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                continue
            nuevos_map[str(pid)] = precio_dec

        # ---------- 3) registros existentes del proveedor ----------
        existentes_qs   = PreciosProveedor.objects.filter(proveedorid=prov)
        existentes_dict = {str(pp.productoid_id): pp for pp in existentes_qs}

        to_create, to_update = [], []

        # ---------- 4) create / update ----------
        for pid, new_price in nuevos_map.items():
            if pid in existentes_dict:
                obj = existentes_dict.pop(pid)      # ya existe → quizás actualizar
                if obj.precio != new_price:
                    obj.precio = new_price
                    to_update.append(obj)
            else:                                   # nuevo
                to_create.append(
                    PreciosProveedor(
                        proveedorid   = prov,
                        productoid_id = int(pid),
                        precio        = new_price
                    )
                )

        # ---------- 5) delete (los que quedaron fuera del JSON) ----------
        if existentes_dict:
            PreciosProveedor.objects.filter(pk__in=existentes_dict).delete()

        # ---------- 6) bulk ops ----------
        if to_create:
            PreciosProveedor.objects.bulk_create(to_create)
        if to_update:
            PreciosProveedor.objects.bulk_update(to_update, ["precio"])

        messages.success(
            request,
            f"Productos y precios actualizados exitosamente para «{prov.nombre}»."
        )
        return JsonResponse({
            "success"     : True,
            "redirect_url": reverse("visualizar_productos_precios_proveedores")
        })

@method_decorator(transaction.atomic, name="dispatch")
class PuntosPagoCreateAJAXView(LoginRequiredMixin, View):
    """
    · GET  →  formulario + DataSet inicial.
    · POST →  crea puntos de pago a partir de `puntos_temp` (JSON).
              Responde {success, errors}
    """
    template_name = "agregar_punto_pago.html"
    form_class    = PuntosPagoForm

    # ---------- GET ----------
    def get(self, request):
        form = self.form_class()

        sin_pp = (Sucursal.objects
                  .annotate(pp_count=Count("puntospago"))
                  .filter(pp_count=0))

        if not sin_pp.exists():
            messages.error(request, "Todas las sucursales ya tienen puntos de pago.")

        ctx = {"form": form, "sucursales": sin_pp}
        return render(request, self.template_name, ctx)

    # ---------- POST ----------
    def post(self, request):
        form = self.form_class(request.POST)

        # 1) Val. básica del formulario
        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors" : json.dumps(form.errors.get_json_data(escape_html=True))
            })

        sucursal = form.cleaned_data["sucursal"]
        raw_json = request.POST.get("puntos_temp", "[]")

        # 2) Parse JSON
        try:
            items = json.loads(raw_json)
        except json.JSONDecodeError:
            items = []

        if not items:
            return JsonResponse({
                "success": False,
                "errors" : json.dumps({
                    "puntos_temp": [{"message": "Debe agregar al menos un punto de pago."}]
                })
            })

        # 3) Construir lote
        batch = []
        for it in items:
            nombre  = (it.get("nombre") or "").strip()
            descr   = (it.get("descripcion") or "").strip()
            caja    = it.get("dinerocaja") or "0"

            if not nombre:
                continue

            # evitar duplicados
            if PuntosPago.objects.filter(sucursalid=sucursal, nombre__iexact=nombre).exists():
                return JsonResponse({
                    "success": False,
                    "errors" : json.dumps({
                        "nombre": [{"message": f'«{nombre}» ya existe en la sucursal.'}]
                    })
                })

            try:
                caja_dec = Decimal(caja)
                if caja_dec < 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                caja_dec = Decimal("0")

            batch.append(PuntosPago(
                sucursalid = sucursal,
                nombre     = nombre,
                descripcion= descr,
                dinerocaja = caja_dec
            ))

        if not batch:
            return JsonResponse({
                "success": False,
                "errors" : json.dumps({
                    "__all__": [{"message": "Nada que guardar."}]
                })
            })

        # 4) Guardar
        PuntosPago.objects.bulk_create(batch)
        return JsonResponse({"success": True})


# ────────────────────────────────────────────────
# ②  Autocomplete  Sucursales sin Puntos-de-Pago
# ────────────────────────────────────────────────
class SucursalSinPuntoPagoAutocomplete(PaginatedAutocompleteMixin):
    model      = Sucursal
    text_field = "nombre"
    id_field   = "sucursalid"

    def extra_filter(self, qs, request):
        """
        Devuelve sólo las sucursales que aún NO tienen puntos de pago.
        """
        return (
            qs.annotate(pp_count=Count("puntospago"))
              .filter(pp_count=0)
              .order_by("nombre")
        )


class PuntosPagoListView(LoginRequiredMixin, View):
    """Listado + filtro por sucursal que YA tiene puntos de pago"""

    template_name = "visualizar_puntos_pago.html"

    # ---------- GET ----------
    def get(self, request):
        ctx = self._base_context()
        return render(request, self.template_name, ctx)

    # ---------- POST (filtro) ----------
    def post(self, request):
        ctx = self._base_context()
        sid = request.POST.get("sucursal")
        if sid:
            ctx["sucursal_seleccionada"] = suc = get_object_or_404(Sucursal, pk=sid)
            ctx["puntos_pago"] = PuntosPago.objects.filter(sucursalid=suc)
        return render(request, self.template_name, ctx)

    # ---------- contexto común ----------
    def _base_context(self):
        sucursales = (
            Sucursal.objects.annotate(num=Count("puntospago"))
                            .filter(num__gt=0)
        )
        return {
            "sucursales"          : sucursales,
            "puntos_pago"         : None,
            "sucursal_seleccionada": None,
        }

@login_required
def eliminar_punto_pago_view(request, puntopagoid):
    if request.method == 'POST':
        try:
            punto_pago = get_object_or_404(PuntosPago, pk=puntopagoid)
            nombre_punto = punto_pago.nombre
            punto_pago.delete()
            return JsonResponse({
                'success': True,
                'message': f'Punto de pago "{nombre_punto}" eliminado correctamente.'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Error al eliminar el punto de pago: {str(e)}'
            })
    return JsonResponse({'success': False, 'message': 'Método no permitido.'})

class SucursalConPuntosAutocomplete(PaginatedAutocompleteMixin):
    """
    Autocomplete ▸ solo sucursales que YA tienen al menos un Punto de Pago.
    Conserva term, page, per_page y JSON estándar.
    """
    model        = Sucursal
    label_field  = "nombre"
    per_page     = 10

    def extra_filter(self, qs, request):
        sub = PuntosPago.objects.filter(sucursalid=OuterRef("pk"))
        return (
            qs.annotate(has_pp=Exists(sub))        # True si existe ≥1 punto
              .filter(has_pp=True)                 # ← elimina sucursales vacías
              .order_by("nombre")                  # orden alfabético consistente
        )

@method_decorator(login_required, name="dispatch")
@method_decorator(transaction.atomic,  name="dispatch")
class PuntosPagoUpdateAJAXView(View):
    template_name = "editar_puntos_pago.html"
    form_class    = PuntosPagoEditarForm

    # ---------- GET ----------
    def get(self, request, sucursal_id):
        sucursal = get_object_or_404(Sucursal, pk=sucursal_id)

        puntos_qs = (
            PuntosPago.objects
                      .filter(sucursalid=sucursal)
                      .values("puntopagoid", "nombre", "descripcion", "dinerocaja")
        )
        puntos = [
            {
                "id"         : p["puntopagoid"],
                "nombre"     : p["nombre"],
                "descripcion": p["descripcion"] or "",
                "dinerocaja" : float(p["dinerocaja"] or 0),
            }
            for p in puntos_qs
        ]

        form = self.form_class(initial={
            "sucursal"             : sucursal.pk,
            "sucursal_autocomplete": sucursal.nombre,
        })

        return render(request, self.template_name, {
            "form"       : form,
            "sucursal"   : sucursal,
            "puntos_json": json.dumps(puntos),
        })

    # ---------- POST ----------
    @transaction.atomic
    def post(self, request, sucursal_id):
        old_suc = get_object_or_404(Sucursal, pk=sucursal_id)
        form    = self.form_class(request.POST, initial={"sucursal": old_suc.pk})

        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors" : json.dumps(form.errors.get_json_data(escape_html=True))
            })

        new_suc = form.cleaned_data["sucursal"]  # instancia

        # JSON de la tabla
        try:
            items = json.loads(request.POST.get("puntos_temp", "[]"))
        except json.JSONDecodeError:
            items = []

        if not items:
            return JsonResponse({
                "success": False,
                "errors" : json.dumps({
                    "puntos_temp": [{"message": "Debe agregar al menos un punto de pago."}]
                })
            })

        # helpers
        norm = lambda s: (s or "").strip().casefold()

        # existentes en sucursal origen (para eliminar los que no vengan)
        existentes_origen = {
            pp.puntopagoid: pp
            for pp in PuntosPago.objects.select_for_update().filter(sucursalid=old_suc)
        }

        # existentes por nombre en sucursal destino (para “merge” al crear)
        existentes_dest_por_nombre = {
            norm(pp.nombre): pp
            for pp in PuntosPago.objects.select_for_update().filter(sucursalid=new_suc)
        }

        keep_ids, to_create = set(), []

        for it in items:
            pid    = it.get("id")
            nombre = (it.get("nombre") or "").strip()
            descr  = (it.get("descripcion") or "").strip()
            caja   = it.get("dinerocaja") or "0"

            if not nombre:
                # OJO: esta validación es por ítem de la tabla, no por el input de arriba
                return JsonResponse({
                    "success": False,
                    "errors" : json.dumps({
                        "puntos_temp": [{"message": "Hay una fila sin nombre en la tabla."}]
                    })
                })

            try:
                caja_dec = Decimal(str(caja))
                if caja_dec < 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                caja_dec = Decimal("0")

            # ---------- UPDATE ----------
            if pid:
                pid = int(pid)
                keep_ids.add(pid)
                obj = existentes_origen.get(pid)

                if not obj:
                    # el ID ya no existe en BD: lo tratamos como nuevo
                    # y seguimos la rama CREATE (ver abajo) sin error
                    pid = None
                else:
                    name_changed = norm(obj.nombre) != norm(nombre)
                    suc_changed  = obj.sucursalid_id != new_suc.pk

                    if name_changed or suc_changed:
                        # ¿Hay otro con el mismo nombre en la sucursal destino?
                        dup = PuntosPago.objects.filter(
                            sucursalid=new_suc, nombre__iexact=nombre
                        ).exclude(puntopagoid=pid).first()
                        if dup:
                            # En lugar de error, “fusionamos” al duplicado
                            dup.descripcion = descr
                            dup.dinerocaja  = caja_dec
                            dup.save(update_fields=["descripcion", "dinerocaja"])
                            keep_ids.add(dup.puntopagoid)
                            # y este lo marcamos para borrar si venía de old_suc
                            continue

                    # actualización normal
                    obj.sucursalid  = new_suc
                    obj.nombre      = nombre
                    obj.descripcion = descr
                    obj.dinerocaja  = caja_dec
                    obj.save()
                    continue  # next item

            # ---------- CREATE ----------
            if not pid:
                name_key = norm(nombre)
                if name_key in existentes_dest_por_nombre:
                    # Si ya existe en la sucursal destino con ese nombre,
                    # lo tratamos como UPDATE (merge), no como error.
                    obj = existentes_dest_por_nombre[name_key]
                    obj.descripcion = descr
                    obj.dinerocaja  = caja_dec
                    obj.save(update_fields=["descripcion", "dinerocaja"])
                    keep_ids.add(obj.puntopagoid)
                else:
                    to_create.append(PuntosPago(
                        sucursalid=new_suc, nombre=nombre,
                        descripcion=descr, dinerocaja=caja_dec
                    ))

        # eliminar los que ya no vienen (solo de la sucursal origen)
        delete_ids = [pk for pk in existentes_origen if pk not in keep_ids]
        if delete_ids:
            PuntosPago.objects.filter(puntopagoid__in=delete_ids).delete()

        if to_create:
            PuntosPago.objects.bulk_create(to_create)

        messages.success(request, "Puntos de pago actualizados exitosamente.")
        return JsonResponse({
            "success"     : True,
            "redirect_url": reverse("visualizar_puntos_pago")
        })

class SucursalEditarPuntoPagoAutocomplete(PaginatedAutocompleteMixin):
    """
    Devuelve:
      • la sucursal actual   (?current_sucursal_id=…)
      • + las sucursales que NO tienen puntos de pago
    """
    model       = Sucursal
    label_field = "nombre"
    per_page    = 10   # el mixin hace la paginación

    # ------------ filtro extra ------------
    def extra_filter(self, qs, request):
        term        = request.GET.get("term", "").strip()
        current_id  = request.GET.get("current_sucursal_id", "")

        # ¿la sucursal tiene puntos de pago?
        sub = PuntosPago.objects.filter(sucursalid=OuterRef("pk"))
        qs  = qs.annotate(has_pp=Exists(sub))

        # • sin puntos de pago                 OR
        # • la sucursal actual (si el parámetro es válido)
        filtro = Q(has_pp=False)
        if current_id.isdigit():
            filtro |= Q(pk=current_id)

        qs = qs.filter(filtro)

        if term:
            qs = qs.filter(nombre__icontains=term)

        return qs.order_by("nombre")


def _lock_user_and_web_master_count(user_id):
    """Bloquea el estado administrativo y devuelve usuario, rol y WMs activos."""
    roles = list(
        Rol.objects.select_for_update().only("pk", "nombre").order_by("pk")
    )
    role_names = {role.pk: role.nombre for role in roles}
    web_master_role_ids = [
        role.pk
        for role in roles
        if normalize_permission_key(role.nombre) in WEB_MASTER_ROLE_NAMES
    ]
    active_web_masters = list(
        Usuario.objects
        .select_for_update()
        .filter(is_active=True, rolid_id__in=web_master_role_ids)
        .order_by("pk")
    )
    target = next(
        (user for user in active_web_masters if user.pk == user_id),
        None,
    )
    if target is None:
        target = get_object_or_404(
            Usuario.objects.select_for_update(),
            pk=user_id,
        )
    return target, role_names.get(target.rolid_id, ""), len(active_web_masters)


def _can_manage_role(actor, role):
    return (
        is_web_master_role(actor)
        or not is_privileged_role_name(getattr(role, "nombre", ""))
    )


def _manageable_roles_queryset(queryset, actor):
    if is_web_master_role(actor):
        return queryset
    privileged_ids = [
        role.pk
        for role in queryset.only("pk", "nombre")
        if is_privileged_role_name(role.nombre)
    ]
    return queryset.exclude(pk__in=privileged_ids)


def _can_manage_user_permissions(actor, target_user):
    target_role = getattr(target_user, "rolid", None)
    return target_role is None or _can_manage_role(actor, target_role)


class RolCreateAJAXView(LoginRequiredMixin, FormView):
    """
    • GET  → renderiza formulario clásico
    • POST → alta AJAX; responde JSON {success, message | errors}
    """
    template_name = "agregar_rol.html"
    form_class    = RolForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["allow_privileged_roles"] = is_web_master_role(self.request.user)
        return kwargs

    # ---------- POST OK ----------
    def form_valid(self, form):
        rol = form.save()
        clear_permission_cache()

        # Llamada AJAX (fetch) → devolvemos JSON
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "message": "Rol agregado exitosamente.",
                "rol": {
                    "id":   rol.pk,
                    "name": rol.nombre
                }
            })

        # Petición clásica → redirección donde corresponda
        return redirect("listar_roles")  # ajusta a tu flujo

    # ---------- POST errores ----------
    def form_invalid(self, form):
        return JsonResponse(
            {"success": False, "errors": form.errors.get_json_data()},
            status=400
        )


class RolListView(LoginRequiredMixin, ListView):
    """
    Muestra la tabla de roles con DataTable.
    """
    template_name       = "visualizar_roles.html"
    model               = Rol
    context_object_name = "roles"


class RolUpdateAJAXView(LoginRequiredMixin, UpdateView):
    """
    ▸ Edita un rol vía AJAX manteniendo la UX de ‘Editar Sucursal’.
    """
    model         = Rol
    pk_url_kwarg  = "rol_id"
    form_class    = RolEditarForm
    template_name = "editar_rol.html"
    success_url   = reverse_lazy("visualizar_roles")

    def dispatch(self, request, *args, **kwargs):
        if not getattr(request.user, "is_authenticated", False):
            return super().dispatch(request, *args, **kwargs)
        role = get_object_or_404(Rol, pk=kwargs.get("rol_id"))
        if is_privileged_role_name(role.nombre) and not is_web_master_role(request.user):
            return HttpResponseForbidden("Solo un Web Master puede modificar este rol.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["allow_privileged_roles"] = is_web_master_role(self.request.user)
        return kwargs

    # -------- AJAX OK --------
    def form_valid(self, form):
        self.object = form.save()
        clear_permission_cache()
        msg = f'Rol «{self.object.nombre}» actualizado correctamente.'
        # Siempre guardar el mensaje (aparecerá tras la redirección)
        messages.success(self.request, msg)

        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "message": msg,
                "redirect_url": str(self.success_url),
            })
        return super().form_valid(form)

    def form_invalid(self, form):
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400,
            )
        return super().form_invalid(form)


@login_required
@require_POST
def eliminar_rol_view(request, rol_id):
    rol = get_object_or_404(Rol, pk=rol_id)
    normalized_role = normalize_permission_key(rol.nombre)
    if normalized_role in {"web_master", "webmaster"}:
        return HttpResponseForbidden("El rol Web Master está protegido y no puede eliminarse.")
    if is_privileged_role_name(rol.nombre) and not is_web_master_role(request.user):
        return HttpResponseForbidden("Solo un Web Master puede eliminar este rol.")
    nombre_rol = rol.nombre
    rol.delete()
    clear_permission_cache()
    messages.success(request, f'Se eliminó el rol "{nombre_rol}" correctamente.')
    return redirect('visualizar_roles')


class UsuarioCreateAJAXView(LoginRequiredMixin, FormView):
    template_name = "agregar_usuario.html"
    form_class    = UsuarioForm
    success_url   = reverse_lazy("visualizar_usuarios")   # ajusta la URL si existe

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["allow_privileged_roles"] = is_web_master_role(self.request.user)
        return kwargs

    # ----- POST ↩︎ JSON ----------------------------------------------------
    def form_valid(self, form):
        usuario = form.save()
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "message": "Usuario creado exitosamente.",
                "redirect_url": str(self.success_url),
            })
        messages.success(self.request, "Usuario creado exitosamente.")
        return redirect(self.success_url)

    def form_invalid(self, form):
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400
            )
        return self.render_to_response(self.get_context_data(form=form))


# ──────────────────────────────────────────────────────────────────
#  Autocomplete «Rol»
# ──────────────────────────────────────────────────────────────────
class RolAutocompleteView(PaginatedAutocompleteMixin):
    """
    Devuelve roles paginados para el componente de autocompletado.
    """
    model      = Rol
    text_field = "nombre"
    id_field   = "rolid"
    per_page   = 10

    def extra_filter(self, qs, request):
        return _manageable_roles_queryset(qs, request.user)


class UsuarioListView(LoginRequiredMixin, ListView):
    """
    Muestra los usuarios en una tabla paginada con DataTables.

    • `select_related('rolid')` evita el N+1 al traer el Rol.
    • Se ordena alfabéticamente por nombre de usuario.
    • `context_object_name = "usuarios"` → variable en la plantilla.
    """

    model               = Usuario
    template_name       = "visualizar_usuarios.html"
    context_object_name = "usuarios"
    paginate_by         = 50

    def get_queryset(self):
        return (
            Usuario.objects
            .select_related("rolid")
            .order_by("nombreusuario")
        )

@login_required
@require_POST
@transaction.atomic
def eliminar_usuario_view(request, usuarioid):
    usuario, target_role, active_web_master_count = (
        _lock_user_and_web_master_count(usuarioid)
    )
    if usuario.pk == request.user.pk:
        return HttpResponseForbidden("No puedes eliminar tu propio usuario.")
    if is_privileged_role_name(target_role) and not is_web_master_role(request.user):
        return HttpResponseForbidden("Solo un Web Master puede eliminar este usuario.")
    if (
        usuario.is_active
        and normalize_permission_key(target_role) in WEB_MASTER_ROLE_NAMES
        and active_web_master_count <= 1
    ):
        return HttpResponseForbidden(
            "No se puede eliminar el último Web Master activo."
        )
    nombre_usuario = usuario.nombreusuario
    usuario.delete()
    messages.success(request, f'Usuario "{nombre_usuario}" eliminado exitosamente.')
    return redirect('visualizar_usuarios')


class UsuarioUpdateAJAXView(LoginRequiredMixin, UpdateView):
    """
    Vista de actualización de usuarios:

    • GET  → Renderiza el formulario “editar_usuario.html”.
    • POST →   – Fetch/AJAX  ⇒ JSON   (success / errors)
               – Navegación   ⇒ redirect + messages.

    save() del formulario ya gestiona el cambio de contraseña.
    """
    model         = Usuario
    form_class    = UsuarioEditarForm
    template_name = "editar_usuario.html"
    pk_url_kwarg  = "usuario_id"              # /usuarios/editar/<usuario_id>/

    def dispatch(self, request, *args, **kwargs):
        if not getattr(request.user, "is_authenticated", False):
            return super().dispatch(request, *args, **kwargs)
        target = get_object_or_404(
            Usuario.objects.select_related("rolid"),
            pk=kwargs.get("usuario_id"),
        )
        target_role = getattr(getattr(target, "rolid", None), "nombre", "")
        if is_privileged_role_name(target_role) and not is_web_master_role(request.user):
            return HttpResponseForbidden("Solo un Web Master puede modificar este usuario.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["allow_privileged_roles"] = is_web_master_role(self.request.user)
        return kwargs

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _is_ajax(request) -> bool:
        return request.headers.get("x-requested-with") == "XMLHttpRequest"

    # ---------------------------------------------------------------- context
    def get_context_data(self, **kwargs):
        """Inyectamos la lista de campos de contraseña para el bucle del template."""
        ctx = super().get_context_data(**kwargs)
        frm = ctx["form"]
        ctx["password_fields"] = [frm["contraseña"], frm["confirmar_contraseña"]]
        return ctx

    # ---------------------------------------------------------------- POST
    def form_valid(self, form):
        with transaction.atomic():
            usuario_actual, role_name, active_web_master_count = (
                _lock_user_and_web_master_count(self.object.pk)
            )
            new_role = form.cleaned_data.get("rolid")
            is_current_web_master = (
                usuario_actual.is_active
                and normalize_permission_key(role_name)
                in WEB_MASTER_ROLE_NAMES
            )
            is_new_web_master = (
                new_role is not None
                and normalize_permission_key(new_role.nombre)
                in WEB_MASTER_ROLE_NAMES
            )
            if (
                is_current_web_master
                and not is_new_web_master
                and active_web_master_count <= 1
            ):
                form.add_error(
                    "rolid",
                    "No se puede cambiar el rol del último Web Master activo.",
                )
                return self.form_invalid(form)

            form.instance = usuario_actual
            usuario = form.save()
            self.object = usuario

        if self._is_ajax(self.request):
            return JsonResponse({
                "success"     : True,
                "redirect_url": reverse("visualizar_usuarios"),
                "nombre"      : usuario.nombreusuario,
            })

        messages.success(
            self.request,
            f'Usuario «{usuario.nombreusuario}» actualizado correctamente.'
        )
        return super().form_valid(form)

    def form_invalid(self, form):
        if self._is_ajax(self.request):
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400,
            )
        return super().form_invalid(form)

    # ---------------------------------------------------------------- redirect
    def get_success_url(self):
        return reverse_lazy("visualizar_usuarios")




@method_decorator(transaction.atomic, name="dispatch")
class EmpleadoCreateAJAXView(LoginRequiredMixin, View):
    template_name = "agregar_empleado.html"
    form_class    = EmpleadoCreateForm

    # ---------- GET ----------
    def get(self, request):
        form = self.form_class()
        return render(request, self.template_name, {"form": form})

    # ---------- POST ----------
    def post(self, request):
        form = self.form_class(request.POST)

        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors" : json.dumps(form.errors.get_json_data(escape_html=True))
            })

        try:
            emp = form.save()
            logger.info("Empleado creado %s", emp.pk)
        except EmployeeClientSyncError as exc:
            form.add_error("numerodocumento", str(exc))
            return JsonResponse({
                "success": False,
                "errors": json.dumps(
                    form.errors.get_json_data(escape_html=True)
                ),
            }, status=400)
        except Exception as exc:
            logger.exception("Error al guardar empleado")
            return JsonResponse({
                "success": False,
                "errors" : json.dumps({
                    "__all__": [{"message": "Ocurrió un error inesperado."}]
                })
            })

        return JsonResponse({"success": True})


# ─────────────────────────────────────────────────────────────
# 2. Autocompletados
# ─────────────────────────────────────────────────────────────
class UsuarioDisponibleAutocomplete(PaginatedAutocompleteMixin):
    """
    • Devuelve usuarios que **no** tienen empleado asociado
    • Incluye (?current=<id>) al editar para que siga apareciendo el usuario ya asignado
    """
    model       = Usuario
    id_field    = "pk"
    text_field  = "nombreusuario"

    def extra_filter(self, qs, request):
        # Excluir los que ya están vinculados, sin depender de related_name
        sub = Empleado.objects.filter(usuarioid=OuterRef("pk"))
        qs  = qs.annotate(has_emp=Exists(sub)).filter(has_emp=False)

        # incluir el usuario actual (modo edición)
        cur = request.GET.get("current", "").strip()
        if cur.isdigit():
            qs = qs | Usuario.objects.filter(pk=cur)

        # búsqueda por término
        term = request.GET.get("term", "").strip()
        if term:
            qs = qs.filter(nombreusuario__icontains=term)

        return qs.distinct().order_by("nombreusuario")


class SucursalAutocomplete(PaginatedAutocompleteMixin):
    """Todas las sucursales con búsqueda por nombre."""
    model     = Sucursal
    id_field  = "pk"
    text_field = "nombre"

    def extra_filter(self, qs, request):
        term = request.GET.get("term", "").strip()
        return qs.filter(nombre__icontains=term) if term else qs



class EmpleadoListView(LoginRequiredMixin, ListView):
    """
    Tabla paginada de empleados con DataTables (idéntico estilo a usuarios).

    • `order_by("nombre", "apellido")` para orden alfabético.
    • `context_object_name = "empleados"` → variable usada en la plantilla.
    """
    model               = Empleado
    template_name       = "visualizar_empleados.html"
    context_object_name = "empleados"
    paginate_by         = 50          # DataTables usa toda la page; igualmente paginamos.

    def get_queryset(self):
        return (
            Empleado.objects
            .order_by("nombre", "apellido")   # puedes añadir select_related() si lo necesitas
        )


class EmpleadoUpdateAJAXView(LoginRequiredMixin, UpdateView):
    """
    • GET  → renderiza “editar_empleado.html”.
    • POST →
        – Fetch/AJAX ⇒ JSON (success / errors)
        – Navegación  ⇒ redirect + messages
    """
    model         = Empleado
    form_class    = EditarEmpleadoForm          # ⇠ ver punto 3
    template_name = "editar_empleado.html"
    pk_url_kwarg  = "empleado_id"               # /empleados/editar/<empleado_id>/

    # ---------- util ----------
    @staticmethod
    def _is_ajax(request) -> bool:
        return request.headers.get("x-requested-with") == "XMLHttpRequest"

    # ---------- POST ----------
    def form_valid(self, form):
        try:
            emp = form.save()
        except EmployeeClientSyncError as exc:
            form.add_error("numerodocumento", str(exc))
            return self.form_invalid(form)

        if self._is_ajax(self.request):
            return JsonResponse({
                "success"     : True,
                "redirect_url": reverse("visualizar_empleados"),
                "nombre"      : f"{emp.nombre} {emp.apellido}",
            })

        messages.success(
            self.request,
            f'Empleado «{emp.nombre} {emp.apellido}» actualizado correctamente.',
        )
        return redirect(self.get_success_url())

    def form_invalid(self, form):
        if self._is_ajax(self.request):
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400,
            )
        return super().form_invalid(form)

    # ---------- redirect ----------
    def get_success_url(self):
        return reverse_lazy("visualizar_empleados")


@login_required
def eliminar_empleado_view(request, empleado_id):
    empleado = get_object_or_404(Empleado, pk=empleado_id)
    nombre_completo = f"{empleado.nombre} {empleado.apellido}"
    empleado.delete()
    messages.success(request, f'Empleado "{nombre_completo}" ha sido eliminado exitosamente.')
    return redirect('visualizar_empleados')


@method_decorator(transaction.atomic, name="dispatch")
class HorarioCreateAJAXView(LoginRequiredMixin, View):
    """
    • GET  → renderiza formulario “agregar_horario.html”
    • POST → guarda horarios a partir de 'horarios' (JSON)
               y responde JSON {success, errors}
    """
    template_name = "agregar_horario.html"
    form_class    = HorariosNegocioForm
    success_msg   = "Horario(s) agregado(s) exitosamente."

    def get(self, request):
        form = self.form_class()
        # Lista de días para el template
        days = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]
        return render(request, self.template_name, {
            "form":  form,
            "days":  days,
        })

    def post(self, request):
        form = self.form_class(request.POST)
        # 1) validación del formulario base
        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors": json.dumps(
                    form.errors.get_json_data(escape_html=True)
                )
            }, status=400)

        # 2) cargar array de horarios (JSON)
        raw = request.POST.get("horarios", "[]")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = []
        if not data:
            return JsonResponse({
                "success": False,
                "errors": json.dumps({
                    "horarios": [{"message": "Debe agregar al menos un horario."}]
                })
            }, status=400)

        # 3) construir batch de HorariosNegocio
        suc = form.cleaned_data["sucursalid"]
        batch = []
        for h in data:
            dia = h.get("dia")
            ap  = h.get("horaapertura")
            ci  = h.get("horacierre")
            if dia and ap and ci:
                batch.append(HorariosNegocio(
                    sucursalid   = suc,
                    dia_semana   = dia,
                    horaapertura = ap,
                    horacierre   = ci
                ))
        if not batch:
            return JsonResponse({
                "success": False,
                "errors": json.dumps({
                    "__all__": [{"message": "No hay horarios válidos para guardar."}]
                })
            }, status=400)

        # 4) bulk create y responder éxito
        HorariosNegocio.objects.bulk_create(batch)
        return JsonResponse({"success": True})

class SucursalSinHorarioAutocomplete(PaginatedAutocompleteMixin):
    """
    Autocomplete de sucursales sin horarios (paginado).
    """
    model      = Sucursal
    id_field   = "pk"
    text_field = "nombre"

    def extra_filter(self, qs, request):
        return qs.filter(horariosnegocio__isnull=True).order_by("nombre")

class HorariosListView(LoginRequiredMixin, View):
    template_name = "visualizar_horarios.html"

    # GET
    def get(self, request):
        ctx = self._base_context()
        return render(request, self.template_name, ctx)

    # POST (filtro)
    def post(self, request):
        ctx = self._base_context()
        sid = request.POST.get("sucursal")
        if sid:
            ctx["sucursal_seleccionada"] = suc = get_object_or_404(Sucursal, pk=sid)
            ctx["horarios"] = HorariosNegocio.objects.filter(sucursalid=suc)
        return render(request, self.template_name, ctx)

    # contexto común
    def _base_context(self):
        sucursales = (
            Sucursal.objects.annotate(num=Count("horariosnegocio"))
                            .filter(num__gt=0)               # sólo sucursales con horarios
        )
        return {
            "sucursales"          : sucursales,
            "horarios"            : None,
            "sucursal_seleccionada": None,
        }

# ---------- autocomplete ----------
class SucursalConHorariosAutocomplete(PaginatedAutocompleteMixin):
    """
    Autocomplete ▸ sólo sucursales que YA tienen al menos un horario.
    term, page, per_page & JSON estándar.
    """
    model        = Sucursal
    label_field  = "nombre"
    per_page     = 10

    def extra_filter(self, qs, request):
        sub = HorariosNegocio.objects.filter(sucursalid=OuterRef("pk"))
        return (
            qs.annotate(has_h=Exists(sub))
              .filter(has_h=True)
              .order_by("nombre")
        )


@method_decorator(transaction.atomic, name="dispatch")
class HorarioUpdateAJAXView(LoginRequiredMixin, View):
    """
    • GET  → muestra la plantilla con horarios actuales.
    • POST → recibe JSON con lista de horarios, los reemplaza y responde JSON.
    """
    template_name = "editar_horario.html"
    form_class    = EditarHorariosSucursalForm
    success_msg   = "Horarios actualizados correctamente."

    def get(self, request, sucursal_id):
        suc = get_object_or_404(Sucursal, pk=sucursal_id)
        hrs = (
            HorariosNegocio.objects
            .filter(sucursalid=suc)
            .order_by("dia_semana")
        )
        days = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]
        return render(request, self.template_name, {
            "sucursal": suc,
            "horarios": hrs,
            "days":     days,
        })

    def post(self, request, sucursal_id):
        # 1) Cargo la payload JSON
        try:
            payload = json.loads(request.body)
        except (ValueError, TypeError):
            return JsonResponse(
                {"success": False, "error": "JSON inválido."},
                status=400
            )

        horarios = payload.get("horarios", [])
        form = self.form_class(payload, horarios_present=bool(horarios))

        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors": json.dumps(
                    form.errors.get_json_data(escape_html=True)
                ),
            }, status=400)

        # 2) Borro los horarios de la sucursal original (de la URL)
        original_suc = get_object_or_404(Sucursal, pk=sucursal_id)
        HorariosNegocio.objects.filter(sucursalid=original_suc).delete()

        # 3) Creo los nuevos horarios en la sucursal seleccionada
        new_suc = get_object_or_404(
            Sucursal, pk=form.cleaned_data["sucursalid"]
        )
        nuevos = [
            HorariosNegocio(
                sucursalid=new_suc,
                dia_semana=h["dia"],
                horaapertura=h["horaapertura"],
                horacierre=h["horacierre"],
            )
            for h in horarios
        ]
        HorariosNegocio.objects.bulk_create(nuevos)

        # 4) Mensaje de éxito
        messages.success(request, self.success_msg)
        return JsonResponse({"success": True})



@login_required
def eliminar_horario_view(request, horario_id):
    if request.method == 'POST':
        horario = get_object_or_404(HorariosNegocio, pk=horario_id)
        horario.delete()
        return JsonResponse({'success': True, 'message': 'Horario eliminado exitosamente.'})
    return JsonResponse({'success': False, 'message': 'Método no permitido.'})


# ────────────────────────────────────────────────────────────────
#  AJAX Create — Horario de Caja
# ────────────────────────────────────────────────────────────────
@method_decorator(transaction.atomic, name="dispatch")
class HorarioCajaCreateAJAXView(LoginRequiredMixin, View):
    """
    • GET  → muestra el form y lista vacía.
    • POST → recibe JSON con lista de horarios, los guarda y responde JSON.
    """
    template_name = "agregar_horario_caja.html"
    form_class    = HorarioCajaForm
    success_msg   = "Horario(s) de caja agregado(s) exitosamente."

    def get(self, request):
        form = self.form_class()
        days = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]
        return render(request, self.template_name, {
            "form": form,
            "days": days,
        })

    def post(self, request):
        raw = request.POST.get("horarios", "[]")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = []
        horarios_present = bool(data)

        form = self.form_class(request.POST, horarios_present=horarios_present)
        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors": json.dumps(form.errors.get_json_data(escape_html=True))
            }, status=400)

        puntopago = form.cleaned_data["puntopagoid"]
        batch = []
        # Si viene lista JSON, la usamos directamente
        if horarios_present:
            for h in data:
                batch.append(HorarioCaja(
                    puntopagoid=puntopago,
                    dia_semana=h["dia"],
                    horaapertura=h["horaapertura"],
                    horacierre=h["horacierre"],
                ))
        else:
            # Fallback a campos individuales
            dias = form.cleaned_data["dia_semana"].split(",")
            ap   = form.cleaned_data["horaapertura"]
            ci   = form.cleaned_data["horacierre"]
            for d in dias:
                batch.append(HorarioCaja(
                    puntopagoid=puntopago,
                    dia_semana=d,
                    horaapertura=ap,
                    horacierre=ci,
                ))

        HorarioCaja.objects.bulk_create(batch)
        return JsonResponse({"success": True})


class SucursalAgregarHorarioCajaAutocomplete(View):
    """
    Devuelve sucursales que tienen >=1 Punto de Pago SIN ningún HorarioCaja.
    JSON: { results: [{id, text}], has_more: bool }
    """
    per_page = 10

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        # IDs de sucursales con al menos un punto de pago sin horarios
        suc_ids = (
            PuntosPago.objects
            .filter(horarios_caja__isnull=True)        # ← usa related_name en HorarioCaja
            .values("sucursalid_id")
            .distinct()
        )

        qs = Sucursal.objects.filter(sucursalid__in=Subquery(suc_ids))
        if term:
            qs = qs.filter(nombre__icontains=term)

        qs = qs.order_by("nombre", "sucursalid")       # orden estable para paginación

        paginator = Paginator(qs, self.per_page)
        page_obj  = paginator.get_page(page)

        results = [{"id": s.sucursalid, "text": s.nombre} for s in page_obj.object_list]
        return JsonResponse({"results": results, "has_more": page_obj.has_next()})


class PuntosPagoAgregarHorarioCajaAutocomplete(View):
    """
    Devuelve puntos de pago de la sucursal dada que NO tengan HorarioCaja.
    JSON: { results: [{id, text}], has_more: bool }
    """
    per_page = 10

    def get(self, request):
        term   = (request.GET.get("term") or "").strip()
        page   = int(request.GET.get("page") or 1)
        suc_id = request.GET.get("sucursal_id")

        if not suc_id:
            return JsonResponse({"results": [], "has_more": False})

        qs = PuntosPago.objects.filter(
            sucursalid_id=suc_id,
            horarios_caja__isnull=True                 # ← usa related_name en HorarioCaja
        )
        if term:
            qs = qs.filter(nombre__icontains=term)

        qs = qs.order_by("nombre", "puntopagoid")      # orden estable para paginación

        paginator = Paginator(qs, self.per_page)
        page_obj  = paginator.get_page(page)

        results = [{"id": p.puntopagoid, "text": p.nombre} for p in page_obj.object_list]
        return JsonResponse({"results": results, "has_more": page_obj.has_next()})


# ─────────── Vista principal ───────────
@method_decorator(login_required, name="dispatch")
class VisualizarHorariosCajasView(View):
    template_name = "visualizar_horarios_cajas.html"

    def get(self, request):
        return render(request, self.template_name, self._base_context())

    def post(self, request):
        ctx = self._base_context()
        sid = request.POST.get("sucursal")
        if sid:
            suc = get_object_or_404(Sucursal, pk=sid)
            ctx["sucursal_seleccionada"] = suc

            # sólo puntos de esa sucursal que ya tienen al menos 1 horario
            sub = HorarioCaja.objects.filter(puntopagoid=OuterRef("pk"))
            ctx["puntos_pago"] = (
                PuntosPago.objects
                .filter(sucursalid=suc)
                .annotate(has_h=Exists(sub))
                .filter(has_h=True)
                .order_by("nombre")
            )

            pid = request.POST.get("punto_pago")
            if pid:
                pp = get_object_or_404(PuntosPago, pk=pid)
                ctx["punto_pago_seleccionado"] = pp
                ctx["horarios"] = HorarioCaja.objects.filter(puntopagoid=pp)

        return render(request, self.template_name, ctx)

    def _base_context(self):
        # sucursales que tienen al menos un punto de pago con horarios
        sub_pp = PuntosPago.objects.filter(sucursalid=OuterRef("pk"))
        sub_h  = HorarioCaja.objects.filter(puntopagoid=OuterRef("pk"))
        qs = (
            Sucursal.objects
            .annotate(has_pp=Exists(sub_pp.filter(Exists(sub_h))))
            .filter(has_pp=True)
            .order_by("nombre")
        )
        return {
            "sucursales": qs,
            "sucursal_seleccionada": None,
            "puntos_pago": [],
            "punto_pago_seleccionado": None,
            "horarios": [],
        }


# ─────────── Autocomplete Sucursal ───────────
class SucursalHorarioCajaAutocomplete(PaginatedAutocompleteMixin):
    model        = Sucursal
    id_field     = "pk"
    text_field   = "nombre"
    per_page     = 10

    def extra_filter(self, qs, request):
        # sólo sucursales con al menos un PuntoPago que tenga horarios
        sub_pp = PuntosPago.objects.filter(sucursalid=OuterRef("pk"))
        sub_h  = HorarioCaja.objects.filter(puntopagoid=OuterRef("pk"))
        return (
            qs.annotate(has=Exists(sub_pp.filter(Exists(sub_h))))
              .filter(has=True)
              .order_by("nombre")
        )


# ─────────── Autocomplete PuntoPago ───────────
class PuntoPagoHorarioCajaAutocomplete(PaginatedAutocompleteMixin):
    model        = PuntosPago
    id_field     = "pk"
    text_field   = "nombre"
    per_page     = 10

    def extra_filter(self, qs, request):
        # filtramos por sucursal_id y sólo puntos de pago con al menos un horario
        sid = request.GET.get("sucursal_id")
        sub_h = HorarioCaja.objects.filter(puntopagoid=OuterRef("pk"))
        qs = qs.annotate(has=Exists(sub_h)).filter(has=True)
        if sid:
            qs = qs.filter(sucursalid_id=sid)
        return qs.order_by("nombre")



@login_required
def eliminar_horario_caja_view(request, horario_id):
    try:
        horario = get_object_or_404(HorarioCaja, pk=horario_id)
        horario.delete()
        return JsonResponse({'success': True, 'message': 'Horario eliminado exitosamente.'})
    except Exception as e:
        return JsonResponse({'success': False, 'message': 'Ocurrió un error al eliminar el horario.'})


# ──────────────────────────────────────────────────────────────
#  Vista principal (GET  → plantilla  |  POST → JSON)
# ──────────────────────────────────────────────────────────────
@method_decorator(transaction.atomic, name="dispatch")
class EditarHorarioCajaView(LoginRequiredMixin, View):
    template_name = "editar_horario_caja.html"
    form_class    = EditarHorarioCajaForm
    success_msg   = "Horarios actualizados correctamente."

    # ─── GET ────────────────────────────────────────────────────
    def get(self, request, puntopagoid):
        pp       = get_object_or_404(PuntosPago, pk=puntopagoid)
        horarios = (HorarioCaja.objects
                               .filter(puntopagoid=pp)
                               .order_by("dia_semana"))
        dias     = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]

        return render(request, self.template_name, {
            "punto_pago": pp,
            "sucursal"  : pp.sucursalid,
            "horarios"  : horarios,
            "days"      : dias,
        })

    # ─── POST (AJAX) ────────────────────────────────────────────
    def post(self, request, puntopagoid):
        try:
            payload = json.loads(request.body or "{}")
        except ValueError:
            return JsonResponse({"success": False,
                                 "error":   "JSON inválido."},
                                status=400)

        form = self.form_class(payload,
                               horarios_present=bool(payload.get("horarios")))
        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors" : form.errors.as_json(escape_html=True)
            }, status=400)

        new_sucursal_id  = form.cleaned_data["sucursalid"]
        new_puntopago_id = form.cleaned_data["puntopagoid"]

        old_pp = get_object_or_404(PuntosPago, pk=puntopagoid)

        try:
            with transaction.atomic():

                # 1 · Siempre borrar horarios del punto de pago original
                HorarioCaja.objects.filter(puntopagoid=old_pp).delete()

                # 2 · Si el usuario eligió OTRO punto de pago, limpiar ese nuevo
                if str(new_puntopago_id) != str(old_pp.pk):
                    HorarioCaja.objects.filter(puntopagoid_id=new_puntopago_id).delete()

                # 3 · Mover la caja de sucursal **solo si**:
                #       • El usuario NO cambió de punto de pago (sigue la misma caja)
                #       • Y cambió la sucursal
                if (str(new_puntopago_id) == str(old_pp.pk) and
                    str(new_sucursal_id)  != str(old_pp.sucursalid_id)):
                    new_suc = get_object_or_404(Sucursal, pk=new_sucursal_id)
                    old_pp.sucursalid = new_suc
                    old_pp.save(update_fields=["sucursalid"])

                # 4 · Crear la lista nueva de horarios
                nuevos = [
                    HorarioCaja(
                        puntopagoid_id=new_puntopago_id,
                        dia_semana    =h["dia"],
                        horaapertura  =h["horaapertura"],
                        horacierre    =h["horacierre"],
                    )
                    for h in payload["horarios"]
                ]
                HorarioCaja.objects.bulk_create(nuevos)

            messages.success(request, self.success_msg)
            return JsonResponse({"success": True})

        except Exception as exc:
            # En desarrollo imprime el traceback para ver la causa exacta
            import traceback, sys
            traceback.print_exc(file=sys.stderr)
            return JsonResponse({"success": False,
                                 "error":   str(exc)},
                                status=500)




class SucursalDisponibleCajaAutocomplete(PaginatedAutocompleteMixin):
    model = Sucursal

    def extra_filter(self, qs, request):
        """
        Devuelve sucursales que tengan al menos un punto de pago sin horario
        O la sucursal actualmente ligada al formulario (actual_id).
        """
        actual_id = request.GET.get("actual_id")

        sub_libre = PuntosPago.objects.filter(
            sucursalid=OuterRef("pk")
        ).filter(~Exists(HorarioCaja.objects.filter(puntopagoid=OuterRef("pk"))))

        qs = qs.annotate(tiene_libre=Exists(sub_libre))

        filtros = Q(tiene_libre=True)
        if actual_id and actual_id.isdigit():
            filtros |= Q(pk=actual_id)

        return qs.filter(filtros).distinct()


class PuntoCajaDisponibleAutocomplete(PaginatedAutocompleteMixin):
    model = PuntosPago

    def extra_filter(self, qs, request):
        """
        Devuelve los puntos de pago de la sucursal seleccionada que no tengan
        horario O el punto de pago actualmente ligado al formulario (actual_id).
        """
        suc_id    = request.GET.get("sucursal_id")
        actual_id = request.GET.get("actual_id")

        if suc_id and suc_id.isdigit():
            qs = qs.filter(sucursalid_id=suc_id)

        sub_horario = HorarioCaja.objects.filter(puntopagoid=OuterRef("pk"))
        qs = qs.annotate(ocupado=Exists(sub_horario))

        filtros = Q(ocupado=False)
        if actual_id and actual_id.isdigit():
            filtros |= Q(pk=actual_id)

        return qs.filter(filtros).distinct()





class ClienteCreateAJAXView(LoginRequiredMixin, FormView):
    """
    • GET  → muestra el formulario clásico.
    • POST → alta vía AJAX → responde JSON.
    """
    template_name = "agregar_cliente.html"
    form_class    = ClienteForm

    # ---------- POST OK ----------
    def form_valid(self, form):
        cliente = form.save()

        # llamada AJAX (fetch)
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "message": "Cliente agregado exitosamente.",
                "cliente": {
                    "id":   cliente.pk,
                    "name": f"{cliente.nombre} {cliente.apellido}"
                }
            })

        # Petición clásica (no-AJAX) – redirecciona a donde corresponda
        return redirect("listar_clientes")      # ajusta a tu flujo

    # ---------- POST con errores ----------
    def form_invalid(self, form):
        return JsonResponse(
            {"success": False, "errors": form.errors.get_json_data()},
            status=400
        )


class ClienteListView(LoginRequiredMixin, ListView):
    """
    Lista de clientes con DataTable.
    """
    template_name       = "visualizar_clientes.html"
    model               = Cliente
    context_object_name = "clientes"
    ordering            = ["nombre", "apellido"]   # opcional

    def get_queryset(self):
        return (
            Cliente.objects
            .annotate(
                es_merk2888=Exists(
                    ClienteEspecial.objects.filter(
                        cliente_id=OuterRef("pk"),
                        clave=SPECIAL_CLIENT_KEY,
                    )
                )
            )
            .order_by("nombre", "apellido")
        )


@login_required
def eliminar_cliente(request, clienteid):
    cliente = get_object_or_404(Cliente, clienteid=clienteid)
    if ClienteEspecial.objects.filter(cliente=cliente, clave=SPECIAL_CLIENT_KEY).exists():
        messages.error(
            request,
            "El cliente especial merk2888 está protegido y no puede eliminarse.",
        )
        return redirect("visualizar_clientes")
    cliente.delete()
    messages.success(request, 'Cliente eliminado exitosamente.')
    return redirect('visualizar_clientes')


class ClienteUpdateAJAXView(LoginRequiredMixin, UpdateView):
    model         = Cliente
    pk_url_kwarg  = "cliente_id"
    form_class    = EditarClienteForm
    template_name = "editar_cliente.html"
    success_url   = reverse_lazy("visualizar_clientes")

    def dispatch(self, request, *args, **kwargs):
        if getattr(request.user, "is_authenticated", False):
            cliente_id = kwargs.get(self.pk_url_kwarg)
            if ClienteEspecial.objects.filter(
                cliente_id=cliente_id,
                clave=SPECIAL_CLIENT_KEY,
            ).exists():
                message = (
                    "El cliente especial merk2888 es un registro protegido "
                    "y no puede editarse."
                )
                if request.headers.get("x-requested-with") == "XMLHttpRequest":
                    return JsonResponse(
                        {"success": False, "error": message},
                        status=403,
                    )
                messages.error(request, message)
                return redirect("visualizar_clientes")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        self.object = form.save()
        msg = f"Cliente «{self.object.nombre} {self.object.apellido}» actualizado."

        # Guarda SIEMPRE el mensaje en sesión (sirve tanto para AJAX como no-AJAX)
        messages.success(self.request, msg)

        # Respuesta AJAX: el front hace window.location = redirect_url
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "message": msg,
                "redirect_url": str(self.success_url),
            })

        # No-AJAX: redirección estándar
        return super().form_valid(form)

    def form_invalid(self, form):
        if self.request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse(
                {"success": False, "errors": form.errors.get_json_data()},
                status=400
            )
        return super().form_invalid(form)


@method_decorator(never_cache, name="dispatch")
@method_decorator(
    sensitive_post_parameters("password_web_master"),
    name="dispatch",
)
class ClavesDescuentoMerk2888View(LoginRequiredMixin, View):
    """Genera y revoca claves de un solo uso, exclusivamente para Web Master."""

    template_name = "claves_descuento_merk2888.html"

    def dispatch(self, request, *args, **kwargs):
        if getattr(request.user, "is_authenticated", False) and not is_web_master_role(request.user):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede administrar las claves merk2888."
            )
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _no_store(response):
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response["Pragma"] = "no-cache"
        return response

    def _context(self, *, nueva_clave="", error=""):
        try:
            perfil = get_special_client_profile()
        except SpecialDiscountError:
            perfil = None

        autorizaciones = list(
            AutorizacionDescuentoEspecial.objects
            .select_related(
                "generada_por",
                "revocada_por",
                "usada_por",
                "ultimo_intento_fallido_por",
                "venta",
            )
            .filter(cliente_especial=perfil)
            .order_by("-generada_en")[:30]
        ) if perfil else []
        return {
            "cliente_especial": getattr(perfil, "cliente", None),
            "nueva_clave": nueva_clave,
            "autorizaciones": autorizaciones,
            "clave_vigente": next(
                (
                    autorizacion
                    for autorizacion in autorizaciones
                    if autorizacion.estado == "activa"
                ),
                None,
            ),
            "error": error,
            "ttl_minutos": 15,
            "solicitud_id": secrets.token_hex(16),
        }

    def _render(self, request, *, nueva_clave="", error="", status=200):
        response = render(
            request,
            self.template_name,
            self._context(nueva_clave=nueva_clave, error=error),
            status=status,
        )
        return self._no_store(response)

    def get(self, request, *args, **kwargs):
        return self._render(request)

    def post(self, request, *args, **kwargs):
        if not is_web_master_role(request.user):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede administrar las claves merk2888."
            )

        password = request.POST.get("password_web_master") or ""
        if not request.user.check_password(password):
            return self._render(
                request,
                error="La contraseña del Web Master no es correcta.",
                status=400,
            )

        action = (request.POST.get("action") or "generar").strip().lower()
        try:
            if action == "generar":
                with transaction.atomic():
                    _autorizacion, codigo = generate_one_time_code(
                        request.user, request.POST.get("solicitud_id"))
                    if request.POST.get("reservar_offline") == "1":
                        if not getattr(settings, "NOVA_INTEGRATED_JOURNAL_ENABLED", False):
                            raise SpecialDiscountError("La reserva offline se prepara desde el equipo local autorizado.")
                        from local_pos.integrated_discounts import reserve
                        reserve(_autorizacion, request.user)
                if request.POST.get("reservar_offline") == "1":
                    messages.info(request, "Clave reservada solo para este equipo. Actualiza la copia local antes de desconectarte. Conserva su vencimiento de 15 minutos.")
                return self._render(request, nueva_clave=codigo)

            if action == "revocar":
                raw_id = (request.POST.get("autorizacion_id") or "").strip()
                if not raw_id.isdigit():
                    raise SpecialDiscountError("No se encontró la autorización.")

                with transaction.atomic():
                    perfil = get_special_client_profile(for_update=True)
                    autorizacion = (
                        AutorizacionDescuentoEspecial.objects
                        .select_for_update()
                        .filter(
                            pk=int(raw_id),
                            cliente_especial=perfil,
                            usada_en__isnull=True,
                            revocada_en__isnull=True,
                        )
                        .first()
                    )
                    if not autorizacion:
                        raise SpecialDiscountError(
                            "La clave ya no está disponible para revocar."
                        )
                    autorizacion.revocada_en = timezone.now()
                    autorizacion.revocada_por = request.user
                    autorizacion.revocada_por_nombre = (
                        getattr(request.user, "nombreusuario", "")
                        or str(request.user)
                    )[:160]
                    autorizacion.save(
                        update_fields=[
                            "revocada_en",
                            "revocada_por",
                            "revocada_por_nombre",
                        ]
                    )

                messages.success(request, "La clave fue revocada correctamente.")
                response = redirect("claves_descuento_merk2888")
                return self._no_store(response)

            raise SpecialDiscountError("Acción no válida.")
        except SpecialDiscountError as exc:
            return self._render(request, error=str(exc), status=400)


@method_decorator(never_cache, name="dispatch")
@method_decorator(
    sensitive_post_parameters("password_web_master"),
    name="dispatch",
)
class ConfiguracionFuncionalidadesView(LoginRequiredMixin, View):
    """Panel global de funciones soportadas en modo encendido y apagado."""

    template_name = "configuracion_funcionalidades.html"

    def dispatch(self, request, *args, **kwargs):
        if (
            getattr(request.user, "is_authenticated", False)
            and not is_web_master_role(request.user)
        ):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede administrar las funcionalidades."
            )
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _no_store(response):
        response["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        response["Pragma"] = "no-cache"
        return response

    @staticmethod
    def _client_ip(request):
        raw = (
            request.META.get("HTTP_X_FORWARDED_FOR")
            or request.META.get("REMOTE_ADDR")
            or ""
        )
        raw = str(raw).split(",")[0].strip()
        try:
            return str(ipaddress.ip_address(raw))
        except ValueError:
            return None

    def _context(self, *, error=""):
        cards = feature_rows()
        feature_labels = {
            card["key"]: card["label"]
            for card in cards
        }
        active_turns = TurnoCaja.objects.filter(
            estado__in=["ABIERTO", "CIERRE"],
        ).count()
        for card in cards:
            card["request_id"] = str(uuid4())
            if card["key"] == TURN_REQUIRED_FEATURE:
                card["active_turns"] = active_turns

        history = list(
            CambioConfiguracionFuncionalidad.objects
            .select_related("funcionalidad", "cambiado_por")
            .order_by("-creado_en", "-id")[:50]
        )
        for row in history:
            row.feature_label = feature_labels.get(
                row.funcionalidad_id,
                row.funcionalidad_id,
            )
        return {
            "feature_cards": cards,
            "history_rows": history,
            "active_turns": active_turns,
            "error": error,
        }

    def _render(self, request, *, error="", status=200):
        response = render(
            request,
            self.template_name,
            self._context(error=error),
            status=status,
        )
        return self._no_store(response)

    def get(self, request, *args, **kwargs):
        return self._render(request)

    def post(self, request, *args, **kwargs):
        if not is_web_master_role(request.user):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede administrar las funcionalidades."
            )

        password = request.POST.get("password_web_master") or ""
        if not request.user.check_password(password):
            return self._render(
                request,
                error="La contraseña del Web Master no es correcta.",
                status=400,
            )

        enabled_raw = (request.POST.get("enabled") or "").strip()
        if enabled_raw not in {"0", "1"}:
            return self._render(
                request,
                error="El estado solicitado no es válido.",
                status=400,
            )

        try:
            result = set_feature_enabled(
                key=request.POST.get("key"),
                enabled=enabled_raw == "1",
                expected_version=request.POST.get("version"),
                actor=request.user,
                reason=request.POST.get("reason"),
                request_id=request.POST.get("request_id"),
                ip=self._client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except FeatureFlagError as exc:
            status = 409 if exc.code in {
                "active_cash_turns",
                "stale_version",
            } else 400
            return self._render(request, error=str(exc), status=status)

        if result.duplicate:
            messages.info(
                request,
                "Esta solicitud ya había sido procesada; no se repitió el cambio.",
            )
        elif result.changed:
            state_label = "activada" if result.enabled else "desactivada"
            messages.success(
                request,
                f"La funcionalidad fue {state_label} correctamente.",
            )
        else:
            messages.info(request, "La funcionalidad ya tenía ese estado.")

        response = redirect("configuracion_funcionalidades")
        return self._no_store(response)


@method_decorator(never_cache, name="dispatch")
@method_decorator(
    sensitive_post_parameters("password_web_master"),
    name="dispatch",
)
class ConfiguracionImpresionView(LoginRequiredMixin, View):
    """Configura el transporte y ancho de factura de cada punto de pago."""

    template_name = "configuracion_impresion.html"

    def dispatch(self, request, *args, **kwargs):
        if (
            getattr(request.user, "is_authenticated", False)
            and not is_web_master_role(request.user)
        ):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede configurar la impresión."
            )
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _no_store(response):
        response["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        response["Pragma"] = "no-cache"
        return response

    @staticmethod
    def _actor_name(user):
        return (
            getattr(user, "nombreusuario", "")
            or getattr(user, "username", "")
            or str(user)
        )[:160]

    def _context(self, *, selected_point_id=None, error=""):
        points = list(
            PuntosPago.objects
            .select_related("sucursalid")
            .order_by("sucursalid__nombre", "nombre", "puntopagoid")
        )
        point_ids = [point.pk for point in points]
        migration_ready = True
        try:
            configurations = {
                row.punto_pago_id: row
                for row in ConfiguracionImpresion.objects.filter(
                    punto_pago_id__in=point_ids,
                )
            }
        except DatabaseError:
            configurations = {}
            migration_ready = False

        rows = []
        for point in points:
            configuration = configurations.get(point.pk)
            try:
                profile = (
                    resolve_print_profile(
                        configuration.sistema_operativo,
                        configuration.tamano_factura,
                        getattr(configuration, "corte_automatico", True),
                    )
                    if configuration is not None
                    else DEFAULT_PRINT_PROFILE
                )
            except ValueError:
                profile = DEFAULT_PRINT_PROFILE

            branch_name = str(
                getattr(getattr(point, "sucursalid", None), "nombre", "")
                or "Sin sucursal"
            )
            rows.append({
                "id": point.pk,
                "label": f"{branch_name} · {point.nombre}",
                "operating_system": profile.sistema_operativo,
                "paper_size": profile.tamano_factura,
                "auto_cut": profile.corte_automatico,
                "version": int(getattr(configuration, "version", 0) or 0),
                "updated_at": getattr(configuration, "actualizada_en", None),
                "updated_by": (
                    getattr(configuration, "actualizada_por_nombre", "")
                    if configuration is not None
                    else ""
                ),
            })

        valid_ids = {str(row["id"]) for row in rows}
        selected = str(selected_point_id or "")
        if selected not in valid_ids:
            selected = str(rows[0]["id"]) if rows else ""

        migration_error = ""
        if not migration_ready:
            migration_error = (
                "Falta aplicar la migración 0027 para guardar la configuración "
                "de impresión. Mientras tanto se conserva Windows con factura grande."
            )

        return {
            "print_points": rows,
            "selected_point_id": int(selected) if selected else "",
            "migration_ready": migration_ready,
            "error": error or migration_error,
        }

    def _render(self, request, *, selected_point_id=None, error="", status=200):
        response = render(
            request,
            self.template_name,
            self._context(
                selected_point_id=selected_point_id,
                error=error,
            ),
            status=status,
        )
        return self._no_store(response)

    def get(self, request, *args, **kwargs):
        return self._render(
            request,
            selected_point_id=request.GET.get("punto_pago_id"),
        )

    def post(self, request, *args, **kwargs):
        point_id = str(request.POST.get("punto_pago_id") or "").strip()
        if not point_id.isdigit():
            return self._render(
                request,
                error="Selecciona un punto de pago válido.",
                status=400,
            )

        password = request.POST.get("password_web_master") or ""
        if not request.user.check_password(password):
            return self._render(
                request,
                selected_point_id=point_id,
                error="La contraseña del Web Master no es correcta.",
                status=400,
            )

        try:
            sistema_operativo = normalize_sistema_operativo(
                request.POST.get("operating_system"),
            )
            tamano_factura = normalize_tamano_factura(
                request.POST.get("paper_size"),
            )
        except ValueError as exc:
            return self._render(
                request,
                selected_point_id=point_id,
                error=str(exc),
                status=400,
            )

        raw_auto_cut = str(request.POST.get("auto_cut") or "1").strip().lower()
        if raw_auto_cut not in {"0", "1", "false", "true"}:
            return self._render(
                request,
                selected_point_id=point_id,
                error="La opción de corte automático no es válida.",
                status=400,
            )
        corte_automatico = raw_auto_cut in {"1", "true"}

        raw_version = str(request.POST.get("version") or "0").strip()
        if not raw_version.isdigit():
            return self._render(
                request,
                selected_point_id=point_id,
                error="La versión de la configuración no es válida. Recarga la página.",
                status=400,
            )
        expected_version = int(raw_version)

        class _DeferredConfigResponse(Exception):
            def __init__(self, message, status):
                self.message = message
                self.status = status
                super().__init__(message)

        try:
            with transaction.atomic():
                point = (
                    PuntosPago.objects
                    .select_for_update()
                    .filter(pk=int(point_id))
                    .first()
                )
                if point is None:
                    raise _DeferredConfigResponse(
                        "El punto de pago ya no existe.",
                        404,
                    )

                configuration = (
                    ConfiguracionImpresion.objects
                    .select_for_update()
                    .filter(punto_pago=point)
                    .first()
                )
                current_version = int(
                    getattr(configuration, "version", 0) or 0
                )
                if expected_version != current_version:
                    raise _DeferredConfigResponse(
                        (
                            "La configuración cambió en otra sesión. Recarga la "
                            "página antes de guardar nuevamente."
                        ),
                        409,
                    )

                changed = (
                    configuration is None
                    or configuration.sistema_operativo != sistema_operativo
                    or configuration.tamano_factura != tamano_factura
                    or getattr(configuration, "corte_automatico", True)
                    != corte_automatico
                )
                if configuration is None:
                    configuration = ConfiguracionImpresion.objects.create(
                        punto_pago=point,
                        sistema_operativo=sistema_operativo,
                        tamano_factura=tamano_factura,
                        corte_automatico=corte_automatico,
                        version=1,
                        actualizada_por=request.user,
                        actualizada_por_nombre=self._actor_name(request.user),
                    )
                elif changed:
                    configuration.sistema_operativo = sistema_operativo
                    configuration.tamano_factura = tamano_factura
                    configuration.corte_automatico = corte_automatico
                    configuration.version = current_version + 1
                    configuration.actualizada_por = request.user
                    configuration.actualizada_por_nombre = self._actor_name(
                        request.user,
                    )
                    configuration.save(update_fields=[
                        "sistema_operativo",
                        "tamano_factura",
                        "corte_automatico",
                        "version",
                        "actualizada_por",
                        "actualizada_por_nombre",
                        "actualizada_en",
                    ])
        except _DeferredConfigResponse as exc:
            # El render ocurre después de salir de ``atomic``. Así los context
            # processors nunca consultan sobre una transacción marcada como rota.
            return self._render(
                request,
                selected_point_id=point_id,
                error=exc.message,
                status=exc.status,
            )
        except DatabaseError:
            logger.exception(
                "No se pudo guardar la configuración de impresión del punto %s",
                point_id,
            )
            return self._render(
                request,
                selected_point_id=point_id,
                error=(
                    "No se pudo guardar la configuración. Verifica que la "
                    "migración 0027 esté aplicada e inténtalo nuevamente."
                ),
                status=503,
            )

        if changed:
            clear_print_profile_cache(point_id)

        if changed:
            messages.success(
                request,
                "La configuración de impresión fue actualizada correctamente.",
            )
        else:
            messages.info(
                request,
                "Ese punto de pago ya tenía la configuración seleccionada.",
            )
        response = redirect(
            f"{reverse('configuracion_impresion')}?punto_pago_id={point_id}",
        )
        return self._no_store(response)


@method_decorator(never_cache, name="dispatch")
@method_decorator(
    sensitive_post_parameters("password_web_master"),
    name="dispatch",
)
class ConfiguracionMetodosPagoView(LoginRequiredMixin, View):
    """Catálogo seguro de medios disponibles para nuevos movimientos."""

    template_name = "configuracion_metodos_pago.html"

    def dispatch(self, request, *args, **kwargs):
        if (
            getattr(request.user, "is_authenticated", False)
            and not is_web_master_role(request.user)
        ):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede administrar los métodos de pago."
            )
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _no_store(response):
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response["Pragma"] = "no-cache"
        return response

    @staticmethod
    def _actor_name(user):
        return (
            getattr(user, "nombreusuario", "")
            or getattr(user, "username", "")
            or str(user)
        )[:160]

    @staticmethod
    def _clean_label(value):
        return re.sub(r"\s+", " ", str(value or "").strip())

    @staticmethod
    def _clean_order(value, *, default=100):
        raw = str(value or "").strip()
        if not raw:
            return default
        try:
            order = int(raw)
        except (TypeError, ValueError):
            raise ValueError("El orden debe ser un número entero.")
        if not 1 <= order <= 32767:
            raise ValueError("El orden debe estar entre 1 y 32767.")
        return order

    @staticmethod
    def _expected_version(value):
        try:
            version = int(str(value or "").strip())
        except (TypeError, ValueError):
            raise ValueError("La versión del método no es válida.")
        if version < 1:
            raise ValueError("La versión del método no es válida.")
        return version

    def _context(self, *, error=""):
        migration_ready = payment_method_table_ready()
        methods = payment_method_options(active_only=False)

        # Un solo conteo aproximado es suficiente para advertir que los
        # registros históricos se conservarán al desactivar un método.
        usage = {}
        if migration_ready:
            sources = (
                (Venta, "mediopago"),
                (PagoVenta, "medio_pago"),
                (ReintegroVenta, "medio_pago"),
                (TurnoCajaMedio, "metodo"),
            )
            for model, field in sources:
                try:
                    for row in model.objects.values(field).annotate(total=Count("*")):
                        code = normalize_payment_method_code(row.get(field))
                        if code and code not in INTERNAL_PAYMENT_CODES:
                            usage[code] = usage.get(code, 0) + int(row["total"] or 0)
                except DatabaseError:
                    # Algunas instalaciones antiguas pueden no tener todavía
                    # uno de los libros auxiliares; eso no bloquea el catálogo.
                    continue

        for method in methods:
            method["usage_count"] = usage.get(method["code"], 0)

        if not migration_ready and not error:
            error = (
                "Falta aplicar la migración 0028. Mientras tanto se muestran "
                "los métodos predeterminados, pero no se pueden modificar."
            )
        return {
            "payment_methods": methods,
            "payment_method_labels": {
                method["code"]: method["label"] for method in methods
            },
            "migration_ready": migration_ready,
            "error": error,
        }

    def _render(self, request, *, error="", status=200):
        response = render(
            request,
            self.template_name,
            self._context(error=error),
            status=status,
        )
        return self._no_store(response)

    def get(self, request, *args, **kwargs):
        return self._render(request)

    def _create(self, request):
        label = self._clean_label(request.POST.get("label"))
        if not 2 <= len(label) <= 80:
            raise ValueError("El nombre debe tener entre 2 y 80 caracteres.")

        code = validate_new_payment_method_code(label)
        order = self._clean_order(request.POST.get("order"), default=100)

        if MetodoPago.objects.filter(
            Q(codigo=code) | Q(nombre__iexact=label)
        ).exists():
            raise ValueError("Ya existe un método de pago con ese nombre o código.")

        MetodoPago.objects.create(
            codigo=code,
            nombre=label,
            activo=True,
            es_efectivo=False,
            es_sistema=False,
            aplica_4xmil_egresos=request.POST.get("expense_tax_enabled") == "1",
            orden=order,
            version=1,
            actualizado_por=request.user,
            actualizado_por_nombre=self._actor_name(request.user),
        )
        return f"Se agregó el método «{label}»."

    def _locked_method(self, request):
        code = normalize_payment_method_code(request.POST.get("code"))
        if not code or code in INTERNAL_PAYMENT_CODES:
            raise ValueError("El método de pago no es válido.")
        method = MetodoPago.objects.select_for_update().filter(pk=code).first()
        if not method:
            raise ValueError("El método de pago ya no existe.")
        expected = self._expected_version(request.POST.get("version"))
        if method.version != expected:
            error = ValueError(
                "Otro usuario modificó este método. Actualiza la página e inténtalo de nuevo."
            )
            error.stale = True
            raise error
        return method

    def _update(self, request):
        method = self._locked_method(request)
        label = self._clean_label(request.POST.get("label"))
        if not 2 <= len(label) <= 80:
            raise ValueError("El nombre debe tener entre 2 y 80 caracteres.")
        if not method.es_sistema:
            validate_new_payment_method_code(label)
        order = self._clean_order(request.POST.get("order"), default=method.orden)
        if MetodoPago.objects.exclude(pk=method.pk).filter(nombre__iexact=label).exists():
            raise ValueError("Ya existe otro método con ese nombre.")

        tax_enabled = method.aplica_4xmil_egresos
        if request.POST.get("tax_setting_present") == "1":
            tax_enabled = request.POST.get("expense_tax_enabled") == "1"
        changed = method.nombre != label or method.orden != order or method.aplica_4xmil_egresos != tax_enabled
        if changed:
            method.nombre = label
            method.orden = order
            method.aplica_4xmil_egresos = tax_enabled
            method.version += 1
            method.actualizado_por = request.user
            method.actualizado_por_nombre = self._actor_name(request.user)
            method.save(update_fields=[
                "nombre", "orden", "aplica_4xmil_egresos", "version", "actualizado_en",
                "actualizado_por", "actualizado_por_nombre",
            ])
        return (
            f"Se actualizó el método «{label}»."
            if changed else "El método ya tenía esos datos."
        )

    def _toggle(self, request):
        method = self._locked_method(request)
        active_raw = str(request.POST.get("active") or "").strip().lower()
        if active_raw not in {"0", "1", "false", "true"}:
            raise ValueError("El estado solicitado no es válido.")
        active = active_raw in {"1", "true"}
        if method.es_efectivo and not active:
            raise ValueError(
                "Efectivo no puede desactivarse porque sostiene la caja y las devoluciones."
            )
        if not active and method.activo:
            if MetodoPago.objects.select_for_update().filter(activo=True).count() <= 1:
                raise ValueError("Debe permanecer al menos un método de pago activo.")

        changed = method.activo != active
        if changed:
            method.activo = active
            method.version += 1
            method.actualizado_por = request.user
            method.actualizado_por_nombre = self._actor_name(request.user)
            method.save(update_fields=[
                "activo", "version", "actualizado_en",
                "actualizado_por", "actualizado_por_nombre",
            ])
        state = "activó" if active else "desactivó"
        return (
            f"Se {state} el método «{method.nombre}»."
            if changed else f"El método «{method.nombre}» ya tenía ese estado."
        )

    def post(self, request, *args, **kwargs):
        if not is_web_master_role(request.user):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede administrar los métodos de pago."
            )
        if not payment_method_table_ready():
            return self._render(
                request,
                error="Aplica la migración 0028 antes de administrar los métodos de pago.",
                status=503,
            )
        if not request.user.check_password(request.POST.get("password_web_master") or ""):
            return self._render(
                request,
                error="La contraseña del Web Master no es correcta.",
                status=400,
            )

        action = str(request.POST.get("action") or "").strip().lower()
        handlers = {
            "create": self._create,
            "update": self._update,
            "toggle": self._toggle,
        }
        if action not in handlers:
            return self._render(request, error="La acción solicitada no es válida.", status=400)

        try:
            with transaction.atomic():
                success_message = handlers[action](request)
        except ValueError as exc:
            return self._render(
                request,
                error=str(exc),
                status=409 if getattr(exc, "stale", False) else 400,
            )
        except IntegrityError:
            return self._render(
                request,
                error="No se pudo guardar: el nombre o código ya está en uso.",
                status=409,
            )
        except DatabaseError:
            logger.exception("No se pudo modificar el catálogo de métodos de pago")
            return self._render(
                request,
                error="No se pudo guardar el cambio. Verifica la migración 0028.",
                status=503,
            )

        messages.success(request, success_message)
        return self._no_store(redirect("configuracion_metodos_pago"))


@method_decorator(
    sensitive_post_parameters(
        "empleado_password",
        "codigo_descuento_merk2888",
    ),
    name="dispatch",
)
class GenerarVentaView(LoginRequiredMixin, View):
    template_name = "generar_venta.html"
    success_url   = reverse_lazy("generar_venta")
    EMPLOYEE_DISCOUNT_RATE = Decimal("0.10")
    WEB_MASTER_DISCOUNT_RATE = Decimal("1.00")

    # =========================
    # Helpers TURNO / LOCK
    # =========================
    def _get_turno_activo(self, user):
        return (TurnoCaja.objects
                .select_related("puntopago")
                .filter(cajero=user, estado="ABIERTO")
                .order_by("-inicio")
                .first())

    def _resolve_sucursal_from_turno(self, turno):
        """
        Intenta deducir sucursal desde el punto de pago del turno.
        Ajusta según tu modelo (pp.sucursalid / pp.sucursal).
        """
        pp = getattr(turno, "puntopago", None)
        if not pp:
            return None
        return getattr(pp, "sucursalid", None) or getattr(pp, "sucursal", None)

    def _lock_fields(self, form, field_names=("sucursal", "puntopago")):
        """
        Bloquea campos en el form (solo UX; el backend igual ignora POST).
        """
        for fname in field_names:
            if fname in form.fields:
                form.fields[fname].disabled = True
                form.fields[fname].widget.attrs.update({
                    "readonly": "readonly",
                    "data-locked": "1",
                })
        return form

    @staticmethod
    def _normalize_document(value):
        return re.sub(r"[^0-9A-Za-z]+", "", str(value or "")).lower()

    @classmethod
    def _empleado_es_web_master(cls, empleado):
        usuario = getattr(empleado, "usuarioid", None)
        rol = getattr(usuario, "rolid", None) if usuario else None
        role_name = normalize_permission_key(getattr(rol, "nombre", ""))
        return role_name in WEB_MASTER_ROLE_NAMES

    @classmethod
    def _employee_sale_pricing(cls, empleado_comprador, total_cuenta):
        total_cuenta = _round_account_peso(total_cuenta)
        web_master_free = bool(
            empleado_comprador
            and total_cuenta > 0
            and cls._empleado_es_web_master(empleado_comprador)
        )
        if not empleado_comprador or total_cuenta <= 0:
            return Decimal("0"), total_cuenta, False
        if web_master_free:
            descuento = _round_account_peso(
                total_cuenta * cls.WEB_MASTER_DISCOUNT_RATE
            )
            return descuento, _round_account_peso(total_cuenta - descuento), True

        descuento = _round_account_peso(
            total_cuenta * cls.EMPLOYEE_DISCOUNT_RATE
        )
        total = _round_account_peso(total_cuenta - descuento)
        return descuento, total, False

    @classmethod
    def _empleado_por_documento_cliente(cls, cliente):
        doc = cls._normalize_document(getattr(cliente, "numerodocumento", ""))
        if not doc:
            return None

        matches = []
        for empleado in Empleado.objects.select_related(
            "usuarioid__rolid"
        ).all():
            if cls._normalize_document(empleado.numerodocumento) == doc:
                matches.append(empleado)
                if len(matches) == 2:
                    raise ValueError(
                        "Hay varios empleados con el mismo documento; "
                        "corrige los registros antes de autorizar el descuento."
                    )
        return matches[0] if matches else None

    @classmethod
    def _validar_compra_empleado(cls, *, cajero_user, cliente, empleado_password):
        if not cliente:
            return None

        empleado_comprador = cls._empleado_por_documento_cliente(cliente)
        if not empleado_comprador:
            return None

        empleado_cajero = getattr(cajero_user, "empleado", None)
        if empleado_cajero and empleado_cajero.pk == empleado_comprador.pk:
            raise ValueError("Un empleado no puede autofacturarse con descuento.")

        doc_cajero = cls._normalize_document(getattr(empleado_cajero, "numerodocumento", "")) if empleado_cajero else ""
        doc_comprador = cls._normalize_document(getattr(empleado_comprador, "numerodocumento", ""))
        if doc_cajero and doc_comprador and doc_cajero == doc_comprador:
            raise ValueError("Un empleado no puede autofacturarse con descuento.")

        usuario_comprador = getattr(empleado_comprador, "usuarioid", None)
        if not usuario_comprador:
            raise ValueError("El empleado comprador no tiene usuario asociado para autorizar el descuento.")

        if not empleado_password:
            raise ValueError("La compra de empleado requiere la contrasena del trabajador comprador.")

        if not usuario_comprador.check_password(empleado_password):
            raise ValueError("La contrasena del empleado comprador no es correcta.")

        return empleado_comprador

    # ---------- GET ----------
    def _producto_desde_visor(self, request, turno, sucursal):
        """El visor solo aporta ID y cantidad; precio e inventario salen del POS."""
        if not user_can_access_url_name(request.user, "generar_venta"):
            return None, "No tienes permiso para generar ventas."
        if not turno or request.GET.get("visor_turno") != str(turno.pk):
            return None, "El turno del visor ya no está abierto. Regresa al visor y vuelve a consultar el producto."
        product_id = request.GET.get("visor_producto", "")
        quantity = request.GET.get("visor_cantidad", "")
        if (not re.fullmatch(r"[1-9][0-9]{0,9}", product_id)
                or int(product_id) > 2147483647
                or not re.fullmatch(r"[1-9][0-9]{0,6}", quantity)
                or int(quantity) > 1000000):
            return None, "La cantidad del visor debe estar entre 1 y 1.000.000, en unidades o gramos."
        if not sucursal:
            return None, "Configura la sucursal antes de enviar productos desde el visor."
        item = (Inventario.objects.select_related("productoid")
                .filter(sucursalid=sucursal, productoid_id=int(product_id)).first())
        if not item:
            return None, "Ese producto no está en el inventario de la sucursal de esta venta."
        product = item.productoid
        if product.tipo_ptm:
            return None, "PTM se registra en Operaciones PTM, no en el carrito de productos."
        # Precargar un carrito no reserva ni descuenta inventario. Se permite
        # trasladar la cantidad elegida aunque el stock sea cero o negativo.
        return {
            "id": str(product.pk), "cantidad": int(quantity),
            "nombre": product.nombre, "precio_unitario": str(product.precio),
            "codigo_de_barras": product.codigo_de_barras or "",
            "cantidad_disponible": item.cantidad,
        }, ""

    def get(self, request, *args, **kwargs):
        turno_requerido = is_feature_enabled(
            TURN_REQUIRED_FEATURE,
            fresh=True,
        )
        desde_visor = any(key in request.GET for key in (
            "visor_producto", "visor_cantidad", "visor_turno",
        ))
        turno = self._get_turno_activo(request.user) if turno_requerido else None
        if turno_requerido and not turno:
            messages.error(request, "Debes iniciar un turno de caja para poder generar ventas.")
            return redirect("turno_caja")

        initial = {}
        suc_inst = None
        pp_inst = None
        config_error = ""
        puntos_disponibles = True

        if turno:
            pp_inst = getattr(turno, "puntopago", None)
            suc_inst = self._resolve_sucursal_from_turno(turno)
        else:
            empleado = getattr(request.user, "empleado", None)
            suc_inst = getattr(empleado, "sucursalid", None) if empleado else None
            if suc_inst:
                puntos = list(
                    PuntosPago.objects
                    .filter(sucursalid=suc_inst)
                    .order_by("nombre", "puntopagoid")[:2]
                )
                puntos_disponibles = bool(puntos)
                if len(puntos) == 1:
                    pp_inst = puntos[0]
                elif not puntos:
                    config_error = (
                        "Tu sucursal asignada no tiene puntos de pago. "
                        "Crea uno antes de generar ventas."
                    )
            else:
                puntos_disponibles = False
                config_error = (
                    "Tu empleado no tiene una sucursal asignada. "
                    "Solicita al Web Master que complete ese dato antes de vender."
                )

        if suc_inst:
            initial["sucursal"] = getattr(suc_inst, "pk", suc_inst)
        if pp_inst:
            initial["puntopago"] = getattr(pp_inst, "pk", pp_inst)

        form_data = request.GET.copy()
        for key in ("visor_producto", "visor_cantidad", "visor_turno"):
            form_data.pop(key, None)
        form = GenerarVentaForm(form_data or None, initial=initial)

        if turno:
            form = self._lock_fields(form)
        elif suc_inst:
            form = self._lock_fields(form, ("sucursal",))

        ctx = self._base_context(form)
        ctx["turno_activo"] = bool(turno)
        ctx["turno_requerido"] = turno_requerido
        ctx["venta_habilitada"] = bool(turno) or (
            not turno_requerido
            and bool(suc_inst)
            and puntos_disponibles
        )
        ctx["config_error"] = config_error
        ctx["turno_id"]     = getattr(turno, "pk", None)
        ctx["sucursal_nombre"]  = getattr(suc_inst, "nombre", "") if suc_inst else ""
        ctx["puntopago_nombre"] = getattr(pp_inst, "nombre", "") if pp_inst else ""
        if desde_visor:
            visor_turno = turno if turno_requerido else self._get_turno_activo(request.user)
            ctx["producto_desde_visor"], ctx["visor_venta_error"] = self._producto_desde_visor(
                request, visor_turno, suc_inst,
            )

        return render(request, self.template_name, ctx)

    # ---------- POST ----------
    @protect_sale
    def post(self, request, *args, **kwargs):
        turno_requerido = is_feature_enabled(
            TURN_REQUIRED_FEATURE,
            fresh=True,
        )
        turno = self._get_turno_activo(request.user) if turno_requerido else None
        if turno_requerido and not turno:
            return JsonResponse({
                "success": False,
                "error": "No puedes generar ventas porque NO tienes un turno de caja iniciado (ABIERTO).",
                "configuration_changed": True,
                "redirect_url": reverse("turno_caja"),
            })

        post_data = request.POST.copy()
        pp_inst = None
        suc_inst = None

        if turno_requerido:
            # En modo controlado, ubicación y caja solo salen del turno.
            pp_inst = getattr(turno, "puntopago", None)
            suc_inst = self._resolve_sucursal_from_turno(turno)
            if not pp_inst or not suc_inst:
                return JsonResponse({
                    "success": False,
                    "error": (
                        "Tu turno activo no tiene punto de pago y/o sucursal "
                        "asociada. Revisa la configuración."
                    ),
                })
            post_data["sucursal"] = str(getattr(suc_inst, "pk", suc_inst))
            post_data["puntopago"] = str(getattr(pp_inst, "pk", pp_inst))
        else:
            # Sin turnos, la sucursal sigue siendo autoritativa desde el
            # empleado autenticado. El navegador solo elige una caja de ella.
            empleado = getattr(request.user, "empleado", None)
            suc_inst = getattr(empleado, "sucursalid", None) if empleado else None
            if not suc_inst:
                return JsonResponse({
                    "success": False,
                    "error": (
                        "Tu empleado no tiene una sucursal asignada. "
                        "No es posible determinar de qué inventario vender."
                    ),
                })
            post_data["sucursal"] = str(suc_inst.pk)

        form = GenerarVentaForm(post_data)
        if not form.is_valid():
            if getattr(settings, "DEBUG", False):
                return JsonResponse({'success': False, 'error': 'Formulario inválido.', 'details': form.errors})
            return JsonResponse({'success': False, 'error': 'Formulario inválido.'})

        data = form.cleaned_data
        if not turno_requerido:
            pp_inst = data.get("puntopago")
            if (
                pp_inst is None
                or pp_inst.sucursalid_id != getattr(suc_inst, "pk", None)
            ):
                return JsonResponse({
                    "success": False,
                    "error": (
                        "El punto de pago seleccionado no pertenece a tu "
                        "sucursal asignada."
                    ),
                })

        productos  = data['productos']     # LISTA (por clean_productos)
        cantidades = data['cantidades']    # LISTA (por clean_cantidades)

        if not productos:
            return JsonResponse({'success': False, 'error': 'Carrito vacío.'})

        try:
            prod_ids = [int(p) for p in productos]
        except (ValueError, TypeError):
            return JsonResponse({'success': False, 'error': 'IDs de productos inválidos.'})

        if len(cantidades) < len(prod_ids):
            return JsonResponse({'success': False, 'error': 'Faltan cantidades para algunos productos.'})

        # ✅ parse qty 1 vez (más rápido)
        try:
            qty_list = [int(cantidades[i]) for i in range(len(prod_ids))]
        except (ValueError, TypeError):
            return JsonResponse({'success': False, 'error': 'Cantidad inválida en el carrito.'})

        # ✅ 1 query y solo campos necesarios
        prods_qs = (
            Producto.objects
            .filter(productoid__in=prod_ids)
            .only("productoid", "nombre", "precio")
        )
        prods_map = {p.productoid: p for p in prods_qs}

        if Producto.objects.filter(pk__in=prod_ids, tipo_ptm__isnull=False).exists():
            return JsonResponse({
                "success": False,
                "error": "PTM se registra en Operaciones PTM, no como mercancía. Usa los botones PTM de esta página.",
                "ptm_url": reverse("operaciones_ptm"),
            }, status=400)

        detalles = []
        total = Decimal('0')

        for pid, qty in zip(prod_ids, qty_list):
            if qty == 0:
                continue
            prod = prods_map.get(pid)
            if not prod:
                continue

            try:
                precio_unit = Decimal(str(prod.precio or 0))
            except (InvalidOperation, TypeError):
                precio_unit = Decimal('0')

            subtotal = precio_unit * Decimal(qty)
            total += subtotal

            detalles.append({
                'productoid'     : prod.productoid,
                'producto'       : prod.nombre,
                'cantidad'       : qty,
                'precio_unitario': precio_unit,
                'subtotal'       : subtotal
            })

        if not detalles:
            return JsonResponse({'success': False, 'error': 'No hay ítems válidos para procesar.'})

        detalles, total = self._apply_bag_promo(detalles)

        cliente_id = data.get('cliente_id')
        cliente_inst = Cliente.objects.filter(pk=cliente_id).first() if cliente_id else None
        empleado_comprador = None
        descuento_empleado = Decimal("0")
        beneficio_web_master = False
        beneficio_merk2888 = False
        autorizacion_descuento_id = None
        codigo_descuento_merk2888 = (
            data.get("codigo_descuento_merk2888") or ""
        ).strip()
        subtotal_original = _round_account_peso(total)

        try:
            beneficio_merk2888 = is_special_client(cliente_inst)
            if beneficio_merk2888:
                autorizacion = preview_one_time_code(
                    cliente_inst,
                    codigo_descuento_merk2888,
                    actor=request.user,
                    ip_address=request.META.get("REMOTE_ADDR"),
                )
                autorizacion_descuento_id = autorizacion.pk
                descuento_empleado = subtotal_original
                total = Decimal("0")
            else:
                if codigo_descuento_merk2888:
                    raise SpecialDiscountError(
                        "La clave es inválida, venció o ya fue utilizada."
                    )
                empleado_comprador = self._validar_compra_empleado(
                    cajero_user=request.user,
                    cliente=cliente_inst,
                    empleado_password=data.get("empleado_password"),
                )
                (
                    descuento_empleado,
                    total,
                    beneficio_web_master,
                ) = self._employee_sale_pricing(
                    empleado_comprador,
                    total,
                )
        except SpecialDiscountError:
            return JsonResponse({
                "success": False,
                "error": "La clave es inválida, venció o ya fue utilizada.",
            })
        except ValueError as exc:
            return JsonResponse({'success': False, 'error': str(exc)})

        # pagos puede llegar como LISTA o como STRING JSON
        pagos = data.get("pagos") or []
        if isinstance(pagos, str):
            try:
                pagos = json.loads(pagos or "[]")
            except Exception:
                pagos = []

        medio_pago_simple = (data.get("medio_pago") or "").strip().lower()
        efectivo_recibido = data.get("efectivo_recibido") or Decimal("0")
        nequi_notificacion_id = data.get("nequi_notificacion_id")

        # 🔥 si quieres máxima velocidad en prod, NO imprimas debug
        if getattr(settings, "DEBUG", False):
            try:
                print("\n[VENTA DEBUG] ---------------------------")
                print("TOTAL_BACK:", total)
                print("MEDIO_BACK:", medio_pago_simple)
                print("PAGOS_BACK:", pagos)
                print("EFECTIVO_RECIBIDO_BACK:", efectivo_recibido)
                print("TURNO_ACTIVO:", getattr(turno, "pk", None))
            except Exception:
                pass

        pagos_normalizados = self._normalize_payments(
            pagos,
            total,
            medio_pago_simple,
            allowed_codes=active_payment_method_codes(),
        )

        if total > 0 and not pagos_normalizados:
            return JsonResponse({'success': False, 'error': 'Debe indicar el/los pagos.'})

        if total <= 0:
            pagos_normalizados = []

        # ✅ ULTRA FAST: inventario en 1 UPDATE atómico
        return self._crear_venta_ultra_fast(
            request.user, suc_inst, pp_inst,
            cliente_id,
            pagos_normalizados,
            detalles, total,
            efectivo_recibido,
            cliente_inst=cliente_inst,
            empleado_comprador=empleado_comprador,
            descuento_empleado=descuento_empleado,
            beneficio_web_master=beneficio_web_master,
            beneficio_merk2888=beneficio_merk2888,
            autorizacion_descuento_id=autorizacion_descuento_id,
            codigo_descuento_merk2888=codigo_descuento_merk2888,
            subtotal_original=subtotal_original,
            turno=turno,
            turno_requerido=turno_requerido,
            nequi_notificacion_id=nequi_notificacion_id,
        )

    # =========================
    # base / pagos
    # =========================
    def _base_context(self, form, detalles=None, total=Decimal('0')):
        methods = payment_method_options(active_only=True)
        active_codes = {
            method["code"] for method in methods if method["active"]
        }
        return {
            'integrated_pos_enabled': getattr(settings, 'NOVA_INTEGRATED_POS_ENABLED', False),
            'integrated_journal_enabled': getattr(settings, 'NOVA_INTEGRATED_JOURNAL_ENABLED', False),
            'form': form,
            'detalles': detalles or [],
            'total': total,
            'payment_methods': methods,
            'payment_method_labels': {
                method["code"]: method["label"] for method in methods
            },
            'nequi_payment_method_enabled': NEQUI_PAYMENT_CODE in active_codes,
        }

    @staticmethod
    def _to_decimal(x):
        try:
            value = Decimal(str(x))
            return value if value.is_finite() else Decimal("0")
        except Exception:
            return Decimal("0")

    @staticmethod
    def _nequi_sale_status(nequi_pago_total, nequi_notification):
        has_nequi_payment = GenerarVentaView._to_decimal(nequi_pago_total) > 0
        is_linked = has_nequi_payment and nequi_notification is not None
        return {
            "nequi_payment": has_nequi_payment,
            "nequi_linked": is_linked,
            "nequi_notification_id": (
                getattr(nequi_notification, "pk", None) if is_linked else None
            ),
        }

    @staticmethod
    def _normalize_payments(
        pagos_list,
        total,
        medio_pago_simple="",
        *,
        allowed_codes=None,
    ):
        # El valor predeterminado mantiene este helper puro para pruebas y
        # compatibilidad previa a 0028. Los POST reales siempre inyectan el
        # conjunto activo consultado justo antes de registrar la venta.
        allowed = {
            row["code"] for row in DEFAULT_PAYMENT_METHODS
        } if allowed_codes is None else {
            normalize_payment_method_code(code) for code in allowed_codes
        }
        allowed.discard("")
        total = GenerarVentaView._to_decimal(total)

        if total <= 0:
            return []

        if isinstance(pagos_list, list) and len(pagos_list) > 0:
            amounts = {}
            for it in pagos_list:
                if not isinstance(it, dict):
                    return []

                medio = normalize_payment_method_code(it.get("medio_pago"))
                if medio not in allowed:
                    return []

                monto = GenerarVentaView._to_decimal(it.get("monto", "0"))
                if monto <= 0:
                    continue

                amounts[medio] = amounts.get(medio, Decimal("0")) + monto

            acc = [
                {"medio_pago": medio, "monto": monto}
                for medio, monto in amounts.items()
            ]

            if not acc:
                return []

            suma = sum((p["monto"] for p in acc), Decimal("0"))
            diff = suma - total
            if diff.copy_abs() > Decimal("0.01"):
                return []

            diff2 = total - suma
            if diff2 != 0:
                acc[-1]["monto"] = (acc[-1]["monto"] + diff2)

            return acc

        medio = normalize_payment_method_code(medio_pago_simple)
        if medio in allowed:
            return [{"medio_pago": medio, "monto": total}]

        return []

    @staticmethod
    def _apply_bag_promo(detalles):
        from pos_shared.pricing import apply_bag_promo
        return apply_bag_promo(detalles)

    # =========================
    # Receipt
    # =========================
    @staticmethod
    def _build_receipt_text(
        venta_data: Dict[str, Any],
        detalles: list[dict],
        total,
        pagos: list[dict],
        paper_size=TAMANO_GRANDE,
    ):
        def money(n):
            return _format_money_cop(n)

        try:
            WIDTH = resolve_print_profile(
                SISTEMA_WINDOWS,
                paper_size,
            ).width_chars
        except ValueError:
            WIDTH = DEFAULT_PRINT_PROFILE.width_chars

        def line(txt=""):
            t = str(txt or "")
            return t[:WIDTH]

        def wrapped(txt=""):
            return textwrap.wrap(
                str(txt or ""),
                width=WIDTH,
                break_long_words=True,
                break_on_hyphens=False,
            ) or [""]

        def lr(left, right):
            left = str(left or "")
            right = str(right or "")
            if len(right) >= WIDTH:
                return right[-WIDTH:]
            left = left[:max(0, WIDTH - len(right) - 1)]
            space = max(1, WIDTH - len(left) - len(right))
            return left + (" " * space) + right

        ahora = (venta_data or {}).get("fecha_hora") or timezone.localtime()

        cajero_nombre = (venta_data or {}).get("cajero_nombre", "") or "—"
        refund_total  = Decimal((venta_data or {}).get("refund_total", 0) or 0)
        cambio        = Decimal((venta_data or {}).get("cambio", 0) or 0)
        efectivo_recibido = Decimal(
            (venta_data or {}).get("efectivo_recibido", 0) or 0
        )
        descuento_empleado = Decimal((venta_data or {}).get("descuento_empleado", 0) or 0)
        empleado_comprador = (venta_data or {}).get("empleado_comprador", "") or ""
        beneficio_web_master = bool(
            (venta_data or {}).get("beneficio_web_master", False)
        )
        beneficio_merk2888 = bool(
            (venta_data or {}).get("beneficio_merk2888", False)
        )
        venta_id      = (venta_data or {}).get("venta_id", "")
        total_dec = Decimal(total or 0)
        subtotal_factura_raw = sum(
            (Decimal(d.get("subtotal") or 0) for d in detalles or []),
            Decimal("0"),
        )
        subtotal_factura = _round_account_peso(subtotal_factura_raw)
        descuento_calculado = Decimal("0")
        if subtotal_factura > 0 and total_dec >= 0:
            descuento_calculado = (subtotal_factura - total_dec).quantize(Decimal("0.01"))
            if descuento_calculado < Decimal("0.01"):
                descuento_calculado = Decimal("0")
        descuento_total = max(descuento_empleado, descuento_calculado)
        if descuento_total > 0 and subtotal_factura <= total_dec:
            subtotal_factura = total_dec + descuento_total

        head = [
            line("NOVA POS"),
            line("MERK2888"),
            line("NIT: 28.565.875 - 4"),
            line("FACTURA"),
        ]
        if venta_id not in (None, ""):
            head.append(line(f"Factura #{venta_id}"))
        head.append(lr("Fecha:", ahora.strftime("%Y-%m-%d %H:%M")))
        head.extend(wrapped(
            f"Sucursal: {(venta_data or {}).get('sucursal_nombre', '')}"
        ))
        head.extend(wrapped(f"Cajero: {cajero_nombre}"))
        head.append("-" * WIDTH)

        body = []
        for d in detalles:
            product_lines = textwrap.wrap(
                str(d.get("producto", "") or "(Producto)"),
                width=WIDTH,
                break_long_words=True,
                break_on_hyphens=False,
            ) or ["(Producto)"]
            qty = d.get("cantidad", 1)
            pu  = d.get("precio_unitario", Decimal("0"))
            sub = d.get("subtotal", Decimal("0"))
            body.extend(line(product_line) for product_line in product_lines)
            body.append(lr(f" x{qty}  @ {money(pu)}", money(sub)))

        pay_lines = ["-" * WIDTH]
        if pagos:
            pay_lines.append(line("PAGOS:"))
            payment_labels = payment_method_label_map(
                include_codes=[p.get("medio_pago") for p in pagos],
            )
            for p in pagos:
                mp = payment_method_label(
                    p.get("medio_pago"),
                    labels=payment_labels,
                ).upper()
                pay_lines.append(lr(mp[:18], money(p.get("monto", 0))))
        elif beneficio_merk2888:
            pay_lines.append(line("SIN PAGO - BENEFICIO 100%"))

        foot = ["-" * WIDTH]
        if refund_total > 0:
            foot.append(lr("DEVUELTO:", money(refund_total)))
        if descuento_total > 0:
            foot.append(lr("SUBTOTAL:", money(subtotal_factura)))
            if beneficio_merk2888:
                descuento_label = "BENEFICIO MERK2888:"
            elif beneficio_web_master:
                descuento_label = "BENEFICIO WEB MASTER:"
            else:
                descuento_label = "DESC. EMPLEADO:" if descuento_empleado > 0 else "DESCUENTO:"
            foot.append(lr(descuento_label, f"-{money(descuento_total)}"))
            foot.append(lr("USTED AHORRA:", money(descuento_total)))
            if empleado_comprador:
                foot.append(line(f"Empleado: {empleado_comprador}"))

        foot.append(lr("TOTAL:", money(total)))
        if efectivo_recibido > 0:
            foot.append(lr("RECIBIDO:", money(efectivo_recibido)))
        if cambio > 0:
            foot.append(lr("CAMBIO:", money(cambio)))
        foot += [
            "",
            line("¡Gracias por su compra! :) "),
            "",
        ]

        return "\n".join(head + body + pay_lines + foot)

    # =========================
    # ✅ ULTRA FAST CREAR VENTA
    # =========================
    @staticmethod
    def _crear_venta_ultra_fast(
        user, suc_inst, pp_inst, cliente_id, pagos, detalles, total, efectivo_recibido,
        cliente_inst=None, empleado_comprador=None, descuento_empleado=Decimal("0"),
        beneficio_web_master=False, beneficio_merk2888=False,
        autorizacion_descuento_id=None, codigo_descuento_merk2888="",
        subtotal_original=Decimal("0"), turno=None, turno_requerido=True,
        nequi_notificacion_id=None, occurred_at=None, propagate_errors=False,
        offline_discount_reservation=None
    ):
        """
        ULTRA FAST:
        - NO select_for_update + NO bulk_update con loop Python
        - 1 UPDATE atómico con Case/When para inventario
        - bulk_create detalles y pagos
        """
        try:
            ahora = timezone.localtime(occurred_at) if occurred_at is not None else timezone.localtime()
            submitted_payment_codes = {
                normalize_payment_method_code(payment.get("medio_pago"))
                for payment in (pagos or [])
                if isinstance(payment, dict)
            }
            submitted_payment_codes.discard("")
            catalog_ready = payment_method_table_ready()
            if not catalog_ready:
                fallback_codes = {
                    row["code"]
                    for row in DEFAULT_PAYMENT_METHODS
                    if row["active"]
                }
                if not submitted_payment_codes.issubset(fallback_codes):
                    return JsonResponse({
                        "success": False,
                        "error": "El método de pago no está disponible.",
                        "configuration_changed": True,
                    })

            empleado = getattr(user, "empleado", None)
            if empleado is None:
                return JsonResponse({'success': False, 'error': 'El usuario no tiene un empleado asociado.'})

            cajero_nombre = f"{getattr(empleado, 'nombre', '')} {getattr(empleado, 'apellido', '')}".strip()
            if not cajero_nombre:
                cajero_nombre = (getattr(user, "get_full_name", lambda: "")() or getattr(user, "username", "") or "—").strip()

            refund_total = sum(
                (-(d.get("subtotal") or Decimal("0")))
                for d in (detalles or [])
                if int(d.get("cantidad") or 0) < 0
            )
            if refund_total < 0:
                refund_total = Decimal("0")

            qty_map = {}
            for d in detalles:
                pid = int(d["productoid"])
                qty_map[pid] = qty_map.get(pid, 0) + int(d["cantidad"])
            prod_ids = list(qty_map.keys())

            with transaction.atomic():
                if catalog_ready and submitted_payment_codes:
                    locked_active_codes = set(
                        MetodoPago.objects
                        .select_for_update()
                        .filter(
                            codigo__in=submitted_payment_codes,
                            activo=True,
                        )
                        .values_list("codigo", flat=True)
                    )
                    if locked_active_codes != submitted_payment_codes:
                        return JsonResponse({
                            "success": False,
                            "error": (
                                "Uno de los métodos de pago fue desactivado. "
                                "Actualiza la página y selecciona otro."
                            ),
                            "configuration_changed": True,
                            "redirect_url": reverse("generar_venta"),
                        })

                # El mismo bloqueo es usado por el panel de configuración y
                # por el inicio de turnos. Así un cambio concurrente nunca deja
                # una venta a mitad entre ambos modos.
                turno_requerido_actual = locked_feature_enabled(
                    TURN_REQUIRED_FEATURE,
                )
                if turno_requerido_actual:
                    turno_id = getattr(turno, "pk", turno)
                    turno = (
                        TurnoCaja.objects
                        .select_for_update()
                        .filter(
                            pk=turno_id,
                            cajero=user,
                            puntopago=pp_inst,
                            estado="ABIERTO",
                        )
                        .first()
                    )
                    if not turno:
                        return JsonResponse({
                            "success": False,
                            "error": (
                                "El control de turnos está activo y tu turno "
                                "cambió o ya fue cerrado. Actualiza la página."
                            ),
                            "configuration_changed": True,
                            "redirect_url": reverse("turno_caja"),
                        })
                    if not _can_use_payment_point_for_turn(
                        user,
                        user,
                        pp_inst,
                    ):
                        return JsonResponse({
                            "success": False,
                            "error": (
                                "El punto de pago de tu turno ya no pertenece "
                                "a tu sucursal asignada. Solicita una revisión."
                            ),
                        })
                else:
                    turno = None

                nequi_notification = None
                autorizacion_descuento = None
                nequi_pago_total = sum(
                    (
                        GenerarVentaView._to_decimal(p.get("monto", 0))
                        for p in (pagos or [])
                        if normalize_payment_method_code(p.get("medio_pago")) == NEQUI_PAYMENT_CODE
                    ),
                    Decimal("0")
                )

                if nequi_notificacion_id:
                    if not locked_feature_enabled(NEQUI_API_FEATURE):
                        return JsonResponse({
                            "success": False,
                            "error": (
                                "La vinculación automática con Nequi fue "
                                "desactivada. Actualiza la página y registra "
                                "la venta como Nequi no vinculada."
                            ),
                            "feature_disabled": NEQUI_API_FEATURE,
                            "configuration_changed": True,
                            "redirect_url": reverse("generar_venta"),
                        })
                    if nequi_pago_total <= 0:
                        return JsonResponse({
                            "success": False,
                            "error": "Seleccionaste un pago recibido por Nequi, pero la venta no tiene pago por Nequi."
                        })

                    nequi_notification = (
                        NotificacionNequi.objects
                        .select_for_update()
                        .filter(
                            pk=nequi_notificacion_id,
                            es_ingreso=True,
                            venta__isnull=True,
                        )
                        .first()
                    )
                    if not nequi_notification:
                        return JsonResponse({
                            "success": False,
                            "error": "Ese pago recibido por Nequi ya fue usado o no esta disponible."
                        })

                    nequi_monto = GenerarVentaView._to_decimal(nequi_notification.monto or 0)
                    if nequi_monto < nequi_pago_total:
                        return JsonResponse({
                            "success": False,
                            "error": (
                                f"El pago recibido por Nequi seleccionado ({nequi_monto}) "
                                f"no cubre el pago Nequi ({nequi_pago_total})."
                            )
                        })

                cliente_inst = cliente_inst or (Cliente.objects.filter(pk=cliente_id).first() if cliente_id else None)
                if beneficio_merk2888:
                    if not autorizacion_descuento_id:
                        raise SpecialDiscountError(
                            "La clave es inválida, venció o ya fue utilizada."
                        )
                    if offline_discount_reservation is not None:
                        from local_pos.integrated_discounts import lock_reserved_code
                        autorizacion_descuento = lock_reserved_code(cliente_inst, autorizacion_descuento_id,
                            offline_discount_reservation, user, pp_inst, occurred_at)
                    else:
                        autorizacion_descuento = lock_one_time_code(
                            cliente_inst, codigo_descuento_merk2888, autorizacion_descuento_id)
                elif autorizacion_descuento_id:
                    raise SpecialDiscountError(
                        "La clave no corresponde al cliente seleccionado."
                    )

                mediopago = "mixto" if len(pagos) >= 2 else (pagos[0]["medio_pago"] if pagos else "sin_pago").lower()

                venta = Venta.objects.create(
                    fecha       = ahora.date(),
                    hora        = ahora.time(),
                    clienteid   = cliente_inst,
                    empleadoid  = empleado,
                    sucursalid  = suc_inst,
                    puntopagoid = pp_inst,
                    total       = total,
                    mediopago   = mediopago
                )

                # Detalles (bulk)
                det_objs = [
                    DetalleVenta(
                        ventaid=venta,
                        productoid_id=int(d["productoid"]),
                        cantidad=int(d["cantidad"]),
                        preciounitario=d["precio_unitario"],
                    )
                    for d in detalles
                ]
                DetalleVenta.objects.bulk_create(det_objs, batch_size=1000)

                # Asegura inventarios existentes (solo ids)
                existentes = set(
                    Inventario.objects
                    .filter(sucursalid=suc_inst, productoid_id__in=prod_ids)
                    .values_list("productoid_id", flat=True)
                )
                missing = [pid for pid in prod_ids if pid not in existentes]
                if missing:
                    Inventario.objects.bulk_create(
                        [Inventario(sucursalid=suc_inst, productoid_id=pid, cantidad=0) for pid in missing],
                        batch_size=2000,
                        ignore_conflicts=True
                    )

                # ✅ 1 UPDATE atómico: cantidad = cantidad - qty
                whens = [When(productoid_id=pid, then=Value(qty)) for pid, qty in qty_map.items()]
                delta = Case(*whens, default=Value(0), output_field=IntegerField())

                Inventario.objects.filter(
                    sucursalid=suc_inst,
                    productoid_id__in=prod_ids
                ).update(
                    cantidad=F("cantidad") - delta
                )

                # Pagos (bulk)
                pagos_objs = []
                efectivo_monto = Decimal("0")
                for p in pagos:
                    mp = (p.get("medio_pago") or "").lower()
                    monto = GenerarVentaView._to_decimal(p.get("monto", 0))
                    pagos_objs.append(PagoVenta(ventaid=venta, medio_pago=mp, monto=monto))
                    if mp == CASH_PAYMENT_CODE:
                        efectivo_monto += monto

                if pagos_objs:
                    PagoVenta.objects.bulk_create(pagos_objs, batch_size=500)

                # caja (1 update)
                if efectivo_monto > 0:
                    PuntosPago.objects.filter(pk=pp_inst.pk).update(
                        dinerocaja=F("dinerocaja") + efectivo_monto
                    )

                if nequi_notification:
                    NotificacionNequi.objects.filter(pk=nequi_notification.pk).update(
                        venta=venta,
                        usado_en=timezone.now(),
                    )

                if autorizacion_descuento:
                    consume_one_time_code(
                        autorizacion_descuento,
                        venta=venta,
                        usada_por=user,
                        turno=turno,
                        sucursal=suc_inst,
                        subtotal=subtotal_original,
                        descuento=descuento_empleado,
                        turno_requerido=turno_requerido_actual,
                        offline_reservation=offline_discount_reservation,
                        occurred_at=occurred_at if offline_discount_reservation else None,
                    )

            # CAMBIO: solo pago simple en efectivo
            efectivo_recibido = GenerarVentaView._to_decimal(efectivo_recibido)
            cambio = Decimal("0")
            pago_unico_efectivo = bool(
                total > 0
                and pagos
                and len(pagos) == 1
                and normalize_payment_method_code(
                    pagos[0].get("medio_pago")
                ) == CASH_PAYMENT_CODE
            )
            if pago_unico_efectivo:
                if efectivo_recibido <= 0:
                    efectivo_recibido = total
                if efectivo_recibido > total:
                    cambio = efectivo_recibido - total
            else:
                efectivo_recibido = Decimal("0")

            # Esta decisión controla hardware; se consulta fresca para que un
            # cambio Windows/Linux se aplique incluso entre distintos workers.
            print_profile = get_print_profile(pp_inst, fresh=True)

            try:
                receipt_text = GenerarVentaView._build_receipt_text(
                    {
                        "sucursal_nombre": getattr(suc_inst, "nombre", str(suc_inst)),
                        "cajero_nombre": cajero_nombre,
                        "refund_total": refund_total,
                        "fecha_hora": ahora,
                        "efectivo_recibido": efectivo_recibido,
                        "cambio": cambio,
                        "venta_id": venta.pk,
                        "descuento_empleado": descuento_empleado,
                        "empleado_comprador": str(empleado_comprador or ""),
                        "beneficio_web_master": beneficio_web_master,
                        "beneficio_merk2888": beneficio_merk2888,
                    },
                    detalles,
                    total,
                    pagos,
                    paper_size=print_profile.tamano_factura,
                )
                nequi_status = GenerarVentaView._nequi_sale_status(
                    nequi_pago_total,
                    nequi_notification,
                )
            except Exception:
                # La venta ya quedó confirmada. Nunca responder como fallo y
                # provocar un reintento/duplicado solo porque falló el ticket.
                logger.exception(
                    "Venta %s creada, pero no se pudo construir el recibo.",
                    venta.pk,
                )
                receipt_text = (
                    f"VENTA #{venta.pk}\n"
                    f"TOTAL: {_format_money_cop(total)}\n"
                    "Consulta el detalle para reimprimir la factura.\n"
                )
                nequi_status = {
                    "nequi_payment": nequi_pago_total > 0,
                    "nequi_linked": bool(nequi_notification),
                    "nequi_notification_id": (
                        getattr(nequi_notification, "pk", None)
                        if nequi_notification
                        else None
                    ),
                }

            print_token = ""
            if print_profile.sistema_operativo == SISTEMA_LINUX:
                try:
                    print_token = _build_sale_print_token(
                        venta,
                        user,
                        print_profile,
                        receipt_text,
                    )
                except Exception:
                    # La venta ya está confirmada. Un fallo excepcional al
                    # firmar el ticket no puede convertirla en un POST fallido.
                    logger.exception(
                        "Venta %s creada, pero no se pudo firmar su ticket Linux.",
                        venta.pk,
                    )

            return JsonResponse({
                "success": True,
                "venta_id": venta.pk,
                "receipt_text": receipt_text,
                "print_operating_system": print_profile.sistema_operativo,
                "print_paper_size": print_profile.tamano_factura,
                "print_auto_cut": print_profile.corte_automatico,
                "print_token": print_token,
                "sale_total": str(total),
                "web_master_free_sale": bool(beneficio_web_master),
                "merk2888_free_sale": bool(beneficio_merk2888),
                **nequi_status,
            })

        except SpecialDiscountError:
            return JsonResponse({
                "success": False,
                "error": "La clave es inválida, venció o ya fue utilizada.",
            })
        except Exception as e:
            if propagate_errors:
                raise
            if getattr(settings, "DEBUG", False):
                return JsonResponse({'success': False, 'error': f'Error al crear la venta: {e!s}'})
            return JsonResponse({'success': False, 'error': 'Error al crear la venta.'})

# ============================================================================
# 2) AUTOCOMPLETE SOLO POR ID (FIX: startswith en IntegerField)
# ============================================================================
class ProductoIdAutocompleteView(LoginRequiredMixin, View):
    """
    Autocomplete independiente: SOLO por productoid (ID).
    - term debe ser dígitos.
    - Busca por prefijo (startswith) y prioriza exacto.
    - Filtra por sucursal y stock > 0.
    """
    per_page = 15

    def get(self, request, *args, **kwargs):
        term  = (request.GET.get("term", "") or "").strip()
        sid   = (request.GET.get("sucursal_id") or "").strip()
        limit = int(request.GET.get("limit") or self.per_page)

        if not sid.isdigit():
            return JsonResponse({"results": [], "has_more": False})
        sid = int(sid)

        digits = "".join(ch for ch in term if ch.isdigit())
        if not digits:
            return JsonResponse({"results": [], "has_more": False})

        qs = (
            Producto.objects
            .filter(inventario__sucursalid=sid, inventario__cantidad__gt=0)
            .distinct()
        )

        # ✅ productoid es int: para startswith usamos Cast a texto
        qs = qs.annotate(productoid_str=Cast("productoid", output_field=CharField()))
        qs = qs.filter(productoid_str__startswith=digits)

        try:
            exact_id = int(digits)
        except ValueError:
            exact_id = None

        qs = qs.order_by("productoid")[: max(5, min(50, limit))]

        prod_ids = list(qs.values_list("productoid", flat=True))

        inv_map = {
            inv["productoid_id"]: inv["cantidad"]
            for inv in Inventario.objects.filter(
                productoid_id__in=prod_ids, sucursalid=sid
            ).values("productoid_id", "cantidad")
        }

        rows = list(qs.values("productoid", "nombre", "precio", "codigo_de_barras"))

        if exact_id is not None:
            rows.sort(key=lambda r: (0 if r["productoid"] == exact_id else 1, r["productoid"]))

        results = [{
            "id": r["productoid"],
            "text": f'{r["productoid"]} — {r["nombre"]}',
            "nombre": r["nombre"],
            "precio": float(r["precio"] or 0),
            "stock": int(inv_map.get(r["productoid"], 0)),
            "barcode": r["codigo_de_barras"] or "",
        } for r in rows]

        has_more = len(results) >= limit
        return JsonResponse({"results": results, "has_more": has_more})


# ============================================================================
# 3) SNAPSHOT (permite stock 0 y negativos)
# ============================================================================
class ProductoSnapshotView(View):
    per_hard_limit = 15000

    def get(self, request, *args, **kwargs):
        sid = (request.GET.get("sucursal_id") or "").strip()
        if not sid.isdigit():
            return JsonResponse({"results": []})

        sid = int(sid)

        rows = (Inventario.objects
                .filter(sucursalid=sid)  # ✅ permite stock 0 y negativos
                .select_related("productoid")
                .values(
                    id=F("productoid_id"),
                    name=F("productoid__nombre"),
                    price=F("productoid__precio"),
                    stock=F("cantidad"),
                    barcode=F("productoid__codigo_de_barras"),
                )
                .order_by("productoid__nombre")[:self.per_hard_limit])

        results = [{
            "id": r["id"],
            "name": r["name"],
            "price": float(r["price"] or 0),
            "stock": int(r["stock"] or 0),
            "barcode": r["barcode"] or "",
        } for r in rows]

        return JsonResponse({"results": results})


# ============================================================================
# 4) TICKETS 80mm / 58mm — ESC/POS
#    - Grande: 80mm, 48 columnas, etiqueta objetivo de 60mm.
#    - Pequeña: 58mm, 32 columnas, rollo continuo.
# ============================================================================
TICKET_WIDTH_CHARS = 48
LABEL_HEIGHT_MM    = 60      # ✅ alto objetivo (label)
DOTS_PER_MM        = 8       # 203dpi ~ 8 dots/mm
LABEL_HEIGHT_DOTS  = int(LABEL_HEIGHT_MM * DOTS_PER_MM)  # 60mm => 480 dots aprox
LINE_HEIGHT_DOTS   = 24      # línea Font A aprox (default)

def _format_money_cop(x) -> str:
    """
    Formato COP compacto: $1.234 para enteros y $1,80 cuando hay decimales.
    """
    try:
        q = Decimal(str(x if x is not None else "0"))
    except Exception:
        q = Decimal("0")

    q = q.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if q < 0 else ""
    q_abs = q.copy_abs()

    if q_abs == q_abs.to_integral_value():
        return f"{sign}${int(q_abs):,}".replace(",", ".")

    entero = int(q_abs)
    centavos = int((q_abs - Decimal(entero)) * 100)
    entero_text = f"{entero:,}".replace(",", ".")
    return f"{sign}${entero_text},{centavos:02d}"


def _fmt_money(x: Decimal) -> str:
    return _format_money_cop(x)

def _wrap(text: str, width: int = TICKET_WIDTH_CHARS) -> List[str]:
    """
    Ajusta por palabras y conserva también palabras mayores que el papel.
    """
    s = str(text or "").strip()
    if not s:
        return [""]
    return textwrap.wrap(
        s,
        width=width,
        break_long_words=True,
        break_on_hyphens=False,
    ) or [""]

def _line(width: int = TICKET_WIDTH_CHARS) -> str:
    return "-" * width


def _ticket_subtotal_discount(detalles, total) -> tuple[Decimal, Decimal]:
    subtotal = Decimal("0")
    for det in detalles or []:
        try:
            qty = Decimal(int(getattr(det, "cantidad", 0) or 0))
            price = Decimal(getattr(det, "preciounitario", 0) or 0)
        except Exception:
            continue
        subtotal += qty * price

    try:
        total_dec = Decimal(total or 0)
    except Exception:
        total_dec = Decimal("0")

    subtotal_cuenta = _round_account_peso(subtotal)
    if subtotal_cuenta <= 0 or total_dec < 0:
        return subtotal_cuenta.quantize(Decimal("0.01")), Decimal("0")

    discount = (subtotal_cuenta - total_dec).quantize(Decimal("0.01"))
    if discount < Decimal("0.01"):
        discount = Decimal("0")
    return subtotal_cuenta.quantize(Decimal("0.01")), discount


def _ticket_amount_line(label: str, amount: Decimal, width: int = TICKET_WIDTH_CHARS) -> str:
    try:
        amount_dec = Decimal(amount or 0)
    except Exception:
        amount_dec = Decimal("0")
    right = f"-{_fmt_money(amount_dec.copy_abs())}" if amount_dec < 0 else _fmt_money(amount_dec)
    return _ticket_lr(label, right, width)


def _ticket_lr(left, right, width: int) -> str:
    """Alinea dos columnas sin producir líneas más anchas que el papel."""
    left = str(left or "")
    right = str(right or "")
    if len(right) >= width:
        return right[-width:]
    left = left[:max(0, width - len(right) - 1)]
    return left + (" " * (width - len(left) - len(right))) + right


def _venta_tiene_beneficio_merk2888(venta) -> bool:
    venta_id = getattr(venta, "pk", venta)
    if not venta_id:
        return False
    return AutorizacionDescuentoEspecial.objects.filter(
        venta_id=venta_id,
        usada_en__isnull=False,
    ).exists()


def _build_ticket_lines(venta: Venta, paper_size=TAMANO_GRANDE) -> list[str]:
    """Construye el mismo contenido para Windows y Linux desde la venta guardada."""
    detalles_db = list(
        DetalleVenta.objects
        .filter(ventaid=venta)
        .select_related("productoid")
    )
    detalles = []
    refund_total = Decimal("0")
    for detalle in detalles_db:
        cantidad = int(getattr(detalle, "cantidad", 0) or 0)
        precio = Decimal(getattr(detalle, "preciounitario", 0) or 0)
        subtotal = precio * Decimal(cantidad)
        if cantidad < 0:
            refund_total += -subtotal
        detalles.append({
            "producto": (
                getattr(getattr(detalle, "productoid", None), "nombre", "")
                or "(Producto)"
            ),
            "cantidad": cantidad,
            "precio_unitario": precio,
            "subtotal": subtotal,
        })

    pagos = []
    # Los objetos de prueba y ventas legadas sin filas de PagoVenta conservan
    # un fallback seguro al medio principal de la venta.
    if isinstance(venta, Venta):
        payment_rows = (
            PagoVenta.objects
            .filter(ventaid=venta)
            .values("medio_pago")
            .annotate(total=Sum("monto"))
            .order_by("medio_pago")
        )
        for row in payment_rows:
            amount = Decimal(row.get("total") or 0)
            if amount > 0:
                pagos.append({
                    "medio_pago": row.get("medio_pago") or "",
                    "monto": amount,
                })

    medio = str(getattr(venta, "mediopago", "") or "").strip().lower()
    total = Decimal(getattr(venta, "total", 0) or 0)
    if not pagos and total > 0 and medio and medio != "mixto":
        pagos = [{"medio_pago": medio, "monto": total}]

    empleado = getattr(venta, "empleadoid", None)
    cajero = (
        f"{getattr(empleado, 'nombre', '')} "
        f"{getattr(empleado, 'apellido', '')}"
    ).strip() or "—"
    sale_datetime = datetime.combine(venta.fecha, venta.hora)

    receipt = GenerarVentaView._build_receipt_text(
        {
            "venta_id": venta.pk,
            "fecha_hora": sale_datetime,
            "sucursal_nombre": getattr(venta.sucursalid, "nombre", ""),
            "cajero_nombre": cajero,
            "refund_total": refund_total,
            "beneficio_merk2888": _venta_tiene_beneficio_merk2888(venta),
        },
        detalles,
        total,
        pagos,
        paper_size=paper_size,
    )
    return receipt.splitlines()

def _build_ticket_text(venta: Venta, paper_size=TAMANO_GRANDE) -> str:
    """
    Texto (para POS Agent / JSON).
    """
    lines = _build_ticket_lines(venta, paper_size=paper_size)
    return "\n".join(lines) + "\n\n\n"

def _escpos_feed_dots(dots: int) -> bytes:
    """
    GS J n  (feed en dots). n es 0..255, por eso lo partimos.
    """
    if dots <= 0:
        return b""
    out = b""
    remaining = int(dots)
    while remaining > 0:
        n = min(255, remaining)
        out += b"\x1D\x4A" + bytes([n])  # GS J n
        remaining -= n
    return out

def _build_escpos_payload_from_lines(
    lines: list[str],
    *,
    paper_size=TAMANO_GRANDE,
    open_drawer=True,
    cut=True,
) -> bytes:
    """Genera ESC/POS para 80mm fijo o para rollo continuo de 58mm."""
    try:
        profile = resolve_print_profile(SISTEMA_LINUX, paper_size)
    except ValueError:
        profile = DEFAULT_PRINT_PROFILE

    init      = b"\x1B\x40"          # ESC @
    codepage  = b"\x1B\x74\x00"      # ESC t 0  (CP437 en muchos modelos)
    drawer    = b"\x1B\x70\x00\x32\x32"  # ESC p m t1 t2
    full_cut  = b"\x1D\x56\x41\x00"  # GS V A 0  (full cut; si no soporta, no pasa nada)

    # cuerpo
    body = b"".join(
        (
            str(line)[:profile.width_chars].encode("cp437", errors="ignore")
            + b"\n"
        )
        for line in (lines or [])
    )
    body += b"\n\n\n"  # margen final

    payload = init + codepage + body
    if profile.tamano_factura == TAMANO_GRANDE:
        # El perfil grande conserva la etiqueta 80x60 existente.
        printed_lines = max(0, len(lines) + 3)
        used_dots = printed_lines * LINE_HEIGHT_DOTS
        remaining = max(0, LABEL_HEIGHT_DOTS - used_dots)
        payload += _escpos_feed_dots(remaining)

    if open_drawer:
        payload += drawer
    if cut:
        payload += full_cut

    return payload


def _build_label_80x60_payload_from_lines(
    lines: list[str],
    open_drawer=True,
    cut=True,
) -> bytes:
    """Compatibilidad con el nombre histórico del perfil grande."""
    return _build_escpos_payload_from_lines(
        lines,
        paper_size=TAMANO_GRANDE,
        open_drawer=open_drawer,
        cut=cut,
    )


def _build_ticket_payload(
    venta: Venta,
    *,
    paper_size=TAMANO_GRANDE,
    open_drawer=True,
    cut=True,
) -> bytes:
    lines = _build_ticket_lines(venta, paper_size=paper_size)
    return _build_escpos_payload_from_lines(
        lines,
        paper_size=paper_size,
        open_drawer=open_drawer,
        cut=cut,
    )


def _build_ticket_payload_80x60(venta: Venta) -> bytes:
    """Compatibilidad con llamadas existentes al perfil grande."""
    return _build_ticket_payload(
        venta,
        paper_size=TAMANO_GRANDE,
        open_drawer=True,
        cut=True,
    )

def _just_open_drawer() -> bytes:
    # init + pulso
    return b"\x1B\x40" + b"\n" + b"\x1B\x70\x00\x32\x32"

def _send_to_printer(
    payload: bytes,
    *,
    paper_size=TAMANO_GRANDE,
    punto_pago=None,
) -> tuple[bool, str]:
    """
    Intenta enviar a /dev/usb/lp0; si no existe, intenta CUPS (lp raw).
    Devuelve (ok, error_message).
    """
    try:
        profile = resolve_print_profile(SISTEMA_LINUX, paper_size)
    except ValueError:
        return False, "El tamaño de factura solicitado no es válido."

    point_id = getattr(punto_pago, "pk", punto_pago)
    point_suffix = str(point_id).strip() if point_id not in (None, "") else ""
    device = (
        os.environ.get(f"PRINTER_DEVICE_{point_suffix}")
        if point_suffix.isdigit()
        else None
    ) or os.environ.get("PRINTER_DEVICE", "/dev/usb/lp0")

    # 1) /dev/usb/lp0
    try:
        if os.path.exists(device):
            with open(device, "wb") as f:
                f.write(payload)
            return True, ""
    except Exception:
        logger.exception("No se pudo escribir el ticket en %s", device)
        last_err = "el dispositivo USB no está disponible"
    else:
        last_err = "lp0 no encontrado"

    # 2) CUPS RAW
    try:
        printer = (
            os.environ.get(f"PRINTER_{point_suffix}")
            if point_suffix.isdigit()
            else None
        ) or os.environ.get("PRINTER", "")
        if profile.tamano_factura == TAMANO_PEQUENA:
            media = os.environ.get("CUPS_MEDIA_SMALL", profile.cups_media)
        else:
            media = os.environ.get(
                "CUPS_MEDIA_LARGE",
                os.environ.get("CUPS_MEDIA", profile.cups_media),
            )
        cmd = ["lp", "-o", f"media={media}", "-o", "raw"]
        if printer:
            cmd.extend(["-d", printer])
        raw_timeout = os.environ.get("PRINTER_COMMAND_TIMEOUT_SECONDS", "8")
        try:
            command_timeout = max(1.0, min(float(raw_timeout), 30.0))
        except (TypeError, ValueError):
            command_timeout = 8.0
        subprocess.run(
            cmd,
            input=payload,
            check=True,
            timeout=command_timeout,
        )
        return True, ""
    except Exception:
        logger.exception(
            "No se pudo imprimir mediante CUPS (%s, %s)",
            profile.tamano_factura,
            profile.cups_media,
        )
        return False, (
            "No se pudo acceder a la impresora Linux: "
            f"{last_err} y CUPS no completó el trabajo."
        )


SALE_PRINT_TOKEN_SALT = "mainApp.sale-print.v1"
SALE_PRINT_TOKEN_MAX_AGE_SECONDS = 5 * 60


def _user_can_print_venta(user, venta: Venta) -> bool:
    """Limita el acceso directo por ID para el rol Cajero a su sucursal."""
    if not getattr(user, "is_authenticated", False):
        return False
    role = str(
        getattr(getattr(user, "rolid", None), "nombre", "") or ""
    ).strip().lower()
    if role != "cajero":
        # Los demás roles ya fueron autorizados por el middleware de permisos.
        return True
    user_branch_id = _cajero_sucursal_id(user)
    sale_branch_id = getattr(venta, "sucursalid_id", None)
    if sale_branch_id is None:
        sale_branch_id = getattr(getattr(venta, "sucursalid", None), "pk", None)
    return bool(
        user_branch_id
        and sale_branch_id
        and str(user_branch_id) == str(sale_branch_id)
    )


def _build_sale_print_token(venta, user, profile, receipt_text: str) -> str:
    """Firma el ticket inmediato para imprimirlo sin aceptar texto del cliente."""
    return signing.dumps(
        {
            "venta_id": int(getattr(venta, "pk", venta)),
            "user_id": int(getattr(user, "pk", 0) or 0),
            "punto_pago_id": int(
                getattr(getattr(venta, "puntopagoid", None), "pk", 0)
                or getattr(venta, "puntopagoid_id", 0)
                or 0
            ),
            "paper_size": profile.tamano_factura,
            "auto_cut": profile.corte_automatico,
            "receipt_text": str(receipt_text or ""),
        },
        key=settings.SECRET_KEY,
        salt=SALE_PRINT_TOKEN_SALT,
        compress=True,
    )


def _load_sale_print_token(token: str, venta, user, profile) -> dict:
    payload = signing.loads(
        str(token or ""),
        key=settings.SECRET_KEY,
        salt=SALE_PRINT_TOKEN_SALT,
        max_age=SALE_PRINT_TOKEN_MAX_AGE_SECONDS,
    )
    expected = {
        "venta_id": int(getattr(venta, "pk", venta)),
        "user_id": int(getattr(user, "pk", 0) or 0),
        "punto_pago_id": int(
            getattr(getattr(venta, "puntopagoid", None), "pk", 0)
            or getattr(venta, "puntopagoid_id", 0)
            or 0
        ),
        "paper_size": profile.tamano_factura,
        "auto_cut": profile.corte_automatico,
    }
    if any(payload.get(key) != value for key, value in expected.items()):
        raise BadSignature("El token no corresponde a esta venta.")
    receipt_text = payload.get("receipt_text")
    if not isinstance(receipt_text, str) or not receipt_text or len(receipt_text) > 20000:
        raise BadSignature("El contenido firmado no es válido.")
    return payload


# ============================================================================
# 5) VISTAS DE TICKET / IMPRESIÓN
# ============================================================================
@method_decorator(require_POST, name="dispatch")
class TicketTextoView(LoginRequiredMixin, View):
    """
    POST: {venta_id} → devuelve JSON con 'receipt_text' (para POS Agent).
    """
    def post(self, request, *args, **kwargs):
        venta_id = request.POST.get("venta_id")
        if not venta_id or not str(venta_id).isdigit():
            return HttpResponseBadRequest("venta_id inválido")
        venta = get_object_or_404(
            Venta.objects.select_related(
                "sucursalid",
                "empleadoid",
                "clienteid",
                "puntopagoid",
            ),
            pk=int(venta_id),
        )
        if not _user_can_print_venta(request.user, venta):
            return JsonResponse(
                {"success": False, "error": "No puedes imprimir esta venta."},
                status=403,
            )
        profile = get_print_profile(venta.puntopagoid, fresh=True)
        text = _build_ticket_text(
            venta,
            paper_size=profile.tamano_factura,
        )
        return JsonResponse({
            "success": True,
            "receipt_text": text,
            "print_operating_system": profile.sistema_operativo,
            "print_paper_size": profile.tamano_factura,
            "print_auto_cut": profile.corte_automatico,
        })


@method_decorator(require_POST, name="dispatch")
class ImprimirFacturaView(LoginRequiredMixin, View):
    """
    Imprime por USB/CUPS cuando el punto de pago está configurado para Linux.
    """
    def post(self, request, *args, **kwargs):
        venta_id = request.POST.get("venta_id")
        if not venta_id or not str(venta_id).isdigit():
            return HttpResponseBadRequest("venta_id inválido")

        venta = get_object_or_404(
            Venta.objects.select_related(
                "sucursalid",
                "empleadoid",
                "clienteid",
                "puntopagoid",
            ),
            pk=int(venta_id),
        )
        if not _user_can_print_venta(request.user, venta):
            return JsonResponse(
                {"success": False, "error": "No puedes imprimir esta venta."},
                status=403,
            )
        profile = get_print_profile(venta.puntopagoid, fresh=True)
        if profile.sistema_operativo != SISTEMA_LINUX:
            return JsonResponse({
                "success": False,
                "error": (
                    "Este punto de pago está configurado para Windows. "
                    "La factura debe enviarse mediante el POS Agent local."
                ),
                "print_operating_system": profile.sistema_operativo,
                "print_paper_size": profile.tamano_factura,
                "print_auto_cut": profile.corte_automatico,
            }, status=409)

        requested_size = str(request.POST.get("paper_size") or "").strip()
        if requested_size:
            try:
                requested_size = normalize_tamano_factura(requested_size)
            except ValueError as exc:
                return JsonResponse(
                    {"success": False, "error": str(exc)},
                    status=400,
                )
            if requested_size != profile.tamano_factura:
                return JsonResponse({
                    "success": False,
                    "error": (
                        "La configuración de impresión cambió. Actualiza la "
                        "página antes de volver a imprimir."
                    ),
                    "configuration_changed": True,
                    "print_operating_system": profile.sistema_operativo,
                    "print_paper_size": profile.tamano_factura,
                    "print_auto_cut": profile.corte_automatico,
                }, status=409)

        raw_open_drawer = str(
            request.POST.get("open_drawer", "0")
        ).strip().lower()
        if raw_open_drawer not in {"0", "1", "false", "true"}:
            return JsonResponse(
                {"success": False, "error": "La opción de gaveta no es válida."},
                status=400,
            )
        open_drawer = raw_open_drawer in {"1", "true"}

        signed_payload = None
        print_token = str(request.POST.get("print_token") or "").strip()
        if print_token:
            try:
                signed_payload = _load_sale_print_token(
                    print_token,
                    venta,
                    request.user,
                    profile,
                )
            except (BadSignature, SignatureExpired, ValueError, TypeError):
                return JsonResponse(
                    {
                        "success": False,
                        "error": "La autorización de impresión venció o no corresponde a esta venta.",
                    },
                    status=403,
                )

        if open_drawer and signed_payload is None:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Por seguridad, una reimpresión no abre la gaveta. "
                        "Usa la opción autorizada de apertura de caja."
                    ),
                },
                status=403,
            )

        if signed_payload is not None:
            payload = _build_escpos_payload_from_lines(
                signed_payload["receipt_text"].splitlines(),
                paper_size=profile.tamano_factura,
                open_drawer=open_drawer,
                cut=profile.corte_automatico,
            )
        else:
            payload = _build_ticket_payload(
                venta,
                paper_size=profile.tamano_factura,
                open_drawer=False,
                cut=profile.corte_automatico,
            )

        ok, err = _send_to_printer(
            payload,
            paper_size=profile.tamano_factura,
            punto_pago=venta.puntopagoid,
        )
        if ok:
            return JsonResponse({
                "success": True,
                "print_operating_system": profile.sistema_operativo,
                "print_paper_size": profile.tamano_factura,
                "print_auto_cut": profile.corte_automatico,
            })
        return JsonResponse({"success": False, "error": err}, status=500)


@method_decorator(require_POST, name="dispatch")
class AbrirCajaView(LoginRequiredMixin, View):
    """
    POST: abre la caja sin imprimir ticket.
    """
    def post(self, request, *args, **kwargs):
        payload = _just_open_drawer()
        ok, err = _send_to_printer(payload)
        if ok:
            return JsonResponse({"success": True})
        return JsonResponse({"success": False, "error": err}, status=500)


def _audit_client_ip(request):
    raw = request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR") or ""
    raw = str(raw).split(",")[0].strip()
    try:
        return str(ipaddress.ip_address(raw))
    except ValueError:
        return None


def _audit_decimal(value, places="0.01"):
    try:
        return Decimal(str(value if value not in (None, "") else "0")).quantize(Decimal(places))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0").quantize(Decimal(places))


def _audit_positive_int(value):
    try:
        parsed = int(str(value).strip())
        return parsed if parsed > 0 else None
    except (TypeError, ValueError):
        return None


def _audit_text(value, limit):
    return str(value or "").strip()[:limit]


def _audit_user_is_web_master(user):
    role = getattr(user, "rolid", None)
    role_name = normalize_permission_key(getattr(role, "nombre", ""))
    return role_name in WEB_MASTER_ROLE_NAMES


@transaction.atomic
def _record_cart_clear_with_daily_count(user, **fields):
    # Serializa los vaciados del mismo trabajador, incluso desde varias pestañas.
    Usuario.objects.select_for_update().only("pk").get(pk=user.pk)
    audit = VentaCarritoAudit.objects.create(usuarioid=user.pk, **fields)
    business_tz = timezone.get_default_timezone()
    day = timezone.localtime(audit.creado_en, business_tz).date()
    start = timezone.make_aware(datetime.combine(day, time.min), business_tz)
    end = timezone.make_aware(datetime.combine(day + timedelta(days=1), time.min), business_tz)
    daily_count = (
        VentaCarritoAudit.objects.filter(
            usuarioid=user.pk,
            evento=VentaCarritoAudit.EVENTO_LIMPIADO,
            creado_en__gte=start,
            creado_en__lt=end,
        )
        .exclude(motivo="cierre_sin_borrador")
        .count()
    )
    return audit, daily_count, day


@method_decorator(require_POST, name="dispatch")
class VentaCarritoLimpioAuditView(LoginRequiredMixin, View):
    """
    Registra carritos que fueron armados y luego desaparecieron sin venta.
    No bloquea la caja: si el frontend falla, simplemente vuelve a intentarse en el
    siguiente evento real de limpieza.
    """

    MAX_ITEMS = 250

    def _payload(self, request):
        content_type = request.META.get("CONTENT_TYPE", "")
        if "application/json" in content_type:
            return json.loads((request.body or b"{}").decode("utf-8") or "{}")

        raw = request.POST.get("payload") or "{}"
        return json.loads(raw)

    def _turno_activo(self, request):
        return (
            TurnoCaja.objects
            .select_related("puntopago", "puntopago__sucursalid")
            .filter(cajero=request.user, estado="ABIERTO")
            .order_by("-inicio")
            .first()
        )

    def post(self, request, *args, **kwargs):
        if _audit_user_is_web_master(request.user):
            return JsonResponse({"success": True, "ignored": True, "reason": "web_master"})

        try:
            payload = self._payload(request)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"success": False, "error": "Payload invalido."}, status=400)

        if not isinstance(payload, dict):
            return JsonResponse({"success": False, "error": "Payload invalido."}, status=400)

        raw_items = payload.get("items") or payload.get("productos") or []
        if not isinstance(raw_items, list):
            return JsonResponse({"success": False, "error": "Lista de productos invalida."}, status=400)

        cleaned_items = []
        cantidad_unidades = Decimal("0.000")
        for item in raw_items[: self.MAX_ITEMS]:
            if not isinstance(item, dict):
                continue

            pid = _audit_positive_int(item.get("producto_id") or item.get("pid") or item.get("id"))
            cantidad = _audit_decimal(item.get("cantidad"), "0.001")
            precio = _audit_decimal(item.get("precio"), "0.01")
            subtotal = _audit_decimal(item.get("subtotal"), "0.01")
            nombre = _audit_text(item.get("nombre"), 180)
            if not pid and not nombre:
                continue

            cantidad_unidades += cantidad
            cleaned_items.append({
                "producto_id": pid,
                "nombre": nombre,
                "cantidad": str(cantidad),
                "precio": str(precio),
                "subtotal": str(subtotal),
                "codigo_barras": _audit_text(item.get("codigo_barras") or item.get("barcode"), 120),
            })

        if not cleaned_items:
            return JsonResponse({"success": False, "error": "No hay productos para auditar."}, status=400)

        turno = self._turno_activo(request)
        puntopago = getattr(turno, "puntopago", None) if turno else None
        sucursal = getattr(puntopago, "sucursalid", None) if puntopago else None

        sucursal_id = getattr(sucursal, "pk", None) or _audit_positive_int(payload.get("sucursal_id"))
        puntopago_id = getattr(puntopago, "pk", None) or _audit_positive_int(payload.get("puntopago_id"))
        cliente_id = _audit_positive_int(payload.get("cliente_id"))
        cliente_nombre = _audit_text(payload.get("cliente_nombre"), 180)

        if cliente_id and not cliente_nombre:
            cliente = Cliente.objects.filter(pk=cliente_id).only("nombre", "apellido").first()
            if cliente:
                cliente_nombre = f"{cliente.nombre or ''} {cliente.apellido or ''}".strip()

        audit, daily_count, audit_day = _record_cart_clear_with_daily_count(
            request.user,
            evento=VentaCarritoAudit.EVENTO_LIMPIADO,
            motivo="cierre_sin_borrador" if payload.get("motivo") == "cierre_sin_borrador" else "carrito_vaciado",
            usuario_nombre=_audit_text(getattr(request.user, "nombreusuario", "") or str(request.user), 160),
            sucursalid=sucursal_id,
            sucursal_nombre=_audit_text(getattr(sucursal, "nombre", "") or payload.get("sucursal_nombre"), 120),
            puntopagoid=puntopago_id,
            puntopago_nombre=_audit_text(getattr(puntopago, "nombre", "") or payload.get("puntopago_nombre"), 120),
            turnoid=getattr(turno, "pk", None),
            clienteid=cliente_id,
            cliente_nombre=cliente_nombre,
            subtotal=_audit_decimal(payload.get("subtotal"), "0.01"),
            descuento=_audit_decimal(payload.get("descuento"), "0.01"),
            total=_audit_decimal(payload.get("total"), "0.01"),
            cantidad_productos=len(cleaned_items),
            cantidad_unidades=cantidad_unidades.quantize(Decimal("0.001")),
            productos=cleaned_items,
            user_agent=_audit_text(request.META.get("HTTP_USER_AGENT"), 500),
            ip=_audit_client_ip(request),
        )

        return JsonResponse({
            "success": True,
            "audit_id": audit.pk,
            "daily_count": daily_count,
            "audit_day": audit_day.isoformat(),
        })


class VentaCarritoAuditListView(LoginRequiredMixin, ListView):
    model = VentaCarritoAudit
    template_name = "ventas_no_realizadas.html"
    context_object_name = "auditorias"
    paginate_by = 40

    def dispatch(self, request, *args, **kwargs):
        if not _audit_user_is_web_master(request.user):
            messages.error(request, "Solo el rol Web Master puede ver ventas no realizadas.")
            return redirect("home")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = VentaCarritoAudit.objects.all()
        request = self.request

        desde = parse_date(request.GET.get("desde") or "")
        hasta = parse_date(request.GET.get("hasta") or "")
        busqueda = (request.GET.get("q") or "").strip()

        if desde:
            qs = qs.filter(creado_en__date__gte=desde)
        if hasta:
            qs = qs.filter(creado_en__date__lte=hasta)
        if busqueda:
            qs = qs.filter(
                Q(usuario_nombre__icontains=busqueda)
                | Q(cliente_nombre__icontains=busqueda)
                | Q(sucursal_nombre__icontains=busqueda)
                | Q(puntopago_nombre__icontains=busqueda)
            )

        return qs.order_by("-creado_en", "-auditoriaid")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filtered_qs = self.get_queryset()
        summary = filtered_qs.aggregate(
            eventos=Count("auditoriaid"),
            total=Coalesce(Sum("total"), Decimal("0"), output_field=DecimalField()),
            productos=Coalesce(Sum("cantidad_productos"), 0, output_field=IntegerField()),
            unidades=Coalesce(Sum("cantidad_unidades"), Decimal("0"), output_field=DecimalField()),
        )

        query = self.request.GET.copy()
        query.pop("page", None)

        context.update({
            "summary": summary,
            "filtros": {
                "desde": self.request.GET.get("desde", ""),
                "hasta": self.request.GET.get("hasta", ""),
                "q": self.request.GET.get("q", ""),
            },
            "querystring": query.urlencode(),
        })
        return context


class VentaSucursalAutocompleteView(PaginatedAutocompleteMixin):
    model      = Sucursal
    text_field = "nombre"
    id_field   = "sucursalid"

    @staticmethod
    def extra_filter(qs, request):
        # IDs de sucursales con stock positivo
        inv_ids = Inventario.objects \
                            .filter(cantidad__gt=0) \
                            .values_list('sucursalid', flat=True) \
                            .distinct()
        # IDs de sucursales con puntos de pago
        pp_ids  = PuntosPago.objects \
                            .values_list('sucursalid', flat=True) \
                            .distinct()
        # Primero filtras por inventario, luego por puntos de pago
        return qs.filter(pk__in=inv_ids) \
                 .filter(pk__in=pp_ids)


class PuntoPagoAutocompleteView(PaginatedAutocompleteMixin):
    """
    Lista puntos de pago para la sucursal seleccionada.
    """
    model      = PuntosPago
    text_field = "nombre"
    id_field   = "puntopagoid"

    @staticmethod
    def extra_filter(qs, request):
        sid = request.GET.get("sucursal_id")
        if sid:
            return qs.filter(sucursalid__sucursalid=sid)
        return qs.none()  # si no hay sucursal, no listar

class ProductoAutocompleteView(PaginatedAutocompleteMixin):
    model      = Producto
    text_field = "nombre"
    id_field   = "productoid"
    per_page   = 15

    def get(self, request, *args, **kwargs):
        term  = (request.GET.get("term","") or "").strip()
        sid   = (request.GET.get("sucursal_id") or "").strip()
        limit = int(request.GET.get("limit") or self.per_page)

        if not sid.isdigit():
            return JsonResponse({"results": [], "has_more": False})
        sid = int(sid)

        # ✅ base desde inventario: evita distinct() en Producto
        qs = (Inventario.objects
              .filter(sucursalid=sid, cantidad__gt=0)
              .select_related("productoid"))

        if term:
            qs = qs.filter(productoid__nombre__icontains=term)

        # trae limit+1 para saber si hay más
        rows = list(qs.values(
            "productoid_id",
            "cantidad",
            "productoid__nombre",
            "productoid__precio",
            "productoid__codigo_de_barras",
        ).order_by("productoid__nombre")[:limit+1])

        has_more = len(rows) > limit
        rows = rows[:limit]

        results = [{
            "id": r["productoid_id"],
            "text": r["productoid__nombre"],
            "barcode": r["productoid__codigo_de_barras"] or "",
            "precio": float(r["productoid__precio"] or 0),
            "stock": int(r["cantidad"] or 0),
        } for r in rows]

        return JsonResponse({"results": results, "has_more": has_more})

class ProductoAutocompleteGlobalView(LoginRequiredMixin, View):
    """
    Autocomplete de productos SIN restricción de sucursal.
    Busca por id (exacto/prefijo), nombre (icontains) o código de barras (icontains).
    Usado por el filtro de producto en visualizar_ventas.
    """
    per_page = 15

    def get(self, request, *args, **kwargs):
        term  = (request.GET.get("term", "") or "").strip()
        try:
            limit = int(request.GET.get("limit") or self.per_page)
        except ValueError:
            limit = self.per_page
        limit = max(1, min(limit, 50))

        qs = Producto.objects.all()

        if term:
            cond = Q(nombre__icontains=term) | Q(codigo_de_barras__icontains=term)
            if term.isdigit():
                cond = cond | Q(productoid=int(term))
            qs = qs.filter(cond)

        rows = list(qs.values(
            "productoid", "nombre", "codigo_de_barras", "precio"
        ).order_by("nombre")[:limit + 1])

        has_more = len(rows) > limit
        rows = rows[:limit]

        results = [{
            "id": r["productoid"],
            "text": r["nombre"] or "",
            "barcode": r["codigo_de_barras"] or "",
            "precio": float(r["precio"] or 0),
        } for r in rows]

        return JsonResponse({"results": results, "has_more": has_more})


class ClienteAutocompleteView(PaginatedAutocompleteMixin):
    """
    Cliente por nombre / apellido / documento.
    Usamos un override para poder buscar en varios campos a la vez.
    """
    model = Cliente
    id_field = "clienteid"
    per_page = 12

    def get(self, request, *args, **kwargs):
        term = request.GET.get("term", "").strip()
        exact_cliente_id = None
        if "cliente_id" in request.GET:
            raw_cliente_id = str(request.GET.get("cliente_id") or "").strip()
            if not raw_cliente_id.isdigit():
                return JsonResponse({"results": [], "has_more": False})
            exact_cliente_id = int(raw_cliente_id)

        try:
            page = max(int(request.GET.get("page", 1)), 1)
        except (TypeError, ValueError):
            page = 1
        try:
            limit = max(1, min(int(request.GET.get("limit", self.per_page)), 30))
        except (TypeError, ValueError):
            limit = self.per_page
        if exact_cliente_id is None:
            start, end = (page - 1) * limit, page * limit
        else:
            start, end = 0, 1

        qs = Cliente.objects.annotate(
            is_merk2888=Exists(
                ClienteEspecial.objects.filter(
                    cliente_id=OuterRef("pk"),
                    clave=SPECIAL_CLIENT_KEY,
                    activo=True,
                )
            )
        )
        if exact_cliente_id is not None:
            qs = qs.filter(pk=exact_cliente_id)
        elif term:
            qs = qs.filter(
                Q(nombre__icontains=term)  |
                Q(apellido__icontains=term)|
                Q(numerodocumento__icontains=term)
            )

        clientes = list(
            qs.order_by("nombre", "apellido")
            .values(
                "clienteid",
                "nombre",
                "apellido",
                "numerodocumento",
                "is_merk2888",
            )[start:end + 1]
        )
        has_more = len(clientes) > limit
        clientes = clientes[:limit]

        documentos = {
            str(c["numerodocumento"] or "").strip()
            for c in clientes
            if str(c["numerodocumento"] or "").strip()
        }

        empleados_por_doc = {}
        empleados_qs = Empleado.objects.select_related("usuarioid__rolid")
        if documentos:
            empleados_qs = empleados_qs.filter(numerodocumento__in=documentos)
        else:
            empleados_qs = Empleado.objects.none()

        exact_employee_ids = set()
        for empleado in empleados_qs:
            doc_norm = GenerarVentaView._normalize_document(empleado.numerodocumento)
            if doc_norm:
                empleados_por_doc[doc_norm] = empleado
                exact_employee_ids.add(empleado.pk)

        missing_documents = {
            GenerarVentaView._normalize_document(document)
            for document in documentos
            if GenerarVentaView._normalize_document(document) not in empleados_por_doc
        }
        if missing_documents:
            fallback_qs = (
                Empleado.objects
                .select_related("usuarioid__rolid")
                .exclude(pk__in=exact_employee_ids)
            )
            for empleado in fallback_qs:
                doc_norm = GenerarVentaView._normalize_document(empleado.numerodocumento)
                if doc_norm in missing_documents:
                    empleados_por_doc[doc_norm] = empleado

        results = []
        for c in clientes:
            empleado = empleados_por_doc.get(GenerarVentaView._normalize_document(c["numerodocumento"]))
            nombre = c["nombre"] or ""
            apellido = c["apellido"] or ""
            documento = c["numerodocumento"] or ""
            results.append({
              "id"  : c["clienteid"],
              "text": f"{nombre} {apellido} ({documento})",
              "documento": documento,
              "is_employee": bool(empleado),
              "employee_name": str(empleado or "") if empleado else "",
              "employee_has_user": bool(getattr(empleado, "usuarioid", None)) if empleado else False,
              "employee_is_web_master": GenerarVentaView._empleado_es_web_master(empleado) if empleado else False,
              "is_merk2888": bool(c["is_merk2888"]),
            })
        if getattr(settings, "NOVA_INTEGRATED_JOURNAL_ENABLED", False):
            from local_pos.integrated_discounts import client_flags
            client_flags(results)
        return JsonResponse({"results": results, "has_more": has_more})



# ───────────────────────────────────────────────────────────────────────────
# ··· Vistas AJAX utilitarias ···
# ───────────────────────────────────────────────────────────────────────────
class VerificarProductoView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        producto_id = request.POST.get("producto_id")
        sucursal_id = request.POST.get("sucursal_id")

        try:
            cantidad = int(request.POST.get("cantidad") or 0)
        except ValueError:
            cantidad = 0

        if not (producto_id and str(producto_id).isdigit() and sucursal_id and str(sucursal_id).isdigit()):
            return JsonResponse({"exists": False})

        pid = int(producto_id)
        sid = int(sucursal_id)

        # ✅ 1 sola query: inventario + producto
        row = (Inventario.objects
               .filter(sucursalid=sid, productoid_id=pid)
               .select_related("productoid")
               .values(
                   "cantidad",
                   "productoid_id",
                   "productoid__nombre",
                   "productoid__precio",
                   "productoid__codigo_de_barras",
               )
               .first())

        if not row:
            return JsonResponse({"exists": False})

        disponible = int(row["cantidad"] or 0)
        if disponible < cantidad and not getattr(settings, "NOVA_INTEGRATED_POS_ENABLED", False):
            return JsonResponse({"exists": True, "cantidad_disponible": disponible})

        precio = row["productoid__precio"] or 0
        subtotal = precio * cantidad

        return JsonResponse({
            "exists": True,
            "precio_unitario": precio,
            "precio_unitario_fmt": f"${precio:,.2f}",
            "subtotal": subtotal,
            "subtotal_fmt": f"${subtotal:,.2f}",
            "cantidad_disponible": disponible,
            "nombre": row["productoid__nombre"],
            "codigo_de_barras": row["productoid__codigo_de_barras"] or "",
        })


class BuscarProductoPorCodigoView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        codigo = (request.GET.get("codigo_de_barras", "") or "").strip()
        sucursal_id = request.GET.get("sucursal_id")

        if not codigo or not (sucursal_id and str(sucursal_id).isdigit()):
            return JsonResponse({"exists": False})

        sid = int(sucursal_id)

        rows = list(
            Inventario.objects
            .filter(sucursalid=sid, productoid__codigo_de_barras=codigo)
            .select_related("productoid")
            .values(
                "productoid_id",
                "cantidad",
                "productoid__nombre",
                "productoid__codigo_de_barras",
                "productoid__precio",
            )
            .order_by("productoid_id", "inventarioid")
        )

        if not rows:
            return JsonResponse({"exists": False})

        product_ids = {row["productoid_id"] for row in rows}
        if len(product_ids) > 1:
            return JsonResponse({
                "exists": False,
                "ambiguous": True,
                "error": f'El código de barras "{codigo}" está asignado a más de un producto en esta sucursal.',
            })

        row = rows[0]

        return JsonResponse({
            "exists": True,
            "producto": {
                "id": row["productoid_id"],
                "nombre": row["productoid__nombre"],
                "codigo_de_barras": row["productoid__codigo_de_barras"] or "",
                "precio": float(row["productoid__precio"] or 0),
                "stock": int(row["cantidad"] or 0),
            }
        })

class ProductoCodigoAutocompleteView(LoginRequiredMixin, View):
    per_page = 15
    def get(self, request, *args, **kwargs):
        term = (request.GET.get("term","") or "").strip()
        sid  = (request.GET.get("sucursal_id") or "").strip()
        if not sid.isdigit():
            return JsonResponse({"results": [], "has_more": False})

        qs = Producto.objects.filter(
            inventario__sucursalid=sid, inventario__cantidad__gt=0
        ).distinct()
        if term:
            filt = Q(nombre__icontains=term)
            if term.isdigit():
                try:
                    filt |= Q(productoid=int(term))
                except ValueError:
                    pass
            qs = qs.filter(filt)

        total = qs.count()
        qs = qs.order_by("nombre")[:self.per_page]

        inv_map = {inv.productoid_id: inv.cantidad
                   for inv in Inventario.objects.filter(
                        productoid__in=qs, sucursalid=int(sid)
                   )}

        results = [{
            "id": p.productoid,
            "text": p.nombre,
            "barcode": p.codigo_de_barras or "",
            "precio": float(p.precio or 0),
            "stock": int(inv_map.get(p.productoid, 0)),
        } for p in qs]

        return JsonResponse({"results": results, "has_more": total > self.per_page})

class ProductoBarrasAutocompleteView(LoginRequiredMixin, View):
    per_page = 15
    def get(self, request, *args, **kwargs):
        term = (request.GET.get("term","") or "").strip()
        sid  = (request.GET.get("sucursal_id") or "").strip()
        exact = request.GET.get("exact") == "1"
        if not sid.isdigit():
            return JsonResponse({"results": [], "has_more": False})

        qs = Producto.objects.filter(
            inventario__sucursalid=sid, inventario__cantidad__gt=0
        ).distinct()
        if term:
            if exact:
                qs = qs.filter(codigo_de_barras=term)
            else:
                qs = qs.filter(Q(codigo_de_barras__icontains=term) | Q(nombre__icontains=term))

        total = qs.count()
        qs = qs.order_by("nombre")[:self.per_page]

        inv_map = {inv.productoid_id: inv.cantidad
                   for inv in Inventario.objects.filter(
                        productoid__in=qs, sucursalid=int(sid)
                   )}

        results = [{
            "id": p.productoid,
            "text": p.nombre,
            "barcode": p.codigo_de_barras or "",
            "precio": float(p.precio or 0),
            "stock": int(inv_map.get(p.productoid, 0)),
        } for p in qs]

        return JsonResponse({"results": results, "has_more": total > self.per_page})


class VentaListView( LoginRequiredMixin, TemplateView):
    """
    Todas las ventas con la MÁS RECIENTE primero.
    """
    model               = Venta
    template_name       = "visualizar_ventas.html"
    context_object_name = "ventas"
    paginate_by         = None  # sin paginación

    def get_queryset(self):
      return (
          Venta.objects
          .select_related("clienteid", "empleadoid", "sucursalid", "puntopagoid")
          # Opción 1 (si tu PK real es ventaid):
          .order_by("-ventaid")
          # Opción 2 (si usas PK estándar id): .order_by("-pk")
      )

    # (opcional/redundante) deja explícito que no hay paginación
    def get_paginate_by(self, queryset):
        return None

class VentaDataTableView(LoginRequiredMixin, View):
    """
    Endpoint server-side ultra-rápido para DataTables en visualizar_ventas.
    Devuelve solo las ventas necesarias para la página actual.
    """

    def get(self, request, *args, **kwargs):
        # ---------- parámetros básicos DataTables ----------
        draw   = int(request.GET.get("draw", "1"))
        start  = int(request.GET.get("start", "0"))
        length = int(request.GET.get("length", "25"))
        search_value = request.GET.get("search[value]", "").strip()

        # ---------- base queryset ----------
        base_qs = Venta.objects.select_related(
            "clienteid", "empleadoid", "sucursalid", "puntopagoid"
        )

        records_total = base_qs.count()
        qs = base_qs

        # ---------- filtro (buscador) ----------
        if search_value:
            tokens = search_value.split()
            for token in tokens:
                qs = qs.filter(
                    Q(ventaid__icontains=token) |
                    Q(clienteid__nombre__icontains=token) |
                    Q(clienteid__apellido__icontains=token) |
                    Q(empleadoid__nombre__icontains=token) |
                    Q(empleadoid__apellido__icontains=token) |
                    Q(sucursalid__nombre__icontains=token) |
                    Q(puntopagoid__nombre__icontains=token) |
                    Q(mediopago__icontains=token)
                )

        records_filtered = qs.count()

        # ---------- ordenamiento ----------
        order_column_index = request.GET.get("order[0][column]", "0")
        order_dir          = request.GET.get("order[0][dir]", "desc")  # más recientes

        columns = [
            "ventaid",                   # 0
            "fecha",                     # 1
            "hora",                      # 2
            "clienteid__nombre",         # 3 (solo nombre, para ordenar)
            "empleadoid__nombre",        # 4
            "sucursalid__nombre",        # 5
            "puntopagoid__nombre",       # 6
            "total",                     # 7
            "mediopago",                 # 8
        ]

        try:
            idx = int(order_column_index)
            order_column = columns[idx]
        except (ValueError, IndexError):
            order_column = "ventaid"

        if order_dir == "desc":
            order_column = "-" + order_column

        # ---------- slice + values (solo columnas que usamos) ----------
        qs_values = (
            qs.order_by(order_column)
              .values(
                  "ventaid",
                  "fecha",
                  "hora",
                  "total",
                  "mediopago",
                  "clienteid__nombre",
                  "clienteid__apellido",
                  "empleadoid__nombre",
                  "empleadoid__apellido",
                  "sucursalid__nombre",
                  "puntopagoid__nombre",
              )
        )
        qs_page = qs_values[start:] if length == -1 else qs_values[start:start + length]

        # ---------- construir datos para DataTables ----------
        data = []
        for v in qs_page:
            cliente = "—"
            if v["clienteid__nombre"]:
                apellido = v["clienteid__apellido"] or ""
                cliente = f"{v['clienteid__nombre']} {apellido}".strip()

            empleado = f"{v['empleadoid__nombre']} {(v['empleadoid__apellido'] or '')}".strip()
            sucursal = v["sucursalid__nombre"] or "—"
            punto    = v["puntopagoid__nombre"] or "—"
            medio    = (v["mediopago"] or "").title()

            fecha_str = v["fecha"].strftime("%d/%m/%Y") if v["fecha"] else ""
            hora_str  = v["hora"].strftime("%H:%M") if v["hora"] else ""

            data.append({
                "ventaid"   : v["ventaid"],
                "fecha"     : fecha_str,
                "hora"      : hora_str,
                "cliente"   : cliente,
                "empleado"  : empleado,
                "sucursal"  : sucursal,
                "puntopago" : punto,
                "total"     : f"${v['total']:.2f}",
                "mediopago" : medio,
            })

        return JsonResponse({
            "draw"            : draw,
            "recordsTotal"    : records_total,
            "recordsFiltered" : records_filtered,
            "data"            : data,
        })



Q2 = Decimal("0.01")
def _to_q2(x: Decimal) -> Decimal:
    return (x or Decimal("0.00")).quantize(Q2)


def _venta_nequi_status(
    mediopago,
    has_payment_rows,
    has_nequi_payment_row,
    nequi_notification_id,
):
    medio = (mediopago or "").strip().lower()
    nequi_payment = bool(has_nequi_payment_row) or (
        not bool(has_payment_rows) and medio == "nequi"
    )
    nequi_linked = nequi_payment and nequi_notification_id is not None
    return {
        "nequi_payment": nequi_payment,
        "nequi_linked": nequi_linked,
        "nequi_notification_id": (
            nequi_notification_id if nequi_linked else None
        ),
    }


class VentaListView(LoginRequiredMixin, ListView):
    """
    Todas las ventas con la MÁS RECIENTE primero.
    """
    model = Venta
    template_name = "visualizar_ventas.html"
    context_object_name = "ventas"
    paginate_by = None

    def get_queryset(self):
        return (
            Venta.objects
            .select_related("clienteid", "empleadoid", "sucursalid", "puntopagoid")
            .order_by("-ventaid")  # ✅ más recientes primero
        )

    def get_paginate_by(self, queryset):
        return None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "sucursales": Sucursal.objects.order_by("nombre"),
            "puntos_pago": (
                PuntosPago.objects
                .select_related("sucursalid")
                .order_by("sucursalid__nombre", "nombre")
            ),
            "empleados": Empleado.objects.order_by("nombre", "apellido"),
            "medios_pago": [
                ("mixto", "Mixto"),
                *payment_method_choices(active_only=False),
            ],
        })
        return context


class VentaDataTableView(LoginRequiredMixin, View):
    """
    Endpoint server-side ultra-rápido para DataTables en visualizar_ventas.
    Devuelve solo las ventas necesarias para la página actual.
    """

    def get(self, request, *args, **kwargs):
        from django.http import JsonResponse

        draw   = int(request.GET.get("draw", "1"))
        start  = int(request.GET.get("start", "0"))
        length = int(request.GET.get("length", "25"))
        search_value = request.GET.get("search[value]", "").strip()

        # ✅ Filtro por producto (id, nombre o código de barras).
        # Acepta:
        #   - producto_id: ID exacto (preferente, más rápido)
        #   - producto_term: texto libre (busca por nombre o codigo_de_barras)
        producto_id   = (request.GET.get("producto_id", "") or "").strip()
        producto_term = (request.GET.get("producto_term", "") or "").strip()
        venta_id      = (request.GET.get("venta_id", "") or "").strip()
        fecha_desde   = parse_date((request.GET.get("fecha_desde", "") or "").strip())
        fecha_hasta   = parse_date((request.GET.get("fecha_hasta", "") or "").strip())
        hora_desde    = (request.GET.get("hora_desde", "") or "").strip()
        hora_hasta    = (request.GET.get("hora_hasta", "") or "").strip()
        sucursal_id   = (request.GET.get("sucursal_id", "") or "").strip()
        puntopago_id  = (request.GET.get("puntopago_id", "") or "").strip()
        empleado_id   = (request.GET.get("empleado_id", "") or "").strip()
        cliente_term  = (request.GET.get("cliente_term", "") or "").strip()
        mediopago_raw = (request.GET.get("mediopago", "") or "").strip().lower()
        mediopago = (
            "mixto"
            if mediopago_raw == "mixto"
            else normalize_payment_method_code(mediopago_raw)
        )
        nequi_status  = (request.GET.get("nequi_status", "") or "").strip().lower()
        total_min_raw = (request.GET.get("total_min", "") or "").strip().replace(",", ".")
        total_max_raw = (request.GET.get("total_max", "") or "").strip().replace(",", ".")
        devoluciones  = (request.GET.get("devoluciones", "") or "").strip().lower()

        payment_rows = PagoVenta.objects.filter(
            ventaid_id=OuterRef("ventaid")
        )
        nequi_payment_rows = payment_rows.filter(
            medio_pago__iexact="nequi",
            monto__gt=0,
        )
        nequi_links = (
            NotificacionNequi.objects
            .filter(
                es_ingreso=True,
                venta_id=OuterRef("ventaid"),
            )
            .order_by("notificacionid")
        )

        base_qs = (
            Venta.objects
            .select_related("clienteid", "empleadoid", "sucursalid", "puntopagoid")
            .annotate(
                has_payment_rows=Exists(payment_rows),
                has_nequi_payment_row=Exists(nequi_payment_rows),
                nequi_notification_id=Subquery(
                    nequi_links.values("notificacionid")[:1]
                ),
            )
        )

        records_total = base_qs.count()
        qs = base_qs
        nequi_payment_filter = (
            Q(has_nequi_payment_row=True)
            | Q(has_payment_rows=False, mediopago__iexact="nequi")
        )

        if venta_id.isdigit():
            qs = qs.filter(ventaid=int(venta_id))

        if fecha_desde:
            qs = qs.filter(fecha__gte=fecha_desde)
        if fecha_hasta:
            qs = qs.filter(fecha__lte=fecha_hasta)

        if hora_desde:
            try:
                qs = qs.filter(hora__gte=time.fromisoformat(hora_desde))
            except ValueError:
                pass
        if hora_hasta:
            try:
                qs = qs.filter(hora__lte=time.fromisoformat(hora_hasta))
            except ValueError:
                pass

        if sucursal_id.isdigit():
            qs = qs.filter(sucursalid_id=int(sucursal_id))
        if puntopago_id.isdigit():
            qs = qs.filter(puntopagoid_id=int(puntopago_id))
        if empleado_id.isdigit():
            qs = qs.filter(empleadoid_id=int(empleado_id))

        if mediopago:
            if mediopago == "mixto":
                qs = qs.filter(mediopago__iexact="mixto")
            elif mediopago not in all_payment_method_codes():
                qs = qs.none()
            else:
                selected_payment_rows = payment_rows.filter(
                    medio_pago__iexact=mediopago,
                    monto__gt=0,
                )
                qs = qs.annotate(
                    has_selected_payment_row=Exists(selected_payment_rows),
                ).filter(
                    Q(has_selected_payment_row=True)
                    | Q(has_payment_rows=False, mediopago__iexact=mediopago)
                )

        if nequi_status == "linked":
            qs = qs.filter(
                nequi_payment_filter,
                nequi_notification_id__isnull=False,
            )
        elif nequi_status == "unlinked":
            qs = qs.filter(
                nequi_payment_filter,
                nequi_notification_id__isnull=True,
            )

        if cliente_term:
            cliente_q = (
                Q(clienteid__nombre__icontains=cliente_term) |
                Q(clienteid__apellido__icontains=cliente_term) |
                Q(clienteid__numerodocumento__icontains=cliente_term) |
                Q(clienteid__telefono__icontains=cliente_term)
            )
            for token in cliente_term.split():
                cliente_q |= Q(clienteid__nombre__icontains=token) | Q(clienteid__apellido__icontains=token)
            qs = qs.filter(cliente_q)

        try:
            if total_min_raw:
                qs = qs.filter(total__gte=Decimal(total_min_raw))
        except InvalidOperation:
            pass
        try:
            if total_max_raw:
                qs = qs.filter(total__lte=Decimal(total_max_raw))
        except InvalidOperation:
            pass

        if devoluciones == "con":
            qs = qs.filter(cambios__isnull=False).distinct()
        elif devoluciones == "sin":
            qs = qs.filter(cambios__isnull=True)

        if producto_id.isdigit():
            qs = qs.filter(detalleventa__productoid_id=int(producto_id)).distinct()
        elif producto_term:
            prod_q = (
                Q(detalleventa__productoid__nombre__icontains=producto_term) |
                Q(detalleventa__productoid__codigo_de_barras__icontains=producto_term)
            )
            if producto_term.isdigit():
                prod_q = prod_q | Q(detalleventa__productoid_id=int(producto_term))
            qs = qs.filter(prod_q).distinct()

        if search_value:
            tokens = search_value.split()
            for token in tokens:
                qs = qs.filter(
                    Q(ventaid__icontains=token) |
                    Q(clienteid__nombre__icontains=token) |
                    Q(clienteid__apellido__icontains=token) |
                    Q(empleadoid__nombre__icontains=token) |
                    Q(empleadoid__apellido__icontains=token) |
                    Q(sucursalid__nombre__icontains=token) |
                    Q(puntopagoid__nombre__icontains=token) |
                    Q(mediopago__icontains=token)
                )

        records_filtered = qs.count()

        order_column_index = request.GET.get("order[0][column]", "0")
        order_dir          = request.GET.get("order[0][dir]", "desc")

        columns = [
            "ventaid",                   # 0
            "fecha",                     # 1
            "hora",                      # 2
            "clienteid__nombre",         # 3
            "empleadoid__nombre",        # 4
            "sucursalid__nombre",        # 5
            "puntopagoid__nombre",       # 6
            "total",                     # 7
            "mediopago",                 # 8
        ]

        try:
            idx = int(order_column_index)
            order_column = columns[idx]
        except (ValueError, IndexError):
            order_column = "ventaid"

        if order_dir == "desc":
            order_column = "-" + order_column

        qs_values = (
            qs.order_by(order_column)
              .values(
                  "ventaid",
                  "fecha",
                  "hora",
                  "total",
                  "mediopago",
                  "clienteid__nombre",
                  "clienteid__apellido",
                  "empleadoid__nombre",
                  "empleadoid__apellido",
                  "sucursalid__nombre",
                  "puntopagoid__nombre",
                  "has_payment_rows",
                  "has_nequi_payment_row",
                  "nequi_notification_id",
              )
        )
        qs_page = qs_values[start:] if length == -1 else qs_values[start:start + length]

        data = []
        payment_labels = payment_method_label_map()
        for v in qs_page:
            cliente = "—"
            if v["clienteid__nombre"]:
                apellido = v["clienteid__apellido"] or ""
                cliente = f"{v['clienteid__nombre']} {apellido}".strip()

            empleado = f"{v['empleadoid__nombre']} {(v['empleadoid__apellido'] or '')}".strip()
            sucursal = v["sucursalid__nombre"] or "—"
            punto    = v["puntopagoid__nombre"] or "—"
            medio_code = normalize_payment_method_code(v["mediopago"])
            medio = (
                "Mixto"
                if (v["mediopago"] or "").strip().lower() == "mixto"
                else payment_method_label(medio_code, labels=payment_labels)
            )

            fecha_str = v["fecha"].strftime("%d/%m/%Y") if v["fecha"] else ""
            hora_str  = v["hora"].strftime("%H:%M") if v["hora"] else ""
            nequi_status = _venta_nequi_status(
                v["mediopago"],
                v["has_payment_rows"],
                v["has_nequi_payment_row"],
                v["nequi_notification_id"],
            )

            data.append({
                "ventaid"   : v["ventaid"],
                "fecha"     : fecha_str,
                "hora"      : hora_str,
                "cliente"   : cliente,
                "empleado"  : empleado,
                "sucursal"  : sucursal,
                "puntopago" : punto,
                "total"     : f"${v['total']:.2f}",
                "mediopago" : medio,
                **nequi_status,
            })

        return JsonResponse({
            "draw"            : draw,
            "recordsTotal"    : records_total,
            "recordsFiltered" : records_filtered,
            "data"            : data,
        })


class VentaDetailView(LoginRequiredMixin, DenyRolesMixin, View):
    deny_roles = []
    template_name = "ver_venta.html"
    view_permission = "ventas_ver"
    edit_permission = "ventas_cambios"
    print_permission = "ventas_imprimir"

    def _is_cajero_role(self, user) -> bool:
        try:
            role_name = (getattr(getattr(user, "rolid", None), "nombre", "") or "").strip().lower()
        except Exception:
            role_name = ""
        return role_name == "cajero"

    def _can_view_venta(self, user) -> bool:
        return user_has_permission(user, self.view_permission)

    def _can_edit_venta(self, user) -> bool:
        from .permissions import user_can_change_sale
        return user_can_change_sale(user)

    def _can_print_venta(self, user, venta=None) -> bool:
        if self._is_cajero_role(user):
            return venta is None or _user_can_print_venta(user, venta)
        allowed = (
            self._can_view_venta(user)
            or self._can_edit_venta(user)
            or user_has_permission(user, self.print_permission)
        )
        return allowed

    def _is_print_only(self, user, venta=None) -> bool:
        if self._is_cajero_role(user) and self._can_print_venta(user, venta):
            return True
        return self._can_print_venta(user, venta) and not self._can_edit_venta(user)

    def dispatch(self, request, *args, **kwargs):
        if not getattr(request.user, "is_authenticated", False):
            return super().dispatch(request, *args, **kwargs)
        if self._can_print_venta(request.user):
            return View.dispatch(self, request, *args, **kwargs)
        message = "No tienes permiso para ver esta venta."
        wants_json = (
            request.headers.get("x-requested-with") == "XMLHttpRequest"
            or "application/json" in request.headers.get("accept", "")
        )
        if wants_json:
            return JsonResponse({"success": False, "error": message}, status=403)
        messages.error(request, message)
        return redirect("home")

    # -------------------------
    # Helpers
    # -------------------------
    def _venta_es_mixta(self, venta) -> bool:
        return (venta.mediopago or "").strip().lower() == "mixto"

    def _hay_devolucion_en_post(self, request) -> bool:
        """
        True si en el POST hay al menos un devolver > 0.
        Si no hay devoluciones, NO obligamos a validar/ejecutar el flujo de devolución.
        """
        for k, v in request.POST.items():
            if k.startswith("dev-") and k.endswith("-devolver"):
                s = (v or "").strip()
                if s == "":
                    continue
                try:
                    if int(s) > 0:
                        return True
                except ValueError:
                    # Si escribió algo raro, tratamos como "hay devolución"
                    # para que el formset falle con mensaje.
                    return True
        return False

    def _build_pagos_initial(self, venta):
        """
        Precarga pagos actuales desde venta_pagos (PagoVenta.monto) agrupado por medio_pago.
        """
        pagos_bd = {}
        if self._venta_es_mixta(venta):
            rows = (
                PagoVenta.objects
                .filter(ventaid=venta)
                .values("medio_pago")
                .annotate(total=Sum("monto"))
            )
            pagos_bd = {
                (r["medio_pago"] or "").strip().lower(): (r["total"] or Decimal("0.00"))
                for r in rows
            }

        options = payment_method_options(
            active_only=True,
            include_codes=pagos_bd.keys(),
        )
        initial = []
        for option in options:
            key = option["code"]
            initial.append({
                "medio_pago": key,
                "monto": (pagos_bd.get(key, Decimal("0.00"))).quantize(Q2)
            })
        return initial

    def _build_reintegro_initial(self, venta):
        return [
            {"medio_pago": option["code"], "monto": Decimal("0.00")}
            for option in payment_method_options(active_only=True)
        ]

    def _calcular_total_reintegro(self, venta, devoluciones) -> Decimal:
        return CambioDevolucion.calcular_total_devolucion(venta, devoluciones).quantize(Q2)

    def _venta_total_cobrado(self, venta) -> Decimal:
        """Total ingresado originalmente: saldo actual + devoluciones financieras."""
        if not _reintegro_ledger_ready():
            return _to_q2(venta.total or Decimal("0.00"))
        reintegrado = (
            ReintegroVenta.objects
            .filter(venta=venta)
            .aggregate(total=Coalesce(Sum("monto"), Decimal("0.00")))["total"]
            or Decimal("0.00")
        )
        return _to_q2((venta.total or Decimal("0.00")) + reintegrado)

    def _sum_formset_montos(self, formset) -> Decimal:
        s = Decimal("0.00")
        for row in (formset.cleaned_data or []):
            s += (row.get("monto") or Decimal("0.00"))
        return s.quantize(Q2)

    @staticmethod
    def _medios_pago_validos(*, active_only=True, include_codes=None) -> set[str]:
        return {
            option["code"]
            for option in payment_method_options(
                active_only=active_only,
                include_codes=include_codes,
            )
            if not active_only or option["active"] or option["code"] in set(include_codes or ())
        }

    def _mapa_pagos_originales(
        self,
        venta,
        *,
        total_cobrado=None,
    ) -> dict[str, Decimal]:
        """
        Reconstruye cómo entró el pago original.

        Los reintegros son salidas independientes y nunca reducen este mapa.
        En ventas de un solo medio, ``Venta.mediopago`` es la autoridad y el
        monto corresponde al total originalmente cobrado.
        """

        total_cobrado = _to_q2(
            self._venta_total_cobrado(venta)
            if total_cobrado is None
            else total_cobrado
        )
        if total_cobrado <= 0:
            return {}

        metodo = normalize_payment_method_code(venta.mediopago)
        if metodo != "mixto":
            medios_validos = self._medios_pago_validos(
                active_only=False,
                include_codes=[metodo],
            )
            if not metodo or metodo in INTERNAL_PAYMENT_CODES or metodo not in medios_validos:
                raise ValueError(
                    "El medio de pago original de la venta no es válido."
                )
            return {metodo: total_cobrado}

        mapa = {}
        rows = (
            PagoVenta.objects
            .filter(ventaid=venta)
            .values("medio_pago")
            .annotate(total=Sum("monto"))
        )
        rows = list(rows)
        row_codes = [
            normalize_payment_method_code(row["medio_pago"])
            for row in rows
        ]
        medios_validos = self._medios_pago_validos(
            active_only=False,
            include_codes=row_codes,
        )
        for row in rows:
            medio = normalize_payment_method_code(row["medio_pago"])
            monto = _to_q2(row["total"] or Decimal("0.00"))
            if monto <= 0:
                continue
            if (
                not medio
                or medio in INTERNAL_PAYMENT_CODES
                or medio not in medios_validos
            ):
                raise ValueError(
                    f"La venta tiene un medio de pago no válido: {medio}."
                )
            mapa[medio] = _to_q2(
                mapa.get(medio, Decimal("0.00")) + monto
            )

        suma = _to_q2(sum(mapa.values(), Decimal("0.00")))
        if suma != total_cobrado:
            raise ValueError(
                "La distribución original de pagos no coincide con el total "
                "cobrado. Corrige los pagos de la venta antes de reclasificarlos."
            )
        return mapa

    def _mapa_pagos_desde_formset(self, formset) -> dict[str, Decimal]:
        mapa = {}
        for row in (formset.cleaned_data or []):
            medio = normalize_payment_method_code(row.get("medio_pago"))
            monto = _to_q2(row.get("monto") or Decimal("0.00"))
            if medio and monto > 0:
                mapa[medio] = _to_q2(
                    mapa.get(medio, Decimal("0.00")) + monto
                )
        return mapa

    @staticmethod
    def _aplicar_delta_mapa_pagos(
        venta,
        mapa_anterior,
        mapa_nuevo,
        *,
        turno_requerido,
    ):
        """
        Reclasifica el ingreso original sin tocar los reintegros.

        El efectivo modifica el saldo físico del punto de pago. Cuando el
        control de turnos está activo, todos los medios se mueven también en
        el turno vigente para que el cuadre conserve la misma suma total.
        """

        medios_validos = {
            normalize_payment_method_code(medio)
            for medio in set(mapa_anterior) | set(mapa_nuevo)
        }
        medios_validos.discard("")
        medios_validos -= INTERNAL_PAYMENT_CODES
        anterior = {
            medio: _to_q2(mapa_anterior.get(medio, Decimal("0.00")))
            for medio in medios_validos
        }
        nuevo = {
            medio: _to_q2(mapa_nuevo.get(medio, Decimal("0.00")))
            for medio in medios_validos
        }
        total_anterior = _to_q2(
            sum(anterior.values(), Decimal("0.00"))
        )
        total_nuevo = _to_q2(sum(nuevo.values(), Decimal("0.00")))
        if total_anterior != total_nuevo:
            raise ValueError(
                "La reclasificación debe conservar el total originalmente cobrado."
            )

        deltas = {
            medio: _to_q2(nuevo[medio] - anterior[medio])
            for medio in medios_validos
            if _to_q2(nuevo[medio] - anterior[medio]) != 0
        }
        if not deltas:
            return

        if turno_requerido:
            turno = CambioDevolucion._turno_abierto_para_venta_locked(venta)
            if turno is None:
                raise ValueError(
                    "No hay un turno activo en el punto de pago de esta venta."
                )

            for medio, delta in deltas.items():
                CambioDevolucion._upsert_turno_medio_delta(
                    turno,
                    medio,
                    delta,
                )

            delta_efectivo = deltas.get(CASH_PAYMENT_CODE, Decimal("0.00"))
            delta_no_efectivo = _to_q2(
                sum(
                    (
                        delta
                        for medio, delta in deltas.items()
                        if medio != CASH_PAYMENT_CODE
                    ),
                    Decimal("0.00"),
                )
            )
            TurnoCaja.objects.filter(pk=turno.pk).update(
                ventas_efectivo=F("ventas_efectivo") + delta_efectivo,
                ventas_no_efectivo=(
                    F("ventas_no_efectivo") + delta_no_efectivo
                ),
            )

        delta_caja = deltas.get(CASH_PAYMENT_CODE, Decimal("0.00"))
        if delta_caja:
            PuntosPago.objects.filter(pk=venta.puntopagoid_id).update(
                dinerocaja=F("dinerocaja") + delta_caja,
            )

    # -------------------------
    # ✅ Ticket texto (impresión)
    # -------------------------
    @staticmethod
    def _money(n) -> str:
        return _format_money_cop(n)

    @classmethod
    def _build_ticket_text_from_venta(cls, venta) -> str:
        profile = get_print_profile(venta.puntopagoid, fresh=True)
        return _build_ticket_text(
            venta,
            paper_size=profile.tamano_factura,
        )

    # -------------------------
    # Pagos mixtos: validar/guardar
    # -------------------------
    def _validar_pagos_mixtos(
        self,
        venta,
        pagos_formset,
        *,
        total_cobrado=None,
        active_codes=None,
        previous_map=None,
    ):
        if not pagos_formset.is_valid():
            return False, "Montos de pago inválidos."

        total = _to_q2(
            self._venta_total_cobrado(venta)
            if total_cobrado is None
            else total_cobrado
        )
        suma = self._sum_formset_montos(pagos_formset)

        active_codes = {
            normalize_payment_method_code(code)
            for code in (active_codes or self._medios_pago_validos())
        }
        previous_map = {
            normalize_payment_method_code(code): _to_q2(amount)
            for code, amount in (previous_map or {}).items()
        }
        allowed_codes = active_codes | set(previous_map)
        seen_codes = set()

        for row in pagos_formset.cleaned_data:
            medio = normalize_payment_method_code(row.get("medio_pago"))
            monto = (row.get("monto") or Decimal("0.00")).quantize(Q2)
            if monto < 0:
                return False, "No puedes poner montos negativos."
            if (
                not medio
                or medio in INTERNAL_PAYMENT_CODES
                or medio not in allowed_codes
            ):
                return False, "Uno de los métodos de pago no es válido."
            if medio in seen_codes:
                return False, "No puedes repetir un método de pago."
            seen_codes.add(medio)
            if (
                medio not in active_codes
                and monto > previous_map.get(medio, Decimal("0.00"))
            ):
                return False, (
                    f"{payment_method_label(medio)} está desactivado; "
                    "solo puedes conservar o reducir su valor histórico."
                )

        if suma != total:
            return False, f"La suma de pagos ({suma}) debe ser igual al total ({total})."

        return True, None

    def _validar_reintegro_mixto(
        self,
        venta,
        reintegro_formset,
        total_reintegro,
        *,
        active_codes=None,
    ):
        if not reintegro_formset.is_valid():
            return False, "Montos de reintegro invalidos.", {}

        total_reintegro = _to_q2(total_reintegro)
        medios_validos = {
            normalize_payment_method_code(code)
            for code in (active_codes or self._medios_pago_validos())
        }

        reintegro_map = {}
        suma = Decimal("0.00")

        for row in (reintegro_formset.cleaned_data or []):
            medio = normalize_payment_method_code(row.get("medio_pago"))
            monto = _to_q2(row.get("monto") or Decimal("0.00"))

            if monto < 0:
                return False, "No puedes poner montos negativos en el reintegro.", {}
            if not medio or monto <= 0:
                continue
            if medio not in medios_validos:
                return False, f"Medio de devolución no válido: {medio}.", {}

            reintegro_map[medio] = (reintegro_map.get(medio, Decimal("0.00")) + monto).quantize(Q2)
            suma += monto

        suma = _to_q2(suma)

        # Si no se indicó ningún monto, tomar todo el reintegro como efectivo.
        # Cualquier distribución explícita continúa validándose exactamente.
        if total_reintegro > 0 and not reintegro_map:
            return True, None, {CASH_PAYMENT_CODE: total_reintegro}

        if suma != total_reintegro:
            return False, f"Reintegro mixto ({suma}) debe ser igual al total a devolver ({total_reintegro}).", {}

        return True, None, reintegro_map

    def _guardar_pagos_mixtos(self, venta, pagos_formset):
        PagoVenta.objects.filter(ventaid=venta).delete()

        nuevos = []
        for row in pagos_formset.cleaned_data:
            medio = normalize_payment_method_code(row.get("medio_pago"))
            monto = (row.get("monto") or Decimal("0.00")).quantize(Q2)
            if monto > 0:
                nuevos.append(PagoVenta(ventaid=venta, medio_pago=medio, monto=monto))

        if nuevos:
            PagoVenta.objects.bulk_create(nuevos)

    def _guardar_pago_unico(self, venta):
        PagoVenta.objects.filter(ventaid=venta).delete()

        medio = normalize_payment_method_code(venta.mediopago)
        total = self._venta_total_cobrado(venta)

        if total > 0 and medio:
            PagoVenta.objects.create(
                ventaid=venta,
                medio_pago=medio,
                monto=total
            )

    def _preparar_reintegro(self, request, venta, detalles, active_codes, *, turno_requerido):
        from .services.refund_turns import lock_destination

        dev_formset = DevolucionFormSet(request.POST, prefix="dev")
        if not dev_formset.is_valid():
            raise ValueError("Revisa las cantidades a devolver.")

        det_map = {d.pk: d for d in detalles}
        devoluciones = []
        seen = set()
        for row in dev_formset.cleaned_data:
            cant = int(row.get("devolver") or 0)
            if cant <= 0:
                continue
            det = det_map.get(row["detalle_id"])
            if det is None or det.pk in seen:
                raise ValueError("La devolución tiene un producto repetido o que no pertenece a esta venta.")
            if cant > int(det.cantidad):
                raise ValueError(f"No puedes devolver {cant} porque solo se vendieron {det.cantidad}.")
            seen.add(det.pk)
            devoluciones.append({"detalle": det, "cantidad": cant})
        if not devoluciones:
            raise ValueError("Indica al menos una cantidad a devolver.")

        total = self._calcular_total_reintegro(venta, devoluciones)
        ok, err, reintegro_map = self._validar_reintegro_mixto(
            venta, ReintegroMixtoFormSet(request.POST, prefix="reint"), total,
            active_codes=active_codes,
        )
        if not ok:
            raise ValueError(err)

        turno_destino = lock_destination(
            venta, request.POST.get("turno_reintegro_id"), turn_required=turno_requerido,
        ) if total > 0 else None
        return devoluciones, reintegro_map, turno_destino

    # -------------------------
    # GET
    # -------------------------
    def get(self, request, venta_id):
        venta = get_object_or_404(
            Venta.objects.select_related("clienteid", "empleadoid", "sucursalid", "puntopagoid"),
            pk=venta_id
        )
        if not self._can_print_venta(request.user, venta):
            return HttpResponseForbidden(
                "No puedes consultar una venta de otra sucursal."
            )

        detalles = (
            DetalleVenta.objects
            .filter(ventaid=venta)
            .select_related("productoid")
            .annotate(
                subtotal=ExpressionWrapper(
                    F("cantidad") * F("preciounitario"),
                    output_field=DecimalField(max_digits=10, decimal_places=2)
                )
            )
        )

        dev_formset = DevolucionFormSet(
            initial=[{"detalle_id": d.pk, "devolver": 0} for d in detalles],
            prefix="dev"
        )

        pagos_formset = PagoMixtoFormSet(
            initial=self._build_pagos_initial(venta),
            prefix="pagos"
        )

        reintegro_formset = ReintegroMixtoFormSet(
            initial=self._build_reintegro_initial(venta),
            prefix="reint"
        )

        payment_flags = PagoVenta.objects.filter(ventaid=venta).aggregate(
            payment_count=Count("pk"),
            nequi_payment_count=Count(
                "pk",
                filter=Q(medio_pago__iexact="nequi", monto__gt=0),
            ),
        )
        nequi_notification_id = (
            NotificacionNequi.objects
            .filter(venta=venta, es_ingreso=True)
            .order_by("notificacionid")
            .values_list("notificacionid", flat=True)
            .first()
        )
        nequi_status = _venta_nequi_status(
            venta.mediopago,
            payment_flags["payment_count"] > 0,
            payment_flags["nequi_payment_count"] > 0,
            nequi_notification_id,
        )

        venta_url = f"https://merk888.pythonanywhere.com{reverse('ver_venta', args=[venta.pk])}"
        solicitud_texto = (
            f"Hola, solicito revisar un cambio/devolución para la venta #{venta.pk}: "
            f"{venta_url}"
        )
        solicitud_whatsapp_url = f"https://wa.me/573054622892?text={quote(solicitud_texto)}"
        reintegro_ledger_ready = _reintegro_ledger_ready()
        autorizacion_merk2888 = (
            AutorizacionDescuentoEspecial.objects
            .select_related("generada_por", "usada_por")
            .filter(venta=venta, usada_en__isnull=False)
            .first()
        )
        reintegros = []
        if reintegro_ledger_ready:
            reintegros = list(
                ReintegroVenta.objects
                .filter(venta=venta)
                .select_related("turno__puntopago", "registrado_por")
                .order_by("-creado_en", "-reintegroid")
            )

        historical_codes = [venta.mediopago]
        historical_codes.extend(
            PagoVenta.objects
            .filter(ventaid=venta)
            .values_list("medio_pago", flat=True)
        )
        historical_codes.extend(row.medio_pago for row in reintegros)
        payment_methods = payment_method_options(
            active_only=True,
            include_codes=historical_codes,
        )
        refund_payment_methods = payment_method_options(active_only=True)
        payment_method_labels = payment_method_label_map(
            include_codes=historical_codes,
        )
        for raw_code in historical_codes:
            raw_key = str(raw_code or "").strip().lower()
            normalized = normalize_payment_method_code(raw_code)
            if raw_key and normalized:
                payment_method_labels[raw_key] = payment_method_label(
                    normalized,
                    labels=payment_method_labels,
                )
        payment_method_labels.update({
            "mixto": "Mixto",
            "sin_pago": "Sin pago",
        })
        for form_row in pagos_formset.forms:
            code = normalize_payment_method_code(
                form_row.initial.get("medio_pago")
            )
            form_row.payment_method_label = payment_method_label(
                code,
                labels=payment_method_labels,
            )
        for form_row in reintegro_formset.forms:
            code = normalize_payment_method_code(
                form_row.initial.get("medio_pago")
            )
            form_row.payment_method_label = payment_method_label(
                code,
                labels=payment_method_labels,
            )
        for reintegro in reintegros:
            reintegro.payment_method_label = payment_method_label(
                reintegro.medio_pago,
                labels=payment_method_labels,
            )

        print_only = self._is_print_only(request.user, venta)
        refund_turn_picker = None
        if not print_only and reintegro_ledger_ready and venta.total > 0:
            from local_pos.request_context import offline_request
            if not offline_request() and is_feature_enabled(TURN_REQUIRED_FEATURE, fresh=True):
                from .services.refund_turns import choices
                refund_turn_picker = choices(venta)

        return render(request, self.template_name, {
            "venta": venta,
            "filas": zip(detalles, dev_formset.forms),
            "dev_formset": dev_formset,
            "pagos_formset": pagos_formset,
            "reintegro_formset": reintegro_formset,
            "es_mixto": self._venta_es_mixta(venta),
            "payment_methods": payment_methods,
            "refund_payment_methods": refund_payment_methods,
            "payment_method_labels": payment_method_labels,
            "medios_pago": [
                (method["code"], method["label"])
                for method in payment_methods
            ],
            "venta_total": (venta.total or Decimal("0.00")).quantize(Q2),
            "venta_total_cobrado": self._venta_total_cobrado(venta),
            "reintegros": reintegros,
            "reintegro_ledger_ready": reintegro_ledger_ready,
            "venta_print_only": print_only,
            "refund_turn_picker": refund_turn_picker,
            "venta_solicitud_cambio_whatsapp_url": solicitud_whatsapp_url,
            "autorizacion_merk2888": autorizacion_merk2888,
            "beneficio_merk2888": bool(autorizacion_merk2888),
            **nequi_status,
        })

    # -------------------------
    # POST
    # -------------------------
    @protect_business("refund")
    def post(self, request, venta_id):
        try:
            with transaction.atomic():
                return self._post_atomic(request, venta_id)
        except DatabaseError:
            # Este bloque se ejecuta después de que atomic hizo rollback. Así
            # podemos usar mensajes sin provocar un TransactionManagementError
            # ni dejar una devolución aplicada parcialmente.
            logger.exception(
                "Error de base de datos registrando cambios de la venta %s",
                venta_id,
            )
            messages.error(
                request,
                "No se pudo registrar la devolución. No se aplicó ningún cambio; "
                "intenta nuevamente.",
            )
            return redirect(reverse_lazy("ver_venta", kwargs={"venta_id": venta_id}))

    def _post_atomic(self, request, venta_id):
        venta = Venta.objects.select_for_update().get(pk=venta_id)
        if not self._can_print_venta(request.user, venta):
            return HttpResponseForbidden(
                "No puedes consultar una venta de otra sucursal."
            )

        accion = (request.POST.get("accion") or "").strip()

        # ✅ 0) IMPRIMIR FACTURA (no toca devoluciones/pagos)
        if accion == "imprimir_factura":
            if not _user_can_print_venta(request.user, venta):
                return JsonResponse(
                    {"ok": False, "error": "No puedes imprimir esta venta."},
                    status=403,
                )
            try:
                text = self._build_ticket_text_from_venta(venta)
                return JsonResponse({"ok": True, "text": text, "venta_id": venta.pk})
            except Exception as e:
                return JsonResponse({"ok": False, "error": str(e)}, status=400)

        if self._is_print_only(request.user, venta):
            message = "Este permiso solo permite ver e imprimir la factura."
            wants_json = (
                request.headers.get("x-requested-with") == "XMLHttpRequest"
                or "application/json" in request.headers.get("accept", "")
            )
            if wants_json:
                return JsonResponse({"success": False, "error": message}, status=403)
            return HttpResponseForbidden(message)

        turno_requerido_actual = locked_feature_enabled(
            TURN_REQUIRED_FEATURE,
        )
        detalles = list(DetalleVenta.objects.filter(ventaid=venta))

        nuevo_mediopago_raw = (request.POST.get("mediopago") or "").strip().lower()
        nuevo_mediopago = (
            "mixto"
            if nuevo_mediopago_raw == "mixto"
            else normalize_payment_method_code(nuevo_mediopago_raw)
        )

        pagos_formset = PagoMixtoFormSet(request.POST, prefix="pagos")

        metodo_old_raw = (venta.mediopago or "").strip().lower()
        metodo_old = (
            "mixto"
            if metodo_old_raw == "mixto"
            else normalize_payment_method_code(metodo_old_raw)
        )

        # ✅ clave: detectar si realmente hay devoluciones
        hay_devolucion = accion != "volver_lista" and self._hay_devolucion_en_post(request)

        if hay_devolucion and not _reintegro_ledger_ready():
            messages.error(
                request,
                "Las devoluciones están temporalmente bloqueadas: falta aplicar la migración 0021.",
            )
            return redirect(reverse_lazy("ver_venta", kwargs={"venta_id": venta_id}))

        # 0) Reclasificar el ingreso original. Los reintegros ya registrados
        # son salidas independientes y no se mezclan con este mapa.
        metodo_objetivo = nuevo_mediopago or metodo_old
        if payment_method_table_ready():
            medios_activos = set(
                MetodoPago.objects
                .select_for_update()
                .filter(activo=True)
                .values_list("codigo", flat=True)
            )
        else:
            medios_activos = active_payment_method_codes()
        total_cobrado = self._venta_total_cobrado(venta)

        if total_cobrado > 0:
            if (
                metodo_objetivo not in medios_activos | {"mixto"}
                and metodo_objetivo != metodo_old
            ):
                messages.error(request, "⚠️ Medio de pago no válido.")
                return redirect(
                    reverse_lazy("ver_venta", kwargs={"venta_id": venta_id})
                )
        elif metodo_objetivo not in {"", "sin_pago"}:
            messages.error(
                request,
                "⚠️ Una venta sin cobro debe conservar el medio «Sin pago».",
            )
            return redirect(
                reverse_lazy("ver_venta", kwargs={"venta_id": venta_id})
            )

        try:
            mapa_anterior = self._mapa_pagos_originales(
                venta,
                total_cobrado=total_cobrado,
            )
        except ValueError as exc:
            messages.error(request, f"⚠️ {exc}")
            return redirect(
                reverse_lazy("ver_venta", kwargs={"venta_id": venta_id})
            )

        if metodo_objetivo == "mixto":
            ok, err = self._validar_pagos_mixtos(
                venta,
                pagos_formset,
                total_cobrado=total_cobrado,
                active_codes=medios_activos,
                previous_map=mapa_anterior,
            )
            if not ok:
                messages.error(request, f"⚠️ {err}")
                return redirect(
                    reverse_lazy("ver_venta", kwargs={"venta_id": venta_id})
                )
            mapa_nuevo = self._mapa_pagos_desde_formset(pagos_formset)
        elif total_cobrado > 0:
            mapa_nuevo = {metodo_objetivo: _to_q2(total_cobrado)}
        else:
            mapa_nuevo = {}

        for medio, nuevo_monto in mapa_nuevo.items():
            if (
                medio not in medios_activos
                and _to_q2(nuevo_monto)
                > _to_q2(mapa_anterior.get(medio, Decimal("0.00")))
            ):
                messages.error(
                    request,
                    f"{payment_method_label(medio)} está desactivado y no puede recibir un valor nuevo.",
                )
                return redirect(
                    reverse_lazy("ver_venta", kwargs={"venta_id": venta_id})
                )

        if hay_devolucion:
            try:
                devoluciones, reintegro_map, turno_destino = self._preparar_reintegro(
                    request, venta, detalles, medios_activos, turno_requerido=turno_requerido_actual,
                )
            except ValueError as exc:
                if request.headers.get("X-Nova-Business") == "1":
                    return JsonResponse({"success": False, "error": str(exc)}, status=409)
                messages.error(request, f"⚠️ {exc}")
                return redirect(reverse_lazy("ver_venta", kwargs={"venta_id": venta_id}))

        try:
            self._aplicar_delta_mapa_pagos(
                venta,
                mapa_anterior,
                mapa_nuevo,
                turno_requerido=turno_requerido_actual,
            )
        except ValueError as exc:
            messages.error(request, f"⚠️ {exc}")
            return redirect(
                reverse_lazy("ver_venta", kwargs={"venta_id": venta_id})
            )

        if metodo_objetivo != metodo_old:
            venta.mediopago = metodo_objetivo
            venta.save(update_fields=["mediopago"])

        # 1) Persistir el nuevo mapa solo después de validarlo y ajustar caja.
        if metodo_objetivo == "mixto":
            self._guardar_pagos_mixtos(venta, pagos_formset)
        else:
            self._guardar_pago_unico(venta)

        if not hay_devolucion:
            if metodo_objetivo != metodo_old:
                messages.success(request, "✅ Medio de pago actualizado.")
            if accion == "volver_lista":
                return redirect(reverse_lazy("visualizar_ventas"))
            messages.success(request, "✅ Cambios guardados.")
            return redirect(reverse_lazy("ver_venta", kwargs={"venta_id": venta_id}))

        try:
            CambioDevolucion.registrar_devolucion(
                venta,
                devoluciones,
                reintegro_map=reintegro_map,
                registrado_por=request.user,
                turno_requerido=False,
                turno_destino=turno_destino,
            )
        except ValueError as exc:
            transaction.set_rollback(True)
            messages.error(request, f"⚠️ {exc}")
            return redirect(reverse_lazy("ver_venta", kwargs={"venta_id": venta_id}))

        messages.success(request, (
            f"✅ Devolución registrada correctamente en el turno #{turno_destino.pk}."
            if turno_destino else "✅ Devolución registrada correctamente."
        ))
        return redirect(reverse_lazy("visualizar_ventas"))

    @staticmethod
    def _get_field_esperado_name(obj) -> str:
        for name in ("esperado", "monto_esperado", "monto", "total", "valor"):
            if hasattr(obj, name):
                return name
        raise ValueError(
            "No encontré el campo 'esperado' en TurnoCajaMedio. "
            "Revisa tu modelo: debe existir un DecimalField tipo esperado/monto_esperado/monto/etc."
        )




class CambiosListView(LoginRequiredMixin, ListView):
    model = CambioDevolucion
    template_name = "visualizar_cambios.html"
    context_object_name = "cambios"
    paginate_by = 50
    ordering = ["-fecha", "-cambioid"]

    def get_queryset(self):
        return (
            CambioDevolucion.objects
            .select_related("venta", "productoid", "detalle")
            .order_by("-fecha", "-cambioid")
        )






@method_decorator(transaction.atomic, name="dispatch")
class PedidoProveedorCreateAJAXView(LoginRequiredMixin, View):
    """
    • GET  → renderiza form + selects iniciales
    • POST → valida, guarda y responde JSON {success, message|errors}
    """
    template_name = "agregar_pedido.html"
    form_class    = PedidoProveedorForm
    success_msg   = "Pedido guardado exitosamente."

    def get(self, request):
        form        = self.form_class()
        # opcionales: lista completa de proveedores y sucursales
        proveedores = Proveedor.objects.all().order_by("nombre")
        sucursales  = Sucursal.objects.all().order_by("nombre")
        return render(request, self.template_name, {
            "form": form,
            "proveedores": proveedores,
            "sucursales": sucursales,
        })

    def post(self, request):
        from mainApp.services.business_operations import BusinessOperationError, create_supplier_order
        form = self.form_class(request.POST)
        if not form.is_valid():
            return JsonResponse({"success": False, "errors": json.dumps(form.errors.get_json_data())})
        try:
            create_supplier_order(request.POST)
        except BusinessOperationError as exc:
            return JsonResponse({"success": False, "message": str(exc)})
        return JsonResponse({"success": True, "message": self.success_msg})


class ProductoPedidoAutocomplete(PaginatedAutocompleteMixin):
    """
    • Filtra por proveedor (GET ?proveedor_id=)
    • Excluye los IDs ya listados (?excluded=1,2,3)
    • Devuelve   id, text, precio   por página
    """
    model      = Producto
    text_field = "nombre"
    id_field   = "productoid"
    per_page   = 10           # si tu mixin ya lo trae, esta línea es opcional

    # --- filtros dinámicos --------------------------------------------------
    def extra_filter(self, qs, request):
        prov_id = request.GET.get("proveedor_id", "").strip()
        if prov_id:
            qs = qs.filter(
                Exists(
                    PreciosProveedor.objects.filter(
                        productoid=OuterRef("pk"),
                        proveedorid=prov_id
                    )
                )
            )

        excl = request.GET.get("excluded", "").split(",")
        excl_ids = [int(x) for x in excl if x.isdigit()]
        if excl_ids:
            qs = qs.exclude(productoid__in=excl_ids)

        return qs.order_by("nombre")

    # --- sobrescribimos GET para inyectar el precio -------------------------
    def get(self, request, *args, **kwargs):
        import json

        # respuesta «base» del mixin (JsonResponse)
        base_response = super().get(request, *args, **kwargs)

        # lo convertimos a dict
        base_data = json.loads(base_response.content)

        prov_id = request.GET.get("proveedor_id")
        nuevos  = []
        for itm in base_data["results"]:
            precio = (
                PreciosProveedor.objects
                .filter(productoid_id=itm["id"], proveedorid=prov_id)
                .values_list("precio", flat=True)
                .first()   # None → usamos 0
            ) or 0
            nuevos.append({**itm, "precio": str(precio)})

        return JsonResponse(
            {"results": nuevos, "has_more": base_data["has_more"]},
            safe=False
        )

class PedidoListView(LoginRequiredMixin, ListView):
    """
    Lista de pedidos a proveedor, más recientes primero, paginada
    y con la variable *just_updated* para mostrar la alerta cuando
    se vuelve desde “Editar Pedido”.
    """
    model               = PedidoProveedor
    template_name       = "visualizar_pedidos.html"
    context_object_name = "pedidos"
    paginate_by         = 50
    ordering            = ["-fechapedido"]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["just_updated"] = self.request.GET.get("updated") == "1"
        return ctx


@login_required
def eliminar_pedido(request, pedido_id):
    if request.method == 'POST':
        try:
            pedido = get_object_or_404(PedidoProveedor, pk=pedido_id)
            pedido.delete()
            return JsonResponse({'success': True})
        except Exception as e:
            print("Error al eliminar:", e)  # Para debug en la consola del servidor
            return JsonResponse({'success': False, 'message': 'Error al eliminar el pedido.'})
    else:
        return JsonResponse({'success': False, 'message': 'Método no permitido.'})

class PedidoDetailView(LoginRequiredMixin, DetailView):
    model               = PedidoProveedor
    template_name       = "ver_pedido.html"
    context_object_name = "pedido"
    pk_url_kwarg        = "pedido_id"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # obtenemos los detalles asociados
        detalles = DetallePedidoProveedor.objects.filter(pedidoid=self.object)
        # calculamos subtotal en cada uno
        for det in detalles:
            det.subtotal = det.preciounitario * det.cantidad
        ctx["detalles"] = detalles
        return ctx

@method_decorator(login_required, name="dispatch")
class EditarPedidoView(View):
    template_name = "editar_pedido.html"

    def get(self, request, pedido_id):
        pedido = get_object_or_404(PedidoProveedor, pk=pedido_id)

        detalles_qs = (
            DetallePedidoProveedor.objects
            .filter(pedidoid=pedido)
            .select_related("productoid")
            .annotate(
                subtotal=ExpressionWrapper(
                    F("cantidad") * F("preciounitario"),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                )
            )
            .order_by("productoid__nombre")
        )

        detalles_json = json.dumps([
            {
                "detallepedidoid": det.detallepedidoid,
                "productoid":      det.productoid_id,
                "producto":        det.productoid.nombre,
                "cantidad":        det.cantidad,
                "precio_unitario": float(det.preciounitario),
                "subtotal":        float(det.subtotal),
            }
            for det in detalles_qs
        ])

        form = EditarPedidoForm(initial={
            "proveedor":               pedido.proveedorid_id,
            "proveedor_autocomplete":  pedido.proveedorid.nombre,
            "sucursal":                pedido.sucursalid_id,
            "sucursal_autocomplete":   pedido.sucursalid.nombre,
            "fechaestimadaentrega":    pedido.fechaestimadaentrega,
            "comentario":              pedido.comentario or "",
            "estado":                  pedido.estado,
            "monto_pagado":            pedido.monto_pagado or "",
            "caja_pagoid":             pedido.caja_pago_id or "",
            "caja_pago_autocomplete":  pedido.caja_pago.nombre if pedido.caja_pago else "",
            "detalles":                detalles_json,
        })

        return render(request, self.template_name, {
            "form":          form,
            "pedido":        pedido,
            "detalles_qs":   detalles_qs,
            "detalles_json": detalles_json,
        })

    @transaction.atomic
    def post(self, request, pedido_id):
        form = EditarPedidoForm(request.POST)
        if not form.is_valid():
            errs = {
                f: [{"message": e["message"]} for e in ferr]
                for f, ferr in form.errors.get_json_data().items()
            }
            return JsonResponse({"success": False, "errors": errs})

        pedido = get_object_or_404(PedidoProveedor, pk=pedido_id)

        # Estado previo para decidir caja y si sumar inventario
        previo_estado  = pedido.estado
        previo_caja_id = pedido.caja_pago_id  # puede ser None

        # Campos base
        pedido.proveedorid_id       = form.cleaned_data["proveedor"]
        pedido.sucursalid_id        = form.cleaned_data["sucursal"]
        pedido.fechaestimadaentrega = form.cleaned_data["fechaestimadaentrega"]
        pedido.comentario           = form.cleaned_data.get("comentario", "")
        pedido.estado               = form.cleaned_data["estado"]

        # Detalles desde el form (JSON)
        detalles = json.loads(form.cleaned_data["detalles"] or "[]")

        # Recalcular total
        total = sum(
            Decimal(str(d["precio_unitario"])) * Decimal(str(d["cantidad"]))
            for d in detalles
        )
        pedido.costototal = total

        # Si pasa a "Recibido", validar caja/pago
        if pedido.estado == "Recibido":
            monto   = Decimal(str(form.cleaned_data["monto_pagado"]))
            caja_id = form.cleaned_data["caja_pagoid"]

            # Descontar solo si antes no estaba recibido o cambió la caja
            debe_descontar = (previo_estado != "Recibido") or (str(previo_caja_id) != str(caja_id))
            if debe_descontar:
                caja = get_object_or_404(PuntosPago.objects.select_for_update(), pk=caja_id)
                if caja.dinerocaja < monto:
                    return JsonResponse({
                        "success": False,
                        "errors": {"monto_pagado": [{"message": "Saldo insuficiente en la caja seleccionada."}]}
                    })
                caja.dinerocaja -= monto
                caja.save(update_fields=["dinerocaja"])

            pedido.monto_pagado   = monto
            pedido.caja_pago_id   = caja_id
            pedido.fecha_recibido = date.today()
        else:
            # Limpiar campos de recibido si cambió de estado
            pedido.monto_pagado   = None
            pedido.caja_pago      = None
            pedido.fecha_recibido = None

        # Guardar cabecera antes de tocar líneas
        pedido.save()

        # Reemplazar detalles del pedido
        DetallePedidoProveedor.objects.filter(pedidoid=pedido).delete()
        nuevas = [
            DetallePedidoProveedor(
                pedidoid       = pedido,
                productoid_id  = d["productoid"],
                cantidad       = d["cantidad"],
                preciounitario = Decimal(str(d["precio_unitario"])),
            )
            for d in detalles
        ]
        if nuevas:
            DetallePedidoProveedor.objects.bulk_create(nuevas)

        # === Si quedó RECIBIDO ===
        if pedido.estado == "Recibido":
            proveedor_id = pedido.proveedorid_id
            sucursal_id  = pedido.sucursalid_id

            # 1) Actualizar precios del proveedor si cambiaron
            for d in detalles:
                prod_id      = int(d["productoid"])
                precio_nuevo = Decimal(str(d["precio_unitario"])).quantize(Decimal("0.01"))
                pp, created = PreciosProveedor.objects.get_or_create(
                    productoid_id=prod_id,
                    proveedorid_id=proveedor_id,
                    defaults={"precio": precio_nuevo},
                )
                if not created and pp.precio != precio_nuevo:
                    pp.precio = precio_nuevo
                    pp.save(update_fields=["precio"])

            # 2) Sumar al inventario de la sucursal (solo si antes NO estaba recibido)
            if previo_estado != "Recibido":
                for d in detalles:
                    prod_id = int(d["productoid"])
                    qty     = Decimal(str(d["cantidad"]))  # usa int(...) si tu campo es entero

                    inv, _ = Inventario.objects.select_for_update().get_or_create(
                        sucursalid_id=sucursal_id,
                        productoid_id=prod_id,
                        defaults={"cantidad": 0}
                    )
                    # Incremento atómico
                    Inventario.objects.filter(pk=inv.pk).update(
                        cantidad = F("cantidad") + qty
                    )

        # ✅ Mensaje de éxito (sistema de mensajes de Django)
        messages.success(request, f"El pedido #{pedido.pedidoid} se actualizó correctamente.")

        # ✅ Redirección con query param para alert en visualizar_pedidos
        return JsonResponse({
            "success": True,
            "redirect_url": reverse("visualizar_pedidos") + "?updated=1&msg=Pedido%20actualizado%20correctamente",
        })

class PuntoPagoPorSucursalAutocomplete(PaginatedAutocompleteMixin):
    model      = PuntosPago
    text_field = "nombre"
    id_field   = "puntopagoid"
    per_page   = 10

    def extra_filter(self, qs, request):
        sid = request.GET.get("sucursal_id")
        if sid:
            qs = qs.filter(sucursalid_id=sid)
        return qs.order_by(self.text_field)

class PermisoListView(LoginRequiredMixin, ListView):
    """
    Muestra la tabla de permisos con DataTable.
    """
    template_name       = "visualizar_permisos.html"
    model               = Permiso
    context_object_name = "permisos"

    def get_queryset(self):
        return (
            assignable_permissions_queryset()
            .annotate(
                roles_asignados=Count("rolespermisos", distinct=True),
                usuarios_asignados=Count("usuarios_permisos", distinct=True),
            )
            .order_by("nombre")
        )

class RolPermisoAssignView(LoginRequiredMixin, View):
    """
    Página + endpoint AJAX para asociar 1..n permisos a un rol.
    Espera:
      - form.rol (hidden) con el rol elegido.
      - permisos_temp (hidden) con JSON: [{permisoId:<id>, permisoName:<txt>}, ...]
    """
    template_name = "roles_permisos.html"
    form_class = RolPermisoAssignForm

    def get(self, request):
        return render(request, self.template_name, {"form": self.form_class()})

    @transaction.atomic
    def post(self, request):
        form = self.form_class(request.POST)
        if not form.is_valid():
            # form.errors.get_json_data() ya viene estructurado; lo serializamos
            return JsonResponse(
                {"success": False, "errors": json.dumps(form.errors.get_json_data(escape_html=True))},
                status=400,
            )

        # Rol
        rol = form.cleaned_data["rol"]
        if not _can_manage_role(request.user, rol):
            return JsonResponse(
                {
                    "success": False,
                    "errors": json.dumps({
                        "rol": [{
                            "message": (
                                "Solo un Web Master puede modificar los "
                                "permisos de este rol."
                            )
                        }]
                    }),
                },
                status=403,
            )

        # Lista de permisos venida del front
        raw = request.POST.get("permisos_temp", "[]")
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            return JsonResponse(
                {"success": False, "errors": json.dumps({"__all__":[{"message":"JSON inválido"}]})},
                status=400,
            )

        if not items:
            return JsonResponse(
                {"success": False, "errors": json.dumps({"__all__":[{"message":"Debe agregar al menos un permiso."}]})},
                status=400,
            )

        creados = 0
        for it in items:
            pid = it.get("permisoId")
            if not pid:
                continue
            permiso = get_object_or_404(
                assignable_permissions_queryset(),
                pk=pid,
            )

            # Gracias al unique(rol, permiso) esto es seguro y atómico
            _, was_created = RolPermiso.objects.get_or_create(rol=rol, permiso=permiso)
            if was_created:
                creados += 1

        if not creados:
            return JsonResponse(
                {"success": False, "errors": json.dumps({"__all__":[{"message":"Nada que guardar."}]})},
                status=400,
            )

        clear_permission_cache()
        messages.success(request, f"Se asociaron {creados} permisos al rol «{rol.nombre}».")
        return JsonResponse({"success": True, "created": creados})


# ---------- Autocompletes ----------
class RolAutocomplete(LoginRequiredMixin, View):
    """
    Devuelve {results: [{id, text}, ...], has_more: bool}
    • Solo roles SIN permisos asociados en rolespermisos
    • Filtro por 'term' y paginación por 'page'
    """
    PAGE_SIZE = 20

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        # Subquery: ¿existe algún rol-permiso para este rol?
        has_perms = Exists(
            RolPermiso.objects.filter(rol=OuterRef("pk"))
        )

        qs = (
            Rol.objects
               .annotate(_has_perms=has_perms)
               .filter(_has_perms=False)          # <-- solo SIN permisos
               .order_by("nombre")
        )
        qs = _manageable_roles_queryset(qs, request.user)

        if term:
            qs = qs.filter(Q(nombre__icontains=term))

        start = (page - 1) * self.PAGE_SIZE
        end   = start + self.PAGE_SIZE
        total = qs.count()
        rows  = qs[start:end]

        results = [{"id": r.pk, "text": r.nombre} for r in rows]
        has_more = end < total
        return JsonResponse({"results": results, "has_more": has_more})


class PermisoAutocomplete(LoginRequiredMixin, View):
    """
    Devuelve permisos excluyendo IDs ya listados (?excluded=1,2,3).
    Respuesta {results:[{id,text}], has_more}
    """
    PAGE_SIZE = 30

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = max(int(request.GET.get("page") or 1), 1)

        excluded = request.GET.get("excluded", "")
        ids = [int(x) for x in excluded.split(",") if x.isdigit()]

        qs = (
            assignable_permissions_queryset()
            .exclude(pk__in=ids)
            .order_by("nombre")
        )
        if term:
            qs = qs.filter(Q(nombre__icontains=term) | Q(descripcion__icontains=term))

        start, end = (page - 1) * self.PAGE_SIZE, page * self.PAGE_SIZE
        total = qs.count()
        rows = qs[start:end]

        results = [{"id": p.pk, "text": p.nombre} for p in rows]
        return JsonResponse({"results": results, "has_more": end < total})

class VisualizarRolesPermisosView(LoginRequiredMixin, View):
    """
    GET  -> página base sin tabla (hasta que el usuario elija un rol)
    POST -> recibe rol (id) y muestra sus permisos en tabla
    """
    template_name = "visualizar_roles_permisos.html"

    def get(self, request):
        return render(request, self.template_name, self._ctx())

    def post(self, request):
        ctx = self._ctx()
        rid = (request.POST.get("rol") or "").strip()  # <input name="rol" ...>
        if rid.isdigit():
            rol = get_object_or_404(Rol, pk=int(rid))
            if not _can_manage_role(request.user, rol):
                return HttpResponseForbidden(
                    "Solo un Web Master puede consultar los permisos de este rol."
                )
            permisos_rel = (
                RolPermiso.objects
                .select_related("permiso")
                .filter(rol=rol)
                .order_by("permiso__nombre")
            )
            ctx["rol_seleccionado"] = rol
            ctx["permisos_rel"] = permisos_rel
        # si no hay id válido, vuelve con página base
        return render(request, self.template_name, ctx)

    def _ctx(self):
        # contexto mínimo; la búsqueda se hace con un endpoint de autocomplete
        return {"rol_seleccionado": None, "permisos_rel": None}


@login_required
@require_POST
def eliminar_rol_permiso_view(request, rp_id):
    """
    Elimina una relación RolPermiso por PK (botón papelera) y devuelve JSON.
    Maneja grácilmente el caso 'no encontrado' para clientes AJAX.
    """
    try:
        rel = RolPermiso.objects.select_related("permiso", "rol").get(pk=rp_id)
    except RolPermiso.DoesNotExist:
        return JsonResponse(
            {"success": False, "message": "Relación no encontrada."},
            status=404
        )

    if not _can_manage_role(request.user, rel.rol):
        return JsonResponse(
            {
                "success": False,
                "message": "Solo un Web Master puede modificar este rol.",
            },
            status=403,
        )

    nombre_perm = rel.permiso.nombre
    rel.delete()
    clear_permission_cache()
    return JsonResponse(
        {"success": True, "message": f'Permiso "{nombre_perm}" desvinculado correctamente.'}
    )


class RolConPermisosAutocomplete(LoginRequiredMixin, View):
    """
    Respuesta: {results:[{id,text}], has_more:bool}
    GET: term, page
    """
    PAGE = 20

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        sub = RolPermiso.objects.filter(rol_id=OuterRef("pk"))
        qs = (Rol.objects
              .annotate(has_perms=Exists(sub))
              .filter(has_perms=True)
              .order_by("nombre"))
        qs = _manageable_roles_queryset(qs, request.user)
        if term:
            qs = qs.filter(nombre__icontains=term)

        total = qs.count()
        start = (page - 1) * self.PAGE
        end   = start + self.PAGE
        rows  = qs[start:end]

        results = [{"id": r.pk, "text": r.nombre} for r in rows]
        return JsonResponse({"results": results, "has_more": end < total})

class RolesPermisosEditView(LoginRequiredMixin, View):
    """
    Editar permisos de un rol con 'buffer':
      • GET  -> muestra permisos actuales
      • POST -> aplica altas (permisos_temp) y bajas (permisos_borrar) en batch
    """
    template_name = "editar_roles_permisos.html"
    form_class    = RolPermisoEditForm
    success_url   = reverse_lazy("visualizar_roles_permisos")

    def get(self, request, rol_id):
        rol = get_object_or_404(Rol, pk=rol_id)
        if not _can_manage_role(request.user, rol):
            return HttpResponseForbidden(
                "Solo un Web Master puede modificar los permisos de este rol."
            )

        rels = (RolPermiso.objects
                .select_related("permiso")
                .filter(rol=rol)
                .order_by("permiso__nombre"))

        form = self.form_class(initial={"rol": rol})
        ctx = {"rol": rol, "form": form, "permisos_rel": rels}
        return render(request, self.template_name, ctx)

    @transaction.atomic
    def post(self, request, rol_id):
        """
        Espera:
          - 'permisos_temp'   => JSON con altas [{permisoId, permisoName}]
          - 'permisos_borrar' => JSON con bajas  [permisoId, ...]
        """
        rol  = get_object_or_404(Rol, pk=rol_id)
        if not _can_manage_role(request.user, rol):
            return JsonResponse(
                {
                    "success": False,
                    "errors": {
                        "rol": [{
                            "message": (
                                "Solo un Web Master puede modificar los "
                                "permisos de este rol."
                            )
                        }]
                    },
                },
                status=403,
            )
        form = self.form_class(request.POST, initial={"rol": rol})

        if not form.is_valid():
            return JsonResponse({
                "success": False,
                "errors": form.errors.get_json_data(escape_html=True),
            }, status=400)

        import json

        # ALTAS
        raw_add = request.POST.get("permisos_temp", "[]")
        try:
            items_add = json.loads(raw_add)
        except json.JSONDecodeError:
            items_add = []

        # BAJAS
        raw_del = request.POST.get("permisos_borrar", "[]")
        try:
            items_del = json.loads(raw_del)
        except json.JSONDecodeError:
            items_del = []

        # Nada que hacer
        if not items_add and not items_del:
            return JsonResponse({
                "success": False,
                "errors": {"__all__": [{"message": "No hay cambios para guardar."}]}
            }, status=400)

        creados = 0
        eliminados = 0

        # Procesar ALTAS (evitar duplicados)
        for it in items_add:
            pid = it.get("permisoId")
            if not pid:
                continue
            permiso = get_object_or_404(
                assignable_permissions_queryset(),
                pk=pid,
            )
            _, was_created = RolPermiso.objects.get_or_create(rol=rol, permiso=permiso)
            if was_created:
                creados += 1

        # Procesar BAJAS (por permiso_id)
        if items_del:
            ids = [int(x) for x in items_del if str(x).isdigit()]
            if ids:
                qs = RolPermiso.objects.filter(rol=rol, permiso_id__in=ids)
                eliminados = qs.count()
                qs.delete()

        messages.success(
            request,
            f"Cambios guardados para «{rol.nombre}». (+{creados} altas, −{eliminados} bajas)"
        )
        clear_permission_cache()
        return JsonResponse({
            "success": True,
            "created": creados,
            "deleted": eliminados,
            "redirect_url": str(self.success_url)
        })


class PermisoParaRolAutocomplete(LoginRequiredMixin, View):
    """
    Autocomplete de permisos EXCLUYENDO:
      • los que ya tiene el rol en BD (salvo los marcados en 'pending_remove')
      • los listados en 'excluded' (agregados en el front)
    GET:
      term, page, rol_id, excluded, pending_remove
    Resp: {results:[{id,text}], has_more:bool}
    """
    PAGE = 30

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        # agregados en el front (no deben aparecer)
        excluded = request.GET.get("excluded", "")
        excluded_ids = [int(x) for x in excluded.split(",") if x.isdigit()]

        # ids marcados PARA BORRAR (en borrador) -> deben volver a aparecer
        pend = request.GET.get("pending_remove", "")
        pending_remove_ids = [int(x) for x in pend.split(",") if x.isdigit()]

        # rol actual (para excluir los que tiene en BD, menos los pending_remove)
        rid = request.GET.get("rol_id")
        already_ids = []
        if rid and rid.isdigit():
            already_ids = list(
                RolPermiso.objects.filter(rol_id=int(rid))
                                   .values_list("permiso_id", flat=True)
            )
            if pending_remove_ids:
                # quita de "ya vinculados" los que están marcados para borrar en borrador
                already_ids = [pid for pid in already_ids if pid not in set(pending_remove_ids)]

        # construir queryset final
        qs = (
            assignable_permissions_queryset()
            .exclude(pk__in=already_ids + excluded_ids)
            .order_by("nombre")
        )
        if term:
            qs = qs.filter(Q(nombre__icontains=term) | Q(descripcion__icontains=term))

        total = qs.count()
        start = (page - 1) * self.PAGE
        rows  = qs[start:start + self.PAGE]

        data = [{"id": p.pk, "text": p.nombre} for p in rows]
        return JsonResponse({"results": data, "has_more": start + self.PAGE < total})


class UsuarioPermisoAssignView(LoginRequiredMixin, View):
    template_name = "usuarios_permisos.html"

    def _selected_user(self, request):
        raw_id = (request.POST.get("usuario") or request.GET.get("usuario") or "").strip()
        if not raw_id.isdigit():
            return None
        return Usuario.objects.select_related("rolid").filter(pk=int(raw_id)).first()

    def _context(self, request, selected_user=None):
        usuarios = Usuario.objects.select_related("rolid").order_by("nombreusuario")
        if not is_web_master_role(request.user):
            privileged_role_ids = [
                role.pk
                for role in Rol.objects.only("pk", "nombre")
                if is_privileged_role_name(role.nombre)
            ]
            usuarios = usuarios.exclude(rolid_id__in=privileged_role_ids)
        permisos = list(assignable_permissions_queryset().order_by("nombre"))
        selected_user = selected_user or self._selected_user(request)

        direct_by_perm = {}
        role_perm_ids = set()
        if selected_user:
            direct_by_perm = {
                row.permiso_id: row.permitido
                for row in UsuarioPermiso.objects.filter(usuario=selected_user)
            }
            role_id = getattr(selected_user, "rolid_id", None)
            if role_id:
                role_perm_ids = set(
                    RolPermiso.objects
                    .filter(rol_id=role_id)
                    .values_list("permiso_id", flat=True)
                )

        permission_rows = []
        for permiso in permisos:
            estado = "heredar"
            if permiso.pk in direct_by_perm:
                estado = "permitir" if direct_by_perm[permiso.pk] else "bloquear"
            permission_rows.append({
                "permiso": permiso,
                "estado": estado,
                "role_has": permiso.pk in role_perm_ids,
            })

        return {
            "usuarios": usuarios,
            "selected_user": selected_user,
            "permission_rows": permission_rows,
            "catalog_count": len(permission_catalog()),
        }

    def get(self, request):
        selected_user = self._selected_user(request)
        if (
            selected_user is not None
            and not _can_manage_user_permissions(request.user, selected_user)
        ):
            return HttpResponseForbidden(
                "Solo un Web Master puede modificar los permisos de este usuario."
            )
        return render(
            request,
            self.template_name,
            self._context(request, selected_user),
        )

    @transaction.atomic
    def post(self, request):
        selected_user = self._selected_user(request)
        if not selected_user:
            messages.error(request, "Seleccione un usuario valido.")
            return render(request, self.template_name, self._context(request), status=400)
        if not _can_manage_user_permissions(request.user, selected_user):
            return HttpResponseForbidden(
                "Solo un Web Master puede modificar los permisos de este usuario."
            )

        permisos = assignable_permissions_queryset().only("pk")
        valid_id_values = {permiso.pk for permiso in permisos}
        valid_ids = {str(permission_id) for permission_id in valid_id_values}
        UsuarioPermiso.objects.filter(
            usuario=selected_user,
            permiso_id__in=valid_id_values,
        ).delete()

        nuevos = []
        for key, value in request.POST.items():
            if not key.startswith("permiso_"):
                continue
            permiso_id = key.split("_", 1)[1]
            if permiso_id not in valid_ids or value not in {"permitir", "bloquear"}:
                continue
            nuevos.append(UsuarioPermiso(
                usuario=selected_user,
                permiso_id=int(permiso_id),
                permitido=value == "permitir",
            ))

        if nuevos:
            UsuarioPermiso.objects.bulk_create(nuevos, ignore_conflicts=True)

        clear_permission_cache(selected_user)
        messages.success(
            request,
            f"Permisos directos actualizados para {selected_user.nombreusuario}.",
        )
        return redirect(f"{reverse('usuarios_permisos')}?usuario={selected_user.pk}")

PAGE_SIZE = 20


class VentasDiariasStatsView(LoginRequiredMixin, View):
    """
    Devuelve {num_ventas, total_vendido} para (sucursal, puntopago, fecha) y modo.

    + Ahora soporta filtro por intervalo cerrado de horas:
      - hora_desde (HH:MM o HH:MM:SS)
      - hora_hasta (HH:MM o HH:MM:SS)
      Incluye endpoints: >= y <=
    """

    def _resolve_canonical(self, modo_upper: str):
        code = normalize_payment_method_code(modo_upper)
        return code if code in all_payment_method_codes() else None

    def _pick_field(self, model, candidates):
        for name in candidates:
            try:
                model._meta.get_field(name)
                return name
            except FieldDoesNotExist:
                continue
        return None

    def _parse_time(self, s: str):
        """
        Acepta:
          - '07:00'
          - '07:00:00'
        """
        s = (s or "").strip()
        if not s:
            return None
        try:
            # time.fromisoformat soporta HH:MM[:SS[.ffffff]]
            return time.fromisoformat(s)
        except ValueError:
            return None

    def get(self, request):
        sid  = request.GET.get("sucursal_id")
        pid  = request.GET.get("puntopago_id")          # numérico o "ALL"
        f    = request.GET.get("fecha")                  # fecha desde
        f_to = request.GET.get("fecha_hasta")            # ✅ nuevo: opcional, define rango
        modo = (request.GET.get("modo") or "TOTAL").upper().strip()

        # nuevas horas
        h_desde = request.GET.get("hora_desde")  # HH:MM o HH:MM:SS
        h_hasta = request.GET.get("hora_hasta")

        if not (sid and pid and f):
            return JsonResponse({"success": False, "error": "Parámetros incompletos."}, status=400)

        suc = get_object_or_404(Sucursal, pk=sid)

        # ✅ Punto de pago: 'ALL' suma todos los puntos de la sucursal
        is_all_pp = (str(pid).strip().upper() == "ALL")
        pp = None
        if not is_all_pp:
            pp = get_object_or_404(PuntosPago, pk=pid, sucursalid=suc)

        # fecha desde yyyy-mm-dd
        try:
            fecha_desde = datetime.fromisoformat(f).date()
        except Exception:
            return JsonResponse({"success": False, "error": "Fecha inválida."}, status=400)

        # ✅ fecha hasta (opcional). Si no llega, equivale a la misma fecha (un solo día).
        fecha_hasta = fecha_desde
        if f_to:
            try:
                fecha_hasta = datetime.fromisoformat(f_to).date()
            except Exception:
                return JsonResponse({"success": False, "error": "Fecha hasta inválida."}, status=400)
            if fecha_hasta < fecha_desde:
                return JsonResponse({"success": False, "error": "fecha_hasta no puede ser menor que fecha."}, status=400)
            # Cota dura para evitar consultas demasiado amplias.
            if (fecha_hasta - fecha_desde).days > 366:
                return JsonResponse({"success": False, "error": "Rango de fechas demasiado amplio (máx. 366 días)."}, status=400)

        # Base: ventas de la sucursal (y, si aplica, del punto de pago)
        ventas_qs = Venta.objects.filter(sucursalid=suc)
        if pp is not None:
            ventas_qs = ventas_qs.filter(puntopagoid=pp)

        # Filtro por fecha (un día o rango cerrado)
        if fecha_desde == fecha_hasta:
            ventas_qs = ventas_qs.filter(fecha=fecha_desde)
        else:
            ventas_qs = ventas_qs.filter(fecha__range=(fecha_desde, fecha_hasta))

        # --------- aplicar intervalo de horas (CERRADO, por día) ----------
        t_from = self._parse_time(h_desde)
        t_to   = self._parse_time(h_hasta)

        # Si el usuario pone solo una:
        # - solo desde => hasta fin del día
        # - solo hasta => desde inicio del día
        if t_from and not t_to:
            t_to = time(23, 59, 59)
        if t_to and not t_from:
            t_from = time(0, 0, 0)

        if t_from and t_to:
            # 1) Si existe DateTimeField en Venta (recomendado)
            dt_field = self._pick_field(Venta, [
                "fechahora", "fecha_hora", "created_at", "fecha_creacion", "fecha_registro"
            ])

            # 2) Si no existe DateTimeField, buscamos TimeField
            tm_field = self._pick_field(Venta, [
                "hora", "hora_venta", "hora_registro"
            ])

            if dt_field:
                if fecha_desde == fecha_hasta:
                    # Un solo día: usamos rango de DateTime aware (comportamiento anterior)
                    tz = timezone.get_current_timezone()
                    dt_from = timezone.make_aware(datetime.combine(fecha_desde, t_from), tz)
                    dt_to   = timezone.make_aware(datetime.combine(fecha_desde, t_to), tz)
                    ventas_qs = ventas_qs.filter(**{
                        f"{dt_field}__gte": dt_from,
                        f"{dt_field}__lte": dt_to,
                    })
                else:
                    # Rango: el filtro por hora aplica a cada día del rango.
                    ventas_qs = ventas_qs.filter(**{
                        f"{dt_field}__time__gte": t_from,
                        f"{dt_field}__time__lte": t_to,
                    })

            elif tm_field:
                ventas_qs = ventas_qs.filter(**{
                    f"{tm_field}__gte": t_from,
                    f"{tm_field}__lte": t_to,
                })

            else:
                return JsonResponse({
                    "success": False,
                    "error": "Tu modelo Venta no tiene campo de hora/fecha-hora para filtrar (DateTimeField o TimeField)."
                }, status=400)
        # --------------------------------------------------------

        # TOTAL: cuenta ventas y suma total de ventas
        if modo == "TOTAL":
            agg = ventas_qs.aggregate(num=Count("ventaid"), total=Sum("total"))
            return JsonResponse({
                "success": True,
                "num_ventas": int(agg["num"] or 0),
                "total_vendido": float(agg["total"] or 0),
            })

        # Por método: usar venta_pagos (incluye mixtas)
        canon = self._resolve_canonical(modo)
        if not canon:
            return JsonResponse({"success": False, "error": "Modo de pago inválido."}, status=400)

        pagos_qs = (
            PagoVenta.objects
            .filter(ventaid__in=ventas_qs)
            .annotate(_mp=Lower(Trim(F("medio_pago"))))
            .filter(_mp=canon)
        )

        num_ventas = pagos_qs.values("ventaid_id").distinct().count()
        total_vendido = pagos_qs.aggregate(total=Sum("monto"))["total"] or Decimal("0")

        # Compatibilidad con ventas históricas anteriores al libro de
        # PagoVenta: si no tienen filas auxiliares, Venta conserva el método.
        payment_rows_for_sale = PagoVenta.objects.filter(
            ventaid_id=OuterRef("ventaid")
        )
        legacy_qs = (
            ventas_qs
            .annotate(has_payment_rows=Exists(payment_rows_for_sale))
            .filter(has_payment_rows=False, mediopago__iexact=canon)
        )
        num_ventas += legacy_qs.count()
        total_vendido += (
            legacy_qs.aggregate(total=Sum("total"))["total"]
            or Decimal("0")
        )

        return JsonResponse({
            "success": True,
            "num_ventas": int(num_ventas),
            "total_vendido": float(total_vendido),
        })


class VentasDiariasView(LoginRequiredMixin, View):
    template_name = "ventas_diarias.html"



    template_name = "ventas_diarias.html"

    def get(self, request):
        hoy = timezone.localdate()  # date
        return render(request, self.template_name, {
            "fecha_hoy": _iso_co(hoy),
            "payment_methods": payment_method_options(active_only=False),
        })


NEQUI_NOTIFICATION_LIMIT = 80

NEQUI_INCOMING_MARKERS = (
    "te envio",
    "te enviaron",
    "te llego plata",
    "te llego dinero",
    "te pagaron",
    "te consignaron",
    "te transfirieron",
    "te depositaron",
    "pago recibido",
    "plata recibida",
    "dinero recibido",
    "transferencia recibida",
    "recibiste plata",
    "recibiste dinero",
    "recibiste un pago",
    "recibiste una transferencia",
)

NEQUI_OUTGOING_MARKERS = (
    "enviaste",
    "transferiste",
    "pagaste",
    "hiciste un pago",
    "pago exitoso",
    "envio exitoso",
    "envio de plata exitoso",
    "tu plata llego con exito",
    "compra exitosa",
    "compra rechazada",
    "fondos insuficientes",
    "sacaste",
    "retiraste",
    "retiro en cajero",
    "nequi destino",
    "recarga pse",
    "de vuelta",
    "devolucion",
    "devuelto",
    "devuelta",
    "reversa",
    "reverso",
    "revertido",
    "revertida",
)


def _nequi_field(payload, *names):
    for name in names:
        value = payload.get(name)
        if value not in (None, ""):
            return str(value).strip()
    return ""


def _nequi_plain_text(value):
    value = str(value or "")
    return unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii").lower()


def _normalize_money_value(raw_value):
    raw_value = (raw_value or "").strip()
    raw_value = re.sub(r"[^\d,.]", "", raw_value)
    if not raw_value:
        return None

    last_comma = raw_value.rfind(",")
    last_dot = raw_value.rfind(".")
    last_sep = max(last_comma, last_dot)
    if last_sep > -1:
        decimals = len(raw_value) - last_sep - 1
        sep = raw_value[last_sep]
        if decimals == 2 and raw_value.count(sep) == 1:
            whole = re.sub(r"[^\d]", "", raw_value[:last_sep]) or "0"
            cents = re.sub(r"[^\d]", "", raw_value[last_sep + 1:])
            return Decimal(f"{whole}.{cents}").quantize(Decimal("0.01"))

    digits = re.sub(r"[^\d]", "", raw_value)
    if not digits:
        return None
    return Decimal(digits).quantize(Decimal("0.01"))


def _parse_nequi_amount(text):
    text = text or ""
    search_text = _nequi_plain_text(text)
    patterns = [
        r"(?:\$|cop\s*)\s*([0-9][0-9.,]*)",
        r"(?:recibiste|enviaron|envio|depositaron|pagaron|pago|por)\s+(?:de\s+)?([0-9][0-9.,]*)",
        r"([0-9]{1,3}(?:[.,][0-9]{3})+(?:[.,][0-9]{2})?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, search_text, flags=re.IGNORECASE)
        if not match:
            continue
        try:
            amount = _normalize_money_value(match.group(1))
        except (InvalidOperation, ValueError):
            amount = None
        if amount is not None:
            return amount
    return None


def _parse_nequi_sender(text):
    text = text or ""
    direct = re.search(r"^\s*(.+?)\s+te\s+envi[oó]\b", text, flags=re.IGNORECASE)
    if direct:
        sender = re.sub(r"\s+", " ", direct.group(1)).strip()
        return sender[:160]

    match = re.search(r"(?:\bde|\bdesde)\s+([^,.\n]{3,100})", text, flags=re.IGNORECASE)
    if not match:
        return ""
    sender = re.sub(r"\s+", " ", match.group(1)).strip()
    return sender[:160]


def _parse_nequi_sender_plain(text):
    text = text or ""
    plain_text = _nequi_plain_text(text)
    direct = re.search(r"^\s*(.+?)\s+te\s+envio\b", plain_text, flags=re.IGNORECASE)
    if direct:
        sender = re.sub(r"\s+", " ", text[: direct.end(1)]).strip()
        return sender[:160]

    match = re.search(r"(?:\bde|\bdesde)\s+([^,.\n]{3,100})", plain_text, flags=re.IGNORECASE)
    if not match:
        return ""
    sender = re.sub(r"\s+", " ", text[match.start(1): match.end(1)]).strip()
    return sender[:160]


def _parse_nequi_reference(text):
    text = text or ""
    match = re.search(
        r"(?:referencia|ref\.?|codigo|transaccion)\s*[:#-]?\s*([A-Za-z0-9-]{4,80})",
        text,
        flags=re.IGNORECASE,
    )
    return match.group(1)[:120] if match else ""


def _parse_nequi_received_at(payload):
    raw_value = _nequi_field(payload, "received_at", "fecha", "timestamp", "notification_time", "time")
    if raw_value:
        parsed = parse_datetime(raw_value)
        if parsed:
            if timezone.is_naive(parsed):
                parsed = timezone.make_aware(parsed, CO_TZ)
            return parsed
        parsed_date = parse_date(raw_value)
        if parsed_date:
            return timezone.make_aware(datetime.combine(parsed_date, time.min), CO_TZ)
    return timezone.now()


def _make_nequi_fingerprint(payload, title, text, package, received_at):
    explicit_id = _nequi_field(payload, "id", "notification_id", "event_id", "macro_id")
    raw_time = _nequi_field(payload, "received_at", "fecha", "timestamp", "notification_time", "time")
    unique_part = explicit_id or raw_time
    if not unique_part:
        unique_part = received_at.isoformat(timespec="microseconds")
    base = f"{package}|{title}|{text}|{unique_part}"
    return hashlib.sha256(base.encode("utf-8", errors="ignore")).hexdigest()


def _looks_like_nequi_payment(title, text, amount):
    try:
        parsed_amount = Decimal(amount)
    except (InvalidOperation, TypeError, ValueError):
        return False
    if parsed_amount <= 0:
        return False

    plain_text = _nequi_plain_text(f"{title} {text}")

    def contains_marker(marker):
        phrase = re.escape(marker).replace(r"\ ", r"\s+")
        return re.search(rf"(?<!\w){phrase}(?!\w)", plain_text) is not None

    if any(contains_marker(marker) for marker in NEQUI_OUTGOING_MARKERS):
        return False
    return any(contains_marker(marker) for marker in NEQUI_INCOMING_MARKERS)


def _nequi_item_json(item):
    recibido = _as_co(item.recibido_en)
    return {
        "id": item.notificacionid,
        "titulo": item.titulo,
        "texto": item.texto,
        "app": item.app,
        "paquete": item.paquete,
        "monto": str(item.monto) if item.monto is not None else "",
        "remitente": item.remitente,
        "referencia": item.referencia,
        "fecha": recibido.strftime("%Y-%m-%d"),
        "hora": recibido.strftime("%I:%M %p").lower(),
        "iso": recibido.isoformat(),
        "venta_id": item.venta_id,
        "usada": bool(item.venta_id),
    }


def _nequi_sender_names(sender):
    parts = [p for p in re.split(r"\s+", str(sender or "").strip()) if p]
    return {
        "nombre": parts[0] if len(parts) >= 1 else "",
        "segundo_nombre": parts[1] if len(parts) >= 2 else "",
    }


def _nequi_sale_item_json(item):
    data = _nequi_item_json(item)
    names = _nequi_sender_names(item.remitente)
    data.update({
        "nombre": names["nombre"],
        "segundo_nombre": names["segundo_nombre"],
        "monto_num": float(item.monto or 0),
        "monto_label": f"$ {int(item.monto or 0):,}".replace(",", "."),
    })
    return data


def _nequi_summary():
    today = timezone.localdate()
    today_qs = NotificacionNequi.objects.filter(
        es_ingreso=True,
        recibido_en__date=today,
    )
    total = today_qs.aggregate(total=Sum("monto"))["total"] or Decimal("0")
    last_item = (
        NotificacionNequi.objects
        .filter(es_ingreso=True)
        .order_by("-recibido_en", "-notificacionid")
        .first()
    )
    return {
        "hoy_total": str(total.quantize(Decimal("0.01"))),
        "hoy_count": today_qs.count(),
        "ultima_hora": _as_co(last_item.recibido_en).strftime("%I:%M %p").lower() if last_item else "",
        "ultima_monto": str(last_item.monto) if last_item and last_item.monto is not None else "",
    }


def _nequi_api_disabled_response():
    response = JsonResponse({
        "success": False,
        "error": (
            "El API de Nequi está desactivado en la configuración del sistema."
        ),
        "feature_disabled": NEQUI_API_FEATURE,
    }, status=409)
    response["Cache-Control"] = "no-store, max-age=0"
    response["Pragma"] = "no-cache"
    return response


class NequiNotificacionesView(LoginRequiredMixin, TemplateView):
    template_name = "nequi_notificaciones.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        items = (
            NotificacionNequi.objects
            .filter(es_ingreso=True)
            .order_by("-recibido_en", "-notificacionid")[:NEQUI_NOTIFICATION_LIMIT]
        )
        context["notificaciones"] = items
        context["resumen_nequi"] = _nequi_summary()
        context["can_delete_nequi_notifications"] = user_can_access_url_name(
            self.request.user,
            "nequi_notificacion_eliminar",
        )
        return context


class NequiNotificacionesDataView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        items = (
            NotificacionNequi.objects
            .filter(es_ingreso=True)
            .order_by("-recibido_en", "-notificacionid")[:NEQUI_NOTIFICATION_LIMIT]
        )
        return JsonResponse({
            "success": True,
            "summary": _nequi_summary(),
            "items": [_nequi_item_json(item) for item in items],
        })


class NequiNotificacionEliminarView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, notificacion_id, *args, **kwargs):
        item = get_object_or_404(NotificacionNequi, pk=notificacion_id)
        if item.venta_id:
            return JsonResponse({
                "success": False,
                "error": "Esta notificacion ya fue usada en una venta y no se puede eliminar desde aqui.",
            }, status=409)

        item.delete()
        return JsonResponse({
            "success": True,
            "summary": _nequi_summary(),
        })


class NequiNotificacionesEliminarSeleccionadasView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        ids = []
        content_type = (request.headers.get("Content-Type") or "").lower()
        if "application/json" in content_type:
            try:
                payload = json.loads(request.body.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                payload = {}
            raw_ids = payload.get("ids", [])
        else:
            raw_ids = request.POST.getlist("ids[]") or request.POST.getlist("ids") or []

        for value in raw_ids:
            try:
                parsed = int(value)
            except (TypeError, ValueError):
                continue
            if parsed > 0:
                ids.append(parsed)

        ids = list(dict.fromkeys(ids))
        if not ids:
            return JsonResponse({
                "success": False,
                "error": "No seleccionaste notificaciones para eliminar.",
            }, status=400)

        qs = NotificacionNequi.objects.filter(pk__in=ids)
        protected_count = qs.filter(venta__isnull=False).count()
        deleted_count, _ = qs.filter(venta__isnull=True).delete()

        return JsonResponse({
            "success": True,
            "deleted": deleted_count,
            "protected": protected_count,
            "summary": _nequi_summary(),
        })


class NequiNotificacionesDisponiblesView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        if not is_feature_enabled(NEQUI_API_FEATURE):
            return _nequi_api_disabled_response()
        available = NotificacionNequi.objects.filter(
            es_ingreso=True,
            venta__isnull=True,
            monto__isnull=False,
            monto__gt=0,
        )
        items = list(available.order_by("-recibido_en", "-notificacionid")[:120])
        # Mantener el seleccionado aunque nuevas notificaciones lo desplacen
        # fuera de la ventana de 120; no reservarlo ni vincularlo en este GET.
        selected_id = (request.GET.get("selected_id") or "").strip()
        if re.fullmatch(r"[1-9][0-9]{0,18}", selected_id) and int(selected_id) <= 9223372036854775807:
            if not any(str(item.pk) == selected_id for item in items):
                selected = available.filter(pk=int(selected_id)).first()
                if selected is not None:
                    items.append(selected)
        response = JsonResponse({
            "success": True,
            "items": [_nequi_sale_item_json(item) for item in items],
        })
        response["Cache-Control"] = "no-store, max-age=0"
        response["Pragma"] = "no-cache"
        response["Expires"] = "0"
        return response


@method_decorator(csrf_exempt, name="dispatch")
class NequiNotificationWebhookView(View):
    http_method_names = ["post"]

    def _payload(self, request):
        payload = request.GET.dict()
        content_type = (request.headers.get("Content-Type") or "").lower()
        if "application/json" in content_type:
            try:
                data = json.loads(request.body.decode("utf-8") or "{}")
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSON invalido: {exc}") from exc
            if not isinstance(data, dict):
                raise ValueError("El cuerpo JSON debe ser un objeto.")
            payload.update(data)
            return payload
        form_data = request.POST.dict()
        if form_data:
            payload.update(form_data)
            return payload

        raw_body = (request.body or b"").decode("utf-8", errors="ignore").strip()
        if raw_body:
            if raw_body.startswith("{"):
                try:
                    data = json.loads(raw_body)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"JSON invalido: {exc}") from exc
                if not isinstance(data, dict):
                    raise ValueError("El cuerpo JSON debe ser un objeto.")
                payload.update(data)
            elif "=" in raw_body:
                payload.update(dict(parse_qsl(raw_body, keep_blank_values=True)))
            else:
                payload["raw_text"] = raw_body
        return payload

    def _request_token(self, request, payload):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.lower().startswith("bearer "):
            return auth_header.split(" ", 1)[1].strip()
        return (
            request.headers.get("X-Macrodroid-Token")
            or request.headers.get("X-MacroDroid-Token")
            or request.GET.get("token")
            or payload.get("token")
            or ""
        )

    def post(self, request, *args, **kwargs):
        configured_token = getattr(settings, "MACRODROID_NEQUI_TOKEN", "")
        if not configured_token:
            return JsonResponse({
                "success": False,
                "error": "MACRODROID_NEQUI_TOKEN no esta configurado en el servidor.",
            }, status=503)

        try:
            payload = self._payload(request)
        except ValueError as exc:
            return JsonResponse({"success": False, "error": str(exc)}, status=400)

        request_token = str(self._request_token(request, payload)).strip()
        if not hmac.compare_digest(request_token, configured_token):
            return JsonResponse({"success": False, "error": "Token invalido."}, status=403)
        if not is_feature_enabled(NEQUI_API_FEATURE, fresh=True):
            return _nequi_api_disabled_response()

        title = _nequi_field(
            payload,
            "title", "titulo", "notification_title", "not_title", "subject",
        )
        text = _nequi_field(
            payload,
            "text", "texto", "body", "message", "notification_text", "not_text",
            "notification_body", "notification_message", "big_text", "not_big_text",
            "not_text_lines", "ticker", "not_ticker", "content", "raw_text",
        )
        app_name = _nequi_field(
            payload,
            "app", "application", "application_name", "notification_app_name",
            "notification_app", "app_name", "not_app_name", "not_application_name",
        )
        package = _nequi_field(
            payload,
            "package", "package_name", "notification_package", "notification_package_name",
            "app_package", "not_package", "not_package_name",
        )

        if not text and not title:
            return JsonResponse({
                "success": False,
                "error": "La notificacion llego sin titulo ni texto.",
            }, status=400)

        source = _nequi_plain_text(f"{app_name} {package}").strip()
        if source and "nequi" not in source:
            return JsonResponse({
                "success": True,
                "ignored": True,
                "reason": "La notificacion no proviene de Nequi.",
            }, status=202)

        amount = _parse_nequi_amount(f"{title} {text}")
        if not _looks_like_nequi_payment(title, text, amount):
            return JsonResponse({
                "success": True,
                "ignored": True,
                "reason": (
                    "La notificacion no corresponde a dinero recibido "
                    "por Nequi."
                ),
            }, status=202)

        received_at = _parse_nequi_received_at(payload)
        sender = _nequi_field(payload, "sender", "remitente") or _parse_nequi_sender_plain(text)
        reference = _nequi_field(payload, "reference", "referencia") or _parse_nequi_reference(text)
        fingerprint = _make_nequi_fingerprint(payload, title, text, package, received_at)
        safe_payload = {key: value for key, value in payload.items() if key.lower() != "token"}

        with transaction.atomic():
            if not locked_feature_enabled(NEQUI_API_FEATURE):
                return _nequi_api_disabled_response()
            notification, created = NotificacionNequi.objects.get_or_create(
                fingerprint=fingerprint,
                defaults={
                    "titulo": title[:180],
                    "texto": text or title,
                    "app": app_name[:120],
                    "paquete": package[:160],
                    "monto": amount,
                    "es_ingreso": True,
                    "remitente": sender[:160],
                    "referencia": reference[:120],
                    "recibido_en": received_at,
                    "raw_payload": safe_payload,
                },
            )

        return JsonResponse({
            "success": True,
            "created": created,
            "item": _nequi_item_json(notification),
        }, status=201 if created else 200)




def _telegram_tables_ready():
    required = {
        "telegram_actualizaciones",
        "telegram_usuarios",
        "telegram_codigos_vinculacion",
        "telegram_acciones_pendientes",
        "telegram_auditoria",
    }
    try:
        return required.issubset(set(connection.introspection.table_names()))
    except DatabaseError:
        return False


@method_decorator(csrf_exempt, name="dispatch")
class TelegramWebhookView(View):
    """Entrada pública mínima: valida el secreto y encola sin llamar a la IA."""

    http_method_names = ["post", "options"]

    def post(self, request, *args, **kwargs):
        if not is_feature_enabled(TELEGRAM_BOT_FEATURE, fresh=True):
            return JsonResponse({"ok": True, "ignored": "feature_disabled"})

        expected = str(getattr(settings, "TELEGRAM_WEBHOOK_SECRET", "") or "")
        received = str(request.headers.get("X-Telegram-Bot-Api-Secret-Token") or "")
        if not expected:
            return JsonResponse(
                {"ok": False, "error": "webhook_not_configured"},
                status=503,
            )
        if not hmac.compare_digest(received, expected):
            return JsonResponse({"ok": False, "error": "forbidden"}, status=403)

        try:
            content_length = int(request.META.get("CONTENT_LENGTH") or 0)
        except (TypeError, ValueError):
            content_length = 0
        if content_length > 262144:
            return JsonResponse({"ok": False, "error": "payload_too_large"}, status=413)
        try:
            from django.core.exceptions import RequestDataTooBig
            raw_body = request.body
            if len(raw_body) > 262144:
                return JsonResponse({"ok": False, "error": "payload_too_large"}, status=413)
            payload = json.loads(raw_body.decode("utf-8"))
            normalized = normalize_webhook_update(payload)
        except (RecursionError, RequestDataTooBig):
            return JsonResponse({"ok": False, "error": "payload_too_large"}, status=413)
        except (UnicodeDecodeError, json.JSONDecodeError, TelegramBotError) as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=400)
        if not _telegram_tables_ready():
            return JsonResponse(
                {"ok": False, "error": "migration_0036_required"},
                status=503,
            )
        try:
            _update, created = TelegramActualizacion.objects.get_or_create(
                update_id=normalized.pop("update_id"),
                defaults=normalized,
            )
        except DatabaseError as exc:
            logger.error("Telegram cola=no_disponible clase=%s", type(exc).__name__)
            return JsonResponse({"ok": False, "error": "queue_unavailable"}, status=503)
        return JsonResponse({"ok": True, "created": created}, status=202 if created else 200)


@method_decorator(never_cache, name="dispatch")
@method_decorator(sensitive_post_parameters("password_web_master"), name="dispatch")
class ConfiguracionTelegramBotView(LoginRequiredMixin, View):
    template_name = "configuracion_telegram_bot.html"

    def dispatch(self, request, *args, **kwargs):
        if (
            getattr(request.user, "is_authenticated", False)
            and not is_web_master_role(request.user)
        ):
            return HttpResponseForbidden(
                "Solo el rol Web Master puede administrar el bot de Telegram."
            )
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _no_store(response):
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response["Pragma"] = "no-cache"
        return response

    def _context(self, *, error="", generated_code="", generated_for=None, expires=None):
        ready = _telegram_tables_ready()
        profiles = []
        recent_updates = []
        recent_audit = []
        pending_count = 0
        error_count = 0
        if ready:
            profiles = list(
                TelegramUsuario.objects
                .select_related("usuario", "usuario__rolid")
                .order_by("usuario__nombreusuario")
            )
            recent_updates = list(TelegramActualizacion.objects.order_by("-recibido_en")[:20])
            recent_audit = list(
                TelegramAuditoria.objects
                .select_related("usuario")
                .order_by("-creado_en")[:20]
            )
            pending_count = TelegramActualizacion.objects.filter(estado="PENDIENTE").count()
            error_count = TelegramActualizacion.objects.filter(estado="ERROR").count()
        webhook_url = str(getattr(settings, "TELEGRAM_WEBHOOK_URL", "") or "").strip()
        if not webhook_url:
            webhook_url = self.request.build_absolute_uri(reverse("telegram_webhook"))
            if not settings.DEBUG and webhook_url.startswith("http://"):
                webhook_url = "https://" + webhook_url[len("http://"):]
        return {
            "integration": telegram_integration_status(),
            "migration_ready": ready,
            "users": Usuario.objects.filter(is_active=True).order_by("nombreusuario"),
            "profiles": profiles,
            "recent_updates": recent_updates,
            "recent_audit": recent_audit,
            "pending_count": pending_count,
            "error_count": error_count,
            "webhook_url": webhook_url,
            "generated_code": generated_code,
            "generated_for": generated_for,
            "generated_expires": expires,
            "error": error or ("Debes aplicar la migración 0036." if not ready else ""),
        }

    def _render(self, request, *, status=200, **kwargs):
        response = render(request, self.template_name, self._context(**kwargs), status=status)
        return self._no_store(response)

    def get(self, request, *args, **kwargs):
        return self._render(request)

    def post(self, request, *args, **kwargs):
        if not _telegram_tables_ready():
            return self._render(request, error="Debes aplicar la migración 0036.", status=503)
        if not request.user.check_password(request.POST.get("password_web_master") or ""):
            return self._render(
                request,
                error="La contraseña del Web Master no es correcta.",
                status=400,
            )
        action = str(request.POST.get("action") or "").strip()
        try:
            if action == "generate_code":
                raw_user_id = str(request.POST.get("user_id") or "").strip()
                if not raw_user_id.isdigit():
                    raise TelegramBotError("Selecciona un usuario válido.")
                target = Usuario.objects.filter(pk=int(raw_user_id), is_active=True).first()
                if target is None:
                    raise TelegramBotError("El usuario no existe o está inactivo.")
                code, expires = generate_link_code(user=target, created_by=request.user)
                return self._render(
                    request,
                    generated_code=code,
                    generated_for=target,
                    expires=expires,
                )
            if action in {"deactivate", "reactivate"}:
                raw_profile_id = str(request.POST.get("profile_id") or "").strip()
                if not raw_profile_id.isdigit():
                    raise TelegramBotError("El vínculo indicado no es válido.")
                profile = TelegramUsuario.objects.filter(pk=int(raw_profile_id)).first()
                if profile is None:
                    raise TelegramBotError("El vínculo ya no existe.")
                profile.activo = action == "reactivate"
                profile.save(update_fields=["activo"])
                messages.success(
                    request,
                    "Vínculo activado correctamente." if profile.activo else "Vínculo desactivado correctamente.",
                )
            elif action == "configure_webhook":
                if not is_feature_enabled(TELEGRAM_BOT_FEATURE, fresh=True):
                    raise TelegramBotError(
                        "Primero activa el Bot inteligente de Telegram en Funcionalidades del sistema."
                    )
                webhook_url = self._context()["webhook_url"]
                if not webhook_url.startswith("https://"):
                    raise TelegramBotError("Telegram exige una URL pública HTTPS para el webhook.")
                TelegramApiClient().configure_webhook(webhook_url)
                messages.success(request, "Webhook y comandos de Telegram configurados correctamente.")
            elif action == "remove_webhook":
                TelegramApiClient().remove_webhook()
                messages.success(request, "Webhook retirado de Telegram.")
            else:
                raise TelegramBotError("La acción solicitada no es válida.")
        except TelegramBotError as exc:
            return self._render(request, error=str(exc), status=400)
        return self._no_store(redirect("configuracion_telegram_bot"))


class RegistrarEgresoView(LoginRequiredMixin, View):
    """Registra pagos independientes de los turnos y cajas operativas."""

    template_name = "registrar_egreso.html"

    def _page_context(self, request, *, form=None):
        from .services.expense_editing import can_edit_expenses
        from .services.expense_tax import expense_tax_preview
        metodos = payment_method_options(active_only=True)
        ledger_ready = _egreso_ledger_ready()
        if form is None:
            form = RegistrarEgresoForm(
                payment_methods=metodos,
            )

        history = (
            list(
                Egreso.objects
                .select_related("concepto", "registrado_por")[:30]
            )
            if ledger_ready
            else []
        )
        method_labels = payment_method_label_map(
            include_codes=[item.medio_pago for item in history],
        )
        for item in history:
            item.medio_pago_label = payment_method_label(
                item.medio_pago,
                labels=method_labels,
            )
        today_total = Decimal("0.00")
        if ledger_ready:
            today_total = (
                Egreso.objects
                .filter(creado_en__date=timezone.localdate())
                .aggregate(total=Sum("monto"))["total"]
                or Decimal("0.00")
            )
        return {
            "form": form,
            "conceptos": (
                ConceptoEgreso.objects.order_by("nombre")
                if ledger_ready
                else ConceptoEgreso.objects.none()
            ),
            "payment_method_labels": {
                row["code"]: row["label"] for row in metodos
            },
            "migration_ready": ledger_ready,
            "history": history,
            "today_total": today_total,
            "expense_tax_rules": expense_tax_preview(metodos),
            "can_edit_expenses": can_edit_expenses(request.user),
        }

    def get(self, request, *args, **kwargs):
        context = self._page_context(request)
        if getattr(settings, "NOVA_INTEGRATED_JOURNAL_ENABLED", False):
            from local_pos.request_context import offline_request
            if offline_request():
                from local_pos.models import ReplicaState
                state = ReplicaState.objects.using("offline").get(node_id=settings.LOCAL_CONFIG["instance_id"])
                names = set(state.scope.get("offline_business", {}).get("concepts", []))
                names.update(ConceptoEgreso.objects.values_list("nombre", flat=True))
                context.update(conceptos=[{"nombre": name} for name in sorted(names)], can_edit_expenses=False)
        return render(request, self.template_name, context)

    @protect_business("expense")
    def post(self, request, *args, **kwargs):
        metodos = payment_method_options(active_only=True)
        form = RegistrarEgresoForm(
            request.POST,
            payment_methods=metodos,
        )
        if not form.is_valid():
            return render(
                request,
                self.template_name,
                self._page_context(request, form=form),
                status=400,
            )
        if not _egreso_ledger_ready():
            form.add_error(
                None,
                "Debes aplicar la migración 0034 antes de registrar pagos.",
            )
            return render(
                request,
                self.template_name,
                self._page_context(request, form=form),
                status=503,
            )

        concepto_nombre = form.cleaned_data["concepto"]
        monto = form.cleaned_data["monto"].quantize(Decimal("0.01"))
        metodo = normalize_payment_method_code(form.cleaned_data["medio_pago"])

        try:
            egreso = register_operational_expense(
                user=request.user,
                concept=concepto_nombre,
                amount=monto,
                payment_method=metodo,
                expected_tax=(form.cleaned_data["impuesto_esperado"] == "1") if form.cleaned_data.get("impuesto_esperado") else None,
            )
        except OperationalExpenseError as exc:
            form.add_error("medio_pago", str(exc))
            return render(
                request,
                self.template_name,
                self._page_context(request, form=form),
                status=400,
            )

        messages.success(
            request,
            (
                f"Pago #{egreso.pk} registrado: {egreso.concepto.nombre} por "
                f"${egreso.monto:,.2f} en total"
                + (f" (pago ${egreso.monto_base:,.2f} + 4 × 1.000 ${egreso.impuesto_4xmil:,.2f})." if egreso.aplica_4xmil else ".")
            ),
        )
        return redirect("registrar_egreso")


class MetricasNegocioView(LoginRequiredMixin, View):
    template_name = "metricas_negocio.html"

    def get(self, request, *args, **kwargs):
        today = timezone.localdate()
        return render(request, self.template_name, {
            "fecha_desde_default": (today - timedelta(days=30)).isoformat(),
            "fecha_hasta_default": today.isoformat(),
            "sucursales": Sucursal.objects.order_by("nombre"),
            "puntos_pago": PuntosPago.objects.select_related("sucursalid").order_by("sucursalid__nombre", "nombre"),
        })


class MetricasNegocioDataView(LoginRequiredMixin, View):
    MAX_RANGE_DAYS = 731

    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except Exception as exc:
            logger.exception("Error calculando metricas del negocio")
            return JsonResponse({
                "success": False,
                "error": f"No se pudieron calcular las metricas: {exc}",
            }, status=500)

    @staticmethod
    def _dec(value):
        try:
            return float(value or 0)
        except Exception:
            return 0.0

    @staticmethod
    def _int(value):
        try:
            return int(value or 0)
        except Exception:
            return 0

    @staticmethod
    def _pct(current, previous):
        current = Decimal(str(current or 0))
        previous = Decimal(str(previous or 0))
        if previous == 0:
            return None if current == 0 else 100.0
        return float(((current - previous) / previous * Decimal("100")).quantize(Decimal("0.01")))

    @staticmethod
    def _avg_decimal(value, divisor):
        if not divisor:
            return Decimal("0")
        return (Decimal(str(value or 0)) / Decimal(divisor)).quantize(Decimal("0.01"))

    @staticmethod
    def _parse_date_param(value, default):
        parsed = parse_date(value) if value else None
        return parsed or default

    def _filters(self, request):
        today = timezone.localdate()
        start = self._parse_date_param(request.GET.get("desde"), today - timedelta(days=30))
        end = self._parse_date_param(request.GET.get("hasta"), today)
        if end < start:
            start, end = end, start
        if (end - start).days > self.MAX_RANGE_DAYS:
            raise ValueError("El rango maximo permitido es de 731 dias.")

        sucursal_id = (request.GET.get("sucursal_id") or "").strip()
        puntopago_id = (request.GET.get("puntopago_id") or "").strip()
        if sucursal_id and not sucursal_id.isdigit():
            raise ValueError("Sucursal invalida.")
        if puntopago_id and puntopago_id.upper() != "ALL" and not puntopago_id.isdigit():
            raise ValueError("Punto de pago invalido.")

        return {
            "start": start,
            "end": end,
            "sucursal_id": int(sucursal_id) if sucursal_id else None,
            "puntopago_id": int(puntopago_id) if puntopago_id and puntopago_id.upper() != "ALL" else None,
        }

    @staticmethod
    def _sales_qs(start, end, sucursal_id=None, puntopago_id=None):
        qs = Venta.objects.filter(fecha__range=(start, end))
        if sucursal_id:
            qs = qs.filter(sucursalid_id=sucursal_id)
        if puntopago_id:
            qs = qs.filter(puntopagoid_id=puntopago_id)
        return qs

    def _period_summary(self, ventas_qs):
        agg = ventas_qs.aggregate(total=Sum("total"), ventas=Count("ventaid"))
        total = agg["total"] or Decimal("0")
        ventas = agg["ventas"] or 0
        promedio = (total / ventas).quantize(Decimal("0.01")) if ventas else Decimal("0")

        ventas_ids = ventas_qs.values("ventaid")
        detalle_qs = DetalleVenta.objects.filter(ventaid__in=ventas_ids, cantidad__gt=0)
        unidades = detalle_qs.aggregate(unidades=Sum("cantidad"))["unidades"] or 0

        pagos_qs = PagoVenta.objects.filter(ventaid__in=ventas_ids)
        efectivo = pagos_qs.filter(medio_pago__iexact="efectivo").aggregate(total=Sum("monto"))["total"] or Decimal("0")
        total_pagos = pagos_qs.aggregate(total=Sum("monto"))["total"] or Decimal("0")
        if total_pagos == 0 and total > 0:
            medio_rows = ventas_qs.values("mediopago").annotate(total=Sum("total"))
            efectivo = sum(
                (row["total"] or Decimal("0"))
                for row in medio_rows
                if (row["mediopago"] or "").strip().lower() == "efectivo"
            )
            total_pagos = total

        return {
            "total_sales": total,
            "sale_count": ventas,
            "avg_ticket": promedio,
            "units_sold": unidades,
            "cash_total": efectivo,
            "non_cash_total": max(total_pagos - efectivo, Decimal("0")),
            "active_customers": ventas_qs.exclude(clienteid__isnull=True).values("clienteid").distinct().count(),
        }

    def _inventory_summary(self, sucursal_id=None):
        qs = Inventario.objects.select_related("productoid", "sucursalid")
        if sucursal_id:
            qs = qs.filter(sucursalid_id=sucursal_id)

        value_expr = ExpressionWrapper(
            F("cantidad") * F("productoid__precio"),
            output_field=DecimalField(max_digits=18, decimal_places=2),
        )
        inv_value = qs.filter(cantidad__gt=0).aggregate(total=Sum(value_expr))["total"] or Decimal("0")
        low_qs = qs.filter(cantidad__lte=5).order_by("cantidad", "productoid__nombre")

        return {
            "inventory_value": inv_value,
            "low_stock_count": low_qs.count(),
            "negative_stock_count": qs.filter(cantidad__lt=0).count(),
            "low_stock": [
                {
                    "producto": item.productoid.nombre,
                    "sucursal": item.sucursalid.nombre,
                    "cantidad": item.cantidad,
                }
                for item in low_qs[:12]
            ],
        }

    def get(self, request, *args, **kwargs):
        try:
            filters = self._filters(request)
        except ValueError as exc:
            return JsonResponse({"success": False, "error": str(exc)}, status=400)

        start = filters["start"]
        end = filters["end"]
        sucursal_id = filters["sucursal_id"]
        puntopago_id = filters["puntopago_id"]

        ventas_qs = self._sales_qs(start, end, sucursal_id, puntopago_id)
        ventas_ids = ventas_qs.values("ventaid")
        summary_raw = self._period_summary(ventas_qs)

        period_days = (end - start).days + 1
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=period_days - 1)
        previous_raw = self._period_summary(self._sales_qs(prev_start, prev_end, sucursal_id, puntopago_id))
        inventory_raw = self._inventory_summary(sucursal_id)

        pedidos_qs = PedidoProveedor.objects.filter(fechapedido__range=(start, end))
        if sucursal_id:
            pedidos_qs = pedidos_qs.filter(sucursalid_id=sucursal_id)
        pedidos_agg = pedidos_qs.aggregate(total=Sum("costototal"), cantidad=Count("pedidoid"))

        cambios_qs = CambioDevolucion.objects.filter(fecha__range=(start, end))
        if sucursal_id:
            cambios_qs = cambios_qs.filter(Q(venta__sucursalid_id=sucursal_id) | Q(venta__isnull=True))
        if puntopago_id:
            cambios_qs = cambios_qs.filter(Q(venta__puntopagoid_id=puntopago_id) | Q(venta__isnull=True))

        egresos_qs = (
            Egreso.objects.filter(creado_en__date__range=(start, end))
            if _egreso_ledger_ready()
            else Egreso.objects.none()
        )

        line_total = _sale_line_revenue_expr()

        daily_map = {
            row["fecha"].isoformat(): row
            for row in ventas_qs.values("fecha").annotate(total=Sum("total"), ventas=Count("ventaid")).order_by("fecha")
        }
        daily = []
        weekday_occurrences = {day: 0 for day in range(1, 8)}
        month_day_occurrences = {day: 0 for day in range(1, 32)}
        cursor = start
        while cursor <= end:
            row = daily_map.get(cursor.isoformat(), {})
            daily.append({
                "label": cursor.isoformat(),
                "total": self._dec(row.get("total")),
                "ventas": self._int(row.get("ventas")),
            })
            weekday_occurrences[cursor.isoweekday()] += 1
            month_day_occurrences[cursor.day] += 1
            cursor += timedelta(days=1)

        hours_map = {
            self._int(row["hour"]): row
            for row in ventas_qs.annotate(hour=ExtractHour("hora"))
            .values("hour")
            .annotate(total=Sum("total"), ventas=Count("ventaid"))
            .order_by("hour")
        }
        by_hour = [
            {
                "label": f"{hour:02d}:00",
                "total": self._dec(hours_map.get(hour, {}).get("total")),
                "ventas": self._int(hours_map.get(hour, {}).get("ventas")),
            }
            for hour in range(24)
        ]

        weekday_labels = {
            1: "Lunes",
            2: "Martes",
            3: "Miercoles",
            4: "Jueves",
            5: "Viernes",
            6: "Sabado",
            7: "Domingo",
        }
        weekday_map = {
            self._int(row["weekday"]): row
            for row in ventas_qs.annotate(weekday=ExtractIsoWeekDay("fecha"))
            .values("weekday")
            .annotate(total=Sum("total"), ventas=Count("ventaid"))
            .order_by("weekday")
        }
        by_weekday = [
            {
                "day": day,
                "label": weekday_labels[day],
                "occurrences": weekday_occurrences.get(day, 0),
                "total": self._dec(weekday_map.get(day, {}).get("total")),
                "average_total": self._dec(self._avg_decimal(
                    weekday_map.get(day, {}).get("total"),
                    weekday_occurrences.get(day, 0),
                )),
                "ventas": self._int(weekday_map.get(day, {}).get("ventas")),
                "average_sales": self._dec(self._avg_decimal(
                    weekday_map.get(day, {}).get("ventas"),
                    weekday_occurrences.get(day, 0),
                )),
            }
            for day in range(1, 8)
        ]

        month_day_map = {
            self._int(row["month_day"]): row
            for row in ventas_qs.annotate(month_day=ExtractDay("fecha"))
            .values("month_day")
            .annotate(total=Sum("total"), ventas=Count("ventaid"))
            .order_by("month_day")
        }
        by_month_day = [
            {
                "day": day,
                "label": str(day),
                "occurrences": month_day_occurrences.get(day, 0),
                "total": self._dec(month_day_map.get(day, {}).get("total")),
                "average_total": self._dec(self._avg_decimal(
                    month_day_map.get(day, {}).get("total"),
                    month_day_occurrences.get(day, 0),
                )),
                "ventas": self._int(month_day_map.get(day, {}).get("ventas")),
                "average_sales": self._dec(self._avg_decimal(
                    month_day_map.get(day, {}).get("ventas"),
                    month_day_occurrences.get(day, 0),
                )),
            }
            for day in range(1, 32)
            if month_day_occurrences.get(day, 0) > 0
        ]

        def sales_by_payment_method(sales_queryset):
            sale_ids = sales_queryset.values("ventaid")
            payment_rows = list(
                PagoVenta.objects.filter(ventaid__in=sale_ids)
                .values("medio_pago")
                .annotate(total=Sum("monto"), cantidad=Count("id"))
                .order_by("-total")
            )
            legacy_sales = sales_queryset.annotate(
                has_payment_rows=Exists(
                    PagoVenta.objects.filter(ventaid_id=OuterRef("pk"))
                )
            ).filter(has_payment_rows=False)
            fallback_rows = list(
                legacy_sales.values("mediopago")
                .annotate(total=Sum("total"), cantidad=Count("ventaid"))
                .order_by("-total")
            )

            totals = {}
            counts = {}
            for row in payment_rows:
                code = normalize_payment_method_code(row["medio_pago"])
                totals[code] = (
                    totals.get(code, Decimal("0.00"))
                    + (row["total"] or Decimal("0.00"))
                )
                counts[code] = counts.get(code, 0) + int(row["cantidad"] or 0)
            for row in fallback_rows:
                code = normalize_payment_method_code(row["mediopago"])
                totals[code] = (
                    totals.get(code, Decimal("0.00"))
                    + (row["total"] or Decimal("0.00"))
                )
                counts[code] = counts.get(code, 0) + int(row["cantidad"] or 0)
            return totals, counts

        sales_by_method, sales_count_by_method = sales_by_payment_method(
            ventas_qs
        )
        global_sales_qs = self._sales_qs(start, end)
        balance_sales_by_method, _balance_sales_counts = (
            sales_by_payment_method(global_sales_qs)
        )

        expense_by_method = {
            normalize_payment_method_code(row["medio_pago"]): row["total"] or Decimal("0.00")
            for row in egresos_qs.values("medio_pago")
            .annotate(total=Sum("monto"))
        }
        movement_codes = (
            set(sales_by_method)
            | set(balance_sales_by_method)
            | set(expense_by_method)
        )
        metric_payment_labels = payment_method_label_map(
            include_codes=movement_codes,
        )
        ordered_codes = [
            row["code"]
            for row in payment_method_options(
                active_only=False,
                include_codes=movement_codes,
            )
            if row["code"] in movement_codes
        ]
        ordered_codes.extend(sorted(movement_codes - set(ordered_codes)))

        def metric_method_label(code):
            if code == "mixto":
                return "Mixto"
            return payment_method_label(code, labels=metric_payment_labels)

        payments = [
            {
                "code": code,
                "label": metric_method_label(code),
                "total": self._dec(sales_by_method.get(code)),
                "cantidad": self._int(sales_count_by_method.get(code)),
            }
            for code in ordered_codes
            if sales_by_method.get(code, Decimal("0.00")) != 0
        ]
        payment_balance = []
        for code in ordered_codes:
            ingresos = balance_sales_by_method.get(code, Decimal("0.00"))
            pagado = expense_by_method.get(code, Decimal("0.00"))
            payment_balance.append({
                "code": code,
                "label": metric_method_label(code),
                "sales": self._dec(ingresos),
                "expenses": self._dec(pagado),
                "remaining": self._dec(ingresos - pagado),
            })

        expense_detail = []
        for expense in egresos_qs.select_related(
            "concepto",
        ).order_by("-creado_en", "-egresoid")[:50]:
            expense_detail.append({
                "fecha": timezone.localtime(expense.creado_en).strftime("%d/%m/%Y %H:%M"),
                "concepto": expense.concepto.nombre,
                "medio": metric_method_label(
                    normalize_payment_method_code(expense.medio_pago)
                ),
                "usuario": expense.registrado_por_nombre,
                "monto": self._dec(expense.monto),
                "monto_base": self._dec(expense.monto_base),
                "impuesto_4xmil": self._dec(expense.impuesto_4xmil),
            })

        top_products = [
            {
                "producto": row["productoid__nombre"] or "Sin nombre",
                "cantidad": self._int(row["cantidad"]),
                "total": self._dec(row["total"]),
            }
            for row in DetalleVenta.objects.filter(ventaid__in=ventas_ids, cantidad__gt=0)
            .annotate(line_total=line_total)
            .values("productoid__nombre")
            .annotate(cantidad=Sum("cantidad"), total=Sum("line_total"))
            .order_by("-total", "-cantidad")[:12]
        ]

        categories = [
            {
                "label": row["productoid__categoria__nombre"] or "Sin categoria",
                "total": self._dec(row["total"]),
                "cantidad": self._int(row["cantidad"]),
            }
            for row in DetalleVenta.objects.filter(ventaid__in=ventas_ids, cantidad__gt=0)
            .annotate(line_total=line_total)
            .values("productoid__categoria__nombre")
            .annotate(cantidad=Sum("cantidad"), total=Sum("line_total"))
            .order_by("-total")[:10]
        ]

        cashiers = [
            {
                "nombre": f"{row['empleadoid__nombre'] or ''} {row['empleadoid__apellido'] or ''}".strip() or "Sin cajero",
                "ventas": self._int(row["ventas"]),
                "total": self._dec(row["total"]),
                "promedio": self._dec((row["total"] or Decimal("0")) / row["ventas"]) if row["ventas"] else 0,
            }
            for row in ventas_qs.values("empleadoid__nombre", "empleadoid__apellido")
            .annotate(total=Sum("total"), ventas=Count("ventaid"))
            .order_by("-total")[:10]
        ]

        pedidos_estado = [
            {
                "estado": row["estado"] or "Sin estado",
                "cantidad": self._int(row["cantidad"]),
                "total": self._dec(row["total"]),
            }
            for row in pedidos_qs.values("estado").annotate(cantidad=Count("pedidoid"), total=Sum("costototal")).order_by("-total")
        ]

        cambios_estado = [
            {
                "tipo": row["tipo"] or "Sin tipo",
                "estado": row["estado"] or "Sin estado",
                "cantidad": self._int(row["cantidad"]),
            }
            for row in cambios_qs.values("tipo", "estado").annotate(cantidad=Count("cambioid")).order_by("tipo", "estado")
        ]

        collected_total = sum(
            balance_sales_by_method.values(),
            Decimal("0.00"),
        )
        balance_sales_total = (
            global_sales_qs.aggregate(total=Sum("total"))["total"]
            or Decimal("0.00")
        )
        expenses_total = sum(expense_by_method.values(), Decimal("0.00"))
        remaining_total = balance_sales_total - expenses_total

        summary = {
            **{key: self._dec(value) if isinstance(value, Decimal) else value for key, value in summary_raw.items()},
            "inventory_value": self._dec(inventory_raw["inventory_value"]),
            "low_stock_count": inventory_raw["low_stock_count"],
            "negative_stock_count": inventory_raw["negative_stock_count"],
            "orders_total": self._dec(pedidos_agg["total"]),
            "orders_count": pedidos_agg["cantidad"] or 0,
            "returns_count": cambios_qs.count(),
            "collected_total": self._dec(collected_total),
            "balance_sales_total": self._dec(balance_sales_total),
            "expenses_total": self._dec(expenses_total),
            "expenses_tax_total": self._dec(egresos_qs.aggregate(total=Sum("impuesto_4xmil"))["total"]),
            "remaining_total": self._dec(remaining_total),
        }

        return JsonResponse({
            "success": True,
            "filters": {
                "desde": start.isoformat(),
                "hasta": end.isoformat(),
                "dias": period_days,
                "comparacion_desde": prev_start.isoformat(),
                "comparacion_hasta": prev_end.isoformat(),
            },
            "summary": summary,
            "comparison": {
                "total_sales_pct": self._pct(summary_raw["total_sales"], previous_raw["total_sales"]),
                "sale_count_pct": self._pct(summary_raw["sale_count"], previous_raw["sale_count"]),
                "avg_ticket_pct": self._pct(summary_raw["avg_ticket"], previous_raw["avg_ticket"]),
            },
            "charts": {
                "daily": daily,
                "by_hour": by_hour,
                "by_weekday": by_weekday,
                "by_month_day": by_month_day,
                "payments": payments,
                "top_products": top_products[:10],
                "categories": categories,
            },
            "tables": {
                "top_products": top_products,
                "cashiers": cashiers,
                "low_stock": inventory_raw["low_stock"],
                "by_weekday": by_weekday,
                "by_month_day": by_month_day,
                "orders": pedidos_estado,
                "returns": cambios_estado,
                "payment_balance": payment_balance,
                "expenses": expense_detail,
            },
        })


class SucursalParaVentasAutocomplete(LoginRequiredMixin, View):
    """Autocomplete de sucursales que tienen al menos un Punto de Pago."""
    PAGE = PAGE_SIZE

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        sub = PuntosPago.objects.filter(sucursalid=OuterRef("pk"))
        qs = (
            Sucursal.objects
            .annotate(has_pp=Exists(sub))
            .filter(has_pp=True)
            .order_by("nombre")
        )

        if term:
            qs = qs.filter(nombre__icontains=term)

        total = qs.count()
        start, end = (page - 1) * self.PAGE, page * self.PAGE
        data = [{"id": s.pk, "text": s.nombre} for s in qs[start:end]]
        return JsonResponse({"results": data, "has_more": end < total})

class PuntoPagoParaVentasAutocomplete(LoginRequiredMixin, View):
    """Autocomplete de puntos de pago filtrados por sucursal."""
    PAGE = PAGE_SIZE

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)
        sid = request.GET.get("sucursal_id")

        qs = PuntosPago.objects.all().order_by("nombre")
        if sid and str(sid).isdigit():
            qs = qs.filter(sucursalid_id=int(sid))
        if term:
            qs = qs.filter(nombre__icontains=term)

        total = qs.count()
        start, end = (page - 1) * self.PAGE, page * self.PAGE
        data = [{"id": p.pk, "text": p.nombre} for p in qs[start:end]]
        return JsonResponse({"results": data, "has_more": end < total})


class SucursalConPedidosPagadosAutocomplete(LoginRequiredMixin, View):
    """
    Sucursales que tengan al menos un pedido 'Recibido' con monto_pagado > 0.
    GET: term, page, [fecha]
    """
    PAGE = 25
    def get(self, request):
        term  = (request.GET.get("term") or "").strip()
        page  = int(request.GET.get("page") or 1)
        fecha = request.GET.get("fecha")
        fecha = parse_date(fecha) if fecha else None

        subq = PedidoProveedor.objects.filter(
            sucursalid_id=OuterRef("pk"),
            estado="Recibido",
        ).exclude(monto_pagado__isnull=True).exclude(monto_pagado=0)

        if fecha:
            subq = subq.filter(fecha_recibido=fecha)

        qs = (Sucursal.objects
              .annotate(tiene=Exists(subq))
              .filter(tiene=True)
              .order_by("nombre"))
        if term:
            qs = qs.filter(nombre__icontains=term)

        total = qs.count()
        start = (page-1)*self.PAGE
        end   = start + self.PAGE
        rows  = qs[start:end]
        data  = [{"id": s.pk, "text": s.nombre} for s in rows]
        return JsonResponse({"results": data, "has_more": end < total})

class PuntosPagoConPedidosPagadosAutocomplete(LoginRequiredMixin, View):
    """
    Puntos de pago con pedidos 'Recibido' y monto_pagado > 0.
    GET: term, page, sucursal_id, [fecha]
    """
    PAGE = 25
    def get(self, request):
        term   = (request.GET.get("term") or "").strip()
        page   = int(request.GET.get("page") or 1)
        suc_id = request.GET.get("sucursal_id")
        fecha  = request.GET.get("fecha")
        fecha  = parse_date(fecha) if fecha else None

        qs = PuntosPago.objects.all()
        if suc_id and str(suc_id).isdigit():
            qs = qs.filter(sucursalid_id=int(suc_id))

        subq = PedidoProveedor.objects.filter(
            caja_pago_id=OuterRef("pk"),
            estado="Recibido",
        ).exclude(monto_pagado__isnull=True).exclude(monto_pagado=0)

        if fecha:
            subq = subq.filter(fecha_recibido=fecha)

        qs = qs.annotate(tiene=Exists(subq)).filter(tiene=True).order_by("nombre")
        if term:
            qs = qs.filter(nombre__icontains=term)

        total = qs.count()
        start = (page-1)*self.PAGE
        end   = start + self.PAGE
        rows  = qs[start:end]
        data  = [{"id": p.pk, "text": p.nombre} for p in rows]
        return JsonResponse({"results": data, "has_more": end < total})

class PedidosPagadosView(LoginRequiredMixin, View):
    """
    Página y endpoint para resumir pedidos pagados.
    GET  -> render
    POST -> JSON con 'cantidad' y 'total'
    """
    template_name = "pedidos_pagados.html"

    def get(self, request):
        return render(request, self.template_name, {})

    def post(self, request):
        suc_id  = request.POST.get("sucursal_id")
        pp_id   = request.POST.get("puntopago_id")
        fecha_s = request.POST.get("fecha")  # opcional
        fecha   = parse_date(fecha_s) if fecha_s else None

        if not (suc_id and str(suc_id).isdigit()):
            return JsonResponse({"success": False,
                                 "message": "Selecciona una sucursal."}, status=400)

        qs = PedidoProveedor.objects.filter(
            sucursalid_id=int(suc_id),
            estado="Recibido",
        ).exclude(monto_pagado__isnull=True).exclude(monto_pagado=0)

        if fecha:
            qs = qs.filter(fecha_recibido=fecha)

        if pp_id and str(pp_id).isdigit():
            qs = qs.filter(caja_pago_id=int(pp_id))

        agg = qs.aggregate(
            cantidad=Count("pedidoid"),
            total=Sum("monto_pagado")
        )
        cantidad = agg["cantidad"] or 0
        total    = agg["total"] or 0

        return JsonResponse({
            "success": True,
            "cantidad": int(cantidad),
            "total": f"{total:.2f}"
        })







CO_TZ = ZoneInfo("America/Bogota")
PAGE_SIZE = 20

FACTURAS_PAGADAS_METODO = "facturas_pagadas"

def _now_co():
    return timezone.now().astimezone(CO_TZ)

def _to_decimal(v, default=Decimal("0")) -> Decimal:
    try:
        if v is None or str(v).strip() == "":
            return default
        s = str(v).strip().replace(" ", "")
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        elif "." in s and s.rsplit(".", 1)[-1].isdigit() and len(s.rsplit(".", 1)[-1]) == 3:
            s = s.replace(".", "")
        value = Decimal(s)
        if not value.is_finite():
            return default
        return value.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return default

def _normalize_metodo(s: str) -> str:
    return normalize_payment_method_code(s)


def _turn_payment_method_codes(*, expected=None, existing_codes=()):
    """
    Orden estable para caja: catalogo activo + movimientos + filas historicas.

    ``include_codes`` hace que el servicio conserve metodos inactivos usados.
    Los pseudo-metodos nunca se convierten en medios de pago del turno.
    """

    included = []
    seen_included = set()
    for raw in [*(expected or {}).keys(), *(existing_codes or ())]:
        code = _normalize_metodo(raw)
        if (
            code
            and code not in INTERNAL_PAYMENT_CODES
            and code not in seen_included
        ):
            seen_included.add(code)
            included.append(code)

    codes = []
    seen = set()
    for row in payment_method_options(
        active_only=True,
        include_codes=included,
    ):
        code = _normalize_metodo(row.get("code"))
        if code and code not in INTERNAL_PAYMENT_CODES and code not in seen:
            seen.add(code)
            codes.append(code)

    # Efectivo sostiene apertura, denominaciones y devoluciones. Incluso una
    # configuracion incompleta no debe eliminarlo de un cuadre.
    if CASH_PAYMENT_CODE not in seen:
        codes.insert(0, CASH_PAYMENT_CODE)
        seen.add(CASH_PAYMENT_CODE)

    for code in included:
        if code not in seen:
            seen.add(code)
            codes.append(code)
    return codes


def _turn_payment_method_labels(codes):
    normalized = []
    for raw_code in codes:
        code = _normalize_metodo(raw_code)
        if code and code not in INTERNAL_PAYMENT_CODES:
            normalized.append(code)
    return payment_method_label_map(include_codes=normalized)


def _turn_method_label(code, *, labels=None):
    normalized = _normalize_metodo(code)
    return payment_method_label(normalized, labels=labels)

def _turno_label_usuario(usuario) -> str:
    return getattr(usuario, "nombreusuario", None) or str(getattr(usuario, "pk", "") or usuario)

def _can_operate_cajero(user, cajero) -> bool:
    return _require_admin(user) or getattr(user, "pk", None) == getattr(cajero, "pk", None)

def _can_operate_turno(user, turno) -> bool:
    return _require_admin(user) or getattr(user, "pk", None) == getattr(turno, "cajero_id", None)


def _cajero_sucursal_id(cajero):
    cajero_id = getattr(cajero, "pk", None)
    if not cajero_id:
        return None
    return (
        Empleado.objects
        .filter(usuarioid_id=cajero_id)
        .values_list("sucursalid_id", flat=True)
        .first()
    )


def _can_use_payment_point_for_turn(operator, cajero, payment_point) -> bool:
    """Impide que un cajero opere inventario de una sucursal ajena."""

    if _require_admin(operator):
        return True
    if getattr(operator, "pk", None) != getattr(cajero, "pk", None):
        return False
    branch_id = _cajero_sucursal_id(cajero)
    return bool(
        branch_id
        and branch_id == getattr(payment_point, "sucursalid_id", None)
    )


def _reintegro_ledger_ready() -> bool:
    """Permite que la aplicación siga operativa mientras 0021 está pendiente."""
    try:
        return ReintegroVenta._meta.db_table in connection.introspection.table_names()
    except Exception:
        return False


def _sum_reintegros_por_metodo(turno: TurnoCaja) -> dict[str, Decimal]:
    if not _reintegro_ledger_ready():
        return {}
    out = {}
    rows = (
        ReintegroVenta.objects
        .filter(turno=turno)
        .values("medio_pago")
        .annotate(total=Coalesce(Sum("monto"), Decimal("0.00")))
    )
    for row in rows:
        metodo = _normalize_metodo(row["medio_pago"])
        out[metodo] = _to_decimal(row["total"])
    return out


def _egreso_ledger_ready() -> bool:
    """Evita afectar los cierres durante un despliegue previo a la migración."""

    try:
        return Egreso._meta.db_table in connection.introspection.table_names()
    except Exception:
        return False


def _aplicar_reintegros_a_esperados(expected, reintegros):
    resultado = {
        _normalize_metodo(metodo): _to_decimal(total)
        for metodo, total in (expected or {}).items()
    }
    for metodo, total in (reintegros or {}).items():
        metodo = _normalize_metodo(metodo)
        resultado[metodo] = (
            resultado.get(metodo, Decimal("0.00")) - _to_decimal(total)
        ).quantize(Decimal("0.01"))
    return resultado

def _turno_identity_payload(turno):
    return {
        "id": turno.id,
        "estado": turno.estado,
        "inicio": _iso_dt(turno.inicio),
        "cierre_iniciado": _iso_dt(turno.cierre_iniciado),
        "base": float(turno.saldo_apertura_efectivo or 0),
        "puntopago": {
            "id": turno.puntopago_id,
            "nombre": getattr(turno.puntopago, "nombre", str(turno.puntopago_id)),
        },
        "cajero": {
            "id": turno.cajero_id,
            "nombreusuario": _turno_label_usuario(turno.cajero),
        },
    }

def _medios_payload(
    turno,
    auto_confirmados=None,
    manuales_sin_api=None,
    reintegros=None,
):
    auto_confirmados = auto_confirmados or {}
    manuales_sin_api = manuales_sin_api or {}
    reintegros = _sum_reintegros_por_metodo(turno) if reintegros is None else reintegros
    medios_rows = list(TurnoCajaMedio.objects.filter(turno=turno))
    codes = _turn_payment_method_codes(
        existing_codes=[m.metodo for m in medios_rows],
    )
    order = {code: index for index, code in enumerate(codes)}
    labels = _turn_payment_method_labels(codes)
    medios_rows.sort(
        key=lambda row: (
            order.get(_normalize_metodo(row.metodo), len(order)),
            _normalize_metodo(row.metodo),
        )
    )
    medios = []
    for m in medios_rows:
        metodo = _normalize_metodo(m.metodo)
        if metodo in INTERNAL_PAYMENT_CODES:
            continue
        auto_confirmado = auto_confirmados.get(metodo, Decimal("0.00")) or Decimal("0.00")
        manual_info = manuales_sin_api.get(metodo) or {}
        reintegrado = reintegros.get(metodo, Decimal("0.00")) or Decimal("0.00")
        manual_count = int(manual_info.get("cantidad") or 0)
        manual_total = manual_info.get("total", Decimal("0.00")) or Decimal("0.00")
        medios.append({
            "metodo": metodo,
            "label": _turn_method_label(metodo, labels=labels),
            "esperado": float(m.esperado or 0),
            "contado": float(m.contado) if m.contado is not None else None,
            "diferencia": float(m.diferencia or 0),
            "auto_confirmado": float(auto_confirmado),
            "manual_sin_api_count": manual_count,
            "manual_sin_api_total": float(manual_total),
            "reintegrado": float(reintegrado),
        })
    return medios

def _sync_turno_medios_esperados(turno, expected: dict[str, Decimal], reset_contados=False):
    existing_objs = {
        _normalize_metodo(m.metodo): m
        for m in TurnoCajaMedio.objects.filter(turno=turno)
    }
    existing = {metodo: obj.metodo for metodo, obj in existing_objs.items()}
    expected_normalized = {}
    for raw_method, amount in (expected or {}).items():
        method = _normalize_metodo(raw_method)
        if not method or method in INTERNAL_PAYMENT_CODES:
            continue
        expected_normalized[method] = (
            expected_normalized.get(method, Decimal("0.00"))
            + (amount or Decimal("0.00"))
        ).quantize(Decimal("0.01"))

    all_methods = _turn_payment_method_codes(
        expected=expected_normalized,
        existing_codes=existing.keys(),
    )

    missing = [
        TurnoCajaMedio(
            turno=turno,
            metodo=metodo,
            esperado=Decimal("0.00"),
            contado=None,
            diferencia=Decimal("0.00"),
        )
        for metodo in all_methods
        if metodo not in existing_objs
    ]
    if missing:
        TurnoCajaMedio.objects.bulk_create(missing, ignore_conflicts=True, batch_size=100)
        existing_objs = {
            _normalize_metodo(m.metodo): m
            for m in TurnoCajaMedio.objects.filter(turno=turno)
        }

    to_update = []
    for metodo in all_methods:
        metodo = _normalize_metodo(metodo)
        medio = existing_objs.get(metodo)
        if medio is None:
            continue
        created = metodo not in existing
        medio.esperado = (
            expected_normalized.get(metodo, Decimal("0.00"))
            or Decimal("0.00")
        ).quantize(Decimal("0.01"))
        if reset_contados or created:
            medio.contado = None
            medio.diferencia = Decimal("0.00")
        elif medio.contado is not None:
            medio.diferencia = ((medio.contado or Decimal("0.00")) - medio.esperado).quantize(Decimal("0.01"))
        else:
            medio.diferencia = Decimal("0.00")
        to_update.append(medio)

    if to_update:
        TurnoCajaMedio.objects.bulk_update(
            to_update,
            ["esperado", "contado", "diferencia"],
            batch_size=100,
        )

    return all_methods

def _password_ok(usuario: Usuario, raw_password: str) -> bool:
    raw_password = raw_password or ""
    # 1) si es Django User real (o tiene check_password)
    if hasattr(usuario, "check_password") and callable(getattr(usuario, "check_password")):
        try:
            return bool(usuario.check_password(raw_password))
        except Exception:
            pass

    # 2) si guardas en campo "contraseña" o similares
    for attr in ("contraseña", "contrasena", "password"):
        if hasattr(usuario, attr):
            stored = getattr(usuario, attr)
            if stored is None:
                continue
            stored = str(stored)
            # si parece hash Django -> check_password
            if stored.startswith("pbkdf2_") or stored.startswith("argon2$") or stored.startswith("bcrypt$"):
                return check_password(raw_password, stored)
            # si es texto plano
            return stored == raw_password

    return False

def _range_local_naive(turno: TurnoCaja, end_dt_aware) -> tuple:
    """
    ventas.fecha + ventas.hora es timestamp sin tz (asumimos hora local Colombia).
    Por eso convertimos inicio/cierre a hora CO y los volvemos naive.
    """
    start = timezone.localtime(turno.inicio, CO_TZ).replace(tzinfo=None)
    end   = timezone.localtime(end_dt_aware, CO_TZ).replace(tzinfo=None)
    return start, end

def _sum_pagos_por_metodo(puntopago_id: int, start_naive, end_naive) -> dict[str, Decimal]:
    """
    Preferido: venta_pagos (incluye ventas mixtas).
    Intervalo CERRADO: >= start AND <= end
    """
    sql = """
        SELECT lower(trim(vp.metodo)) as metodo, COALESCE(SUM(vp.monto),0) as total
        FROM venta_pagos vp
        JOIN ventas v ON v.ventaid = vp.ventaid
        WHERE v.puntopagoid = %s
          AND (v.fecha + v.hora) >= %s
          AND (v.fecha + v.hora) <= %s
        GROUP BY lower(trim(vp.metodo))
    """
    out: dict[str, Decimal] = {}
    with connection.cursor() as cur:
        cur.execute(sql, [puntopago_id, start_naive, end_naive])
        for metodo_raw, total in cur.fetchall():
            m = _normalize_metodo(metodo_raw)
            out[m] = _to_decimal(total)
    return out

def _sum_ventas_por_mediopago_fallback(puntopago_id: int, start_naive, end_naive) -> dict[str, Decimal]:
    """
    Fallback: ventas.mediopago + ventas.total para ventas sin filas en venta_pagos.
    """
    sql = """
        SELECT lower(trim(v.mediopago)) as metodo, COALESCE(SUM(v.total),0) as total
        FROM ventas v
        WHERE v.puntopagoid = %s
          AND (v.fecha + v.hora) >= %s
          AND (v.fecha + v.hora) <= %s
          AND NOT EXISTS (
              SELECT 1
              FROM venta_pagos vp
              WHERE vp.ventaid = v.ventaid
          )
        GROUP BY lower(trim(v.mediopago))
    """
    out: dict[str, Decimal] = {}
    with connection.cursor() as cur:
        cur.execute(sql, [puntopago_id, start_naive, end_naive])
        for metodo_raw, total in cur.fetchall():
            m = _normalize_metodo(metodo_raw)
            out[m] = _to_decimal(total)
    return out

def _sum_nequi_confirmado_api(turno: TurnoCaja) -> Decimal:
    """
    Nequi confirmado por MacroDroid/API dentro del intervalo del turno.
    Sumamos el valor del pago registrado en la venta, no el monto bruto de la
    notificacion, para que el cierre cuadre contra lo vendido.
    """
    if not turno.cierre_iniciado:
        return Decimal("0.00")

    start_naive, end_naive = _range_local_naive(turno, turno.cierre_iniciado)

    sql_pagos = """
        SELECT COALESCE(SUM(np.total_nequi),0) as total
        FROM (
            SELECT vp.ventaid, COALESCE(SUM(vp.monto),0) as total_nequi
            FROM venta_pagos vp
            WHERE lower(trim(vp.metodo)) = 'nequi'
            GROUP BY vp.ventaid
        ) np
        JOIN ventas v ON v.ventaid = np.ventaid
        WHERE v.puntopagoid = %s
          AND (v.fecha + v.hora) >= %s
          AND (v.fecha + v.hora) <= %s
          AND EXISTS (
              SELECT 1
              FROM notificaciones_nequi nn
              WHERE nn.ventaid = v.ventaid
                AND nn.es_ingreso
          )
    """
    sql_fallback = """
        SELECT COALESCE(SUM(v.total),0) as total
        FROM ventas v
        WHERE v.puntopagoid = %s
          AND (v.fecha + v.hora) >= %s
          AND (v.fecha + v.hora) <= %s
          AND lower(trim(v.mediopago)) = 'nequi'
          AND NOT EXISTS (
              SELECT 1
              FROM venta_pagos vp
              WHERE vp.ventaid = v.ventaid
          )
          AND EXISTS (
              SELECT 1
              FROM notificaciones_nequi nn
              WHERE nn.ventaid = v.ventaid
                AND nn.es_ingreso
          )
    """

    with connection.cursor() as cur:
        cur.execute(sql_pagos, [turno.puntopago_id, start_naive, end_naive])
        total_pagos = _to_decimal(cur.fetchone()[0])
        cur.execute(sql_fallback, [turno.puntopago_id, start_naive, end_naive])
        total_fallback = _to_decimal(cur.fetchone()[0])

    return (total_pagos + total_fallback).quantize(Decimal("0.01"))


def _nequi_sin_api_stats(turno: TurnoCaja) -> dict[str, Decimal | int]:
    """
    Ventas con pago Nequi dentro del cierre que NO fueron asociadas a una
    notificacion de MacroDroid. Ese es el valor que el cajero debe digitar.
    """
    if not turno.cierre_iniciado:
        return {"cantidad": 0, "total": Decimal("0.00")}

    start_naive, end_naive = _range_local_naive(turno, turno.cierre_iniciado)

    sql_pagos = """
        SELECT
          COUNT(*) as cantidad,
          COALESCE(SUM(np.total_nequi),0) as total
        FROM (
            SELECT vp.ventaid, COALESCE(SUM(vp.monto),0) as total_nequi
            FROM venta_pagos vp
            WHERE lower(trim(vp.metodo)) = 'nequi'
            GROUP BY vp.ventaid
        ) np
        JOIN ventas v ON v.ventaid = np.ventaid
        WHERE v.puntopagoid = %s
          AND (v.fecha + v.hora) >= %s
          AND (v.fecha + v.hora) <= %s
          AND NOT EXISTS (
              SELECT 1
              FROM notificaciones_nequi nn
              WHERE nn.ventaid = v.ventaid
                AND nn.es_ingreso
          )
    """
    sql_fallback = """
        SELECT COUNT(*) as cantidad, COALESCE(SUM(v.total),0) as total
        FROM ventas v
        WHERE v.puntopagoid = %s
          AND (v.fecha + v.hora) >= %s
          AND (v.fecha + v.hora) <= %s
          AND lower(trim(v.mediopago)) = 'nequi'
          AND NOT EXISTS (
              SELECT 1
              FROM venta_pagos vp
              WHERE vp.ventaid = v.ventaid
          )
          AND NOT EXISTS (
              SELECT 1
              FROM notificaciones_nequi nn
              WHERE nn.ventaid = v.ventaid
                AND nn.es_ingreso
          )
    """

    with connection.cursor() as cur:
        cur.execute(sql_pagos, [turno.puntopago_id, start_naive, end_naive])
        cantidad_pagos, total_pagos = cur.fetchone()
        cur.execute(sql_fallback, [turno.puntopago_id, start_naive, end_naive])
        cantidad_fallback, total_fallback = cur.fetchone()

    return {
        "cantidad": int(cantidad_pagos or 0) + int(cantidad_fallback or 0),
        "total": (_to_decimal(total_pagos) + _to_decimal(total_fallback)).quantize(Decimal("0.01")),
    }


def _auto_confirmados_por_metodo(turno: TurnoCaja) -> dict[str, Decimal]:
    return {
        "nequi": _sum_nequi_confirmado_api(turno),
    }


def _manuales_sin_api_por_metodo(turno: TurnoCaja) -> dict[str, dict[str, Decimal | int]]:
    return {
        "nequi": _nequi_sin_api_stats(turno),
    }


@transaction.atomic
def _turno_frontend_payload(turno: TurnoCaja, user=None) -> dict:
    if getattr(settings, "NOVA_INTEGRATED_JOURNAL_ENABLED", False):
        from local_pos.request_context import offline_request
        if offline_request():
            from local_pos.integrated_business import turn_payload
            return turn_payload(turno, user)
    if turno.estado == "CIERRE":
        # No regenerar el snapshot viejo si un administrador acaba de reabrirlo.
        turno = get_object_or_404(TurnoCaja.objects.select_for_update(), pk=turno.pk)
    payload = {
        "success": True,
        "bolsa_ptm": ptm_cash_pool.payload(turno),
        "modo": "AUTO_RECUPERADO",
        "turno_id": turno.pk,
        "estado": turno.estado,
        "inicio": _iso_dt(turno.inicio),
        "cierre_iniciado": _iso_dt(turno.cierre_iniciado) if turno.cierre_iniciado else None,
        "cierre_intento": close_progress.attempt_id(turno),
        "base": float(turno.saldo_apertura_efectivo or 0),
        "puntopago": {
            "id": turno.puntopago_id,
            "nombre": getattr(turno.puntopago, "nombre", str(turno.puntopago_id)),
        },
        "cajero": {
            "id": turno.cajero_id,
            "nombreusuario": _turno_label_usuario(turno.cajero),
        },
        "hide_bd_cols": _hide_bd_cols_for_user(user) if user is not None else False,
    }

    if turno.estado == "CIERRE":
        expected, esperado_total, esperado_efectivo, esperado_no_efectivo = _expected_por_metodo(turno)
        _sync_turno_medios_esperados(turno, expected, reset_contados=False)
        auto_confirmados = _auto_confirmados_por_metodo(turno)
        manuales_sin_api = _manuales_sin_api_por_metodo(turno)
        reintegros = _sum_reintegros_por_metodo(turno)

        turno.esperado_total = esperado_total
        turno.ventas_total = esperado_total
        turno.ventas_efectivo = esperado_efectivo
        turno.ventas_no_efectivo = esperado_no_efectivo
        turno.save(update_fields=["esperado_total", "ventas_total", "ventas_efectivo", "ventas_no_efectivo"])

        payload.update({
            "esperado_total": float(esperado_total),
            "medios": _medios_payload(
                turno,
                auto_confirmados=auto_confirmados,
                manuales_sin_api=manuales_sin_api,
                reintegros=reintegros,
            ),
            "auto_confirmados": {k: float(v or 0) for k, v in auto_confirmados.items()},
            "manuales_sin_api": {
                k: {"cantidad": int(v.get("cantidad") or 0), "total": float(v.get("total") or 0)}
                for k, v in manuales_sin_api.items()
            },
        })

    return payload


def _expected_por_metodo(turno: TurnoCaja) -> tuple[dict[str, Decimal], Decimal, Decimal, Decimal]:
    """
    Retorna:
      expected_by_method, esperado_total, esperado_efectivo, esperado_no_efectivo
    """
    if not turno.cierre_iniciado:
        return {}, Decimal("0"), Decimal("0"), Decimal("0")

    start_naive, end_naive = _range_local_naive(turno, turno.cierre_iniciado)

    expected = _sum_pagos_por_metodo(turno.puntopago_id, start_naive, end_naive)
    fallback = _sum_ventas_por_mediopago_fallback(turno.puntopago_id, start_naive, end_naive)
    for metodo, total in fallback.items():
        expected[metodo] = expected.get(metodo, Decimal("0.00")) + total

    expected = _aplicar_reintegros_a_esperados(
        expected,
        _sum_reintegros_por_metodo(turno),
    )
    normalized_expected = {}
    for raw_method, amount in expected.items():
        method = _normalize_metodo(raw_method)
        if not method or method in INTERNAL_PAYMENT_CODES:
            continue
        normalized_expected[method] = (
            normalized_expected.get(method, Decimal("0.00"))
            + (amount or Decimal("0.00"))
        ).quantize(Decimal("0.01"))
    expected = normalized_expected

    # PTM mueve efectivo de terceros, pero no crea ventas ni pagos de mercancía.
    expected[CASH_PAYMENT_CODE] = (
        expected.get(CASH_PAYMENT_CODE, Decimal("0.00")) + resumen_ptm(turno)["neto_caja"]
    )

    # Los activos aparecen aunque no tengan movimientos. Los inactivos solo
    # permanecen si el turno conserva ventas, reintegros o una fila historica.
    existing_codes = TurnoCajaMedio.objects.filter(turno=turno).values_list(
        "metodo",
        flat=True,
    )
    for m in _turn_payment_method_codes(
        expected=expected,
        existing_codes=existing_codes,
    ):
        expected.setdefault(m, Decimal("0.00"))

    esperado_total = sum(expected.values(), Decimal("0.00"))
    esperado_efectivo = expected.get(CASH_PAYMENT_CODE, Decimal("0.00"))
    esperado_no_efectivo = (esperado_total - esperado_efectivo)

    return expected, esperado_total, esperado_efectivo, esperado_no_efectivo


# =========================
# PAGE
# =========================
class TurnoCajaPageView(LoginRequiredMixin, TemplateView):
    template_name = "turno_caja.html"
    close_page = ""

    def get_turno_activo(self):
        if not hasattr(self, "_active_turn"):
            self._active_turn = (
                TurnoCaja.objects.select_related("puntopago", "cajero")
                .filter(cajero=self.request.user, estado__in=["ABIERTO", "CIERRE"])
                .order_by("-inicio").first()
            )
        return self._active_turn

    def get(self, request, *args, **kwargs):
        turno = self.get_turno_activo()
        if not self.close_page and turno and turno.estado == "CIERRE":
            # La página inicial ya no contiene los formularios de cierre.
            # La navegación no debe depender de un JS antiguo en caché.
            response = redirect("turno_caja_cierre_pagos", turno_id=turno.pk)
        else:
            response = super().get(request, *args, **kwargs)
        response["Cache-Control"] = "no-store, private"
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        # ✅ Ajusta a tu lógica real:
        # Opción A: por grupos
        hide_bd = _hide_bd_cols_for_user(self.request.user)

        # Opción B: si tienes un campo rol (ej: user.rol)
        # hide_bd = getattr(self.request.user, "rol", "") in ["Cajero", "Auxiliar"]

        turno_activo = self.get_turno_activo()

        ctx["close_page"] = self.close_page
        ctx["hide_bd_cols"] = hide_bd
        ctx["turno_activo_inicial"] = (
            _turno_frontend_payload(turno_activo, self.request.user)
            if turno_activo else None
        )
        ctx["bolsa_ptm"] = (ctx["turno_activo_inicial"] or {}).get("bolsa_ptm", {})
        return ctx


class TurnoCajaCierrePageView(TurnoCajaPageView):
    """Cada URL renderiza exclusivamente el formulario de su paso de cierre."""

    def get_turno_activo(self):
        if not hasattr(self, "_close_turn"):
            self._close_turn = get_object_or_404(
                TurnoCaja.objects.select_related("puntopago", "cajero"),
                pk=self.kwargs["turno_id"],
            )
            if not _can_operate_turno(self.request.user, self._close_turn):
                from django.core.exceptions import PermissionDenied
                raise PermissionDenied("No puedes operar un turno de otro cajero.")
        return self._close_turn

    def get(self, request, *args, **kwargs):
        if self.get_turno_activo().estado != "CIERRE":
            return redirect("turno_caja")
        from local_pos.request_context import offline_request
        if not offline_request():
            data = ptm_cash_pool.payload(self.get_turno_activo())
            if data.get("participa") and not data.get("entregada"):
                return redirect("bolsa_ptm_turno", turno_id=self.get_turno_activo().pk)
        response = super().get(request, *args, **kwargs)
        response["Cache-Control"] = "no-store, private"
        return response

# =========================
# AUTOCOMPLETES
# =========================
class PuntoPagoAutocomplete(LoginRequiredMixin, View):
    PAGE = PAGE_SIZE

    def get(self, request: HttpRequest):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        qs = PuntosPago.objects.all().order_by("nombre")
        if not _require_admin(request.user):
            sucursal_id = _cajero_sucursal_id(request.user)
            qs = (
                qs.filter(sucursalid_id=sucursal_id)
                if sucursal_id
                else qs.none()
            )
        if term:
            qs = qs.filter(nombre__icontains=term)

        total = qs.count()
        start, end = (page - 1) * self.PAGE, page * self.PAGE
        data = [{"id": p.pk, "text": p.nombre} for p in qs[start:end]]
        return JsonResponse({"results": data, "has_more": end < total})


class CajeroAutocomplete(LoginRequiredMixin, View):
    PAGE = PAGE_SIZE

    def get(self, request: HttpRequest):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        qs = Usuario.objects.all().order_by("nombreusuario")
        if not _require_admin(request.user):
            qs = qs.filter(pk=request.user.pk)
        if term:
            qs = qs.filter(nombreusuario__icontains=term)

        total = qs.count()
        start, end = (page - 1) * self.PAGE, page * self.PAGE
        data = [{"id": u.pk, "text": u.nombreusuario} for u in qs[start:end]]
        return JsonResponse({"results": data, "has_more": end < total})


# =========================
# APIs
# =========================
class TurnoCajaIniciarApi(LoginRequiredMixin, View):
    @protect_business("open")
    @transaction.atomic
    def post(self, request: HttpRequest):
        if not locked_feature_enabled(TURN_REQUIRED_FEATURE):
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "El inicio manual de turnos está desactivado en la "
                        "configuración del sistema."
                    ),
                    "feature_disabled": TURN_REQUIRED_FEATURE,
                },
                status=409,
            )

        puntopago_id = (request.POST.get("puntopago_id") or "").strip()
        cajero_id    = (request.POST.get("cajero_id") or "").strip()
        password     = request.POST.get("password", "")
        base_str     = (request.POST.get("saldo_apertura_efectivo", "0") or "0").strip()

        if not (puntopago_id.isdigit() and cajero_id.isdigit()):
            return JsonResponse({"success": False, "error": "Datos incompletos."}, status=400)

        pp = get_object_or_404(PuntosPago.objects.select_for_update(), pk=int(puntopago_id))
        cajero = get_object_or_404(Usuario, pk=int(cajero_id))

        if not _can_operate_cajero(request.user, cajero):
            return JsonResponse({"success": False, "error": "No puedes iniciar turno para otro cajero."}, status=403)

        if not _can_use_payment_point_for_turn(request.user, cajero, pp):
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "El punto de pago no pertenece a la sucursal asignada "
                        "al cajero."
                    ),
                },
                status=403,
            )

        if not _password_ok(cajero, password):
            return JsonResponse({"success": False, "error": "Usuario o contraseña inválidos."}, status=401)

        # Evita dos turnos abiertos por punto de pago.
        turno_existente = (
            TurnoCaja.objects
            .select_for_update()
            .select_related("puntopago", "cajero")
            .filter(puntopago=pp, estado__in=["ABIERTO", "CIERRE"])
            .order_by("-inicio")
            .first()
        )
        if turno_existente:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Ya existe un turno ABIERTO/CIERRE en este punto de pago "
                        f"para {_turno_label_usuario(turno_existente.cajero)}."
                    ),
                    "turno_id": turno_existente.pk,
                    "estado": turno_existente.estado,
                },
                status=409
            )

        base = _to_decimal(base_str, Decimal("0.00"))
        if base < 0:
            base = Decimal("0.00")
        turno = TurnoCaja.objects.create(
            puntopago=pp,
            cajero=cajero,
            saldo_apertura_efectivo=base,
            estado="ABIERTO",
        )

        return JsonResponse({
            "success": True,
            "turno_id": turno.id,
            "estado": turno.estado,
            "inicio": _iso_co(timezone.localtime(turno.inicio, CO_TZ)),
            "bolsa_ptm": ptm_cash_pool.payload(turno),
            "base": float(turno.saldo_apertura_efectivo),
            "puntopago": {"id": pp.pk, "nombre": getattr(pp, "nombre", str(pp.pk))},
            "cajero": {"id": cajero.pk, "nombreusuario": getattr(cajero, "nombreusuario", str(cajero.pk))},

            # ✅ CLAVE
            "hide_bd_cols": _hide_bd_cols_for_user(request.user),
        })


class TurnoCajaIniciarCierreApi(LoginRequiredMixin, View):
    @protect_business("close_begin")
    @transaction.atomic
    def post(self, request: HttpRequest):
        turno_id = request.POST.get("turno_id")
        if not turno_id:
            return JsonResponse({"success": False, "error": "Falta turno_id."}, status=400)
        if not str(turno_id).isdigit():
            return JsonResponse({"success": False, "error": "turno_id invÃ¡lido."}, status=400)

        turno = get_object_or_404(
            TurnoCaja.objects.select_for_update().select_related("puntopago", "cajero"),
            pk=int(turno_id),
        )

        if not _can_operate_turno(request.user, turno):
            return JsonResponse({"success": False, "error": "No puedes operar un turno de otro cajero."}, status=403)

        from .services.hybrid import assert_turn_released
        try:
            assert_turn_released(turno.pk)
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        if turno.estado == "CERRADO":
            return JsonResponse({"success": False, "error": "El turno ya esta CERRADO."}, status=409)
            return JsonResponse(
                {"success": False, "error": f"El turno no está ABIERTO (estado={turno.estado})."},
                status=409
            )

        reset_contados = False
        if turno.estado == "ABIERTO":
            try:
                ptm_cash_pool.assert_received(turno)
            except DjangoValidationError as exc:
                return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)
            turno.cierre_iniciado = _now_co()
            turno.estado = "CIERRE"
            turno.save(update_fields=["cierre_iniciado", "estado"])
            reset_contados = True
        elif turno.estado != "CIERRE":
            return JsonResponse(
                {"success": False, "error": f"Estado de turno invalido ({turno.estado})."},
                status=409
            )

        expected, esperado_total, esperado_efectivo, esperado_no_efectivo = _expected_por_metodo(turno)

        turno.ventas_total = esperado_total
        turno.ventas_efectivo = esperado_efectivo
        turno.ventas_no_efectivo = esperado_no_efectivo

        turno.esperado_total = esperado_total
        turno.save(update_fields=[
            "ventas_total", "ventas_efectivo", "ventas_no_efectivo",
            "esperado_total"
        ])

        _sync_turno_medios_esperados(turno, expected, reset_contados=reset_contados)
        auto_confirmados = _auto_confirmados_por_metodo(turno)
        manuales_sin_api = _manuales_sin_api_por_metodo(turno)

        return JsonResponse({
            "success": True,
            "turno_id": turno.id,
            "estado": turno.estado,
            "cierre_iniciado": _iso_co(timezone.localtime(turno.cierre_iniciado, CO_TZ)),
            "cierre_intento": close_progress.attempt_id(turno),
            "bolsa_ptm": ptm_cash_pool.payload(turno),
            "base": float(turno.saldo_apertura_efectivo),
            "esperado_total": float(esperado_total),
            "esperado_efectivo": float(esperado_efectivo),
            "esperado_no_efectivo": float(esperado_no_efectivo),
            "puntopago": {"id": turno.puntopago_id, "nombre": getattr(turno.puntopago, "nombre", str(turno.puntopago_id))},
            "cajero": {"id": turno.cajero_id, "nombreusuario": _turno_label_usuario(turno.cajero)},
            "medios": _medios_payload(
                turno,
                auto_confirmados=auto_confirmados,
                manuales_sin_api=manuales_sin_api,
            ),
            "auto_confirmados": {k: float(v or 0) for k, v in auto_confirmados.items()},
            "manuales_sin_api": {
                k: {"cantidad": int(v.get("cantidad") or 0), "total": float(v.get("total") or 0)}
                for k, v in manuales_sin_api.items()
            },

            # ✅ CLAVE
            "hide_bd_cols": _hide_bd_cols_for_user(request.user),
        })


class TurnoCajaCerrarApi(LoginRequiredMixin, View):
    @protect_business("close")
    @transaction.atomic
    def post(self, request: HttpRequest, *, _allow_legacy_payment_details=False):
        turno_id = request.POST.get("turno_id")
        if not turno_id:
            return JsonResponse({"success": False, "error": "Falta turno_id."}, status=400)
        if not str(turno_id).isdigit():
            return JsonResponse({"success": False, "error": "turno_id invÃ¡lido."}, status=400)

        turno = get_object_or_404(
            TurnoCaja.objects.select_for_update().select_related("puntopago", "cajero"),
            pk=int(turno_id),
        )

        if not _can_operate_turno(request.user, turno):
            return JsonResponse({"success": False, "error": "No puedes cerrar un turno de otro cajero."}, status=403)

        from .services.hybrid import assert_turn_released
        try:
            assert_turn_released(turno.pk)
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        if turno.estado != "CIERRE":
            return JsonResponse(
                {"success": False, "error": f"El turno no está en CIERRE (estado={turno.estado})."},
                status=409
            )

        from .services import close_payments
        try:
            ptm_cash_pool.assert_delivered(turno)
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages),
                "bolsa_ptm": ptm_cash_pool.payload(turno)}, status=409)
        try:
            facturas_pagadas, pagos_detalle = close_payments.validate(
                request.POST.get("facturas_pagadas", "0"), request.POST.get("pagos_detalle"),
                allow_legacy=_allow_legacy_payment_details)
        except ValueError as exc:
            return JsonResponse({"success": False, "error": str(exc), "code": "close_payment_details"}, status=400)

        efectivo_entregado = _to_decimal(request.POST.get("efectivo_entregado"), Decimal("0.00"))
        if efectivo_entregado < 0:
            return JsonResponse({"success": False, "error": "Efectivo entregado no puede ser negativo."}, status=400)

        try:
            close_progress.validate_final(
                turno, facturas_pagadas, pagos_detalle, efectivo_entregado,
                attempt=request.POST.get("cierre_intento", ""),
            )
        except ValueError as exc:
            return JsonResponse({"success": False, "error": str(exc)}, status=409)

        try:
            validar_conteo_ptm(turno, request.user, request.POST.get("ptm_transacciones"))
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=400)

        base = turno.saldo_apertura_efectivo or Decimal("0.00")
        efectivo_contado = (efectivo_entregado - base).quantize(Decimal("0.01"))
        efectivo_para_cuadre = (efectivo_contado + facturas_pagadas).quantize(Decimal("0.01"))

        import json
        medios_json = request.POST.get("medios_json", "[]")
        try:
            medios_in = json.loads(medios_json) if medios_json else []
        except Exception:
            return JsonResponse({"success": False, "error": "medios_json inválido."}, status=400)

        if not isinstance(medios_in, list):
            return JsonResponse({"success": False, "error": "medios_json debe ser una lista."}, status=400)

        expected, esperado_total, esperado_efectivo, esperado_no_efectivo = _expected_por_metodo(turno)
        _sync_turno_medios_esperados(turno, expected, reset_contados=False)
        auto_confirmados = _auto_confirmados_por_metodo(turno)
        manuales_sin_api = _manuales_sin_api_por_metodo(turno)

        reintegros = _sum_reintegros_por_metodo(turno)
        medios_db = {
            _normalize_metodo(m.metodo): m
            for m in turno.medios.select_for_update().all()
            if _normalize_metodo(m.metodo) not in INTERNAL_PAYMENT_CODES
        }
        if CASH_PAYMENT_CODE not in medios_db:
            return JsonResponse(
                {
                    "success": False,
                    "error": "El turno no tiene configurado el medio Efectivo.",
                },
                status=409,
            )

        contados: dict[str, Decimal] = {}
        for item in medios_in:
            if not isinstance(item, dict):
                return JsonResponse(
                    {"success": False, "error": "Cada medio contado debe ser un objeto."},
                    status=400,
                )
            metodo = _normalize_metodo(item.get("metodo"))
            if not metodo or metodo in INTERNAL_PAYMENT_CODES:
                return JsonResponse(
                    {"success": False, "error": "Medio de pago no valido en el cierre."},
                    status=400,
                )
            if metodo == CASH_PAYMENT_CODE:
                return JsonResponse(
                    {
                        "success": False,
                        "error": "El efectivo se envia mediante el conteo de denominaciones.",
                    },
                    status=400,
                )
            if metodo not in medios_db:
                return JsonResponse(
                    {
                        "success": False,
                        "error": f"El medio {_turn_method_label(metodo)} no pertenece a este turno.",
                    },
                    status=400,
                )
            if metodo in contados:
                return JsonResponse(
                    {"success": False, "error": "Hay un medio de pago repetido en el cierre."},
                    status=400,
                )

            contado = _to_decimal(item.get("contado"), Decimal("0.00"))
            if contado < 0:
                contado = Decimal("0.00")

            contados[metodo] = contado

        for metodo, confirmado in auto_confirmados.items():
            metodo = _normalize_metodo(metodo)
            if metodo not in medios_db or metodo in INTERNAL_PAYMENT_CODES:
                continue
            confirmado = (confirmado or Decimal("0.00")).quantize(Decimal("0.01"))
            if confirmado > 0:
                contados[metodo] = (contados.get(metodo, Decimal("0.00")) + confirmado).quantize(Decimal("0.01"))

        # Los inputs representan ingresos. Las salidas electrónicas por
        # devolución se descuentan automáticamente del medio correspondiente.
        # Efectivo no se descuenta aquí porque ya está reflejado físicamente en
        # efectivo_entregado - base.
        for metodo, reintegrado in reintegros.items():
            metodo = _normalize_metodo(metodo)
            if metodo == CASH_PAYMENT_CODE or metodo not in medios_db:
                continue
            contados[metodo] = (
                contados.get(metodo, Decimal("0.00")) - reintegrado
            ).quantize(Decimal("0.01"))

        contados[CASH_PAYMENT_CODE] = efectivo_para_cuadre

        sum_contado = Decimal("0.00")
        sum_esperado = Decimal("0.00")
        esperado_efectivo = Decimal("0.00")
        contado_efectivo = Decimal("0.00")
        contado_no_efectivo = Decimal("0.00")

        deuda_total = Decimal("0.00")  # NEGATIVA o 0
        medios_to_update = []

        for metodo, medio_obj in medios_db.items():
            if metodo in INTERNAL_PAYMENT_CODES:
                continue

            esperado = medio_obj.esperado or Decimal("0.00")
            contado = contados.get(metodo)

            if contado is None and metodo != CASH_PAYMENT_CODE:
                contado = Decimal("0.00")

            if metodo == CASH_PAYMENT_CODE:
                contado = efectivo_para_cuadre
                esperado_efectivo = esperado

            contado = (contado or Decimal("0.00")).quantize(Decimal("0.01"))
            diff = (contado - esperado).quantize(Decimal("0.01"))

            medio_obj.contado = contado
            medio_obj.diferencia = diff
            medios_to_update.append(medio_obj)

            sum_contado += contado
            sum_esperado += esperado
            if metodo == CASH_PAYMENT_CODE:
                contado_efectivo += contado
            else:
                contado_no_efectivo += contado

            if diff < 0:
                deuda_total += diff  # diff negativo

        if medios_to_update:
            TurnoCajaMedio.objects.bulk_update(
                medios_to_update,
                ["contado", "diferencia"],
                batch_size=100,
            )

        diferencia_total = (sum_contado - sum_esperado).quantize(Decimal("0.01"))
        deuda_total = deuda_total.quantize(Decimal("0.01"))

        facturas_medio, _ = TurnoCajaMedio.objects.get_or_create(
            turno=turno,
            metodo=FACTURAS_PAGADAS_METODO,
            defaults={
                "esperado": Decimal("0.00"),
                "contado": Decimal("0.00"),
                "diferencia": Decimal("0.00"),
            },
        )
        facturas_medio.esperado = Decimal("0.00")
        facturas_medio.contado = facturas_pagadas
        facturas_medio.diferencia = Decimal("0.00")
        facturas_medio.save(update_fields=["esperado", "contado", "diferencia"])

        real_total = (efectivo_entregado + (sum_contado - efectivo_para_cuadre)).quantize(Decimal("0.01"))

        turno.fin = _now_co()
        turno.estado = "CERRADO"

        turno.efectivo_real = efectivo_entregado
        turno.diferencia_efectivo = (efectivo_para_cuadre - esperado_efectivo).quantize(Decimal("0.01"))

        turno.esperado_total = sum_esperado
        turno.real_total = real_total
        turno.ventas_total = sum_contado
        turno.ventas_efectivo = contado_efectivo
        turno.ventas_no_efectivo = contado_no_efectivo
        turno.diferencia_total = diferencia_total
        turno.deuda_total = deuda_total

        turno.save(update_fields=[
            "fin", "estado",
            "efectivo_real", "diferencia_efectivo",
            "esperado_total", "real_total",
            "ventas_total", "ventas_efectivo", "ventas_no_efectivo",
            "diferencia_total", "deuda_total",
        ])

        close_payments.save(turno, request.user, facturas_pagadas, pagos_detalle)

        faltante_abs = abs(deuda_total)
        msg = "Cierre OK. Sin faltantes." if deuda_total == 0 else f"⚠️ Faltante: {faltante_abs}."

        return JsonResponse({
            "success": True,
            "bolsa_ptm": ptm_cash_pool.payload(turno),
            "turno_id": turno.id,
            "estado": turno.estado,
            "ventas_total": float(turno.ventas_total),
            "esperado_total": float(turno.esperado_total),
            "diferencia_total": float(turno.diferencia_total),
            "deuda_total": float(turno.deuda_total),
            "facturas_pagadas": float(facturas_pagadas),
            "auto_confirmados": {k: float(v or 0) for k, v in auto_confirmados.items()},
            "manuales_sin_api": {
                k: {"cantidad": int(v.get("cantidad") or 0), "total": float(v.get("total") or 0)}
                for k, v in manuales_sin_api.items()
            },
            "retiro_url": reverse("turno_caja_retiro", kwargs={"turno_id": turno.id}),
            "msg": msg,

            # ✅ CLAVE (para mantener el ocultamiento en frontend)
            "hide_bd_cols": _hide_bd_cols_for_user(request.user),
        })






class TurnoCajaRetiroActualView(LoginRequiredMixin, View):
    def get(self, request: HttpRequest):
        turno = (
            TurnoCaja.objects
            .filter(cajero=request.user, estado="CERRADO")
            .order_by("-fin", "-cierre_iniciado", "-inicio")
            .first()
        )
        if not turno:
            messages.warning(request, "No tienes un turno cerrado listo para retirar la base.")
            return redirect("turno_caja")

        return redirect("turno_caja_retiro", turno_id=turno.pk)


class TurnoCajaRetiroView(LoginRequiredMixin, View):
    template_name = "turno_caja_retiro.html"

    def get(self, request: HttpRequest, turno_id: int):
        from .services.close_payments import payload as payment_details_payload

        turno = get_object_or_404(
            TurnoCaja.objects.select_related("puntopago", "cajero"),
            pk=turno_id,
        )

        if not _can_operate_turno(request.user, turno):
            return HttpResponseForbidden("No puedes revisar el cierre de otro cajero.")

        if turno.estado != "CERRADO":
            messages.warning(request, "El retiro de denominaciones solo aplica despues de cerrar el turno.")
            return redirect("turno_caja")

        medios = []
        facturas_pagadas = Decimal("0.00")
        medios_rows = list(TurnoCajaMedio.objects.filter(turno=turno))
        codes = _turn_payment_method_codes(
            existing_codes=[medio.metodo for medio in medios_rows],
        )
        order = {code: index for index, code in enumerate(codes)}
        labels = _turn_payment_method_labels(codes)
        medios_rows.sort(
            key=lambda medio: (
                order.get(_normalize_metodo(medio.metodo), len(order)),
                _normalize_metodo(medio.metodo),
            )
        )
        for medio in medios_rows:
            metodo = _normalize_metodo(medio.metodo)
            contado = (medio.contado or Decimal("0.00")).quantize(Decimal("0.01"))
            if metodo == FACTURAS_PAGADAS_METODO:
                facturas_pagadas = contado
                continue
            if metodo in INTERNAL_PAYMENT_CODES:
                continue
            medios.append({
                "metodo": metodo,
                "label": _turn_method_label(metodo, labels=labels),
                "contado": float(contado),
                "vendido": float(contado),
            })

        print_profile = get_print_profile(turno.puntopago_id, fresh=True)
        payment_details = payment_details_payload(turno)
        retiro_data = {
            "ptm": resumen_ptm_json(turno),
            "bolsa_ptm": ptm_cash_pool.payload(turno),
            "turno_id": turno.id,
            "puntopago": getattr(turno.puntopago, "nombre", str(turno.puntopago_id)),
            "cajero": _turno_label_usuario(turno.cajero),
            "inicio": _iso_dt(turno.inicio),
            "cierre_iniciado": _iso_dt(turno.cierre_iniciado),
            "cierre_intento": close_progress.attempt_id(turno),
            "fin": _iso_dt(turno.fin),
            "base_apertura": float(turno.saldo_apertura_efectivo or 0),
            "efectivo_real": float(turno.efectivo_real or 0),
            "facturas_pagadas": str(facturas_pagadas),
            "pagos_cierre": {
                "disponible": payment_details["disponible"],
                "pagos": payment_details["pagos"],
            },
            "print_width_chars": print_profile.width_chars,
            "print_auto_cut": print_profile.corte_automatico,
            "ventas_total": float(turno.ventas_total or 0),
            "ventas_total_vendido": float(turno.ventas_total or 0),
            "ventas_efectivo": float(turno.ventas_efectivo or 0),
            "ventas_no_efectivo": float(turno.ventas_no_efectivo or 0),
            "medios": medios,
        }

        return render(request, self.template_name, {
            "turno": turno,
            "retiro_data": retiro_data,
            "bolsa_ptm": retiro_data["bolsa_ptm"],
        })


# =========================
# Helpers (intervalo cerrado)
# =========================
def _q_ventas_intervalo_cerrado(start_dt, end_dt):
    """
    Ventas están en tabla ventas: fecha (date) + hora (time).
    Intervalo cerrado: [start_dt, end_dt]
    """
    sd, ed = start_dt.date(), end_dt.date()
    st, et = start_dt.time(), end_dt.time()

    if sd == ed:
        return Q(fecha=sd, hora__gte=st, hora__lte=et)

    return (
        Q(fecha=sd, hora__gte=st) |
        Q(fecha=ed, hora__lte=et) |
        Q(fecha__gt=sd, fecha__lt=ed)
    )


def _canon_metodo(raw: str) -> str:
    return _normalize_metodo(raw)


def _calcular_esperados_por_metodo(pp_id, start_dt, end_dt, turno=None):
    """
    Devuelve:
      - esperado_total (suma ventas.total)
      - esperado_por_metodo (dict canonical->Decimal)
    Usa venta_pagos cuando existan pagos (incluye mixtas).
    Fallback: ventas sin pagos => usa ventas.mediopago.
    """
    q_int = _q_ventas_intervalo_cerrado(start_dt, end_dt)

    ventas_qs = Venta.objects.filter(puntopagoid_id=pp_id).filter(q_int)

    # total esperado
    esperado_total = ventas_qs.aggregate(t=Coalesce(Sum("total"), Decimal("0")))["t"] or Decimal("0")

    # detecta ventas con pagos
    sub_pagos = PagoVenta.objects.filter(ventaid_id=OuterRef("pk"))
    ventas_qs = ventas_qs.annotate(has_pagos=Exists(sub_pagos))

    # pagos (para ventas con pagos)
    ventas_con_pagos = ventas_qs.filter(has_pagos=True)
    pagos_qs = (
        PagoVenta.objects
        .filter(ventaid__in=ventas_con_pagos)
        .annotate(_m=Lower(Trim(F("metodo"))) if hasattr(PagoVenta, "metodo") else Lower(Trim(F("medio_pago"))))
    )

    # ojo: si tu modelo se llama medio_pago, cambia arriba a F("medio_pago")
    # aquí lo hacemos compatible si existe "metodo", si no, usa "medio_pago"

    # sum por método en pagos
    pagos_sums = (
        pagos_qs.values("_m")
        .annotate(total=Coalesce(Sum("monto"), Decimal("0")))
    )

    esperado_por = {}

    for row in pagos_sums:
        canon = _canon_metodo(row["_m"])
        esperado_por[canon] = (esperado_por.get(canon, Decimal("0")) + (row["total"] or Decimal("0")))

    # fallback: ventas sin pagos => ventas.mediopago
    ventas_sin_pagos = ventas_qs.filter(has_pagos=False)
    if ventas_sin_pagos.exists():
        simple_sums = (
            ventas_sin_pagos
            .annotate(_m=Lower(Trim(F("mediopago"))))
            .values("_m")
            .annotate(total=Coalesce(Sum("total"), Decimal("0")))
        )
        for row in simple_sums:
            canon = _canon_metodo(row["_m"])
            esperado_por[canon] = (esperado_por.get(canon, Decimal("0")) + (row["total"] or Decimal("0")))

    if turno is not None:
        esperado_por = _aplicar_reintegros_a_esperados(
            esperado_por,
            _sum_reintegros_por_metodo(turno),
        )
        esperado_por[CASH_PAYMENT_CODE] = (
            esperado_por.get(CASH_PAYMENT_CODE, Decimal("0.00")) + resumen_ptm(turno)["neto_caja"]
        )

    esperado_normalizado = {}
    for method, amount in esperado_por.items():
        code = _normalize_metodo(method)
        if not code or code in INTERNAL_PAYMENT_CODES:
            continue
        esperado_normalizado[code] = (
            esperado_normalizado.get(code, Decimal("0.00"))
            + (amount or Decimal("0.00"))
        ).quantize(Decimal("0.01"))
    esperado_por = esperado_normalizado

    existing_codes = (
        TurnoCajaMedio.objects.filter(turno=turno).values_list("metodo", flat=True)
        if turno is not None
        else ()
    )
    for code in _turn_payment_method_codes(
        expected=esperado_por,
        existing_codes=existing_codes,
    ):
        esperado_por.setdefault(code, Decimal("0.00"))

    esperado_total = sum(esperado_por.values(), Decimal("0.00")).quantize(Decimal("0.01"))

    return esperado_total, esperado_por


PAGE_SIZE = 30

ESTADOS_TURNO = ("ABIERTO", "CIERRE", "CERRADO")


# =========================
# ✅ Helpers rol (ocultar BD)
# =========================
def _role_name(user) -> str:
    """
    Intenta inferir el nombre del rol de forma robusta:
    - user.rol (str o FK con .nombre/.name)
    - user.role
    - user.perfil.rol, etc.
    - grupos de Django (si aplicara)
    """
    for key in ("rol", "rolid", "role", "perfil", "cargo"):
        obj = getattr(user, key, None)
        if not obj:
            continue
        if isinstance(obj, str):
            return obj
        for attr in ("nombre", "name", "rol", "tipo"):
            if hasattr(obj, attr):
                try:
                    v = getattr(obj, attr)
                    if v:
                        return str(v)
                except Exception:
                    pass
        try:
            return str(obj)
        except Exception:
            pass

    try:
        g = user.groups.first()
        if g:
            return str(g.name)
    except Exception:
        pass

    return ""


def _hide_bd_cols_for_user(user) -> bool:
    # ✅ Cajero y Auxiliar NO deben ver columnas BD
    try:
        if user.groups.filter(name__in=["Cajero", "Auxiliar"]).exists():
            return True
    except Exception:
        pass
    return _role_name(user).strip().lower() in {"cajero", "auxiliar"}


# =========================
# Helpers num / fechas (admin)
# =========================
def _to_dec(v, default=Decimal("0.00")):
    try:
        s = str(v).strip()
        if s == "":
            return default
        s = s.replace(" ", "")
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        elif "." in s and s.rsplit(".", 1)[-1].isdigit() and len(s.rsplit(".", 1)[-1]) == 3:
            s = s.replace(".", "")
        value = Decimal(s)
        if not value.is_finite():
            return default
        return value.quantize(Decimal("0.01"))
    except Exception:
        return default


def _iso_dt(dt):
    if not dt:
        return None
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M:%S")


def _iso_dt_local_input(dt):
    """Para <input type="datetime-local">"""
    if not dt:
        return ""
    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M")


def _require_admin(user):
    return is_web_master_role(user) or is_permission_admin(user)


def _can_admin_turnos(user):
    return _require_admin(user) or user_can_access_url_name(user, "api_admin_turno_delete")


def _can_edit_turnos(user):
    return _can_admin_turnos(user) or user_can_access_url_name(user, "turnos_caja_admin")


def _recalc_turno_from_medios(turno):
    """
    ✅ REGLA AJUSTADA:
      - deuda_total = SUMA SOLO de diferencias negativas (diff < 0), queda NEGATIVA o 0
      - diferencia_total = sum(contado) - sum(esperado)  (neto)
    """
    medios = list(TurnoCajaMedio.objects.filter(turno=turno))

    esperado_total = Decimal("0.00")
    ventas_total = Decimal("0.00")

    esperado_ef = Decimal("0.00")
    contado_ef = Decimal("0.00")

    deuda_total = Decimal("0.00")  # ✅ suma SOLO negativos

    for m in medios:
        metodo_norm = _normalize_metodo(m.metodo)
        if metodo_norm in INTERNAL_PAYMENT_CODES:
            m.diferencia = Decimal("0.00")
            m.save(update_fields=["diferencia"])
            continue

        esp = (m.esperado or Decimal("0.00")).quantize(Decimal("0.01"))
        con = (m.contado or Decimal("0.00")).quantize(Decimal("0.01")) if m.contado is not None else Decimal("0.00")

        esperado_total += esp
        ventas_total += con

        if metodo_norm == CASH_PAYMENT_CODE:
            esperado_ef = esp
            contado_ef = con

        diff = (con - esp).quantize(Decimal("0.01"))
        m.diferencia = diff
        m.save(update_fields=["diferencia"])

        if diff < 0:
            deuda_total += diff  # ✅ solo negativos

    diferencia_total = (ventas_total - esperado_total).quantize(Decimal("0.01"))
    deuda_total = deuda_total.quantize(Decimal("0.01"))  # negativo o 0

    turno.esperado_total = esperado_total
    turno.ventas_total = ventas_total
    turno.ventas_efectivo = contado_ef
    turno.ventas_no_efectivo = (ventas_total - contado_ef).quantize(Decimal("0.01"))
    turno.diferencia_total = diferencia_total
    turno.deuda_total = deuda_total
    turno.diferencia_efectivo = (contado_ef - esperado_ef).quantize(Decimal("0.01"))

    turno.save(update_fields=[
        "esperado_total", "ventas_total", "ventas_efectivo", "ventas_no_efectivo",
        "diferencia_total", "deuda_total", "diferencia_efectivo"
    ])


# =========================
# Página dashboard
# =========================
@method_decorator(login_required, name="dispatch")
class TurnosCajaDashboardView(View):
    template_name = "turnos_caja_dashboard.html"

    def get(self, request: HttpRequest):
        return render(request, self.template_name, {
            "can_edit_turnos": _can_edit_turnos(request.user),
        })


# =========================
# Autocomplete punto de pago
# =========================
@method_decorator(login_required, name="dispatch")
class PuntoPagoAutocompleteSimple(View):
    def get(self, request: HttpRequest):
        term = (request.GET.get("term") or "").strip()
        qs = PuntosPago.objects.all().order_by("nombre")
        if term:
            qs = qs.filter(nombre__icontains=term)
        data = [{"id": p.pk, "text": p.nombre} for p in qs[:30]]
        return JsonResponse({"results": data})


# =========================
# API: listar turnos en curso
# =========================
@method_decorator(login_required, name="dispatch")
class TurnosCajaListAPI(View):
    def get(self, request: HttpRequest):
        pp_id = request.GET.get("puntopago_id")
        estado = (request.GET.get("estado") or "").strip().upper()  # "", ABIERTO, CIERRE

        qs = TurnoCaja.objects.exclude(estado="CERRADO").select_related("puntopago", "cajero").order_by("-inicio")

        if pp_id and str(pp_id).isdigit():
            qs = qs.filter(puntopago_id=int(pp_id))
        if estado in {"ABIERTO", "CIERRE"}:
            qs = qs.filter(estado=estado)

        out = []
        for t in qs[:200]:
            out.append({
                "id": t.id,
                "estado": t.estado,
                "puntopago": getattr(t.puntopago, "nombre", str(t.puntopago_id)),
                "cajero": getattr(t.cajero, "nombreusuario", str(t.cajero_id)),
                "inicio": timezone.localtime(t.inicio).strftime("%Y-%m-%d %H:%M:%S") if t.inicio else None,
                "cierre_iniciado": timezone.localtime(t.cierre_iniciado).strftime("%Y-%m-%d %H:%M:%S") if t.cierre_iniciado else None,
            })

        return JsonResponse({"success": True, "turnos": out})


# =========================
# API: iniciar cierre (set cierre_iniciado + generar esperados)
# =========================
@method_decorator(login_required, name="dispatch")
class TurnoCajaIniciarCierreAPI(View):
    @transaction.atomic
    def post(self, request: HttpRequest, turno_id: int):
        turno = get_object_or_404(TurnoCaja.objects.select_for_update(), pk=turno_id)
        if not _can_operate_turno(request.user, turno):
            return JsonResponse({"success": False, "error": "No puedes operar un turno de otro cajero."}, status=403)
        if turno.estado == "ABIERTO":
            try:
                ptm_cash_pool.assert_received(turno)
            except DjangoValidationError as exc:
                return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        from .services.hybrid import assert_turn_released
        try:
            assert_turn_released(turno.pk)
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        if turno.estado == "CERRADO":
            return JsonResponse({"success": False, "error": "El turno ya está cerrado."}, status=400)

        if not turno.cierre_iniciado:
            turno.cierre_iniciado = timezone.now()
            turno.estado = "CIERRE"
            turno.save(update_fields=["cierre_iniciado", "estado"])

        esperado_total, esperado_por = _calcular_esperados_por_metodo(
            pp_id=turno.puntopago_id,
            start_dt=turno.inicio,
            end_dt=turno.cierre_iniciado,
            turno=turno,
        )

        _sync_turno_medios_esperados(
            turno,
            esperado_por,
            reset_contados=False,
        )

        turno.esperado_total = esperado_total
        turno.save(update_fields=["esperado_total"])

        medios = _medios_payload(turno)

        return JsonResponse({
            "success": True,
            "bolsa_ptm": ptm_cash_pool.payload(turno),
            "turno": {
                "id": turno.id,
                "estado": turno.estado,
                "puntopago": getattr(turno.puntopago, "nombre", str(turno.puntopago_id)),
                "cajero": getattr(turno.cajero, "nombreusuario", str(turno.cajero_id)),
                "inicio": timezone.localtime(turno.inicio).strftime("%Y-%m-%d %H:%M:%S"),
                "cierre_iniciado": timezone.localtime(turno.cierre_iniciado).strftime("%Y-%m-%d %H:%M:%S"),
                "saldo_apertura_efectivo": float(turno.saldo_apertura_efectivo or 0),
                "esperado_total": float(turno.esperado_total or 0),
            },
            "medios": medios,
            # ✅ para el front
            "hide_bd_cols": _hide_bd_cols_for_user(request.user),
        })


# =========================
# API: snapshot (para continuar cierres ya iniciados)
# =========================
@method_decorator(login_required, name="dispatch")
class TurnoCajaSnapshotAPI(View):
    def get(self, request: HttpRequest, turno_id: int):
        turno = get_object_or_404(TurnoCaja.objects.select_related("puntopago", "cajero"), pk=turno_id)

        if turno.estado == "CERRADO":
            return JsonResponse({"success": False, "error": "El turno ya está cerrado."}, status=400)

        if not turno.cierre_iniciado:
            return JsonResponse({"success": False, "error": "Este turno aún no tiene cierre iniciado."}, status=400)

        medios_rows = list(TurnoCajaMedio.objects.filter(turno=turno))
        medios_by_code = {
            _normalize_metodo(m.metodo): m
            for m in medios_rows
            if _normalize_metodo(m.metodo) not in INTERNAL_PAYMENT_CODES
        }
        codes = _turn_payment_method_codes(existing_codes=medios_by_code)
        labels = _turn_payment_method_labels(codes)
        medios = []
        for code in codes:
            medio = medios_by_code.get(code)
            medios.append({
                "metodo": code,
                "label": _turn_method_label(code, labels=labels),
                "esperado": float(medio.esperado or 0) if medio else 0.0,
                "contado": (
                    float(medio.contado)
                    if medio is not None and medio.contado is not None
                    else None
                ),
                "diferencia": float(medio.diferencia or 0) if medio else 0.0,
            })

        return JsonResponse({
            "success": True,
            "turno": {
                "id": turno.id,
                "estado": turno.estado,
                "puntopago": getattr(turno.puntopago, "nombre", str(turno.puntopago_id)),
                "cajero": getattr(turno.cajero, "nombreusuario", str(turno.cajero_id)),
                "inicio": timezone.localtime(turno.inicio).strftime("%Y-%m-%d %H:%M:%S") if turno.inicio else None,
                "cierre_iniciado": timezone.localtime(turno.cierre_iniciado).strftime("%Y-%m-%d %H:%M:%S") if turno.cierre_iniciado else None,
                "saldo_apertura_efectivo": float(turno.saldo_apertura_efectivo or 0),
                "esperado_total": float(turno.esperado_total or 0),
                "efectivo_real": float(turno.efectivo_real or 0) if turno.efectivo_real is not None else None,
                "ventas_total": float(turno.ventas_total or 0),
                "deuda_total": float(turno.deuda_total or 0),
            },
            "medios": medios,
            "hide_bd_cols": _hide_bd_cols_for_user(request.user),
        })


# =========================
# API: cerrar turno (guardar contados + diferencias + fin)
# =========================
@method_decorator(login_required, name="dispatch")
class TurnoCajaCerrarAPI(View):
    @transaction.atomic
    def post(self, request: HttpRequest, turno_id: int):
        turno = get_object_or_404(TurnoCaja.objects.select_for_update(), pk=turno_id)

        if not _can_operate_turno(request.user, turno):
            return JsonResponse({"success": False, "error": "No puedes cerrar otro turno."}, status=403)
        try:
            ptm_cash_pool.assert_delivered(turno)
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        from .services.hybrid import assert_turn_released
        try:
            assert_turn_released(turno.pk)
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        if turno.estado == "CERRADO":
            return JsonResponse({"success": False, "error": "El turno ya está cerrado."}, status=400)
        if not turno.cierre_iniciado:
            return JsonResponse({"success": False, "error": "Primero inicia el cierre."}, status=400)

        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"success": False, "error": "JSON inválido."}, status=400)
        if not isinstance(payload, dict):
            return JsonResponse(
                {"success": False, "error": "El cuerpo JSON debe ser un objeto."},
                status=400,
            )

        efectivo_entregado = _to_dec(payload.get("efectivo_entregado"), Decimal("0.00"))
        if efectivo_entregado < 0:
            return JsonResponse(
                {"success": False, "error": "El efectivo entregado no puede ser negativo."},
                status=400,
            )
        contados_in = payload.get("contados") or {}
        if not isinstance(contados_in, dict):
            return JsonResponse(
                {"success": False, "error": "contados debe ser un objeto."},
                status=400,
            )

        esperado_total, esperado_por = _calcular_esperados_por_metodo(
            pp_id=turno.puntopago_id,
            start_dt=turno.inicio,
            end_dt=turno.cierre_iniciado,
            turno=turno,
        )
        _sync_turno_medios_esperados(turno, esperado_por, reset_contados=False)

        medios_rows = list(
            TurnoCajaMedio.objects.select_for_update().filter(turno=turno)
        )
        medios_db = {
            _normalize_metodo(m.metodo): m
            for m in medios_rows
            if _normalize_metodo(m.metodo) not in INTERNAL_PAYMENT_CODES
        }
        if CASH_PAYMENT_CODE not in medios_db:
            return JsonResponse(
                {"success": False, "error": "El turno no tiene configurado Efectivo."},
                status=409,
            )

        contados = {}
        for raw_method, raw_value in contados_in.items():
            method = _normalize_metodo(raw_method)
            if (
                not method
                or method in INTERNAL_PAYMENT_CODES
                or method == CASH_PAYMENT_CODE
                or method not in medios_db
            ):
                return JsonResponse(
                    {"success": False, "error": "Hay un medio de pago no valido para este turno."},
                    status=400,
                )
            if method in contados:
                return JsonResponse(
                    {"success": False, "error": "Hay un medio de pago repetido."},
                    status=400,
                )
            value = _to_dec(raw_value, Decimal("0.00"))
            contados[method] = max(value, Decimal("0.00"))

        base = turno.saldo_apertura_efectivo or Decimal("0.00")
        efectivo_contado = (efectivo_entregado - base).quantize(Decimal("0.01"))

        ventas_no_efectivo_real = Decimal("0.00")
        for m in medios_rows:
            metodo = _canon_metodo(m.metodo)
            if metodo in INTERNAL_PAYMENT_CODES:
                continue

            if metodo == CASH_PAYMENT_CODE:
                m.contado = efectivo_contado
            else:
                v = contados.get(metodo, Decimal("0.00"))
                m.contado = v
                ventas_no_efectivo_real += v

            m.diferencia = (m.contado or Decimal("0.00")) - (m.esperado or Decimal("0.00"))
            m.save(update_fields=["contado", "diferencia"])

        ventas_total_real = (ventas_no_efectivo_real + efectivo_contado).quantize(Decimal("0.01"))
        diferencia_total = (ventas_total_real - esperado_total).quantize(Decimal("0.01"))

        # ✅ deuda_total = SUMA SOLO de negativos por medio (diff < 0). Queda NEGATIVA o 0.
        deuda_total = Decimal("0.00")
        for m in medios_rows:
            if _normalize_metodo(m.metodo) in INTERNAL_PAYMENT_CODES:
                continue
            diff = (m.diferencia or Decimal("0.00")).quantize(Decimal("0.01"))
            if diff < 0:
                deuda_total += diff
        deuda_total = deuda_total.quantize(Decimal("0.01"))

        turno.ventas_total = ventas_total_real
        turno.ventas_efectivo = efectivo_contado
        turno.ventas_no_efectivo = ventas_no_efectivo_real

        turno.esperado_total = esperado_total
        turno.efectivo_real = efectivo_entregado

        turno.diferencia_total = diferencia_total
        turno.diferencia_efectivo = (
            efectivo_contado
            - esperado_por.get(CASH_PAYMENT_CODE, Decimal("0.00"))
        ).quantize(Decimal("0.01"))

        turno.deuda_total = deuda_total

        turno.fin = timezone.now()
        turno.estado = "CERRADO"
        turno.save(update_fields=[
            "ventas_total","ventas_efectivo","ventas_no_efectivo",
            "esperado_total","efectivo_real","diferencia_total","diferencia_efectivo",
            "deuda_total","fin","estado"
        ])

        return JsonResponse({
            "success": True,
            "turno_id": turno.id,
            "ventas_total": float(turno.ventas_total or 0),
            "esperado_total": float(turno.esperado_total or 0),
            "diferencia_total": float(turno.diferencia_total or 0),
            "deuda_total": float(turno.deuda_total or 0),  # negativo o 0
            "bolsa_ptm": ptm_cash_pool.payload(turno),
            "hide_bd_cols": _hide_bd_cols_for_user(request.user),
        })


# =========================
# Recuperar o iniciar (tu endpoint actual)
# =========================
def _resolve_turno_cajero(usuario_id, usuario_nombre):
    """Resuelve el cajero aunque el gestor de contraseñas omita el ID oculto."""
    usuario_id = (usuario_id or "").strip()
    usuario_nombre = (usuario_nombre or "").strip()

    if not usuario_id and not usuario_nombre:
        return None, "Selecciona un cajero."

    if usuario_id:
        if not usuario_id.isdigit():
            return None, "El cajero seleccionado no es válido."
        cajero = Usuario.objects.filter(pk=int(usuario_id)).first()
    else:
        cajero = Usuario.objects.filter(nombreusuario=usuario_nombre).first()

    if cajero is None:
        return None, "El cajero seleccionado no existe."

    if usuario_nombre and usuario_nombre != str(cajero.nombreusuario).strip():
        return None, "El cajero seleccionado no coincide con el usuario mostrado."

    return cajero, None


class TurnoCajaRecuperarOIniciarView(LoginRequiredMixin, View):
    @protect_business("open")
    @transaction.atomic
    def post(self, request: HttpRequest):
        if not locked_feature_enabled(TURN_REQUIRED_FEATURE):
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "El inicio manual de turnos está desactivado en la "
                        "configuración del sistema."
                    ),
                    "feature_disabled": TURN_REQUIRED_FEATURE,
                },
                status=409,
            )

        action = (request.POST.get("action") or "").strip()
        if action != "recuperar_o_iniciar":
            return JsonResponse({"success": False, "error": "Acción inválida."}, status=400)

        puntopago_id = (request.POST.get("puntopago_id") or "").strip()
        usuario_id   = (request.POST.get("usuario_id") or request.POST.get("cajero_id") or "").strip()
        usuario_nombre = (request.POST.get("cajero_nombre") or "").strip()
        password     = request.POST.get("password", "")
        base_str     = (request.POST.get("saldo_apertura_efectivo") or "0").strip()

        if not puntopago_id.isdigit():
            return JsonResponse({"success": False, "error": "Falta puntopago_id."}, status=400)
        cajero, cajero_error = _resolve_turno_cajero(usuario_id, usuario_nombre)
        if cajero_error:
            return JsonResponse({"success": False, "error": cajero_error}, status=400)

        base = _to_dec(base_str, Decimal("0.00"))
        if base < 0:
            base = Decimal("0.00")

        pp = get_object_or_404(PuntosPago.objects.select_for_update(), pk=int(puntopago_id))

        if not _can_operate_cajero(request.user, cajero):
            return JsonResponse({"success": False, "error": "No puedes iniciar o retomar turno para otro cajero."}, status=403)

        if not _can_use_payment_point_for_turn(request.user, cajero, pp):
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "El punto de pago no pertenece a la sucursal asignada "
                        "al cajero."
                    ),
                },
                status=403,
            )

        if not _password_ok(cajero, password):
            return JsonResponse({"success": False, "error": "Contraseña incorrecta."}, status=403)

        turno = (TurnoCaja.objects
                 .select_for_update()
                 .select_related("puntopago", "cajero")
                 .filter(puntopago=pp, estado__in=["ABIERTO", "CIERRE"])
                 .order_by("-inicio")
                 .first())

        if turno:
            if turno.cajero_id != cajero.pk:
                return JsonResponse({
                    "success": False,
                    "error": (
                        "Este punto de pago ya tiene un turno activo "
                        f"para {_turno_label_usuario(turno.cajero)}."
                    ),
                    "turno_id": turno.pk,
                    "estado": turno.estado,
                }, status=409)

            if turno.estado == "CIERRE":
                expected, esperado_total, esperado_efectivo, esperado_no_efectivo = _expected_por_metodo(turno)
                _sync_turno_medios_esperados(turno, expected, reset_contados=False)
                auto_confirmados = _auto_confirmados_por_metodo(turno)
                manuales_sin_api = _manuales_sin_api_por_metodo(turno)
                turno.esperado_total = esperado_total
                turno.ventas_total = esperado_total
                turno.ventas_efectivo = esperado_efectivo
                turno.ventas_no_efectivo = esperado_no_efectivo
                turno.save(update_fields=["esperado_total", "ventas_total", "ventas_efectivo", "ventas_no_efectivo"])
                return JsonResponse({
                    "success": True,
                    "msg": "Turno retomado.",
                    "modo": "RETOMADO",
                    "bolsa_ptm": ptm_cash_pool.payload(turno),
                    "turno_id": turno.pk,
                    "estado": turno.estado,
                    "inicio": _iso_dt(turno.inicio),
                    "cierre_iniciado": _iso_dt(turno.cierre_iniciado) if turno.cierre_iniciado else None,
                    "cierre_intento": close_progress.attempt_id(turno),
                    "base": float(turno.saldo_apertura_efectivo or 0),
                    "puntopago": {"id": turno.puntopago_id, "nombre": getattr(turno.puntopago, "nombre", str(turno.puntopago_id))},
                    "cajero": {"id": turno.cajero_id, "nombreusuario": _turno_label_usuario(turno.cajero)},
                    "esperado_total": float(esperado_total),
                    "medios": _medios_payload(
                        turno,
                        auto_confirmados=auto_confirmados,
                        manuales_sin_api=manuales_sin_api,
                    ),
                    "auto_confirmados": {k: float(v or 0) for k, v in auto_confirmados.items()},
                    "manuales_sin_api": {
                        k: {"cantidad": int(v.get("cantidad") or 0), "total": float(v.get("total") or 0)}
                        for k, v in manuales_sin_api.items()
                    },
                    "hide_bd_cols": _hide_bd_cols_for_user(request.user),
                })

            return JsonResponse({
                "success": True,
                "msg": "Turno retomado.",
                "modo": "RETOMADO",
                "bolsa_ptm": ptm_cash_pool.payload(turno),
                "turno_id": turno.pk,
                "estado": turno.estado,
                "inicio": _iso_dt(turno.inicio),
                "cierre_iniciado": _iso_dt(turno.cierre_iniciado) if turno.cierre_iniciado else None,
                "cierre_intento": close_progress.attempt_id(turno),
                "base": float(turno.saldo_apertura_efectivo or 0),
                "puntopago": {"id": pp.pk, "nombre": getattr(pp, "nombre", str(pp.pk))},
                "cajero": {"id": cajero.pk, "nombreusuario": getattr(cajero, "nombreusuario", str(cajero.pk))},
                "hide_bd_cols": _hide_bd_cols_for_user(request.user),
            })

        turno = TurnoCaja.objects.create(
            puntopago=pp,
            cajero=cajero,
            saldo_apertura_efectivo=base,
            estado="ABIERTO",
        )

        return JsonResponse({
            "success": True,
            "msg": "Turno creado.",
            "modo": "CREADO",
            "bolsa_ptm": ptm_cash_pool.payload(turno),
            "turno_id": turno.pk,
            "estado": turno.estado,
            "inicio": _iso_dt(turno.inicio),
            "base": float(turno.saldo_apertura_efectivo or 0),
            "puntopago": {"id": pp.pk, "nombre": getattr(pp, "nombre", str(pp.pk))},
            "cajero": {"id": cajero.pk, "nombreusuario": getattr(cajero, "nombreusuario", str(cajero.pk))},
            "hide_bd_cols": _hide_bd_cols_for_user(request.user),
        })


# =========================
# Dashboard extra APIs (las que pegaste)
# =========================
@method_decorator(login_required, name="dispatch")
class TurnosCajaDashboardListAPI(View):
    def get(self, request: HttpRequest):
        estado = (request.GET.get("estado") or "ALL").strip().upper()
        q = (request.GET.get("q") or "").strip()
        pp_id = (request.GET.get("puntopago_id") or "").strip()
        cajero_id = (request.GET.get("cajero_id") or "").strip()
        date_from = (request.GET.get("date_from") or "").strip()
        date_to   = (request.GET.get("date_to") or "").strip()

        page = max(1, int(request.GET.get("page") or 1))
        page_size = min(max(10, int(request.GET.get("page_size") or 25)), 200)

        qs = (TurnoCaja.objects.select_related("puntopago", "cajero").all().order_by("-inicio"))

        if estado in {"ABIERTO", "CIERRE", "CERRADO"}:
            qs = qs.filter(estado=estado)

        if pp_id.isdigit():
            qs = qs.filter(puntopago_id=int(pp_id))
        if cajero_id.isdigit():
            qs = qs.filter(cajero_id=int(cajero_id))

        if date_from:
            qs = qs.filter(inicio__date__gte=date_from)
        if date_to:
            qs = qs.filter(inicio__date__lte=date_to)

        if q:
            qs = qs.filter(Q(puntopago__nombre__icontains=q) | Q(cajero__nombreusuario__icontains=q))

        total = qs.count()
        start = (page - 1) * page_size
        end = start + page_size

        items = []
        for t in qs[start:end]:
            items.append({
                "id": t.id,
                "estado": t.estado,
                "puntopago": getattr(t.puntopago, "nombre", str(t.puntopago_id)),
                "cajero": getattr(t.cajero, "nombreusuario", str(t.cajero_id)),
                "inicio": _iso_dt(t.inicio),
                "cierre_iniciado": _iso_dt(t.cierre_iniciado),
                "fin": _iso_dt(t.fin),
                "base": float(getattr(t, "saldo_apertura_efectivo", Decimal("0")) or 0),
                "esperado_total": float(getattr(t, "esperado_total", Decimal("0")) or 0),
                "ventas_total": float(getattr(t, "ventas_total", Decimal("0")) or 0),
                "diferencia_total": float(getattr(t, "diferencia_total", Decimal("0")) or 0),
                "deuda_total": float(getattr(t, "deuda_total", Decimal("0")) or 0),
            })

        return JsonResponse({
            "success": True,
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_more": end < total,
            "items": items,
        })


@method_decorator(login_required, name="dispatch")
class TurnoCajaDashboardDetailAPI(View):
    def get(self, request: HttpRequest, turno_id: int):
        from .services.close_payments import payload as payment_details_payload
        compute_expected = (request.GET.get("compute_expected") or "0").strip() == "1"

        turno = get_object_or_404(TurnoCaja.objects.select_related("puntopago", "cajero"), pk=turno_id)

        esperado_total_calc = None
        esperado_por_calc = None
        if compute_expected:
            end_dt = turno.cierre_iniciado or (turno.fin if turno.estado == "CERRADO" else timezone.now())
            esperado_total_calc, esperado_por_calc = _calcular_esperados_por_metodo(
                pp_id=turno.puntopago_id,
                start_dt=turno.inicio,
                end_dt=end_dt,
                turno=turno,
            )

        medios_list = list(TurnoCajaMedio.objects.filter(turno=turno))
        medios_by_code = {
            _normalize_metodo(medio.metodo): medio
            for medio in medios_list
            if _normalize_metodo(medio.metodo) not in INTERNAL_PAYMENT_CODES
        }
        codes = _turn_payment_method_codes(
            expected=esperado_por_calc,
            existing_codes=medios_by_code,
        )
        labels = _turn_payment_method_labels(codes)

        medios_out = []
        for metodo in codes:
            medio = medios_by_code.get(metodo)
            esperado = medio.esperado or Decimal("0.00") if medio else Decimal("0.00")
            contado = medio.contado if medio else None
            diferencia = medio.diferencia or Decimal("0.00") if medio else Decimal("0.00")

            esperado_calc = None
            if esperado_por_calc is not None:
                esperado_calc = esperado_por_calc.get(metodo, Decimal("0.00"))

            medios_out.append({
                "metodo": metodo,
                "label": _turn_method_label(metodo, labels=labels),
                "esperado_bd": float(esperado),
                "esperado_calc": float(esperado_calc) if esperado_calc is not None else None,
                "contado": float(contado) if contado is not None else None,
                "diferencia": float(diferencia),
            })

        out = {
            "success": True,
            "bolsa_ptm": ptm_cash_pool.payload(turno, admin=_can_edit_turnos(request.user)),
            "pagos_cierre": payment_details_payload(turno),
            "turno": {
                "id": turno.id,
                "estado": turno.estado,
                "puntopago": getattr(turno.puntopago, "nombre", str(turno.puntopago_id)),
                "cajero": getattr(turno.cajero, "nombreusuario", str(turno.cajero_id)),
                "inicio": _iso_dt(turno.inicio),
                "cierre_iniciado": _iso_dt(turno.cierre_iniciado),
                "fin": _iso_dt(turno.fin),
                "base": float(getattr(turno, "saldo_apertura_efectivo", Decimal("0")) or 0),
                "facturas_pagadas": str(sum((medio.contado or Decimal("0") for medio in medios_list
                    if _normalize_metodo(medio.metodo) == FACTURAS_PAGADAS_METODO), Decimal("0.00"))),
                "esperado_total_bd": float(getattr(turno, "esperado_total", Decimal("0")) or 0),
                "ventas_total": float(getattr(turno, "ventas_total", Decimal("0")) or 0),
                "diferencia_total": float(getattr(turno, "diferencia_total", Decimal("0")) or 0),
                "deuda_total": float(getattr(turno, "deuda_total", Decimal("0")) or 0),
                "efectivo_real": float(getattr(turno, "efectivo_real", Decimal("0")) or 0) if getattr(turno, "efectivo_real", None) is not None else None,
            },
            "medios": medios_out,
        }

        if compute_expected:
            out["expected_calc"] = {"esperado_total_calc": float(esperado_total_calc or 0)}

        return JsonResponse(out)


# =========================
# Admin Page + APIs (las que pegaste)
# =========================
class TurnosCajaAdminPageView(LoginRequiredMixin, View):
    template_name = "turnos_caja_admin.html"

    def get(self, request: HttpRequest):
        if not _can_edit_turnos(request.user):
            return HttpResponseForbidden("No tienes permiso para editar turnos de caja.")
        return render(request, self.template_name, {
            "can_delete_turnos": _can_admin_turnos(request.user),
        })


class TurnoCajaAdminDetailAPI(LoginRequiredMixin, View):
    def get(self, request: HttpRequest, turno_id: int):
        from .services.close_payments import payload as payment_details_payload
        if not _can_edit_turnos(request.user):
            return JsonResponse({"success": False, "error": "No tienes permiso para editar turnos."}, status=403)
        turno = get_object_or_404(TurnoCaja.objects.select_related("puntopago", "cajero"), pk=turno_id)
        medios_rows = list(TurnoCajaMedio.objects.filter(turno=turno))
        facturas_pagadas = sum(
            (
                medio.contado or Decimal("0.00")
                for medio in medios_rows
                if _normalize_metodo(medio.metodo) == FACTURAS_PAGADAS_METODO
            ),
            Decimal("0.00"),
        )
        medios = {
            _normalize_metodo(medio.metodo): medio
            for medio in medios_rows
            if _normalize_metodo(medio.metodo) not in INTERNAL_PAYMENT_CODES
        }
        codes = _turn_payment_method_codes(existing_codes=medios)
        labels = _turn_payment_method_labels(codes)
        if turno.estado == "CERRADO":
            codes = [code for code in codes if code in medios]

        return JsonResponse({
            "success": True,
            "bolsa_ptm": ptm_cash_pool.payload(turno, admin=True),
            "pagos_cierre": payment_details_payload(turno),
            "turno": {
                "ptm": resumen_ptm_json(turno),
                "id": turno.id,
                "estado": turno.estado,
                "puntopago": getattr(turno.puntopago, "nombre", str(turno.puntopago_id)),
                "cajero": getattr(turno.cajero, "nombreusuario", str(turno.cajero_id)),
                "inicio": _iso_dt(turno.inicio),
                "cierre_iniciado": _iso_dt(turno.cierre_iniciado),
                "cierre_intento": close_progress.attempt_id(turno),
                "fin": _iso_dt(turno.fin),
                "inicio_local": _iso_dt_local_input(turno.inicio),
                "cierre_iniciado_local": _iso_dt_local_input(turno.cierre_iniciado),
                "fin_local": _iso_dt_local_input(turno.fin),
                "facturas_pagadas": float(facturas_pagadas),
                "saldo_apertura_efectivo": float(getattr(turno, "saldo_apertura_efectivo", Decimal("0")) or 0),
                "efectivo_real": float(getattr(turno, "efectivo_real", Decimal("0")) or 0) if getattr(turno, "efectivo_real", None) is not None else None,
                "esperado_total": float(getattr(turno, "esperado_total", Decimal("0")) or 0),
                "ventas_total": float(getattr(turno, "ventas_total", Decimal("0")) or 0),
                "ventas_efectivo": float(getattr(turno, "ventas_efectivo", Decimal("0")) or 0),
                "ventas_no_efectivo": float(getattr(turno, "ventas_no_efectivo", Decimal("0")) or 0),
                "diferencia_total": float(getattr(turno, "diferencia_total", Decimal("0")) or 0),
                "deuda_total": float(getattr(turno, "deuda_total", Decimal("0")) or 0),
                "diferencia_efectivo": float(getattr(turno, "diferencia_efectivo", Decimal("0")) or 0),
            },
            "medios": [
                {
                    "id": m.pk if m else None,
                    "metodo": code,
                    "label": _turn_method_label(code, labels=labels),
                    "esperado": float(m.esperado or 0) if m else 0,
                    "contado": float(m.contado) if m and m.contado is not None else None,
                    "diferencia": float(m.diferencia or 0) if m else 0,
                }
                for code in codes
                for m in [medios.get(code)]
            ]
        })


class TurnoCajaAdminUpdateAPI(LoginRequiredMixin, View):
    @transaction.atomic
    def post(self, request: HttpRequest, turno_id: int):
        if not _can_edit_turnos(request.user):
            return JsonResponse({"success": False, "error": "No tienes permiso para editar turnos."}, status=403)

        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"success": False, "error": "JSON inválido."}, status=400)
        if not isinstance(payload, dict):
            return JsonResponse(
                {"success": False, "error": "El cuerpo JSON debe ser un objeto."},
                status=400,
            )

        estado = payload.get("estado", "")
        if not isinstance(estado, str) or (estado.strip().upper() not in (*ESTADOS_TURNO, "")):
            return JsonResponse({"success": False, "error": "Estado inválido."}, status=400)
        estado = estado.strip().upper()

        # El orden global de bloqueos es configuración → turno. De esta forma
        # una edición administrativa no puede reabrir turnos mientras las
        # ventas operan en modo directo.
        if (
            estado in {"ABIERTO", "CIERRE"}
            and not locked_feature_enabled(TURN_REQUIRED_FEATURE)
        ):
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "No se puede reabrir un turno mientras el control de "
                        "turnos está desactivado."
                    ),
                    "feature_disabled": TURN_REQUIRED_FEATURE,
                },
                status=409,
            )

        # El inicio normal también bloquea primero el punto y luego el turno.
        punto_id = get_object_or_404(TurnoCaja.objects.only("puntopago_id"), pk=turno_id).puntopago_id
        get_object_or_404(PuntosPago.objects.select_for_update(), pk=punto_id)
        turno = get_object_or_404(TurnoCaja.objects.select_for_update(), pk=turno_id, puntopago_id=punto_id)

        from .models import DesglosePagosCierre
        from .services.close_payments import has_audited_payments

        estado_original = turno.estado
        estado = estado or estado_original
        if (
            payload.get("estado_original", estado_original) != estado_original
            or ("cierre_intento_original" in payload
                and payload["cierre_intento_original"] != close_progress.attempt_id(turno))
        ):
            return JsonResponse({"success": False, "error": "El turno cambió. Vuelve a cargarlo antes de guardar."}, status=409)

        from .services.hybrid import assert_turn_released
        try:
            assert_turn_released(turno.pk)
        except DjangoValidationError as exc:
            return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        if turno.operaciones_ptm.exists() or hasattr(turno, "participacion_bolsa_ptm") or turno.conteos_ptm.exists():
            return JsonResponse({
                "success": False,
                "error": "Este turno tiene operaciones PTM auditables: no se permite alterar sus fechas, estado o valores manualmente. Usa el cierre normal.",
            }, status=409)

        now = timezone.now()
        zero = Decimal("0.00")
        max_amount = Decimal("9999999999.99")

        def parse_dt_local(key, current):
            raw = payload.get(key)
            if raw in (None, "") or raw == _iso_dt_local_input(current):
                return current  # No truncar segundos al guardar sin cambiar la fecha.
            try:
                naive = timezone.datetime.strptime(raw, "%Y-%m-%dT%H:%M")
                return timezone.make_aware(naive, timezone.get_current_timezone())
            except (ValueError, TypeError):
                raise ValueError("Revisa el formato de las fechas del turno.") from None

        inicio_anterior = turno.inicio
        base_anterior = turno.saldo_apertura_efectivo
        try:
            turno.inicio = parse_dt_local("inicio_local", turno.inicio)
            turno.saldo_apertura_efectivo = _to_dec(payload.get("saldo_apertura_efectivo", base_anterior), None)
            if turno.saldo_apertura_efectivo is None or not zero <= turno.saldo_apertura_efectivo <= max_amount:
                raise ValueError("Ingresa una base de apertura válida de 0 o más.")
        except ValueError as exc:
            return JsonResponse({"success": False, "error": str(exc)}, status=400)

        declarations = DesglosePagosCierre.objects.filter(turno=turno)
        stale_open = estado == estado_original == "ABIERTO" and (
            turno.cierre_iniciado or turno.fin or turno.efectivo_real is not None or turno.real_total is not None
            or turno.medios.filter(contado__isnull=False).exists()
            or close_progress.confirmed_progress(turno) or declarations.exists()
        )
        restart = estado in {"ABIERTO", "CIERRE"} and (
            estado != estado_original or stale_open or (estado == "CIERRE" and not turno.cierre_iniciado)
        )
        manual_close = estado == "CERRADO" and estado_original != "CERRADO"
        if restart or manual_close or (estado == "ABIERTO" and turno.inicio != inicio_anterior):
            if turno.inicio > now:
                return JsonResponse({"success": False, "error": "El inicio del turno no puede quedar en el futuro."}, status=400)
            overlapping = TurnoCaja.objects.filter(puntopago_id=punto_id).exclude(pk=turno.pk).filter(
                Q(estado__in=["ABIERTO", "CIERRE"]) | Q(inicio__gte=turno.inicio) | Q(fin__gt=turno.inicio),
            ).order_by("-inicio").first()
            if overlapping:
                return JsonResponse({"success": False, "error": (
                    f"El turno #{overlapping.pk} usa ese punto de pago en el mismo periodo o después. "
                    "No se cambiaron los estados ni se mezclaron sus ventas."
                )}, status=409)

        if (restart or manual_close) and estado != "ABIERTO":
            try:
                ptm_cash_pool.assert_received(turno)
            except DjangoValidationError as exc:
                return JsonResponse({"success": False, "error": " ".join(exc.messages)}, status=409)

        if restart:
            if has_audited_payments(turno):
                return JsonResponse({"success": False, "error": (
                    "Este turno tiene pagos conciliados con auditoría. No se puede reiniciar su cierre desde aquí."
                )}, status=409)
            turno.estado = estado
            turno.cierre_iniciado = now if estado == "CIERRE" else None
            turno.fin = None
            turno.real_total = turno.efectivo_real = None
            turno.diferencia_total = turno.diferencia_efectivo = turno.deuda_total = zero
            expected, turno.esperado_total, turno.ventas_efectivo, turno.ventas_no_efectivo = _expected_por_metodo(turno)
            turno.ventas_total = turno.esperado_total
            turno.save()
            turno.medios.update(esperado=zero, contado=None, diferencia=zero)
            if estado == "CIERRE":
                _sync_turno_medios_esperados(turno, expected, reset_contados=True)
            declarations.delete()
            close_progress.restart(turno, request.user)
            return JsonResponse({"success": True, "msg": (
                "Turno abierto. El próximo cierre empezará desde el primer paso."
                if estado == "ABIERTO" else "Cierre iniciado desde el primer paso."
            )})

        if estado == "ABIERTO":
            turno.save(update_fields=["inicio", "saldo_apertura_efectivo"])
            return JsonResponse({"success": True, "msg": "Datos de apertura actualizados."})
        if estado == "CIERRE":
            if turno.inicio != inicio_anterior or turno.saldo_apertura_efectivo != base_anterior:
                return JsonResponse({"success": False, "error": "Reabre el turno para corregir la apertura y empezar un cierre nuevo."}, status=409)
            return JsonResponse({"success": True, "msg": "El cierre en curso conserva sus pasos confirmados."})

        if manual_close and (
            close_progress.confirmed_progress(turno) or has_audited_payments(turno) or declarations.exists()
            or turno.medios.filter(metodo__iexact=FACTURAS_PAGADAS_METODO, contado__isnull=False).exclude(contado=0).exists()
        ):
            return JsonResponse({"success": False, "error": (
                "El turno ya tiene pagos o conteos declarados. Completa el cierre normal para conservarlos."
            )}, status=409)

        try:
            fechas_anteriores = (inicio_anterior, turno.cierre_iniciado, turno.fin)
            if manual_close:
                turno.cierre_iniciado = turno.cierre_iniciado if estado_original == "CIERRE" and turno.cierre_iniciado else now
                turno.fin = now
            else:
                turno.cierre_iniciado = parse_dt_local("cierre_iniciado_local", turno.cierre_iniciado)
                turno.fin = parse_dt_local("fin_local", turno.fin)
            fechas_actuales = (turno.inicio, turno.cierre_iniciado, turno.fin)
            fechas = [dt for dt in fechas_actuales if dt is not None]
            if (manual_close or fechas_actuales != fechas_anteriores) and fechas != sorted(fechas):
                raise ValueError("Las fechas deben ir en orden: inicio, inicio de cierre y fin.")
            efectivo = payload.get("efectivo_real", None if manual_close else turno.efectivo_real)
            turno.efectivo_real = None if efectivo in (None, "") else _to_dec(efectivo, None)
            if (efectivo not in (None, "") or manual_close) and (
                turno.efectivo_real is None or not zero <= turno.efectivo_real <= max_amount
            ):
                raise ValueError("Ingresa el efectivo real contado, incluida la base. Escribe 0 si no hay efectivo.")
        except ValueError as exc:
            return JsonResponse({"success": False, "error": str(exc)}, status=400)

        medios_in = payload.get("medios", [])
        if not isinstance(medios_in, list):
            return JsonResponse(
                {"success": False, "error": "medios debe ser una lista."},
                status=400,
            )
        medios_rows = list(
            TurnoCajaMedio.objects.select_for_update().filter(turno=turno)
        )
        medios_db = {
            _normalize_metodo(medio.metodo): medio
            for medio in medios_rows
            if _normalize_metodo(medio.metodo) not in INTERNAL_PAYMENT_CODES
        }
        expected = _expected_por_metodo(turno)[0] if manual_close else {}
        allowed = set(expected) | set(medios_db)
        medios_validated = {}
        for item in medios_in:
            if not isinstance(item, dict):
                return JsonResponse(
                    {"success": False, "error": "Cada medio debe ser un objeto."},
                    status=400,
                )
            metodo = _normalize_metodo(item.get("metodo"))
            if (
                not metodo
                or metodo in INTERNAL_PAYMENT_CODES
                or metodo not in allowed
            ):
                return JsonResponse(
                    {"success": False, "error": "Hay un medio que no pertenece al turno."},
                    status=400,
                )
            if metodo in medios_validated:
                return JsonResponse(
                    {"success": False, "error": "Hay un medio de pago repetido."},
                    status=400,
                )
            esperado = expected.get(metodo, zero) if manual_close else _to_dec(item.get("esperado"), None)
            contado_raw = item.get("contado")
            counted = None if contado_raw in (None, "") else _to_dec(contado_raw, None)
            if esperado is None or abs(esperado) > max_amount or (contado_raw not in (None, "") and (
                counted is None or abs(counted) > max_amount
            )):
                return JsonResponse({"success": False, "error": "Revisa los importes de los medios de pago."}, status=400)
            medios_validated[metodo] = (esperado, counted)

        if manual_close:
            for code, amount in expected.items():
                if code != CASH_PAYMENT_CODE and amount != zero and medios_validated.get(code, (zero, None))[1] is None:
                    return JsonResponse({"success": False, "error": (
                        f"Indica cuánto contaste en {_turn_method_label(code)}. Escribe 0 si no encontraste dinero."
                    )}, status=400)
            medios_validated[CASH_PAYMENT_CODE] = (
                expected[CASH_PAYMENT_CODE], turno.efectivo_real - turno.saldo_apertura_efectivo,
            )
            _sync_turno_medios_esperados(turno, expected, reset_contados=True)
            medios_db = {_normalize_metodo(m.metodo): m for m in turno.medios.all()}
            close_progress.restart(turno, request.user)

        turno.estado = "CERRADO"
        turno.save()

        for code, (esperado, contado) in medios_validated.items():
            m = medios_db[code]
            m.esperado = esperado
            m.contado = contado
            m.save(update_fields=["esperado", "contado"])

        _recalc_turno_from_medios(turno)
        turno.real_total = (turno.efectivo_real + turno.ventas_no_efectivo) if turno.efectivo_real is not None else None
        turno.save(update_fields=["real_total"])

        return JsonResponse({"success": True, "msg": "Turno cerrado con el cuadre indicado." if manual_close else "Turno actualizado y recalculado."})


class TurnoCajaAdminDeleteAPI(LoginRequiredMixin, View):
    @transaction.atomic
    def post(self, request: HttpRequest, turno_id: int):
        if not _can_admin_turnos(request.user):
            return JsonResponse({"success": False, "error": "No tienes permiso para eliminar turnos."}, status=403)
        turno = get_object_or_404(TurnoCaja.objects.select_for_update(), pk=turno_id)

        try:
            # El savepoint evita que queden borrados los medios si una
            # autorización/reintegro protegido impide eliminar el turno.
            with transaction.atomic():
                TurnoCajaMedio.objects.filter(turno=turno).delete()
                turno.delete()
        except ProtectedError:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Este turno tiene ventas, devoluciones o autorizaciones "
                        "auditables y no puede eliminarse."
                    ),
                },
                status=409,
            )

        return JsonResponse({"success": True, "msg": f"Turno #{turno_id} eliminado."})











# ─────────────────────────────────────────────────────────────────────────────
# Página principal
# ─────────────────────────────────────────────────────────────────────────────
class GestionInventarioMasivaView(LoginRequiredMixin, View):
    """
    GET: renderiza la página
    POST:
      - action=save_rows     -> guarda cambios de producto + suma ingresado a inventario
      - action=create_product-> crea producto + crea/actualiza inventario en sucursal
    """
    template_name = "gestion_inventario_masiva.html"

    def get(self, request):
        return render(request, self.template_name, {})

    @transaction.atomic
    def post(self, request):
        action = (request.POST.get("action") or "").strip()

        if action == "save_rows":
            return self._save_rows(request)

        if action == "create_product":
            return self._create_product(request)

        return JsonResponse({"success": False, "error": "Acción inválida."}, status=400)

    # ------------------ helpers conversion ------------------
    def _to_int_or_none(self, v):
        s = (str(v).strip() if v is not None else "")
        if s == "":
            return None
        try:
            return int(s)
        except (ValueError, TypeError):
            return None

    def _to_int_default(self, v, default=0):
        x = self._to_int_or_none(v)
        return default if x is None else x

    def _to_decimal_or_none(self, v):
        s = (str(v).strip() if v is not None else "")
        if s == "":
            return None
        # Permite coma colombiana
        s = s.replace(",", ".")
        try:
            return Decimal(s)
        except (InvalidOperation, ValueError):
            return None

    def _to_decimal_default(self, v, default=Decimal("0")):
        x = self._to_decimal_or_none(v)
        return default if x is None else x

    def _to_float_or_none(self, v):
        s = (str(v).strip() if v is not None else "")
        if s == "":
            return None
        s = s.replace(",", ".")
        try:
            return float(s)
        except (ValueError, TypeError):
            return None

    # ------------------ save rows ------------------
    def _save_rows(self, request):
        sucursal_id = (request.POST.get("sucursal_id") or "").strip()
        payload_raw = request.POST.get("payload") or "[]"

        if not sucursal_id.isdigit():
            return JsonResponse({"success": False, "error": "Sucursal inválida."}, status=400)

        sucursal = get_object_or_404(Sucursal, pk=int(sucursal_id))

        try:
            payload = json.loads(payload_raw)
        except json.JSONDecodeError:
            return JsonResponse({"success": False, "error": "JSON inválido."}, status=400)

        if not isinstance(payload, list):
            return JsonResponse({"success": False, "error": "Payload debe ser lista."}, status=400)

        # Valida el lote completo antes de modificar la primera fila. Devolver
        # un JSON 400 dentro de ``atomic`` no provoca rollback por sí solo, por
        # eso precios, IVA, productos y categorías se comprueban aquí primero.
        parsed_rows = []
        product_ids = []
        seen_product_ids = set()
        for row in payload:
            if not isinstance(row, dict):
                return JsonResponse(
                    {"success": False, "error": "Cada fila debe ser un objeto."},
                    status=400,
                )
            product_id = self._to_int_or_none(row.get("productId"))
            if not product_id:
                return JsonResponse(
                    {"success": False, "error": "Cada fila debe indicar un producto válido."},
                    status=400,
                )
            if product_id in seen_product_ids:
                return JsonResponse(
                    {
                        "success": False,
                        "error": f"El producto #{product_id} está repetido en el lote.",
                    },
                    status=400,
                )
            seen_product_ids.add(product_id)
            product_ids.append(product_id)
            pdata = row.get("producto") or {}
            if not isinstance(pdata, dict):
                return JsonResponse(
                    {"success": False, "error": "Los datos del producto son inválidos."},
                    status=400,
                )
            if "precio" in pdata and self._to_decimal_or_none(pdata.get("precio")) is None:
                return JsonResponse(
                    {"success": False, "error": f"Precio inválido en producto #{product_id}."},
                    status=400,
                )
            if "iva" in pdata and self._to_float_or_none(pdata.get("iva")) is None:
                return JsonResponse(
                    {"success": False, "error": f"IVA inválido en producto #{product_id}."},
                    status=400,
                )
            parsed_rows.append((row, product_id, pdata))

        products_by_id = Producto.objects.select_for_update().in_bulk(product_ids)
        missing_product_ids = sorted(set(product_ids) - set(products_by_id))
        if missing_product_ids:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Los siguientes productos no existen: "
                        + ", ".join(map(str, missing_product_ids))
                        + "."
                    ),
                },
                status=400,
            )

        requested_category_ids = set()
        for _row, product_id, pdata in parsed_rows:
            category_id = (
                self._to_int_or_none(pdata.get("categoria_id"))
                if "categoria_id" in pdata
                else products_by_id[product_id].categoria_id
            )
            if category_id is None:
                return JsonResponse(
                    {
                        "success": False,
                        "error": (
                            f"El producto #{product_id} debe tener una categoría válida."
                        ),
                    },
                    status=400,
                )
            requested_category_ids.add(category_id)

        existing_category_ids = set(
            Categoria.objects.filter(pk__in=requested_category_ids).values_list(
                "pk", flat=True
            )
        )
        missing_category_ids = sorted(
            requested_category_ids - existing_category_ids
        )
        if missing_category_ids:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Las siguientes categorías no existen: "
                        + ", ".join(map(str, missing_category_ids))
                        + "."
                    ),
                },
                status=400,
            )

        updated = 0

        for row, pid, pdata in parsed_rows:
            ingresado_int = self._to_int_default(row.get("ingresado"), default=0)  # puede ser negativo/0
            producto = products_by_id[pid]

            # --------- Producto: map completo según tu SQL ----------
            # nombre (required)
            if hasattr(producto, "nombre") and "nombre" in pdata:
                nombre = (pdata.get("nombre") or "").strip()
                if nombre:
                    producto.nombre = nombre

            # descripcion (nullable)
            if hasattr(producto, "descripcion") and "descripcion" in pdata:
                producto.descripcion = (pdata.get("descripcion") or "").strip() or None

            # codigo_de_barras (nullable)
            if hasattr(producto, "codigo_de_barras") and "codigo_de_barras" in pdata:
                producto.codigo_de_barras = (pdata.get("codigo_de_barras") or "").strip() or None

            # categoria_id (obligatoria cuando viene en el lote)
            if hasattr(producto, "categoria_id") and "categoria_id" in pdata:
                producto.categoria_id = self._to_int_or_none(pdata.get("categoria_id"))

            # precio (required numeric)
            if hasattr(producto, "precio") and "precio" in pdata:
                precio_dec = self._to_decimal_or_none(pdata.get("precio"))
                if precio_dec is None:
                    return JsonResponse({
                        "success": False,
                        "error": f"Precio inválido en producto #{pid}."
                    }, status=400)
                producto.precio = precio_dec

            # precio_anterior (nullable numeric)
            if hasattr(producto, "precio_anterior") and "precio_anterior" in pdata:
                producto.precio_anterior = self._to_decimal_or_none(pdata.get("precio_anterior"))

            # iva (required double precision)
            if hasattr(producto, "iva") and "iva" in pdata:
                iva_f = self._to_float_or_none(pdata.get("iva"))
                if iva_f is None:
                    return JsonResponse({
                        "success": False,
                        "error": f"IVA inválido en producto #{pid}."
                    }, status=400)
                producto.iva = iva_f

            # impuesto_consumo, icui, ibua, rentabilidad (NOT NULL, defaults 0)
            if hasattr(producto, "impuesto_consumo") and "impuesto_consumo" in pdata:
                producto.impuesto_consumo = self._to_decimal_default(pdata.get("impuesto_consumo"), Decimal("0"))

            if hasattr(producto, "icui") and "icui" in pdata:
                producto.icui = self._to_decimal_default(pdata.get("icui"), Decimal("0"))

            if hasattr(producto, "ibua") and "ibua" in pdata:
                producto.ibua = self._to_decimal_default(pdata.get("ibua"), Decimal("0"))

            if hasattr(producto, "rentabilidad") and "rentabilidad" in pdata:
                producto.rentabilidad = self._to_decimal_default(pdata.get("rentabilidad"), Decimal("0"))

            try:
                producto.save()
            except IntegrityError as e:
                transaction.set_rollback(True)
                return JsonResponse({
                    "success": False,
                    "error": f"Error guardando producto #{pid}: {str(e)}"
                }, status=400)

            # --------- Inventario: suma ingresado ----------
            inv, _created = Inventario.objects.select_for_update().get_or_create(
                sucursalid=sucursal,
                productoid_id=pid,
                defaults={"cantidad": 0}
            )
            inv.cantidad = int(inv.cantidad) + ingresado_int
            inv.save(update_fields=["cantidad"])

            updated += 1

        return JsonResponse({"success": True, "updated": updated})

    # ------------------ create product ------------------
    def _create_product(self, request):
        sucursal_id = (request.POST.get("sucursal_id") or "").strip()
        if not sucursal_id.isdigit():
            return JsonResponse({"success": False, "error": "Sucursal inválida."}, status=400)

        sucursal = get_object_or_404(Sucursal, pk=int(sucursal_id))

        # Required:
        nombre = (request.POST.get("nombre") or "").strip()
        precio_dec = self._to_decimal_or_none(request.POST.get("precio"))
        iva_f = self._to_float_or_none(request.POST.get("iva"))

        if not nombre:
            return JsonResponse({"success": False, "error": "El nombre es obligatorio."}, status=400)
        if precio_dec is None:
            return JsonResponse({"success": False, "error": "El precio es obligatorio y debe ser válido."}, status=400)
        if iva_f is None:
            return JsonResponse({"success": False, "error": "El IVA es obligatorio y debe ser válido."}, status=400)

        # Optional:
        descripcion = (request.POST.get("descripcion") or "").strip() or None
        codigo = (request.POST.get("codigo_de_barras") or "").strip() or None
        categoria_id = self._to_int_or_none(request.POST.get("categoria_id"))
        impuesto_consumo = self._to_decimal_default(request.POST.get("impuesto_consumo"), Decimal("0"))
        icui = self._to_decimal_default(request.POST.get("icui"), Decimal("0"))
        ibua = self._to_decimal_default(request.POST.get("ibua"), Decimal("0"))
        rentabilidad = self._to_decimal_default(request.POST.get("rentabilidad"), Decimal("0"))
        precio_anterior = self._to_decimal_or_none(request.POST.get("precio_anterior"))

        cantidad_inicial = self._to_int_default(request.POST.get("cantidad_inicial"), default=0)

        if categoria_id is None:
            return JsonResponse(
                {"success": False, "error": "La categoría es obligatoria."},
                status=400,
            )
        if not Categoria.objects.filter(pk=categoria_id).exists():
            return JsonResponse(
                {"success": False, "error": "La categoría seleccionada no existe."},
                status=400,
            )

        producto = Producto()
        # Asignaciones (según tu SQL)
        producto.nombre = nombre
        producto.descripcion = descripcion
        producto.precio = precio_dec
        producto.codigo_de_barras = codigo
        producto.iva = iva_f
        producto.categoria_id = categoria_id
        producto.impuesto_consumo = impuesto_consumo
        producto.icui = icui
        producto.ibua = ibua
        producto.rentabilidad = rentabilidad
        producto.precio_anterior = precio_anterior

        try:
            producto.save()
        except IntegrityError as e:
            return JsonResponse({"success": False, "error": f"No se pudo crear producto: {str(e)}"}, status=400)

        inv, _ = Inventario.objects.select_for_update().get_or_create(
            sucursalid=sucursal,
            productoid=producto,
            defaults={"cantidad": cantidad_inicial}
        )
        if int(inv.cantidad) != cantidad_inicial:
            inv.cantidad = cantidad_inicial
            inv.save(update_fields=["cantidad"])

        return JsonResponse({
            "success": True,
            "product": {
                "id": producto.pk,
                "nombre": producto.nombre,
                "descripcion": producto.descripcion or "",
                "codigo_de_barras": producto.codigo_de_barras or "",
                "categoria_id": producto.categoria_id or "",
                "precio": str(producto.precio),
                "precio_anterior": str(producto.precio_anterior) if producto.precio_anterior is not None else "",
                "iva": str(producto.iva),
                "impuesto_consumo": str(producto.impuesto_consumo),
                "icui": str(producto.icui),
                "ibua": str(producto.ibua),
                "rentabilidad": str(producto.rentabilidad),
            },
            "inventario": {"cantidad": int(inv.cantidad)}
        })


# ─────────────────────────────────────────────────────────────────────────────
# Autocomplete SUCURSAL (jQuery UI)
# ─────────────────────────────────────────────────────────────────────────────
class SucursalAutocompleteView(LoginRequiredMixin, View):
    page_size = 30

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        qs = Sucursal.objects.all().only("sucursalid", "nombre")
        if term:
            qs = qs.filter(nombre__icontains=term)
        qs = qs.order_by("nombre")

        paginator = Paginator(qs, self.page_size)
        page_obj = paginator.get_page(page)

        results = [{"id": s.pk, "text": s.nombre} for s in page_obj.object_list]
        return JsonResponse({"results": results, "pagination": {"more": page_obj.has_next()}})


# ─────────────────────────────────────────────────────────────────────────────
# 3 Autocompletes de Producto
# ─────────────────────────────────────────────────────────────────────────────
class _ProductoBaseAutocomplete(LoginRequiredMixin, View):
    page_size = 30

    def base_qs(self):
        return Producto._base_manager.all().only("productoid", "nombre", "codigo_de_barras")

    def paginate(self, qs, page):
        paginator = Paginator(qs, self.page_size)
        page_obj = paginator.get_page(page)
        results = [{
            "id": p.productoid,
            "text": p.nombre,
            "barcode": getattr(p, "codigo_de_barras", "") or "",
        } for p in page_obj.object_list]
        return JsonResponse({"results": results, "pagination": {"more": page_obj.has_next()}})


class ProductoBuscarNombreView(_ProductoBaseAutocomplete):
    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        qs = self.base_qs()
        if term:
            qs = qs.filter(nombre__icontains=term)
        qs = qs.order_by("nombre")
        return self.paginate(qs, page)


class ProductoBuscarBarrasView(_ProductoBaseAutocomplete):
    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        qs = self.base_qs()
        if term:
            qs = qs.filter(Q(codigo_de_barras__startswith=term) | Q(codigo_de_barras__icontains=term))
        qs = qs.order_by("codigo_de_barras", "nombre")
        return self.paginate(qs, page)


class ProductoBuscarIdView(_ProductoBaseAutocomplete):
    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        page = int(request.GET.get("page") or 1)

        if not term.isdigit():
            return JsonResponse({"results": [], "pagination": {"more": False}})

        pid = int(term)
        qs = self.base_qs().filter(productoid=pid).order_by("nombre")
        return self.paginate(qs, page)


# ─────────────────────────────────────────────────────────────────────────────
# Detalle producto + cantidad inventario en sucursal
# ─────────────────────────────────────────────────────────────────────────────
class ProductoDetalleInventarioView(LoginRequiredMixin, View):
    """
    GET ?sucursal_id=<id>&productoid=<id>
    Devuelve producto (todas columnas relevantes) + cantidad inventario en esa sucursal.
    """
    def get(self, request):
        sucursal_id = (request.GET.get("sucursal_id") or "").strip()
        pid = (request.GET.get("productoid") or "").strip()

        if not (sucursal_id.isdigit() and pid.isdigit()):
            return JsonResponse({"success": False, "error": "Parámetros inválidos."}, status=400)

        sucursal = get_object_or_404(Sucursal, pk=int(sucursal_id))

        producto = get_object_or_404(
            Producto._base_manager.only(
                "productoid", "nombre", "descripcion", "precio", "codigo_de_barras", "iva",
                "categoria_id", "impuesto_consumo", "icui", "ibua", "rentabilidad", "precio_anterior"
            ),
            pk=int(pid)
        )

        inv = (Inventario.objects
               .filter(sucursalid=sucursal, productoid_id=int(pid))
               .only("inventarioid", "cantidad")
               .first())

        cantidad = int(inv.cantidad) if inv else 0

        return JsonResponse({
            "success": True,
            "product": {
                "id": producto.pk,
                "nombre": producto.nombre,
                "descripcion": producto.descripcion or "",
                "codigo_de_barras": producto.codigo_de_barras or "",
                "categoria_id": producto.categoria_id or "",
                "precio": str(producto.precio),
                "precio_anterior": str(producto.precio_anterior) if producto.precio_anterior is not None else "",
                "iva": str(producto.iva),
                "impuesto_consumo": str(producto.impuesto_consumo),
                "icui": str(producto.icui),
                "ibua": str(producto.ibua),
                "rentabilidad": str(producto.rentabilidad),
            },
            "inventario": {"cantidad": cantidad}
        })


PLAZA_PRODUCTOS = [
    "Aguacate",
    "Ahuyama",
    "Ajo",
    "Apio",
    "Arracacha",
    "Arveja",
    "Banano",
    "Brócoli",
    "Cilantro",
    "Cabezona blanca",
    "Cabezona morada",
    "Cebolla larga",
    "Espinaca",
    "Fresa",
    "Guascas",
    "Guayaba",
    "Guineo",
    "Habichuela",
    "Jengibre",
    "Laurel tomillo",
    "Lechuga batavia",
    "Lechuga crespa",
    "Limón",
    "Lulo",
    "Mango",
    "Manzana roja",
    "Manzana verde",
    "Maracuyá",
    "Mazorca",
    "Melón",
    "Naranja",
    "Papa criolla",
    "Papa negra",
    "Papaya",
    "Pera",
    "Pepino",
    "Perejil",
    "Pimentón",
    "Piña",
    "Pitaya",
    "Plátano maduro",
    "Plátano verde",
    "Remolacha",
    "Sábila",
    "Sandía",
    "Tomate guiso",
    "Tomate árbol",
    "Tomillo",
    "Yuca",
    "Zanahoria",
]

PLAZA_CARNES_POLLO = [
    "Ala",
    "Contra muslo",
    "Pernil sin rabadilla",
    "Pierna pernil",
    "Muslo",
    "Pechuga entera",
    "Media pechuga",
    "Pechuga deshuesada",
    "Lomo cerdo",
    "Lomo res",
    "Costilla",
]


class InventarioPlazaWhatsappView(LoginRequiredMixin, TemplateView):
    template_name = "inventario_plaza_whatsapp.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["plaza_sections"] = [
            {"title": "Plaza", "items": PLAZA_PRODUCTOS},
            {"title": "Carnes y pollo", "items": PLAZA_CARNES_POLLO},
        ]
        context["whatsapp_phone"] = "573144783398"
        return context








def _visor_venta_context(user):
    if not getattr(user, "is_authenticated", False):
        return {}
    if not user_can_access_url_name(user, "generar_venta"):
        return {}
    turno_id = (TurnoCaja.objects.filter(cajero=user, estado="ABIERTO")
                .order_by("-inicio").values_list("pk", flat=True).first())
    return {"visor_turno_id": turno_id} if turno_id else {}


class VisorProductoBarcodeView( View):
    template_name = "visor_producto_barcode.html"

    def get(self, request):
        return render(request, self.template_name, {
            "visor_cajero": False, **_visor_venta_context(request.user),
        })


class VisorProductosCajeroView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, "visor_producto_barcode.html", {
            "visor_cajero": True, **_visor_venta_context(request.user),
        })


class ProductoBuscarVisorCajeroView(LoginRequiredMixin, View):
    def get(self, request):
        if request.GET.get("catalogo") == "1":
            # Catálogo de precios del visor, sin filtrar por existencias. No
            # expone costos, proveedores ni otros datos internos del producto.
            rows = Producto.objects.order_by("nombre", "pk").values(
                "productoid", "nombre", "precio", "precio_anterior", "codigo_de_barras",
            )
            return JsonResponse({"results": [{
                "id": p["productoid"], "name": p["nombre"],
                "barcode": p["codigo_de_barras"] or "", "price": str(p["precio"]),
                "previous_price": str(p["precio_anterior"]) if p["precio_anterior"] is not None else "",
            } for p in rows]}, headers={"Cache-Control": "private, no-store"})
        term = (request.GET.get("term") or "").strip()[:160]
        if not term:
            return JsonResponse({"results": []})
        filtro = Q()
        for word in term.split():
            filtro &= Q(nombre__icontains=word)
        exact_id = int(term) if term.isascii() and term.isdecimal() and len(term) <= 10 else None
        if exact_id is not None and exact_id <= 2147483647:
            filtro |= Q(pk=exact_id)
        else:
            exact_id = None
        products = Producto.objects.filter(filtro).annotate(
            exact_match=Case(When(pk=exact_id, then=Value(0)), default=Value(1), output_field=IntegerField())
        ).order_by("exact_match", "nombre", "pk").values(
            "productoid", "nombre", "precio", "precio_anterior", "codigo_de_barras",
        )[:31]
        rows = list(products)
        return JsonResponse({"results": [{
            "id": p["productoid"], "text": p["nombre"], "barcode": p["codigo_de_barras"] or "",
            "precio": str(p["precio"]),
            "precio_anterior": str(p["precio_anterior"]) if p["precio_anterior"] is not None else "",
        } for p in rows[:30]], "pagination": {"more": len(rows) > 30}})


class ProductoLookupPorBarrasVisorView(View):
    """
    GET ?barcode=7709...
    Respuesta inmediata para lectores USB (Enter) o input completo.
    """
    def get(self, request):
        barcode = (request.GET.get("barcode") or "").strip()
        if not barcode:
            return JsonResponse({"success": False, "error": "barcode vacío."}, status=400)
        if len(barcode) > 100 or re.search(r"[\s\x00-\x1f\x7f]", barcode):
            return JsonResponse({"success": False, "error": "Ingresa un solo código de barras."}, status=400)

        p = (Producto._base_manager
             .only("productoid", "nombre", "codigo_de_barras", "precio", "precio_anterior")
             .filter(codigo_de_barras=barcode)
             .first())

        if not p:
            return JsonResponse({"success": False, "error": "No encontrado."}, status=404)

        return JsonResponse({
            "success": True,
            "product": {
                "id": p.productoid,
                "nombre": p.nombre,
                "codigo_de_barras": getattr(p, "codigo_de_barras", "") or "",
                "precio": str(p.precio) if p.precio is not None else "0",
                "precio_anterior": str(p.precio_anterior) if p.precio_anterior is not None else ""
            }
        })


class ProductoBuscarBarrasVisorView( View):
    """
    GET ?term=...
    Autocomplete fallback (cuando no hay match exacto).
    """
    page_size = 30

    def get(self, request):
        term = (request.GET.get("term") or "").strip()
        try:
            page = max(1, min(int(request.GET.get("page") or 1), 10000))
        except (ValueError, TypeError):
            page = 1

        if not term:
            return JsonResponse({"results": [], "pagination": {"more": False}})

        qs = (Producto._base_manager
              .only("productoid", "nombre", "codigo_de_barras", "precio", "precio_anterior")
              .filter(
                  Q(codigo_de_barras__startswith=term) |
                  Q(codigo_de_barras__icontains=term)
              )
              .annotate(exact_match=Case(
                  When(codigo_de_barras=term, then=Value(0)),
                  default=Value(1), output_field=IntegerField(),
              ))
              .order_by("exact_match", "codigo_de_barras", "nombre"))

        start = (page - 1) * self.page_size
        rows = list(qs[start:start + self.page_size + 1])

        results = []
        for p in rows[:self.page_size]:
            results.append({
                "id": p.productoid,
                "text": p.nombre,
                "barcode": getattr(p, "codigo_de_barras", "") or "",
                "precio": str(p.precio) if p.precio is not None else "0",
                "precio_anterior": str(p.precio_anterior) if p.precio_anterior is not None else ""
            })

        return JsonResponse({
            "results": results,
            "pagination": {"more": len(rows) > self.page_size}
        })




def _to_dt_bounds(date_ini, date_fin):
    """Convierte fechas (YYYY-MM-DD) a [start_dt, end_dt_exclusive) aware."""
    tz = timezone.get_current_timezone()
    start = datetime.combine(date_ini, datetime.min.time())
    end_excl = datetime.combine(date_fin + timedelta(days=1), datetime.min.time())

    if timezone.is_naive(start):
        start = timezone.make_aware(start, tz)
        end_excl = timezone.make_aware(end_excl, tz)

    return start, end_excl


def _pick_existing_field(model, candidates):
    """Devuelve el primer campo existente en el model, de una lista de candidatos."""
    for name in candidates:
        try:
            model._meta.get_field(name)
            return name
        except FieldDoesNotExist:
            continue
    return None


def _get_qs_int(request, key):
    v = (request.GET.get(key) or "").strip()
    return int(v) if v.isdigit() else None


# ----------------------------
# Page view
# ----------------------------
class VentasProductoRangoView(LoginRequiredMixin, View):
    template_name = "ventas_producto_rango.html"

    def get(self, request, *args, **kwargs):
        # OJO: NO uses .only("id") porque tu PK no se llama "id"
        sucursales = Sucursal.objects.only("nombre").order_by("nombre")

        return render(request, self.template_name, {
            "sucursales": sucursales,
        })


# ----------------------------
# DataTables server-side (por producto)
# ----------------------------
class VentasProductoRangoDataView(LoginRequiredMixin, View):
    """
    DataTables server-side:
    - agrega por producto en BD
    - pagina/ordena/busca sin reventar RAM
    - sucursal_id llega por querystring
    """

    def get(self, request, *args, **kwargs):
        # required
        sucursal_id = _get_qs_int(request, "sucursal_id")
        if not sucursal_id:
            return JsonResponse({"error": "Debe enviar sucursal_id."}, status=400)

        # DataTables params
        draw = int(request.GET.get("draw", 1))
        start = int(request.GET.get("start", 0))
        length = int(request.GET.get("length", 25))
        search = (request.GET.get("search[value]", "") or "").strip()

        order_col = request.GET.get("order[0][column]", "0")
        order_dir = request.GET.get("order[0][dir]", "asc")

        # Fechas
        ini_str = request.GET.get("fecha_ini")
        fin_str = request.GET.get("fecha_fin")

        today = timezone.localdate()
        date_ini = parse_date(ini_str) if ini_str else (today - timedelta(days=30))
        date_fin = parse_date(fin_str) if fin_str else today

        if not date_ini or not date_fin:
            return JsonResponse({"error": "Rango de fechas inválido."}, status=400)
        if date_fin < date_ini:
            date_ini, date_fin = date_fin, date_ini

        # Detecta nombre del campo fecha en Venta
        venta_fecha = _pick_existing_field(Venta, ["fechaventa", "fecha", "fecha_venta", "created_at"])
        if not venta_fecha:
            return JsonResponse({"error": "No se encontró campo fecha en Venta (fechaventa/fecha/...)."}, status=500)

        start_dt, end_dt_excl = _to_dt_bounds(date_ini, date_fin)

        # Detecta subtotal / cantidad
        dv_cant = _pick_existing_field(DetalleVenta, ["cantidad", "cant", "qty"]) or "cantidad"
        dv_subt = _pick_existing_field(DetalleVenta, ["subtotal", "total", "importe"])

        revenue_expr = _sale_line_revenue_expr(
            quantity_field=dv_cant,
            subtotal_field=dv_subt,
        )
        base = (
            DetalleVenta.objects
            .filter(
                ventaid__sucursalid_id=sucursal_id,
                **{
                    f"ventaid__{venta_fecha}__gte": start_dt,
                    f"ventaid__{venta_fecha}__lt": end_dt_excl,
                }
            )
            .values("productoid_id", "productoid__nombre")
            .annotate(
                unidades=Sum(dv_cant),
                total_ventas=Sum(revenue_expr),
                num_ventas=Count("ventaid_id", distinct=True),
            )
        )

        records_total = base.count()

        if search:
            base = base.filter(productoid__nombre__icontains=search)

        records_filtered = base.count()

        col_map = {
            "0": "productoid__nombre",
            "1": "unidades",
            "2": "total_ventas",
            "3": "num_ventas",
        }
        order_field = col_map.get(order_col, "total_ventas")
        if order_dir == "desc":
            order_field = "-" + order_field

        rows = list(base.order_by(order_field)[start:start + length])

        data = [{
            "producto_id": r["productoid_id"],
            "producto": r["productoid__nombre"],
            "unidades": float(r["unidades"] or 0),
            "total_ventas": float(r["total_ventas"] or 0),
            "num_ventas": int(r["num_ventas"] or 0),
        } for r in rows]

        return JsonResponse({
            "draw": draw,
            "recordsTotal": records_total,
            "recordsFiltered": records_filtered,
            "data": data,
        })


# ----------------------------
# Stats (el que usa tu botón "Consultar ventas")
# ----------------------------
class ProductoVentasStatsAjaxView(LoginRequiredMixin, View):
    """
    GET /ventas/producto/stats/?sucursal_id=1&productoid=123&desde=2026-02-01&hasta=2026-02-16
    """

    def get(self, request, *args, **kwargs):
        sucursal_id = _get_qs_int(request, "sucursal_id")
        if not sucursal_id:
            return JsonResponse({"success": False, "error": "Debe enviar sucursal_id."}, status=400)

        sucursal = get_object_or_404(Sucursal, pk=sucursal_id)

        pid = _get_qs_int(request, "productoid")
        if not pid:
            return JsonResponse({"success": False, "error": "productoid inválido."}, status=400)

        producto = get_object_or_404(
            Producto._base_manager.only("productoid", "nombre", "codigo_de_barras"),
            pk=pid
        )

        desde_s = (request.GET.get("desde") or "").strip()
        hasta_s = (request.GET.get("hasta") or "").strip()
        desde = parse_date(desde_s) if desde_s else None
        hasta = parse_date(hasta_s) if hasta_s else None

        if not desde or not hasta:
            return JsonResponse({"success": False, "error": "Debe enviar desde y hasta (YYYY-MM-DD)."}, status=400)
        if desde > hasta:
            return JsonResponse({"success": False, "error": "Rango inválido: desde > hasta."}, status=400)

        # Detecta campo fecha de Venta
        venta_fecha = _pick_existing_field(Venta, ["fechaventa", "fecha", "fecha_venta", "created_at"])
        if not venta_fecha:
            return JsonResponse({"success": False, "error": "No se encontró campo fecha en Venta."}, status=500)

        start_dt, end_dt_excl = _to_dt_bounds(desde, hasta)

        dv_cant = _pick_existing_field(DetalleVenta, ["cantidad", "cant", "qty"]) or "cantidad"
        dv_price = _pick_existing_field(DetalleVenta, ["preciounitario", "precio_unitario", "precio"]) or "preciounitario"
        dv_subt  = _pick_existing_field(DetalleVenta, ["subtotal", "total", "importe"])

        qs = (
            DetalleVenta.objects
            .filter(
                productoid_id=pid,
                ventaid__sucursalid_id=sucursal.pk,
                **{
                    f"ventaid__{venta_fecha}__gte": start_dt,
                    f"ventaid__{venta_fecha}__lt": end_dt_excl,
                }
            )
        )

        ventas_distintas = qs.values("ventaid_id").distinct().count()
        unidades = qs.aggregate(u=Sum(dv_cant))["u"] or 0

        ingresos_expr = _sale_line_revenue_expr(
            quantity_field=dv_cant,
            price_field=dv_price,
            subtotal_field=dv_subt,
        )
        ingresos = qs.aggregate(x=Sum(ingresos_expr))["x"] or 0

        daily = list(
            qs.annotate(dia=TruncDate(f"ventaid__{venta_fecha}"))
              .values("dia")
              .annotate(
                  ventas=Count("ventaid_id", distinct=True),
                  unidades=Sum(dv_cant),
              )
              .order_by("dia")
        )
        daily = [{
            "fecha": str(d["dia"]),
            "ventas": int(d["ventas"] or 0),
            "unidades": int(d["unidades"] or 0),
        } for d in daily]

        return JsonResponse({
            "success": True,
            "product": {
                "id": producto.productoid,
                "nombre": producto.nombre,
                "codigo_de_barras": getattr(producto, "codigo_de_barras", "") or "",
            },
            "range": {"desde": str(desde), "hasta": str(hasta)},
            "stats": {
                "ventas_distintas": int(ventas_distintas),
                "unidades": int(unidades),
                "ingresos": str(ingresos),
            },
            "daily": daily,
        })


# -----------------------------------------------------------------------------
# Inventario desde fotos con agente local
# -----------------------------------------------------------------------------
class InventarioFotosPageView(LoginRequiredMixin, View):
    template_name = "inventario_fotos.html"

    def get(self, request):
        return render(request, self.template_name, {
            "form": InventarioFotosForm(),
        })


class InventarioFotosCatalogoView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="catalogo_productos.csv"'
        writer = csv.writer(response)
        writer.writerow(["nombre", "codigo_de_barras", "productoid"])
        for producto in Producto.objects.order_by("nombre").only("nombre", "codigo_de_barras", "productoid"):
            writer.writerow([
                producto.nombre,
                producto.codigo_de_barras or "",
                producto.productoid,
            ])
        return response


def _normalizar_texto_simple(value):
    texto = str(value or "").strip().lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"[^a-z0-9]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _buscar_proveedor_factura(nombre):
    nombre = str(nombre or "").strip()
    if not nombre:
        return None

    proveedor = Proveedor.objects.filter(
        Q(nombre__iexact=nombre) | Q(empresa__iexact=nombre)
    ).first()
    if proveedor:
        return proveedor

    norm = _normalizar_texto_simple(nombre)
    if not norm:
        return None

    candidatos = Proveedor.objects.filter(
        Q(nombre__icontains=nombre[:80]) | Q(empresa__icontains=nombre[:80])
    )[:10]
    for candidato in candidatos:
        candidato_norm = _normalizar_texto_simple(candidato.nombre) or _normalizar_texto_simple(candidato.empresa)
        if norm in candidato_norm or candidato_norm in norm:
            return candidato

    tokens = set(norm.split())
    mejor = None
    mejor_score = 0
    for candidato in Proveedor.objects.all().only("proveedorid", "nombre", "empresa")[:500]:
        cand_norm = _normalizar_texto_simple(candidato.nombre) or _normalizar_texto_simple(candidato.empresa)
        if not cand_norm:
            continue
        cand_tokens = set(cand_norm.split())
        inter = len(tokens & cand_tokens)
        union = len(tokens | cand_tokens) or 1
        score = inter / union
        if norm in cand_norm or cand_norm in norm:
            score += 0.35
        if score > mejor_score:
            mejor = candidato
            mejor_score = score
    return mejor if mejor_score >= 0.62 else None


def _proveedor_payload(proveedor, detectado=None):
    detectado = detectado or {}
    return {
        "nombre": getattr(proveedor, "nombre", "") if proveedor else str(detectado.get("nombre") or "").strip(),
        "empresa": getattr(proveedor, "empresa", "") if proveedor else str(detectado.get("empresa") or "").strip(),
        "nit": str(detectado.get("nit") or "").strip(),
        "factura": str(detectado.get("factura") or "").strip(),
        "fecha": str(detectado.get("fecha") or "").strip(),
        "proveedorid": proveedor.pk if proveedor else None,
        "encontrado": bool(proveedor),
        "nombre_bd": proveedor.nombre if proveedor else "",
    }


def _decimal_precio_factura(value):
    texto = str(value or "").strip()
    if not texto or texto == "?":
        return None
    if "/" in texto:
        for parte in texto.split("/"):
            precio = _decimal_precio_factura(parte)
            if precio is not None:
                return precio
        return None

    texto = texto.replace("$", "").replace("COP", "").strip()
    texto = re.sub(r"\s+", "", texto)
    texto = re.sub(r"[^0-9.,-]", "", texto)
    if not texto or texto in {"-", ".", ",", "-.", "-,"}:
        return None

    negativo = texto.startswith("-")
    texto = texto.lstrip("-")
    if "." in texto and "," in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        partes = texto.split(",")
        texto = "".join(partes[:-1]) + "." + partes[-1] if len(partes[-1]) in {1, 2} else "".join(partes)
    elif "." in texto:
        partes = texto.split(".")
        texto = partes[0] + "." + partes[-1] if len(partes) == 2 and len(partes[-1]) in {1, 2} else "".join(partes)

    try:
        precio = Decimal(texto)
    except (InvalidOperation, ValueError):
        return None
    if negativo:
        precio = -precio
    if precio <= 0:
        return None
    return precio.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _calcular_rentabilidad_producto(precio_venta, precio_compra):
    try:
        venta = Decimal(str(precio_venta or "0"))
        compra = Decimal(str(precio_compra or "0"))
    except (InvalidOperation, ValueError):
        return None
    if venta <= 0 or compra <= 0:
        return None

    rentabilidad = ((venta - compra) / venta) * Decimal("100")
    if rentabilidad < 0:
        rentabilidad = Decimal("0")
    if rentabilidad > 100:
        rentabilidad = Decimal("100")
    return rentabilidad.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class InventarioFotosProveedorLookupView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        nombre = (request.GET.get("term") or request.GET.get("nombre") or "").strip()
        proveedor = _buscar_proveedor_factura(nombre)
        return JsonResponse({
            "success": True,
            "found": bool(proveedor),
            "proveedor": _proveedor_payload(proveedor, {"nombre": nombre}),
        })


@method_decorator(require_POST, name="dispatch")
class InventarioFotosProcesarView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        form = InventarioFotosForm(request.POST, request.FILES)
        if not form.is_valid():
            return JsonResponse({"success": False, "errors": form.errors}, status=400)

        if not getattr(settings, "INVENTARIO_FOTOS_ALLOW_SERVER_PROCESS", False):
            return JsonResponse({
                "success": False,
                "error": "El procesamiento por fotos se ejecuta mediante el agente local del PC.",
            }, status=400)

        from .services.inventario_fotos import ejecutar_procesador_local, InventarioFotosError

        try:
            resultado = ejecutar_procesador_local(imagenes=form.cleaned_data["fotos"])
        except InventarioFotosError as exc:
            return JsonResponse({"success": False, "error": str(exc)}, status=500)
        except Exception as exc:
            if getattr(settings, "DEBUG", False):
                return JsonResponse({"success": False, "error": f"Error inesperado: {exc}"}, status=500)
            return JsonResponse({"success": False, "error": "Error inesperado procesando las fotos."}, status=500)

        rows = []

        def as_bool(value):
            if isinstance(value, bool):
                return value
            return str(value or "").strip().lower() in {"1", "true", "si", "sí", "yes"}

        for row in (resultado.get("rows") or []):
            nombre = str((row or {}).get("producto") or (row or {}).get("nombre") or "").strip()
            codigo = str((row or {}).get("codigo_de_barras") or (row or {}).get("barcode") or "").strip()
            precio_unitario = str((row or {}).get("precio_unitario") or (row or {}).get("precio") or "").strip()
            precio_unitario_visible = str((row or {}).get("precio_unitario_visible") or "").strip()
            precio_unitario_sin_iva = str((row or {}).get("precio_unitario_sin_iva") or "").strip()
            iva_porcentaje = str((row or {}).get("iva_porcentaje") or (row or {}).get("iva") or "").strip()
            precio_incluye_iva = as_bool((row or {}).get("precio_incluye_iva"))
            precio_iva_calculado = as_bool((row or {}).get("precio_iva_calculado"))
            productoid_raw = (row or {}).get("productoid")
            try:
                productoid = int(productoid_raw) if str(productoid_raw).strip() else None
            except (TypeError, ValueError):
                productoid = None
            try:
                cantidad = int((row or {}).get("cantidad", 0))
            except (TypeError, ValueError):
                cantidad = 0

            if (not nombre and not productoid and not codigo) or cantidad <= 0:
                continue

            producto = None
            if productoid:
                producto = Producto.objects.filter(pk=productoid).only("productoid", "nombre", "codigo_de_barras").first()
            if not producto and codigo:
                producto = Producto.objects.filter(codigo_de_barras=codigo).only("productoid", "nombre", "codigo_de_barras").first()
            if not producto:
                producto = Producto.objects.filter(nombre__iexact=nombre).only("productoid", "nombre", "codigo_de_barras").first()

            rows.append({
                "producto": producto.nombre if producto else nombre,
                "original_producto": nombre,
                "cantidad": cantidad,
                "productoid": producto.pk if producto else None,
                "codigo_de_barras": getattr(producto, "codigo_de_barras", "") if producto else "",
                "precio_unitario": precio_unitario,
                "precio_unitario_visible": precio_unitario_visible,
                "precio_unitario_sin_iva": precio_unitario_sin_iva,
                "iva_porcentaje": iva_porcentaje,
                "precio_incluye_iva": precio_incluye_iva,
                "precio_iva_calculado": precio_iva_calculado,
                "encontrado": bool(producto),
                "reemplazado_por_barcode": False,
            })

        proveedor_factura = resultado.get("proveedor_factura") or {}
        proveedor_nombre = str(
            proveedor_factura.get("nombre") or resultado.get("proveedor_nombre") or resultado.get("proveedor") or ""
        ).strip()
        proveedor_nit = str(proveedor_factura.get("nit") or resultado.get("proveedor_nit") or "").strip()
        proveedor_db = _buscar_proveedor_factura(proveedor_nombre)
        proveedor_payload = _proveedor_payload(proveedor_db, {
            "nombre": proveedor_nombre,
            "empresa": str(proveedor_factura.get("empresa") or "").strip(),
            "nit": proveedor_nit,
            "factura": str(proveedor_factura.get("factura") or resultado.get("factura_numero") or "").strip(),
            "fecha": str(proveedor_factura.get("fecha") or resultado.get("factura_fecha") or "").strip(),
        })

        return JsonResponse({
            "success": True,
            "rows": rows,
            "proveedor": proveedor_nombre,
            "proveedor_nombre": proveedor_nombre,
            "proveedor_nit": proveedor_nit,
            "proveedor_factura": proveedor_payload,
            "factura_numero": proveedor_payload["factura"],
            "factura_fecha": proveedor_payload["fecha"],
            "factura_encabezados": resultado.get("factura_encabezados", {}),
            "raw_text": resultado.get("raw_text", ""),
            "raw_text_modelo": resultado.get("raw_text_modelo", ""),
            "ocr_text": resultado.get("ocr_text", ""),
            "matching_debug": resultado.get("matching_debug", []),
        })


@method_decorator(require_POST, name="dispatch")
class InventarioFotosConfirmarView(LoginRequiredMixin, View):
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        form = InventarioFotosConfirmarForm(request.POST)
        if not form.is_valid():
            return JsonResponse({"success": False, "errors": form.errors}, status=400)

        sucursal = get_object_or_404(Sucursal, pk=form.cleaned_data["sucursal_id"])
        items = form.cleaned_data["items_json"]
        proveedor_data = form.cleaned_data.get("proveedor_json") or {}
        productos_a_sumar = {}

        def as_bool(value):
            if isinstance(value, bool):
                return value
            return str(value or "").strip().lower() in {"1", "true", "si", "sí", "yes"}

        for item in items:
            nombre = item["producto"]
            cantidad = int(item["cantidad"])
            productoid = item.get("productoid")
            codigo = (item.get("codigo_de_barras") or "").strip()
            precio_unitario = (item.get("precio_unitario") or "").strip()
            precio_unitario_visible = (item.get("precio_unitario_visible") or "").strip()
            precio_unitario_sin_iva = (item.get("precio_unitario_sin_iva") or "").strip()
            iva_porcentaje = (item.get("iva_porcentaje") or "").strip()
            precio_incluye_iva = as_bool(item.get("precio_incluye_iva"))
            precio_iva_calculado = as_bool(item.get("precio_iva_calculado"))

            producto = None
            if productoid:
                producto = Producto.objects.filter(pk=productoid).first()
            if not producto and codigo:
                producto = Producto.objects.filter(codigo_de_barras=codigo).first()
            if not producto and nombre:
                producto = Producto.objects.filter(nombre__iexact=nombre).first()
            if not producto:
                return JsonResponse({
                    "success": False,
                    "error": f"El producto '{nombre or codigo or productoid}' no existe en la base de datos."
                }, status=400)

            if producto.pk not in productos_a_sumar:
                productos_a_sumar[producto.pk] = {
                    "producto": producto,
                    "cantidad": 0,
                    "precio_unitario": precio_unitario,
                    "precio_unitario_visible": precio_unitario_visible,
                    "precio_unitario_sin_iva": precio_unitario_sin_iva,
                    "iva_porcentaje": iva_porcentaje,
                    "precio_incluye_iva": precio_incluye_iva,
                    "precio_iva_calculado": precio_iva_calculado,
                }
            productos_a_sumar[producto.pk]["cantidad"] += cantidad
            if precio_unitario and not productos_a_sumar[producto.pk].get("precio_unitario"):
                productos_a_sumar[producto.pk]["precio_unitario"] = precio_unitario
            if precio_unitario_visible and not productos_a_sumar[producto.pk].get("precio_unitario_visible"):
                productos_a_sumar[producto.pk]["precio_unitario_visible"] = precio_unitario_visible
            if precio_unitario_sin_iva and not productos_a_sumar[producto.pk].get("precio_unitario_sin_iva"):
                productos_a_sumar[producto.pk]["precio_unitario_sin_iva"] = precio_unitario_sin_iva
            if iva_porcentaje and not productos_a_sumar[producto.pk].get("iva_porcentaje"):
                productos_a_sumar[producto.pk]["iva_porcentaje"] = iva_porcentaje
            if precio_iva_calculado:
                productos_a_sumar[producto.pk]["precio_iva_calculado"] = True
                productos_a_sumar[producto.pk]["precio_incluye_iva"] = False

        proveedor = None
        proveedorid = proveedor_data.get("proveedorid")
        proveedor_nombre = (proveedor_data.get("nombre") or "").strip()
        if proveedorid:
            proveedor = Proveedor.objects.filter(pk=proveedorid).first()
        if not proveedor and proveedor_nombre:
            proveedor = _buscar_proveedor_factura(proveedor_nombre)
        if not proveedor and proveedor_data.get("create_if_missing"):
            if not proveedor_nombre:
                return JsonResponse({
                    "success": False,
                    "needs_provider": True,
                    "error": "Escribe el nombre del proveedor para poder crearlo.",
                    "proveedor_factura": _proveedor_payload(None, proveedor_data),
                }, status=409)
            proveedor = Proveedor.objects.create(
                nombre=proveedor_nombre[:100],
                empresa=(proveedor_data.get("empresa") or "")[:100],
                telefono=(proveedor_data.get("telefono") or "")[:20],
                email=(proveedor_data.get("email") or "")[:100],
                direccion=proveedor_data.get("direccion") or "",
            )
        if not proveedor:
            return JsonResponse({
                "success": False,
                "needs_provider": True,
                "error": "Confirma o crea el proveedor antes de guardar.",
                "proveedor_factura": _proveedor_payload(None, proveedor_data),
            }, status=409)

        actualizados = []
        precios_actualizados = []

        for data in productos_a_sumar.values():
            producto = data["producto"]
            cantidad = int(data["cantidad"])
            precio_compra = _decimal_precio_factura(data.get("precio_unitario"))

            inv, _created = Inventario.objects.select_for_update().get_or_create(
                sucursalid=sucursal,
                productoid=producto,
                defaults={"cantidad": 0}
            )
            Inventario.objects.filter(pk=inv.pk).update(cantidad=F("cantidad") + cantidad)

            precio_guardado = False
            if precio_compra is not None:
                precio_proveedor, precio_created = PreciosProveedor.objects.update_or_create(
                    productoid=producto,
                    proveedorid=proveedor,
                    defaults={"precio": precio_compra},
                )
                rentabilidad = _calcular_rentabilidad_producto(producto.precio, precio_compra)
                if rentabilidad is not None and producto.rentabilidad != rentabilidad:
                    producto.rentabilidad = rentabilidad
                    producto.save(update_fields=["rentabilidad"])
                precio_guardado = True
                precios_actualizados.append({
                    "id": precio_proveedor.pk,
                    "productoid": producto.pk,
                    "producto": producto.nombre,
                    "proveedorid": proveedor.pk,
                    "proveedor": proveedor.nombre,
                    "precio": str(precio_compra),
                    "precio_venta": str(producto.precio),
                    "rentabilidad": str(producto.rentabilidad),
                    "creado": bool(precio_created),
                })

            actualizados.append({
                "productoid": producto.pk,
                "producto": producto.nombre,
                "codigo_de_barras": getattr(producto, "codigo_de_barras", "") or "",
                "cantidad_sumada": cantidad,
                "precio_unitario": data.get("precio_unitario") or "",
                "precio_proveedor_guardado": precio_guardado,
                "rentabilidad": str(producto.rentabilidad),
                "precio_unitario_visible": data.get("precio_unitario_visible") or "",
                "precio_unitario_sin_iva": data.get("precio_unitario_sin_iva") or "",
                "iva_porcentaje": data.get("iva_porcentaje") or "",
                "precio_incluye_iva": as_bool(data.get("precio_incluye_iva")),
                "precio_iva_calculado": as_bool(data.get("precio_iva_calculado")),
            })

        messages.success(request, f"Inventario actualizado en {sucursal.nombre} con {len(actualizados)} producto(s).")
        return JsonResponse({
            "success": True,
            "message": f"Inventario actualizado en {sucursal.nombre}; proveedor {proveedor.nombre} vinculado con {len(precios_actualizados)} precio(s).",
            "rows": actualizados,
            "proveedor_factura": _proveedor_payload(proveedor, proveedor_data),
            "precios_actualizados": precios_actualizados,
            "redirect_url": reverse("visualizar_inventarios"),
        })

