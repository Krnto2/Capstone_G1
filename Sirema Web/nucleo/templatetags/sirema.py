import os

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.html import format_html, escape
from django.utils.safestring import mark_safe

from nucleo.utilidades import formatear_rut

register = template.Library()

ESTADO_REVISION = {
    "pendiente": ("Pendiente", "estado-pendiente"),
    "en_curso": ("En curso", "estado-en-curso"),
    "realizada": ("Realizada", "estado-realizada"),
    "vencida": ("Vencida", "estado-vencida"),
    "no_realizada": ("No realizada", "estado-no-realizada"),
}
RESULTADO = {
    "conforme": ("Conforme", "resultado-conforme", "bi-check-circle"),
    "observacion": ("Observación", "resultado-observacion", "bi-exclamation-triangle"),
    "falla": ("Falla", "resultado-falla", "bi-x-circle"),
}
CRITICIDAD = {
    "alta": ("Alta", "criticidad-alta"),
    "media": ("Media", "criticidad-media"),
    "baja": ("Baja", "criticidad-baja"),
}
ESTADO_HALLAZGO = {
    "abierto": ("Abierto", "estado-vencida"),
    "en_reparacion": ("En reparación", "estado-en-curso"),
    "cerrado": ("Cerrado", "estado-realizada"),
}


@register.filter
def badge_estado(estado):
    texto, clase = ESTADO_REVISION.get(estado, (estado, "estado-pendiente"))
    return format_html('<span class="badge-sirema {}">{}</span>', clase, texto)


@register.filter
def badge_resultado(resultado):
    if not resultado:
        return format_html('<span class="text-body-secondary">{}</span>', "Sin resultado")
    texto, clase, icono = RESULTADO.get(resultado, (resultado, "", "bi-circle"))
    return format_html('<span class="badge-sirema {}"><i class="bi {}" aria-hidden="true"></i> {}</span>',
                       clase, icono, texto)


@register.filter
def badge_criticidad(criticidad):
    texto, clase = CRITICIDAD.get(criticidad, (criticidad, ""))
    return format_html('<span class="badge-sirema {}">{}</span>', clase, texto)


@register.filter
def badge_hallazgo(estado):
    texto, clase = ESTADO_HALLAZGO.get(estado, (estado, ""))
    return format_html('<span class="badge-sirema {}">{}</span>', clase, texto)


@register.filter
def rut(valor):
    return formatear_rut(valor)


@register.filter
def tiene(usuario, codigo):
    return bool(getattr(usuario, "tiene_permiso", None)) and usuario.tiene_permiso(codigo)


@register.filter
def porcentaje(valor, decimales=1):
    if valor is None:
        return "—"
    texto = f"{float(valor):.{int(decimales)}f}".replace(".", ",")
    if texto.endswith(",0") and float(valor) in (0, 100):
        texto = texto[:-2]
    return f"{texto} %"


@register.filter
def numero(valor):
    if valor is None or valor == "":
        return ""
    texto = f"{valor}"
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    return texto.replace(".", ",")


@register.simple_tag
def estatico(ruta):
    url = static(ruta)
    if settings.DEBUG:
        archivo = finders.find(ruta)
        if archivo:
            url += f"?v={int(os.path.getmtime(archivo))}"
    return url


@register.simple_tag(takes_context=True)
def nav_activo(context, nombres):
    coincidencia = getattr(context.get("request"), "resolver_match", None)
    if coincidencia is None:
        return ""
    for nombre in nombres.split(","):
        nombre = nombre.strip()
        if nombre.endswith(":*") and coincidencia.namespace == nombre[:-2]:
            return "active"
        if coincidencia.view_name == nombre:
            return "active"
    return ""


ETIQUETAS_CAMBIOS = {
    "evento": "Evento",
    "inicio_sesion": "inicio de sesión",
    "cierre_sesion": "cierre de sesión",
    "hash_contrasena": "contraseña",
    "foto_perfil": "foto de perfil",
    "activo": "estado",
    "id_rol": "rol",
    "nombre": "nombre",
    "apellidos": "apellidos",
    "correo": "correo",
    "telefono": "teléfono",
    "rut": "RUT",
    "estado": "estado",
    "tipo": "tipo",
    "marca": "marca",
    "modelo": "modelo",
    "cantidad": "cantidad",
    "bytes": "tamaño",
    "tamano_bytes": "tamaño",
    "hash_sha256": "huella SHA-256",
    "descripcion": "descripción",
    "fotografias": "fotografías",
    "acciones": "acciones tomadas",
}


def _valor_legible(clave, valor):
    if valor is None:
        return "—"
    if isinstance(valor, bool):
        return "sí" if valor else "no"
    if clave == "activo":
        return "activo" if valor else "inactivo"
    if clave == "hash_contrasena":
        return "••••••••"
    if clave in ("bytes", "tamano_bytes") and isinstance(valor, int):
        return f"{valor / 1024:.0f} KB"
    if clave == "hash_sha256":
        return f"{str(valor)[:12]}…"
    if clave.startswith("fecha") and isinstance(valor, str) and (fecha := parse_datetime(valor)):
        return timezone.localtime(fecha).strftime("%d-%m-%Y %H:%M") if timezone.is_aware(fecha) else fecha.strftime("%d-%m-%Y %H:%M")
    if isinstance(valor, list):
        return "; ".join(_valor_legible(clave, v) for v in valor) or "—"
    if isinstance(valor, dict):
        if "id_punto" in valor:
            texto = f"punto {valor['id_punto']}: {_valor_legible('resultado', valor.get('resultado'))}"
            return texto + (f" ({valor['valor']})" if valor.get("valor") not in (None, "") else "")
        return ", ".join(f"{k.replace('_', ' ')}: {_valor_legible(k, v)}" for k, v in valor.items())
    texto = str(valor).replace("_", " ")
    etiqueta = ETIQUETAS_CAMBIOS.get(texto, texto)
    return etiqueta


@register.filter
def formato_cambios(datos):
    if not datos or not isinstance(datos, dict):
        return "—"
    partes = []
    for clave, valor in datos.items():
        # Los identificadores internos y los campos vacíos no aportan al lector; siguen guardados en la bitácora.
        if valor is None or (clave.startswith("id_") and clave != "id_rol"):
            continue
        etiqueta = ETIQUETAS_CAMBIOS.get(clave, clave.replace("_", " "))
        valor_texto = _valor_legible(clave, valor)
        partes.append(format_html(
            '<span class="fw-semibold">{}</span>: {}',
            etiqueta, escape(str(valor_texto)),
        ))
    return mark_safe(", ".join(str(p) for p in partes)) if partes else "—"


@register.inclusion_tag("componentes/_campo.html")
def campo(campo_formulario, etiqueta=None, ayuda=None, clase=""):
    return {"campo": campo_formulario, "etiqueta": etiqueta, "ayuda": ayuda, "clase": clase}
