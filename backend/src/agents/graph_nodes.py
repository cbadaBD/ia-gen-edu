# src/agents/graph_nodes.py
"""
Nodos y aristas condicionales del grafo LangGraph para EduGen AI.

Cada nodo es una función pura:
  - Recibe el estado completo (EduGenState)
  - Devuelve un dict con SOLO las claves que modifica
  - LangGraph fusiona automáticamente el dict en el estado global

Las aristas condicionales son funciones que devuelven el nombre
del siguiente nodo según el estado actual.
"""
import logging
import time

from .graph_state import EduGenState
from .generator_agent import GeneratorAgent
from .validator_agent import ValidatorAgent
from .formatter_agent import FormatterAgent

logger = logging.getLogger(__name__)

# ── Número máximo de correcciones antes de pasar al formateador ──────────────
MAX_CORRECCIONES = 3

# ── Instancias compartidas (se crean una sola vez al importar el módulo) ─────
_generator = None
_validator = None
_formatter = None


def _get_agents():
    """Obtiene las instancias singleton de los agentes."""
    global _generator, _validator, _formatter
    if _generator is None:
        _generator = GeneratorAgent()
        _validator = ValidatorAgent(usar_validacion_llm=True)
        _formatter = FormatterAgent()
    return _generator, _validator, _formatter


# ── NODO 1: Generar ───────────────────────────────────────────────────────────

def nodo_generar(state: EduGenState) -> dict:
    """
    Genera el contenido educativo usando el GeneratorAgent.
    → Produce: contenido_generado
    """
    generator, _, _ = _get_agents()
    t0 = time.monotonic()

    logger.info(f"[Graph:generar] tipo={state.get('tipo')}, grado={state.get('grado')}")

    if state.get("tipo") == "unidad":
        contenido = generator.generar_unidad_didactica(
            area_curricular=state.get("area_curricular", ""),
            grado=state.get("grado", ""),
            competencia_referencia=state.get("competencias", "") or None,
            temas=state.get("temas", "") or None,
            num_sesiones=state.get("num_sesiones", 6),
            producto_final=state.get("producto_final", "") or None,
        )
    else:
        contenido = generator.generar_sesion_aprendizaje(
            titulo_unidad=state.get("titulo_unidad", ""),
            titulo_sesion=state.get("titulo_sesion", ""),
            nivel=state.get("nivel", "Secundaria"),
            grado=state.get("grado", ""),
            seccion=state.get("seccion", "A"),
            duracion=state.get("duracion", "90 min"),
            competencias_unidad=state.get("competencias", "") or None,
            tema=state.get("temas", "") or None,
            metodologia=state.get("metodologia", "") or None,
        )

    duracion_ms = int((time.monotonic() - t0) * 1000)
    logger.info(f"[Graph:generar] Generado en {duracion_ms}ms, {len(contenido)} chars")

    return {
        "contenido_generado": contenido,
        "duracion_ms": state.get("duracion_ms", 0) + duracion_ms,
    }


# ── NODO 2: Validar ───────────────────────────────────────────────────────────

def nodo_validar(state: EduGenState) -> dict:
    """
    Valida la estructura y calidad pedagógica del contenido.
    → Produce: errores_validacion, puntaje_validacion
    """
    _, validator, _ = _get_agents()

    logger.info(
        f"[Graph:validar] intento_previo={state.get('intentos_correccion', 0)}, "
        f"chars={len(state.get('contenido_generado', ''))}"
    )

    if state.get("tipo") == "unidad":
        reporte = validator.validar_unidad(
            contenido=state.get("contenido_generado", ""),
            area_curricular=state.get("area_curricular", ""),
            grado=state.get("grado", ""),
        )
    else:
        reporte = validator.validar_sesion(
            contenido=state.get("contenido_generado", ""),
            area_curricular=state.get("area_curricular", ""),
            grado=state.get("grado", ""),
        )

    errores = [
        {"tipo": e.tipo, "categoria": e.categoria, "mensaje": e.mensaje}
        for e in reporte.errores
    ]

    logger.info(f"[Graph:validar] puntaje={reporte.puntaje}/100, errores={len(errores)}")

    return {
        "errores_validacion": errores,
        "puntaje_validacion": reporte.puntaje,
    }


# ── NODO 3: Corregir ──────────────────────────────────────────────────────────

def nodo_corregir(state: EduGenState) -> dict:
    """
    Corrige los errores críticos detectados por el validador.
    → Produce: contenido_generado (corregido), intentos_correccion
    """
    generator, _, _ = _get_agents()

    errores_criticos = [
        e for e in state.get("errores_validacion", [])
        if e.get("tipo") == "CRITICO"
    ]

    intento_actual = state.get("intentos_correccion", 0) + 1
    logger.info(
        f"[Graph:corregir] intento={intento_actual}/{MAX_CORRECCIONES}, "
        f"errores_criticos={len(errores_criticos)}"
    )

    contenido_corregido = generator.corregir(
        contenido=state.get("contenido_generado", ""),
        errores=errores_criticos,
    )

    return {
        "contenido_generado": contenido_corregido,
        "intentos_correccion": intento_actual,
    }


# ── NODO 4: Formatear ─────────────────────────────────────────────────────────

def nodo_formatear(state: EduGenState) -> dict:
    """
    Aplica limpieza y normalización final al contenido.
    → Produce: contenido_final, tokens_aprox
    """
    _, _, formatter = _get_agents()

    logger.info("[Graph:formatear] Aplicando limpieza final")
    contenido_final = formatter.formatear(state.get("contenido_generado", ""))

    return {
        "contenido_final": contenido_final,
        "tokens_aprox": len(contenido_final) // 4,
    }


# ── ARISTAS CONDICIONALES ─────────────────────────────────────────────────────

def decidir_tras_validacion(state: EduGenState) -> str:
    """
    Decide el siguiente nodo después de validar.

    Lógica:
      - Si hay errores CRITICOS y aún quedan intentos → 'corregir'
      - En cualquier otro caso                        → 'formatear'
    """
    tiene_criticos = any(
        e.get("tipo") == "CRITICO"
        for e in state.get("errores_validacion", [])
    )
    intentos = state.get("intentos_correccion", 0)

    if tiene_criticos and intentos < MAX_CORRECCIONES:
        logger.info(
            f"[Graph:router] Errores críticos, corrigiendo "
            f"(intento {intentos + 1}/{MAX_CORRECCIONES})"
        )
        return "corregir"

    if tiene_criticos:
        logger.warning(
            f"[Graph:router] Máx correcciones alcanzado ({MAX_CORRECCIONES}), "
            "pasando al formateador con errores pendientes"
        )
    else:
        logger.info(
            f"[Graph:router] Validación OK (puntaje={state.get('puntaje_validacion')}/100)"
        )

    return "formatear"
