#!/usr/bin/env python3
"""
Jira Custom Field Inspector
Uso: python get_customfield_data.py --field <customfield_XXXXXXXX>

Las credenciales se cargan desde .env_atlassian (JIRA_URL, JIRA_USER, JIRA_TOKEN).
También se pueden pasar por argumento: --url, --user, --token.
"""

import argparse
import sys
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from requests.auth import HTTPBasicAuth

# Cargar .env_atlassian desde el mismo directorio que este script
load_dotenv(Path(__file__).parent.parent / ".env_atlassian")


# Tipos de campo que pueden tener opciones seleccionables
FIELD_TYPES_WITH_OPTIONS = {
    "com.atlassian.jira.plugin.system.customfieldtypes:select":         "Lista (selección simple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:multiselect":    "Lista múltiple (multi-select)",
    "com.atlassian.jira.plugin.system.customfieldtypes:radiobuttons":   "Radio button",
    "com.atlassian.jira.plugin.system.customfieldtypes:checkboxes":     "Checkboxes",
}

# Todos los tipos conocidos (para mostrar una descripción amigable)
KNOWN_FIELD_TYPES = {
    **FIELD_TYPES_WITH_OPTIONS,
    "com.atlassian.jira.plugin.system.customfieldtypes:textfield":              "Texto (línea simple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:textarea":               "Texto (área)",
    "com.atlassian.jira.plugin.system.customfieldtypes:datepicker":             "Fecha",
    "com.atlassian.jira.plugin.system.customfieldtypes:datetime":               "Fecha y hora",
    "com.atlassian.jira.plugin.system.customfieldtypes:float":                  "Número decimal",
    "com.atlassian.jira.plugin.system.customfieldtypes:url":                    "URL",
    "com.atlassian.jira.plugin.system.customfieldtypes:userpicker":             "Usuario (selección simple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:multiuserpicker":        "Usuarios (selección múltiple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:grouppicker":            "Grupo (selección simple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:multigrouppicker":       "Grupos (selección múltiple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:cascadingselect":        "Lista en cascada",
    "com.atlassian.jira.plugin.system.customfieldtypes:labels":                 "Etiquetas",
    "com.atlassian.jira.plugin.system.customfieldtypes:version":                "Versión (selección simple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:multiversion":           "Versiones (selección múltiple)",
    "com.atlassian.jira.plugin.system.customfieldtypes:project":                "Proyecto",
    "com.atlassian.jira.plugin.system.customfieldtypes:readonlyfield":          "Campo de solo lectura",
}


def get_auth(user: str, token: str) -> HTTPBasicAuth:
    return HTTPBasicAuth(user, token)


def get_field_metadata(base_url: str, auth: HTTPBasicAuth, field_id: str) -> dict:
    """Obtiene los metadatos del campo desde la API de Jira."""
    url = f"{base_url.rstrip('/')}/rest/api/3/field"
    response = requests.get(url, auth=auth, headers={"Accept": "application/json"}, timeout=15)

    if response.status_code == 401:
        print("❌ Error de autenticación: usuario o token incorrecto.")
        sys.exit(1)
    if response.status_code == 403:
        print("❌ Sin permisos para acceder a la API de Jira.")
        sys.exit(1)
    if not response.ok:
        print(f"❌ Error al consultar la API: HTTP {response.status_code}")
        print(response.text)
        sys.exit(1)

    fields = response.json()
    for field in fields:
        if field.get("id") == field_id:
            return field

    return None


def _get(url: str, auth: HTTPBasicAuth, params: dict = None, debug: bool = False):
    """Wrapper de requests.get con logging opcional."""
    response = requests.get(
        url, auth=auth,
        headers={"Accept": "application/json"},
        params=params or {},
        timeout=15,
    )
    if debug:
        print(f"  [DEBUG] GET {response.url}  →  HTTP {response.status_code}")
        if not response.ok:
            print(f"  [DEBUG] Body: {response.text[:400]}")
    return response


def get_field_options(base_url: str, auth: HTTPBasicAuth, field_id: str, debug: bool = False) -> list:
    """Intenta obtener opciones primero por el endpoint global, luego por contextos."""
    field_num = field_id.replace("customfield_", "")
    base = base_url.rstrip("/")

    options = []
    start_at = 0
    max_results = 50

    while True:
        resp = _get(
            f"{base}/rest/api/3/customField/{field_num}/option",
            auth, {"startAt": start_at, "maxResults": max_results}, debug,
        )
        if not resp.ok:
            break
        batch = resp.json().get("values", [])
        options.extend(batch)
        if len(batch) < max_results or resp.json().get("isLast", True):
            break
        start_at += max_results

    if options:
        return options

    # Fallback: endpoint por contextos (Jira Cloud API v3)
    return get_field_options_by_context(base_url, auth, field_id, debug)


def get_field_options_by_context(base_url: str, auth: HTTPBasicAuth, field_id: str, debug: bool = False) -> list:
    """Obtiene opciones iterando todos los contextos del campo via /field/{fieldId}/context."""
    base = base_url.rstrip("/")
    max_results = 50

    # Paso 1: listar todos los contextos (URL correcta para Jira Cloud)
    contexts = []
    start_at = 0
    while True:
        resp = _get(
            f"{base}/rest/api/3/field/{field_id}/context",
            auth, {"startAt": start_at, "maxResults": max_results}, debug,
        )
        if not resp.ok:
            return []
        data = resp.json()
        batch = data.get("values", [])
        contexts.extend(batch)
        if len(batch) < max_results or data.get("isLast", True):
            break
        start_at += max_results

    if debug:
        print(f"  [DEBUG] Contextos encontrados: {len(contexts)} → {[c.get('id') for c in contexts]}")

    if not contexts:
        return []

    # Paso 2: por cada contexto obtener sus opciones
    seen_ids: set = set()
    options: list = []
    for ctx in contexts:
        context_id   = ctx["id"]
        context_name = ctx.get("name", context_id)
        start_at = 0
        while True:
            resp = _get(
                f"{base}/rest/api/3/field/{field_id}/context/{context_id}/option",
                auth, {"startAt": start_at, "maxResults": max_results}, debug,
            )
            if not resp.ok:
                break
            data = resp.json()
            for opt in data.get("values", []):
                if opt.get("id") not in seen_ids:
                    seen_ids.add(opt.get("id"))
                    options.append({**opt, "_context_name": context_name})
            batch_size = len(data.get("values", []))
            if batch_size < max_results or data.get("isLast", True):
                break
            start_at += max_results

    return options


def print_separator(char="─", width=60):
    print(char * width)


def main():
    parser = argparse.ArgumentParser(
        description="Inspecciona un custom field de Jira y muestra su tipo y opciones."
    )
    parser.add_argument("--url",   default=os.getenv("JIRA_URL"),   help="URL base de la instancia de Jira (ej: https://mi-empresa.atlassian.net)")
    parser.add_argument("--user",  default=os.getenv("JIRA_USER"),  help="Email / usuario de Jira")
    parser.add_argument("--token", default=os.getenv("JIRA_TOKEN"), help="API token de Jira")
    parser.add_argument("--field", required=True, help="ID del campo personalizado (ej: customfield_10001)")
    parser.add_argument("--debug", action="store_true", help="Mostrar requests y respuestas HTTP crudas")

    args = parser.parse_args()

    missing = [name for name, val in [("--url", args.url), ("--user", args.user), ("--token", args.token)] if not val]
    if missing:
        print(f"❌ Faltan credenciales: {', '.join(missing)}")
        print("   Completá .env_atlassian o pasalos como argumentos.")
        sys.exit(1)

    # Validar formato del field ID
    if not args.field.startswith("customfield_"):
        print(f"❌ El ID del campo debe tener el formato 'customfield_XXXXXXXX'. Recibido: '{args.field}'")
        sys.exit(1)

    auth = get_auth(args.user, args.token)

    print()
    print_separator("═")
    print(f"  🔍  Jira Custom Field Inspector")
    print_separator("═")
    print(f"  Instancia : {args.url}")
    print(f"  Campo     : {args.field}")
    print_separator()

    # 1. Obtener metadatos del campo
    print("Consultando metadatos del campo...")
    field_meta = get_field_metadata(args.url, auth, args.field)

    if not field_meta:
        print(f"\n❌ No se encontró el campo '{args.field}' en esta instancia de Jira.")
        print("   Verificá que el ID sea correcto y que tu usuario tenga permisos.")
        sys.exit(1)

    field_name   = field_meta.get("name", "Sin nombre")
    schema       = field_meta.get("schema", {})
    custom_type  = schema.get("custom", "")
    field_type   = schema.get("type", "")
    items_type   = schema.get("items", "")

    # Descripción amigable del tipo
    type_label = KNOWN_FIELD_TYPES.get(custom_type, None)
    if not type_label:
        if custom_type:
            type_label = f"Tipo personalizado: {custom_type}"
        else:
            type_label = field_type or "Desconocido"

    print()
    print(f"  📋  Nombre  : {field_name}")
    print(f"  🏷️   Tipo    : {type_label}")
    if custom_type:
        print(f"  🔧  Schema  : {custom_type}")
    print_separator()

    # 2. Si el campo tiene opciones, obtenerlas y mostrarlas
    has_options = custom_type in FIELD_TYPES_WITH_OPTIONS

    if has_options:
        print(f"\n  📂  Opciones disponibles para '{field_name}':\n")
        options = get_field_options(args.url, auth, args.field, args.debug)

        if not options:
            print("  ⚠️  No se encontraron opciones (puede que el campo no tenga opciones configuradas")
            print("      o que se requieran permisos adicionales).")
        else:
            # Encabezado de tabla
            col_id  = max(max(len(str(o.get("id", "")))             for o in options), 4)
            col_val = max(max(len(str(o.get("value", "")))           for o in options), 6)
            col_ctx = max(max(len(o.get("_context_name", ""))        for o in options), 8)
            has_ctx = any(o.get("_context_name") for o in options)

            if has_ctx:
                print(f"  {'ID':<{col_id}}   {'Título':<{col_val}}   {'Contexto':<{col_ctx}}")
                print(f"  {'─'*col_id}   {'─'*col_val}   {'─'*col_ctx}")
            else:
                print(f"  {'ID':<{col_id}}   {'Título':<{col_val}}")
                print(f"  {'─'*col_id}   {'─'*col_val}")

            for opt in options:
                opt_id   = str(opt.get("id", "—"))
                opt_val  = str(opt.get("value", opt.get("label", "—")))
                opt_ctx  = opt.get("_context_name", "")
                disabled = "  ⛔" if opt.get("disabled") else ""
                if has_ctx:
                    print(f"  {opt_id:<{col_id}}   {opt_val:<{col_val}}   {opt_ctx:<{col_ctx}}{disabled}")
                else:
                    print(f"  {opt_id:<{col_id}}   {opt_val:<{col_val}}{disabled}")

            print()
            print(f"  Total: {len(options)} opción/es")
    else:
        print(f"\n  ℹ️  Este tipo de campo no tiene opciones seleccionables.")

    print_separator("═")
    print()


if __name__ == "__main__":
    main()