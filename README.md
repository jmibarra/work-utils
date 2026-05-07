# work-utils

Colección de scripts utilitarios para interactuar con herramientas de gestión: Atlassian (Jira, Confluence) y ServiceNow.

---

## Estructura

```
work-utils/
├── .venv/                          # Entorno virtual compartido (no se commitea)
├── Atlassian/
│   ├── .env_atlassian              # Credenciales reales (no se commitea)
│   ├── .env_atlassian_example      # Template de credenciales (se commitea)
│   └── Jira/
│       ├── get_customfield_data.py
│       └── requirements.txt
└── Service-now/
```

---

## Setup inicial

```bash
# 1. Crear el entorno virtual (solo la primera vez)
python3 -m venv .venv

# 2. Activar el entorno virtual
source .venv/bin/activate

# 3. Instalar dependencias
pip install -r Atlassian/Jira/requirements.txt

# 4. Configurar credenciales
cp Atlassian/.env_atlassian_example Atlassian/.env_atlassian
# Editar Atlassian/.env_atlassian con los valores reales
```

> El entorno virtual se activa una sola vez por sesión de terminal. Para desactivarlo: `deactivate`

---

## Atlassian / Jira

### Credenciales

Las credenciales se leen desde `Atlassian/.env_atlassian`. También pueden pasarse como argumentos al script (tienen precedencia sobre el archivo).

| Variable     | Descripción                                      |
|--------------|--------------------------------------------------|
| `JIRA_URL`   | URL base de la instancia (ej: `https://empresa.atlassian.net`) |
| `JIRA_USER`  | Email / usuario de Jira                          |
| `JIRA_TOKEN` | API token ([generarlo aquí](https://id.atlassian.com/manage-profile/security/api-tokens)) |

---

### `Atlassian/Jira/get_customfield_data.py`

Inspecciona un custom field de Jira: muestra su nombre, tipo de campo y todas las opciones disponibles con su ID, valor y contexto al que pertenecen.

Útil para mapear opciones de campos de tipo select/multiselect antes de usarlos en integraciones o migraciones.

**Argumentos**

| Argumento | Requerido | Descripción |
|-----------|-----------|-------------|
| `--field` | Sí | ID del campo personalizado (ej: `customfield_10001`) |
| `--url`   | No* | URL base de Jira. Si no se pasa, se toma de `.env_atlassian` |
| `--user`  | No* | Usuario/email. Si no se pasa, se toma de `.env_atlassian` |
| `--token` | No* | API token. Si no se pasa, se toma de `.env_atlassian` |
| `--debug` | No | Muestra las URLs y respuestas HTTP de cada llamada a la API |

*Requerido si no está configurado en `.env_atlassian`

**Invocación**

```bash
# Con credenciales en .env_atlassian (forma habitual)
python Atlassian/Jira/get_customfield_data.py --field customfield_10001

# Pasando credenciales por argumento
python Atlassian/Jira/get_customfield_data.py \
  --url https://empresa.atlassian.net \
  --user usuario@empresa.com \
  --token TU_TOKEN \
  --field customfield_10001

# Con debug para ver las llamadas HTTP
python Atlassian/Jira/get_customfield_data.py --field customfield_10001 --debug
```

**Ejemplo de salida**

```
════════════════════════════════════════════════════════════
  🔍  Jira Custom Field Inspector
════════════════════════════════════════════════════════════
  Instancia : https://empresa.atlassian.net
  Campo     : customfield_10001
────────────────────────────────────────────────────────────

  📋  Nombre  : Priority
  🏷️   Tipo    : Lista (selección simple)
  🔧  Schema  : com.atlassian.jira.plugin.system.customfieldtypes:select
────────────────────────────────────────────────────────────

  📂  Opciones disponibles para 'Priority':

  ID      Título    Contexto
  ──────  ────────  ──────────────────
  10001   Alta      Default Context
  10002   Media     Default Context
  10003   Baja      IT Support Context

  Total: 3 opción/es
════════════════════════════════════════════════════════════
```

---

## Service-now

_(En construcción)_

---

## Dependencias

| Paquete        | Versión  | Uso                              |
|----------------|----------|----------------------------------|
| `requests`     | 2.32.3   | Llamadas HTTP a las APIs REST    |
| `python-dotenv`| 1.0.1    | Carga de variables desde `.env`  |
