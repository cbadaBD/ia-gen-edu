# LangSmith & LangGraph — Guía de integración para EduGen AI

> **Contexto:** Este documento explica cómo aplicar LangSmith (observabilidad y trazabilidad) y LangGraph (orquestación de agentes como grafos de estado) al pipeline actual de generación educativa de este proyecto.

---

## Tabla de contenidos

1. [¿Qué problema resuelve cada herramienta?](#1-qué-problema-resuelve-cada-herramienta)
2. [Estado actual de la arquitectura](#2-estado-actual-de-la-arquitectura)
3. [LangSmith — Trazabilidad y evaluación](#3-langsmith--trazabilidad-y-evaluación)
4. [LangGraph — Orquestación como grafo de estado](#4-langgraph--orquestación-como-grafo-de-estado)
5. [Plan de migración paso a paso](#5-plan-de-migración-paso-a-paso)
6. [Comparativa: pipeline actual vs. con LangGraph](#6-comparativa-pipeline-actual-vs-con-langgraph)
7. [Dependencias y configuración](#7-dependencias-y-configuración)

---

## 1. ¿Qué problema resuelve cada herramienta?

| Herramienta | Categoría | Qué resuelve en este proyecto |
|---|---|---|
| **LangSmith** | Observabilidad / DevOps LLM | Permite ver *exactamente* qué prompt se envió a Bedrock, cuántos tokens consumió, cuánto tardó, y cuál fue la respuesta — en cada paso del pipeline |
| **LangGraph** | Orquestación de agentes | Reemplaza el `AgentCoordinator` lineal por un **grafo de estado** con nodos, ramas condicionales y loops, haciéndolo mucho más flexible y depurable |

---

## 2. Estado actual de la arquitectura

El pipeline actual en `src/agents/` sigue un flujo **lineal fijo**:

```
GeneratorAgent
    │
    ▼
ValidatorAgent  ──(errores críticos?)──▶ GeneratorAgent.corregir()
    │                                           │
    ▼◀──────────────────────────────────────────┘
FormatterAgent
    │
    ▼
  resultado final (str)
```

**Limitaciones actuales:**
- Si el validador detecta errores, solo hay **1 intento de corrección** (`max_correcciones = 1`)
- No hay visibilidad de qué pasó dentro del LLM (sin trazas)
- Si falla cualquier paso, el `try/except` en `bedrock_services.py` hace fallback al `legacy_generator` sin información de qué falló
- El grafo de corrección no puede ramificarse (ej: si falla la estructura, vs. si falla el contenido pedagógico, la acción correctora debería ser distinta)

---

## 3. LangSmith — Trazabilidad y evaluación

### ¿Qué es?

LangSmith es la plataforma de observabilidad de LangChain. Captura automáticamente cada llamada al LLM y la estructura en **trazas** (runs) que puedes inspeccionar en su UI web.

### Qué ganas en este proyecto

- Ver el prompt exacto enviado a Claude (Bedrock) para cada unidad o sesión generada
- Métricas de tokens, costo estimado y latencia **por nodo** del pipeline
- Comparar dos versiones de un prompt y ver cuál produce mejores resultados
- Etiquetar generaciones como "buenas" o "malas" para construir un dataset de evaluación
- Detectar cuándo el validador rechaza contenido y por qué

### Instalación

```bash
pip install langsmith
```

### Configuración (`.env`)

```env
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__xxxxxxxxxxxx        # Tu API key de LangSmith
LANGCHAIN_PROJECT=edugen-ai               # Nombre del proyecto en la UI
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
```

### Integración mínima (sin refactorizar nada)

LangSmith puede capturar llamadas a Bedrock si se usa el cliente de **LangChain** en lugar del boto3 directo. La forma más rápida es envolver el `BedrockClient` con un decorador de traza:

```python
# src/core/bedrock_client.py — añadir al método invocar()
from langsmith import traceable

class BedrockClient:

    @traceable(name="bedrock-invoke", run_type="llm")
    def invocar(self, prompt: str, max_tokens: int = 4000, **kwargs) -> str:
        # ... código actual sin cambios ...
```

Esto envía automáticamente a LangSmith:
- El prompt completo
- La respuesta completa
- Duración y metadatos

### Trazas por agente (integración completa)

Para ver cada nodo del pipeline como una traza separada (anidada), decorar cada método relevante:

```python
# src/agents/coordinator.py
from langsmith import traceable

class AgentCoordinator:

    @traceable(name="pipeline-unidad-didactica", run_type="chain")
    def generar_unidad_didactica(self, area_curricular, grado, ...):
        # nodo 1: generación
        contenido = self._run_generator(...)           # sub-traza
        # nodo 2: validación
        reporte = self._run_validator(contenido, ...)  # sub-traza
        # nodo 3: corrección (si aplica)
        if reporte.tiene_errores_criticos:
            contenido = self._run_corrector(...)       # sub-traza
        # nodo 4: formateo
        return self._run_formatter(contenido)          # sub-traza
```

En la UI de LangSmith verás el árbol completo:

```
pipeline-unidad-didactica
  ├── generator-agent (2.3s, 1842 tokens)
  ├── validator-agent (0.8s, 320 tokens)
  ├── corrector-agent (1.9s, 2100 tokens)   ← solo si hubo errores
  └── formatter-agent (0.01s, 0 tokens)
```

### Evaluación automática

LangSmith permite definir evaluadores para medir la calidad de las salidas:

```python
from langsmith.evaluation import evaluate

def evaluar_estructura_unidad(run, example):
    """Evaluador: verifica secciones obligatorias."""
    output = run.outputs.get("output", "")
    secciones = ["SITUACIÓN SIGNIFICATIVA", "PROPÓSITOS", "SECUENCIA"]
    puntaje = sum(1 for s in secciones if s in output.upper()) / len(secciones)
    return {"key": "estructura", "score": puntaje}

evaluate(
    lambda inputs: coordinator.generar_unidad_didactica(**inputs),
    data="dataset-unidades-v1",        # dataset en LangSmith
    evaluators=[evaluar_estructura_unidad],
    experiment_prefix="claude-sonnet-3-5",
)
```

---

## 4. LangGraph — Orquestación como grafo de estado

### ¿Qué es?

LangGraph es una librería de LangChain que permite definir flujos de agentes como un **grafo dirigido** (nodos + aristas condicionales). Cada nodo es una función que transforma el **estado** compartido.

### Instalación

```bash
pip install langgraph
```

### El estado del grafo (reemplaza PipelineMetrics + strings volátiles)

```python
# src/agents/graph_state.py
from typing import TypedDict, Optional, List

class EduGenState(TypedDict):
    # Input
    tipo: str                      # "unidad" | "sesion"
    area_curricular: str
    grado: str
    temas: str
    num_sesiones: int
    producto_final: str
    titulo_unidad: str
    titulo_sesion: str
    nivel: str
    seccion: str
    duracion: str
    metodologia: str
    competencias: str

    # Estado interno del pipeline
    contenido_generado: str        # Output crudo del GeneratorAgent
    errores_validacion: List[dict] # Lista de errores detectados
    puntaje_validacion: int        # 0-100
    intentos_correccion: int       # Contador de loops
    contenido_final: str           # Output del FormatterAgent

    # Métricas
    tokens_totales: int
    duracion_ms: int
```

### Los nodos del grafo

Cada nodo es una función pura que recibe el estado y devuelve un dict con las claves que modifica:

```python
# src/agents/graph_nodes.py
from .graph_state import EduGenState
from .generator_agent import GeneratorAgent
from .validator_agent import ValidatorAgent
from .formatter_agent import FormatterAgent

generator = GeneratorAgent()
validator = ValidatorAgent()
formatter = FormatterAgent()


def nodo_generar(state: EduGenState) -> dict:
    """Nodo 1: Genera el contenido educativo."""
    if state["tipo"] == "unidad":
        contenido = generator.generar_unidad_didactica(
            area_curricular=state["area_curricular"],
            grado=state["grado"],
            competencia_referencia=state["competencias"],
            temas=state["temas"],
            num_sesiones=state["num_sesiones"],
            producto_final=state["producto_final"],
        )
    else:
        contenido = generator.generar_sesion_aprendizaje(
            titulo_unidad=state["titulo_unidad"],
            titulo_sesion=state["titulo_sesion"],
            nivel=state["nivel"],
            grado=state["grado"],
            seccion=state["seccion"],
            duracion=state["duracion"],
            competencias_unidad=state["competencias"],
            metodologia=state["metodologia"],
        )
    return {"contenido_generado": contenido}


def nodo_validar(state: EduGenState) -> dict:
    """Nodo 2: Valida la estructura y calidad pedagógica."""
    if state["tipo"] == "unidad":
        reporte = validator.validar_unidad(
            state["contenido_generado"],
            state["area_curricular"],
            state["grado"],
        )
    else:
        reporte = validator.validar_sesion(state["contenido_generado"])

    errores = [
        {"tipo": e.tipo, "mensaje": e.mensaje}
        for e in reporte.errores
    ]
    return {
        "errores_validacion": errores,
        "puntaje_validacion": reporte.puntaje,
    }


def nodo_corregir(state: EduGenState) -> dict:
    """Nodo 3: Corrige errores críticos (se ejecuta en loop)."""
    errores_criticos = [
        e for e in state["errores_validacion"] if e["tipo"] == "CRITICO"
    ]
    contenido_corregido = generator.corregir(
        state["contenido_generado"], errores_criticos
    )
    return {
        "contenido_generado": contenido_corregido,
        "intentos_correccion": state.get("intentos_correccion", 0) + 1,
    }


def nodo_formatear(state: EduGenState) -> dict:
    """Nodo 4: Formatea y limpia el contenido final."""
    contenido_final = formatter.formatear(state["contenido_generado"])
    return {"contenido_final": contenido_final}
```

### Las aristas condicionales

Las aristas deciden qué nodo ejecutar a continuación según el estado:

```python
# src/agents/graph_nodes.py (continuación)

MAX_CORRECCIONES = 3  # antes era 1; ahora configurable

def decidir_tras_validacion(state: EduGenState) -> str:
    """
    Arista condicional: ¿necesita corrección?
    - Si hay errores críticos Y quedan intentos → "corregir"
    - Si no → "formatear"
    """
    tiene_criticos = any(
        e["tipo"] == "CRITICO" for e in state["errores_validacion"]
    )
    intentos = state.get("intentos_correccion", 0)

    if tiene_criticos and intentos < MAX_CORRECCIONES:
        return "corregir"
    return "formatear"


def decidir_tras_correccion(state: EduGenState) -> str:
    """
    Arista condicional: después de corregir → volver a validar.
    (Siempre vuelve a validar para verificar que la corrección fue efectiva)
    """
    return "validar"
```

### Construcción del grafo

```python
# src/agents/edu_graph.py
from langgraph.graph import StateGraph, END
from .graph_state import EduGenState
from .graph_nodes import (
    nodo_generar, nodo_validar, nodo_corregir, nodo_formatear,
    decidir_tras_validacion, decidir_tras_correccion,
)

def construir_grafo() -> StateGraph:
    grafo = StateGraph(EduGenState)

    # Registrar nodos
    grafo.add_node("generar",   nodo_generar)
    grafo.add_node("validar",   nodo_validar)
    grafo.add_node("corregir",  nodo_corregir)
    grafo.add_node("formatear", nodo_formatear)

    # Nodo de entrada
    grafo.set_entry_point("generar")

    # Aristas fijas
    grafo.add_edge("generar", "validar")

    # Arista condicional: validar → (corregir | formatear)
    grafo.add_conditional_edges(
        "validar",
        decidir_tras_validacion,
        {
            "corregir":  "corregir",
            "formatear": "formatear",
        }
    )

    # Arista de vuelta: corregir → validar (loop)
    grafo.add_edge("corregir", "validar")

    # Arista final
    grafo.add_edge("formatear", END)

    return grafo.compile()


# Singleton del grafo compilado
_grafo_compilado = None

def get_edu_graph():
    global _grafo_compilado
    if _grafo_compilado is None:
        _grafo_compilado = construir_grafo()
    return _grafo_compilado
```

El grafo resultante tiene esta forma:

```
[INICIO]
    │
    ▼
 generar
    │
    ▼
 validar ◀────────────────────┐
    │                         │
    ├─ errores críticos? ──▶ corregir (hasta 3 veces)
    │
    └─ OK / max intentos ──▶ formatear
                                  │
                                  ▼
                               [FIN]
```

### Integración con el coordinator existente

El `AgentCoordinator` puede delegar al grafo sin romper la interfaz actual:

```python
# src/agents/coordinator.py — versión con LangGraph
from .edu_graph import get_edu_graph

class AgentCoordinator:

    def generar_unidad_didactica(self, area_curricular, grado, ...):
        grafo = get_edu_graph()
        estado_inicial = {
            "tipo": "unidad",
            "area_curricular": area_curricular,
            "grado": str(grado),
            "temas": temas or "",
            "num_sesiones": num_sesiones,
            "producto_final": producto_final or "",
            "competencias": competencia_referencia or "",
            # Inicializar claves opcionales
            "titulo_unidad": "", "titulo_sesion": "", "nivel": "",
            "seccion": "", "duracion": "", "metodologia": "",
            "contenido_generado": "", "errores_validacion": [],
            "puntaje_validacion": 0, "intentos_correccion": 0,
            "contenido_final": "", "tokens_totales": 0, "duracion_ms": 0,
        }
        resultado = grafo.invoke(estado_inicial)

        # Construir métricas desde el estado final
        metricas = PipelineMetrics(
            tipo="unidad",
            area_curricular=area_curricular,
            grado=str(grado),
            puntaje_validacion=resultado["puntaje_validacion"],
            correcciones_aplicadas=resultado["intentos_correccion"],
            tokens_aprox=len(resultado["contenido_final"]) // 4,
        )
        return resultado["contenido_final"], metricas
```

### Visualización del grafo

LangGraph puede exportar el grafo como imagen (requiere `graphviz`):

```python
from src.agents.edu_graph import get_edu_graph

grafo = get_edu_graph()
imagen = grafo.get_graph().draw_mermaid_png()
with open("pipeline_grafo.png", "wb") as f:
    f.write(imagen)
```

O directamente en un notebook:

```python
from IPython.display import Image
Image(grafo.get_graph().draw_mermaid_png())
```

---

## 5. Plan de migración paso a paso

### Fase 1 — LangSmith (1-2 días, sin cambios de arquitectura)

1. Instalar `langsmith` y agregar las variables de entorno al `.env`
2. Decorar `BedrockClient.invocar()` con `@traceable`
3. Decorar los métodos principales de `AgentCoordinator` con `@traceable`
4. Verificar trazas en `https://smith.langchain.com`

> **Riesgo bajo** — si LangSmith falla, no afecta la generación de contenido.

### Fase 2 — Refactor del estado del grafo (2-3 días)

1. Crear `src/agents/graph_state.py` con `EduGenState`
2. Crear `src/agents/graph_nodes.py` con los 4 nodos y las 2 aristas condicionales
3. Crear `src/agents/edu_graph.py` con la construcción del grafo
4. Adaptar `AgentCoordinator` para delegar al grafo
5. Mantener compatibilidad de la interfaz pública (mismo contrato: `(contenido, metricas)`)

### Fase 3 — Evaluación con LangSmith (continuo)

1. Crear un **dataset** en LangSmith con ≥ 20 ejemplos de generaciones buenas
2. Definir evaluadores automáticos (estructura, coherencia pedagógica)
3. Correr evaluaciones al cambiar prompts o modelos

---

## 6. Comparativa: pipeline actual vs. con LangGraph

| Característica | Pipeline actual | Con LangGraph |
|---|---|---|
| Tipo de flujo | Lineal, secuencial | Grafo con loops y ramas |
| Intentos de corrección | Fijo: 1 | Configurable: N (recomendado: 3) |
| Visibilidad interna | Solo logs | UI gráfica del grafo + estado en cada nodo |
| Depuración | `logger.info()` en consola | Trazas en LangSmith con prompts completos |
| Evaluación de calidad | Manual | Automatizada con evaluadores LangSmith |
| Ramificación según error | No (un solo corrector) | Sí (ej: nodo diferente para errores de estructura vs. pedagógicos) |
| Checkpoint / resume | No | Sí (`MemorySaver` o `SqliteSaver`) |
| Tests | Difícil (estado implícito) | Fácil (estado es un dict tipado) |

---

## 7. Dependencias y configuración

### `requirements.txt` — añadir

```
langsmith>=0.1.0
langgraph>=0.2.0
langchain-aws>=0.2.0      # Si se migra el cliente Bedrock a LangChain
```

### Variables de entorno adicionales (`.env`)

```env
# LangSmith
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__<tu-api-key>
LANGCHAIN_PROJECT=edugen-ai
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com

# LangGraph (opcional: persistencia de estado entre runs)
LANGGRAPH_CHECKPOINT_BACKEND=sqlite    # o "memory" para desarrollo
LANGGRAPH_CHECKPOINT_PATH=./data/checkpoints.db
```

### Obtener API Key de LangSmith

1. Crear cuenta en [smith.langchain.com](https://smith.langchain.com)
2. Ir a **Settings → API Keys → Create API Key**
3. Copiar la key y pegarla en `.env`

> **Nota:** LangSmith tiene un tier gratuito generoso (hasta 5,000 trazas/mes). Suficiente para desarrollo.

---

*Documento generado para el proyecto EduGen AI — Marzo 2026*
