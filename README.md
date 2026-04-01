# 📘 IA-GEN-EDU — Generador de Planificación Curricular con IA

Plataforma web de grado profesional diseñada para que docentes peruanos generen **Unidades Didácticas** y **Sesiones de Aprendizaje** alineadas al Currículo Nacional (CNEB/MINEDU) utilizando Inteligencia Artificial Generativa.

---

## 🎯 ¿Qué hace?

| Documento | Qué genera |
|---|---|
| **Unidad Didáctica** | Título motivador, Situación Significativa, Propósitos de Aprendizaje, Secuencia de Sesiones, Rúbrica Analítica (C/B/A/AD) vinculada al Producto Final |
| **Sesión de Aprendizaje** | Secuencia Didáctica adaptada a la metodología elegida (ERCA / ABP / Aula Invertida), Rúbrica Simplificada, Materiales, Reflexión docente |

Todos los documentos se exportan como **`.docx`** o **`.pdf`** listos para uso administrativo.

---

## ✨ Características clave

- 🧠 **Orquestación con LangGraph**: Pipeline basado en grafos de estado (Generar → Validar ↔ Corregir → Formatear) con hasta 3 ciclos de corrección automática.
- 🔍 **Observabilidad con LangSmith**: Trazabilidad completa de prompts, tokens y latencia para depuración avanzada y evaluación de calidad.
- 📐 **Reglas Pedagógicas**: El Producto Final gobierna la rúbrica; la Metodología cambia la estructura de la sesión.
- 📚 **RAG Curricular**: Enriquecimiento con documentos oficiales del MINEDU vía Amazon Bedrock Knowledge Bases.
- ✏️ **Editor Interactivo**: Refinamiento por sección mediante instrucciones libres de IA para un ajuste fino del docente.
- 🔐 **Seguridad**: Autenticación JWT con hash `bcrypt` y protección de rutas.

---

## 🏗️ Arquitectura Técnica de Agentes (LangGraph)

El corazón del sistema es un **grafo de estado cíclico** que implementa técnicas de **Self-Criticism** y **Autocorrección**.

### Diagrama de Flujo
```mermaid
graph TD
    Start((Docente Solicita Generación)) --> Init[Inicializar EduGenState]
    
    subgraph Generación_con_RAG [Fase 1: Generación]
        Init --> RAG[RAG: Búsqueda en Bedrock Knowledge Bases]
        RAG --> Bedrock[LLM: Invocación Claude 3 Sonnet]
        Bedrock --> Content[Contenido Generado]
    end

    subgraph Evaluación_Multicapa [Fase 2: Validación]
        Content --> SV[StructureValidator: Regex/Heurísticas]
        SV --> CV[ContentValidator: LLM-as-a-judge Haiku]
        CV --> Report[ValidationReport: Score + Lista Errores]
    end

    Report --> Router{¿Tiene errores críticos?}
    
    subgraph Ciclo_de_Refinamiento [Fase 3: Autocorrección]
        Router -- "SÍ (y < 3 intentos)" --> Corregir[Nodo: Corregir Errores Específicos]
        Corregir --> Bedrock
    end

    Router -- "NO / Max Intentos" --> Formatear[Nodo: Limpieza y Formato final]
    Formatear --> End((Documento Listo / Exportar))

    %% Instrumentación
    subgraph Observabilidad [LangSmith Tracing]
        Init -.-> Trace((Registro de Trazas))
        Bedrock -.-> Trace
        CV -.-> Trace
        Trace -.-> Dashboard[Dashboard: edugen-ai]
    end

    style Observabilidad stroke:#f66,stroke-width:2px,stroke-dasharray: 5 5
    style Generación_con_RAG fill:#f9f,stroke:#333,stroke-width:2px
    style Evaluación_Multicapa fill:#bbf,stroke:#333,stroke-width:2px

```

### El Estado: `EduGenState`
Utilizamos un `TypedDict` que actúa como la memoria compartida del pipeline. Cada nodo recibe este estado y devuelve las claves que ha modificado.

### Los Nodos del Grafo
- **`nodo_generar`**: Invoca a **Claude 3 Sonnet** inyectando plantillas de prompt en Markdown y contexto RAG.
- **`nodo_validar`**: Validación en dos pasos: **Estructural** (Regex) y **Semántica** (LLM-as-a-judge con **Claude 3 Haiku**).
- **`nodo_corregir`**: Re-escritura enfocada únicamente en resolver los fallos estructurales detectados.
- **`nodo_formatear`**: Limpieza de tablas Markdown y normalización de texto para exportación.

---

## 🔍 Observabilidad con LangSmith

El sistema está instrumentado para ofrecer transparencia total:
- **Tracing**: Decorador `@traceable` en wrappers de Bedrock y Coordinator.
- **Labels**: Metadatos enriquecidos con `run_type="llm"`, `model="claude-3-sonnet"`, y tags especializados.
- **Evaluación**: Capacidad de analizar datasets históricos para mejorar la precisión de los prompts.

---

## 📂 Estructura del proyecto

```
ia-gen-edu/
├── frontend/               # React + Vite + TailwindCSS
├── backend/                # FastAPI Core
│   ├── run.py              # Punto de entrada
│   ├── src/
│   │   ├── agents/         # Grafos de LangGraph, nodos y estado
│   │   ├── api/            # Rutas y lógica REST (auth, generation, export)
│   │   ├── core/           # Clientes Bedrock, LangChain y RAGService
│   │   ├── prompts/        # Plantillas Markdown (.md) por documento
│   │   └── validators/     # Validadores programáticos y LLM
│   └── venv/               # Entorno virtual corregido
├── .env                    # Configuración (AWS + LangChain)
└── .vscode/                # Configuración de depuración automática
```

---

## ⚙️ Instalación y Configuración

### 1. Configurar Entorno (`.env`)
```env
# AWS Bedrock
AWS_ACCESS_KEY_ID=tu_key
AWS_SECRET_ACCESS_KEY=tu_secret
AWS_REGION=us-east-1

# LangSmith (Observabilidad)
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__...
LANGCHAIN_PROJECT=edugen-ai
```

### 2. Ejecutar con VS Code (Recomendado)
Usa el panel **Run and Debug** (`Ctrl+Shift+D`):
- Selecciona **`🔥 Backend + Frontend`**.
- Pulsa **F5**. Esto levantará el backend (:8000) y el frontend (:5173) automáticamente.

---

## 🕹️ Flujo de uso

1. **Login** → Crear cuenta o ingresar.
2. **Dashboard** → Botón *Nueva Unidad* o *Nueva Sesión*.
3. **Wizard (3 pasos)**:
   - Paso 1: Área Curricular + Grado.
   - Paso 2: Datos técnicos (Competencias, Temáticas, Producto Final o Metodología).
   - Paso 3: Confirmación y Generación.
4. **Editor** → Revisar y editar cada sección con soporte de IA.
5. **Exportar** → Descargar como `.docx` o `.pdf`.

---

## 🧠 Metodologías soportadas en Sesión

| Metodología | Comportamiento del sistema |
|---|---|
| **ERCA** | Inicio: actividad vivencial. Desarrollo: reflexión → conceptualización → aplicación |
| **ABP** | Inicio: planteamiento de problema real. Desarrollo: análisis → diseño → validación |
| **Aula Invertida** | Inicio: verificar lectura/vídeo previo. Desarrollo: debate y análisis profundo |

---

## 📋 Tecnologías de Vanguardia

| Capa | Tecnología |
|---|---|
| **Orquestación** | **LangGraph** (Grafos de estado) |
| **Observabilidad** | **LangSmith** |
| **Modelos IA** | Amazon Bedrock (**Claude 3 Sonnet / Haiku**) |
| **Backend** | FastAPI, SQLAlchemy (SQLite), JWT Auth |
| **Frontend** | React 18, Vite, TailwindCSS, Lucide Icons |
| **Exportación** | python-docx, WeasyPrint |

---

## 📘 Contexto académico
Este proyecto forma parte de una investigación sobre el impacto de la **IA Generativa en la carga administrativa docente**. Implementa técnicas de **Retrieval-Augmented Generation (RAG)** y **Sistemas de Agentes** para asegurar que la planificación generada cumpla estrictamente con el Currículo Nacional de Educación Básica (CNEB).