# Arquitectura SaaS — Generador Educativo AI 🎓

> Propuesta para evolucionar el prototipo local (Streamlit + AWS Bedrock) hacia una plataforma **Software as a Service** multi-usuario, escalable y lista para producción.

---

## Estado Actual vs. Objetivo

| Aspecto | Prototipo Actual | Objetivo SaaS |
|---|---|---|
| **UI** | Streamlit local | Portal web Next.js |
| **Backend** | Lógica mezclada en `app.py` | FastAPI desacoplado |
| **Generación** | Síncrona (bloquea la UI) | Asíncrona con cola de tareas |
| **Almacenamiento** | `~/Desktop/content_edu_outputs/` | Amazon S3 con URLs firmadas |
| **Usuarios** | Ninguno | Amazon Cognito + PostgreSQL |
| **Escalado** | 1 usuario / máquina | N usuarios con ECS Fargate |
| **Secretos** | `.env` local | AWS Secrets Manager |

---

## Diagrama de Arquitectura General

```mermaid
graph TB
    subgraph "FRONTEND"
        UI[Portal Web\nNext.js / React]
        AUTH[Login / Registro\nCognito Hosted UI]
        DOWN[Descarga DOCX\nURL firmada S3]
    end

    subgraph "API GATEWAY + AUTHN"
        GW[AWS API Gateway\no FastAPI con CORS]
        JWT[Validación JWT\nCognito User Pools]
    end

    subgraph "BACKEND – FastAPI"
        API[API REST\n/generate · /jobs · /documents]
        QUEUE[Cola de Tareas\nCelery + Redis  ó  SQS]
        WORKER[Workers Asíncronos\nGeneración Claude]
    end

    subgraph "CORE – lógica actual reutilizada"
        RAG[rag_service.py]
        LLM[bedrock_services.py]
        COMP[competencias_curriculares.py]
        DOCX[docx_generator.py]
    end

    subgraph "AWS SERVICES"
        BEDROCK[Amazon Bedrock\nClaude Opus]
        KB[Bedrock Knowledge Base\nOpenSearch Hybrid]
        S3[(S3\nDOCX + datos RAG)]
        COGNITO[Amazon Cognito\nIdentidad]
        RDS[(PostgreSQL RDS\nusuarios · historial · planes)]
        SM[Secrets Manager\nAPI keys]
    end

    subgraph "INFRAESTRUCTURA"
        ECS[ECS Fargate\ncontenedores backend]
        CF[CloudFront + S3\nfrontend CDN]
    end

    UI --> GW
    AUTH --> COGNITO
    GW --> JWT --> API
    API --> QUEUE --> WORKER
    WORKER --> RAG & LLM & DOCX
    LLM --> BEDROCK
    RAG --> KB & S3
    DOCX --> S3
    API --> RDS
    API --> SM
    DOWN --> S3
    UI --> CF
    API & WORKER --> ECS
```

---

## Capas de la Arquitectura

### 1. 🖥️ Frontend — Next.js

Reemplaza Streamlit como interfaz de usuario:

- **Formularios interactivos** para Unidad Didáctica, Sesión de Aprendizaje y Programación Curricular.
- **Historial de documentos** generados por usuario.
- **Descarga directa** del DOCX vía URL firmada de S3 (expira en 1 hora).
- **Autenticación** con Amazon Cognito (email/Google).

---

### 2. ⚙️ Backend — FastAPI

Orquesta toda la lógica de negocio exponiendo una **API REST**:

| Endpoint | Descripción |
|---|---|
| `POST /api/generate` | Encola un trabajo de generación; devuelve `job_id` |
| `GET /api/jobs/{id}` | Consulta estado del trabajo (`pending` / `done` / `error`) |
| `GET /api/documents` | Historial de documentos del usuario autenticado |
| `GET /api/documents/{id}/download` | URL firmada de S3 para descarga |
| `POST /api/documents/{id}/improve` | Mejora un documento con instrucción libre |

---

### 3. 🔄 Cola de Tareas Asíncronas

La generación con Claude Opus puede tardar **30–60 segundos**. La cola evita timeouts en el frontend:

```
Usuario
  └─► POST /generate ──► job_id (respuesta inmediata)
                              │
                        Cola (SQS / Redis)
                              │
                        Worker genera RAG + Claude
                              │
                        DOCX guardado en S3
                              │
  └─► GET /jobs/{id} ──► URL de descarga ✅
```

**Opciones:**
- `Celery + Redis` → ideal para contenedores en ECS.
- `AWS SQS + Lambda` → serverless, sin infraestructura adicional.

---

### 4. 🔐 Identidad y Multi-Tenancy — Amazon Cognito

- Cada usuario tiene un `user_id` único (`cognito_sub`).
- Los documentos en S3 se aíslan: `s3://bucket/users/{user_id}/docs/`.
- Los **planes de uso** (Free / Pro / Institucional) controlan cuántas generaciones por mes puede hacer cada usuario.

```sql
-- Esquema PostgreSQL base

CREATE TABLE users (
    id          UUID PRIMARY KEY,
    email       TEXT UNIQUE NOT NULL,
    cognito_sub TEXT UNIQUE NOT NULL,
    plan        TEXT DEFAULT 'free',   -- free | pro | institutional
    created_at  TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE generations (
    id         UUID PRIMARY KEY,
    user_id    UUID REFERENCES users(id),
    tipo       TEXT,        -- unidad | sesion | programacion
    grado      TEXT,
    area       TEXT,
    status     TEXT,        -- pending | done | error
    s3_key     TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE usage (
    user_id TEXT,
    month   TEXT,           -- YYYY-MM
    count   INT DEFAULT 0,
    PRIMARY KEY (user_id, month)
);
```

---

### 5. ☁️ Infraestructura AWS

| Componente | Servicio | Notas |
|---|---|---|
| **Backend + Workers** | ECS Fargate | Sin servidores que administrar; escala automáticamente |
| **Frontend** | Vercel o S3 + CloudFront | CDN global, SSL automático |
| **Base de datos** | RDS PostgreSQL | Multi-AZ en producción |
| **Secretos** | AWS Secrets Manager | Reemplaza el `.env` local |
| **Archivos generados** | S3 + URLs firmadas | Los DOCX expiran a 1 hora |
| **Autenticación** | Amazon Cognito | Integrado con API Gateway |
| **LLM + RAG** | Amazon Bedrock + KB | Ya configurado en el proyecto |

---

## Reutilización del Código Existente

El código core **no necesita reescribirse**, solo reubicarse:

| Módulo actual | Rol en SaaS | Cambio necesario |
|---|---|---|
| `rag_service.py` | Llamado desde workers | Ninguno |
| `bedrock_services.py` | Llamado desde workers | Ninguno |
| `competencias_curriculares.py` | Importado por la API | Ninguno |
| `docx_generator.py` + `docx_parsers.py` | Llamado por workers | Guardar en S3 en vez del Desktop |
| `data/` JSONs | Montados en el contenedor o en S3 | Mínimo |
| `app.py` (Streamlit) | **Reemplazado** por FastAPI + Next.js | Total |

---

## Roadmap de Migración

```mermaid
timeline
    title Evolución a SaaS
    section Fase 1 – API (sem 1-2)
        Semana 1 : Extraer lógica de app.py a FastAPI
        Semana 2 : Cola asíncrona con Celery + Redis
                 : Docker Compose local funcional
    section Fase 2 – Identidad (sem 3-4)
        Semana 3 : Integrar Amazon Cognito
        Semana 4 : JWT en endpoints · PostgreSQL users/generations
    section Fase 3 – Frontend (sem 5-7)
        Semana 5 : Portal Next.js (formularios)
        Semana 6 : Historial y descarga de documentos
        Semana 7 : Deploy Vercel + CloudFront
    section Fase 4 – Producción (sem 8-10)
        Semana 8  : Deploy ECS Fargate · dominio + SSL
        Semana 9  : Planes de uso (Free/Pro)
        Semana 10 : Integración de pagos (Stripe)
```

---

## Seguridad y Consideraciones

- **Credenciales:** nunca en código; usar Secrets Manager o variables de entorno inyectadas por ECS Task Definitions.
- **CORS:** configurar en FastAPI solo los orígenes del frontend.
- **Rate limiting:** aplicar por `user_id` antes de llamar a Bedrock para controlar costos.
- **Logs y trazabilidad:** AWS CloudWatch + X-Ray para monitorear latencia de Claude y errores de generación.
- **DOCX y PII:** los documentos generados pueden contener datos del docente; definir política de retención en S3 (e.g., 90 días).

---

*Arquitectura diseñada para el proyecto **Generador Educativo AI** — Marzo 2026*
