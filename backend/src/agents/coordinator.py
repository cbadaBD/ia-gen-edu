# src/agents/coordinator.py
"""
Orquestador de Agentes: coordina el pipeline Generador → Validador → Formateador.
Devuelve (contenido: str, métricas: PipelineMetrics) para cada generación.

A partir de esta versión el pipeline usa LangGraph (edu_graph.py) como motor
de orquestación, con fallback al pipeline lineal original si LangGraph no está
disponible.
"""
import logging
import time
from dataclasses import dataclass, field
from typing import Optional, Tuple

from .generator_agent import GeneratorAgent
from .validator_agent import ValidatorAgent
from .formatter_agent import FormatterAgent
from ..core.bedrock_client import BedrockClient

# LangSmith: trazabilidad del pipeline completo
try:
    from langsmith import traceable as _ls_traceable
    _LANGSMITH_AVAILABLE = True
except ImportError:
    _LANGSMITH_AVAILABLE = False
    def _ls_traceable(**_kw):
        def decorator(fn):
            return fn
        return decorator

logger = logging.getLogger(__name__)


@dataclass
class PipelineMetrics:
    """Métricas de una ejecución del pipeline."""
    tipo: str = ""                    # 'unidad' | 'sesion'
    area_curricular: str = ""
    grado: str = ""
    metodologia: str = ""
    puntaje_validacion: int = 0       # 0–100
    errores_criticos: int = 0
    errores_advertencia: int = 0
    correcciones_aplicadas: int = 0
    tokens_aprox: int = 0
    duracion_ms: int = 0
    llm_model: str = BedrockClient.CLAUDE_SONNET
    motor: str = "langgraph"          # 'langgraph' | 'lineal'


class AgentCoordinator:
    """
    Orquesta los tres agentes especialistas usando LangGraph como motor.

    Pipeline (grafo de estado):
        generar → validar → (corregir → validar)* → formatear

    Si LangGraph no está disponible, usa el pipeline lineal legado como fallback.
    El contrato público es idéntico en ambos casos:
        generar_unidad_didactica(...)  → (contenido: str, métricas: PipelineMetrics)
        generar_sesion_aprendizaje(...) → (contenido: str, métricas: PipelineMetrics)
        mejorar_documento(...)          → contenido: str
    """

    def __init__(self, usar_validacion_llm: bool = True):
        # Agentes legados (usados en fallback y en mejorar_documento)
        self.generator = GeneratorAgent()
        self.validator = ValidatorAgent(usar_validacion_llm=usar_validacion_llm)
        self.formatter = FormatterAgent()
        self.max_correcciones = 1      # Solo para el pipeline lineal legado

        # Intentar cargar el grafo LangGraph
        try:
            from .edu_graph import get_edu_graph
            self._grafo = get_edu_graph()
        except Exception as e:
            logger.warning(f"[Coordinator] LangGraph no disponible, usando pipeline lineal: {e}")
            self._grafo = None

        motor = "langgraph" if self._grafo is not None else "lineal"
        logger.info(f"[Coordinator] Motor activo: {motor}")

    # ── API pública ───────────────────────────────────────────────────────────

    @_ls_traceable(
        name="pipeline-unidad-didactica",
        run_type="chain",
        tags=["pipeline", "unidad"],
    )
    def generar_unidad_didactica(
        self,
        area_curricular: str,
        grado,
        competencia_referencia: str = None,
        temas: str = None,
        num_sesiones: int = 6,
        producto_final: str = None,
    ) -> Tuple[str, PipelineMetrics]:
        """
        Genera una unidad didáctica con el pipeline completo.
        Returns: (contenido_final, métricas)
        """
        if self._grafo is not None:
            return self._generar_con_grafo_unidad(
                area_curricular, grado, competencia_referencia,
                temas, num_sesiones, producto_final,
            )
        return self._generar_lineal_unidad(
            area_curricular, grado, competencia_referencia,
            temas, num_sesiones, producto_final,
        )

    @_ls_traceable(
        name="pipeline-sesion-aprendizaje",
        run_type="chain",
        tags=["pipeline", "sesion"],
    )
    def generar_sesion_aprendizaje(
        self,
        titulo_unidad: str,
        titulo_sesion: str,
        nivel: str,
        grado: str,
        seccion: str,
        duracion: str,
        competencias_unidad: str = None,
        tema: str = None,
        metodologia: str = None,
    ) -> Tuple[str, PipelineMetrics]:
        """
        Genera una sesión de aprendizaje con el pipeline completo.
        Returns: (contenido_final, métricas)
        """
        if self._grafo is not None:
            return self._generar_con_grafo_sesion(
                titulo_unidad, titulo_sesion, nivel, grado,
                seccion, duracion, competencias_unidad, tema, metodologia,
            )
        return self._generar_lineal_sesion(
            titulo_unidad, titulo_sesion, nivel, grado,
            seccion, duracion, competencias_unidad, tema, metodologia,
        )

    @_ls_traceable(
        name="mejorar-documento",
        run_type="chain",
        tags=["mejora"],
    )
    def mejorar_documento(
        self,
        texto_documento: str,
        instruccion_usuario: str,
        tipo_documento: str = "documento",
    ) -> str:
        """Mejora un documento existente. Devuelve solo el string (sin métricas)."""
        logger.info(f"[Coordinator] Mejorando {tipo_documento}")
        contenido = self.generator.mejorar_documento(
            texto_documento=texto_documento,
            instruccion_usuario=instruccion_usuario,
            tipo_documento=tipo_documento,
        )
        return self.formatter.formatear(contenido)

    # ── Pipeline LangGraph ────────────────────────────────────────────────────

    def _generar_con_grafo_unidad(
        self, area_curricular, grado, competencias, temas, num_sesiones, producto_final,
    ) -> Tuple[str, PipelineMetrics]:
        from .graph_state import estado_inicial_unidad
        t0 = time.monotonic()

        estado = estado_inicial_unidad(
            area_curricular=area_curricular,
            grado=str(grado),
            temas=temas or "",
            num_sesiones=num_sesiones,
            producto_final=producto_final or "",
            competencias=competencias or "",
        )

        resultado = self._grafo.invoke(estado)

        duracion_ms = int((time.monotonic() - t0) * 1000)
        metricas = PipelineMetrics(
            tipo="unidad",
            area_curricular=area_curricular,
            grado=str(grado),
            puntaje_validacion=resultado.get("puntaje_validacion", 0),
            errores_criticos=sum(
                1 for e in resultado.get("errores_validacion", [])
                if e.get("tipo") == "CRITICO"
            ),
            errores_advertencia=sum(
                1 for e in resultado.get("errores_validacion", [])
                if e.get("tipo") == "ADVERTENCIA"
            ),
            correcciones_aplicadas=resultado.get("intentos_correccion", 0),
            tokens_aprox=resultado.get("tokens_aprox", 0),
            duracion_ms=duracion_ms,
            motor="langgraph",
        )

        logger.info(
            f"[Coordinator:LangGraph] Unidad completada. "
            f"Validación: {metricas.puntaje_validacion}/100, "
            f"Correcciones: {metricas.correcciones_aplicadas}, "
            f"Duración: {metricas.duracion_ms}ms"
        )
        return resultado.get("contenido_final", ""), metricas

    def _generar_con_grafo_sesion(
        self, titulo_unidad, titulo_sesion, nivel, grado,
        seccion, duracion, competencias, tema, metodologia,
    ) -> Tuple[str, PipelineMetrics]:
        from .graph_state import estado_inicial_sesion
        t0 = time.monotonic()

        estado = estado_inicial_sesion(
            titulo_unidad=titulo_unidad or "",
            titulo_sesion=titulo_sesion or "",
            nivel=nivel or "Secundaria",
            grado=str(grado),
            seccion=seccion or "A",
            duracion=duracion or "90 min",
            competencias=competencias or "",
            tema=tema or "",
            metodologia=metodologia or "",
        )

        resultado = self._grafo.invoke(estado)

        duracion_ms = int((time.monotonic() - t0) * 1000)
        metricas = PipelineMetrics(
            tipo="sesion",
            grado=str(grado),
            metodologia=metodologia or "",
            puntaje_validacion=resultado.get("puntaje_validacion", 0),
            errores_criticos=sum(
                1 for e in resultado.get("errores_validacion", [])
                if e.get("tipo") == "CRITICO"
            ),
            errores_advertencia=sum(
                1 for e in resultado.get("errores_validacion", [])
                if e.get("tipo") == "ADVERTENCIA"
            ),
            correcciones_aplicadas=resultado.get("intentos_correccion", 0),
            tokens_aprox=resultado.get("tokens_aprox", 0),
            duracion_ms=duracion_ms,
            motor="langgraph",
        )

        logger.info(
            f"[Coordinator:LangGraph] Sesión completada. "
            f"Validación: {metricas.puntaje_validacion}/100, "
            f"Duración: {metricas.duracion_ms}ms"
        )
        return resultado.get("contenido_final", ""), metricas

    # ── Pipeline lineal legado (fallback) ─────────────────────────────────────

    def _generar_lineal_unidad(
        self, area_curricular, grado, competencia_referencia,
        temas, num_sesiones, producto_final,
    ) -> Tuple[str, PipelineMetrics]:
        t0 = time.monotonic()
        metricas = PipelineMetrics(
            tipo="unidad", area_curricular=area_curricular,
            grado=str(grado), motor="lineal",
        )
        contenido = self.generator.generar_unidad_didactica(
            area_curricular=area_curricular, grado=grado,
            competencia_referencia=competencia_referencia, temas=temas,
            num_sesiones=num_sesiones, producto_final=producto_final,
        )
        reporte = self.validator.validar_unidad(
            contenido=contenido, area_curricular=area_curricular, grado=str(grado),
        )
        metricas.puntaje_validacion = reporte.puntaje
        metricas.errores_criticos = sum(1 for e in reporte.errores if e.tipo == "CRITICO")
        metricas.errores_advertencia = sum(1 for e in reporte.errores if e.tipo == "ADVERTENCIA")

        if reporte.tiene_errores_criticos:
            errores = [{"tipo": e.tipo, "mensaje": e.mensaje}
                       for e in reporte.errores if e.tipo == "CRITICO"]
            contenido = self.generator.corregir(contenido, errores)
            metricas.correcciones_aplicadas += 1
            reporte = self.validator.validar_unidad(
                contenido=contenido, area_curricular=area_curricular, grado=str(grado),
            )
            metricas.puntaje_validacion = reporte.puntaje

        contenido_final = self.formatter.formatear(contenido)
        metricas.tokens_aprox = len(contenido_final) // 4
        metricas.duracion_ms = int((time.monotonic() - t0) * 1000)
        return contenido_final, metricas

    def _generar_lineal_sesion(
        self, titulo_unidad, titulo_sesion, nivel, grado,
        seccion, duracion, competencias_unidad, tema, metodologia,
    ) -> Tuple[str, PipelineMetrics]:
        t0 = time.monotonic()
        metricas = PipelineMetrics(
            tipo="sesion", grado=str(grado),
            metodologia=metodologia or "", motor="lineal",
        )
        contenido = self.generator.generar_sesion_aprendizaje(
            titulo_unidad=titulo_unidad, titulo_sesion=titulo_sesion,
            nivel=nivel, grado=str(grado), seccion=seccion, duracion=duracion,
            competencias_unidad=competencias_unidad, tema=tema, metodologia=metodologia,
        )
        reporte = self.validator.validar_sesion(contenido)
        metricas.puntaje_validacion = reporte.puntaje
        metricas.errores_criticos = sum(1 for e in reporte.errores if e.tipo == "CRITICO")
        metricas.errores_advertencia = sum(1 for e in reporte.errores if e.tipo == "ADVERTENCIA")

        if reporte.tiene_errores_criticos:
            errores = [{"tipo": e.tipo, "mensaje": e.mensaje}
                       for e in reporte.errores if e.tipo == "CRITICO"]
            contenido = self.generator.corregir(contenido, errores)
            metricas.correcciones_aplicadas += 1

        contenido_final = self.formatter.formatear(contenido)
        metricas.tokens_aprox = len(contenido_final) // 4
        metricas.duracion_ms = int((time.monotonic() - t0) * 1000)
        return contenido_final, metricas


# ── Singleton ─────────────────────────────────────────────────────────────────
_default_coordinator: Optional[AgentCoordinator] = None


def get_coordinator(usar_validacion_llm: bool = True) -> AgentCoordinator:
    """Obtiene la instancia singleton del AgentCoordinator."""
    global _default_coordinator
    if _default_coordinator is None:
        _default_coordinator = AgentCoordinator(usar_validacion_llm=usar_validacion_llm)
    return _default_coordinator
