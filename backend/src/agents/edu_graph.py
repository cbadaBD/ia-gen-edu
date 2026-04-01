# src/agents/edu_graph.py
"""
Construcción y compilación del grafo LangGraph para EduGen AI.

Grafo:
    [INICIO]
        │
        ▼
     generar
        │
        ▼
     validar ◀──────────────────────────┐
        │                               │
        ├─ errores críticos? ──▶ corregir (hasta MAX_CORRECCIONES veces)
        │
        └─ OK / max intentos ──▶ formatear
                                      │
                                      ▼
                                   [FIN]
"""
import logging
from typing import Optional

# LangGraph
try:
    from langgraph.graph import StateGraph, END
    _LANGGRAPH_AVAILABLE = True
except ImportError:
    _LANGGRAPH_AVAILABLE = False

from .graph_state import EduGenState
from .graph_nodes import (
    nodo_generar,
    nodo_validar,
    nodo_corregir,
    nodo_formatear,
    decidir_tras_validacion,
)

logger = logging.getLogger(__name__)


def construir_grafo():
    """
    Construye y compila el grafo LangGraph del pipeline educativo.

    Returns:
        CompiledGraph si langgraph está disponible, None si no.
    """
    if not _LANGGRAPH_AVAILABLE:
        logger.warning(
            "[EduGraph] langgraph no está instalado. "
            "Ejecuta: pip install langgraph>=0.2.0"
        )
        return None

    grafo = StateGraph(EduGenState)

    # ── Registrar nodos ───────────────────────────────────────────────────────
    grafo.add_node("generar",   nodo_generar)
    grafo.add_node("validar",   nodo_validar)
    grafo.add_node("corregir",  nodo_corregir)
    grafo.add_node("formatear", nodo_formatear)

    # ── Nodo de entrada ───────────────────────────────────────────────────────
    grafo.set_entry_point("generar")

    # ── Aristas fijas ─────────────────────────────────────────────────────────
    grafo.add_edge("generar", "validar")

    # ── Arista condicional: validar → (corregir | formatear) ─────────────────
    grafo.add_conditional_edges(
        "validar",
        decidir_tras_validacion,
        {
            "corregir":  "corregir",
            "formatear": "formatear",
        }
    )

    # ── Loop de corrección: corregir → validar ────────────────────────────────
    grafo.add_edge("corregir", "validar")

    # ── Nodo final ────────────────────────────────────────────────────────────
    grafo.add_edge("formatear", END)

    compiled = grafo.compile()
    logger.info("[EduGraph] Grafo compilado: generar→validar→(corregir→validar)*→formatear")
    return compiled


# ── Singleton del grafo compilado ─────────────────────────────────────────────
_grafo_compilado = None


def get_edu_graph():
    """
    Obtiene la instancia singleton del grafo compilado.

    Returns:
        CompiledGraph o None si langgraph no está instalado.
    """
    global _grafo_compilado
    if _grafo_compilado is None:
        _grafo_compilado = construir_grafo()
    return _grafo_compilado


def exportar_grafo_mermaid() -> Optional[str]:
    """
    Exporta el grafo como diagrama Mermaid (para documentación).

    Returns:
        String con el diagrama Mermaid, o None si no está disponible.
    """
    grafo = get_edu_graph()
    if grafo is None:
        return None
    try:
        return grafo.get_graph().draw_mermaid()
    except Exception as e:
        logger.warning(f"[EduGraph] No se pudo exportar Mermaid: {e}")
        return None


def exportar_grafo_png(ruta: str = "pipeline_grafo.png") -> bool:
    """
    Exporta el grafo como imagen PNG (requiere graphviz instalado).

    Args:
        ruta: Ruta donde guardar la imagen

    Returns:
        True si se generó exitosamente, False si falló.
    """
    grafo = get_edu_graph()
    if grafo is None:
        return False
    try:
        imagen = grafo.get_graph().draw_mermaid_png()
        with open(ruta, "wb") as f:
            f.write(imagen)
        logger.info(f"[EduGraph] Grafo exportado a {ruta}")
        return True
    except Exception as e:
        logger.warning(f"[EduGraph] No se pudo exportar PNG: {e}")
        return False
