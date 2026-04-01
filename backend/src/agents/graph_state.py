# src/agents/graph_state.py
"""
Estado compartido del grafo LangGraph para el pipeline de generación educativa.

Cada nodo recibe este estado y devuelve un dict con las claves que modifica.
LangGraph fusiona automáticamente los dicts devueltos en el estado global.
"""
from typing import TypedDict, List, Optional


class EduGenState(TypedDict, total=False):
    """
    Estado completo del pipeline Generar → Validar → Corregir → Formatear.

    Campos de entrada (requeridos):
        tipo: 'unidad' | 'sesion'

    Campos para unidad didáctica:
        area_curricular, grado, temas, num_sesiones, producto_final, competencias

    Campos para sesión de aprendizaje:
        titulo_unidad, titulo_sesion, nivel, grado, seccion, duracion,
        metodologia, competencias

    Campos internos (llenados por los nodos):
        contenido_generado, errores_validacion, puntaje_validacion,
        intentos_correccion, contenido_final

    Métricas:
        tokens_aprox, duracion_ms
    """
    # ── Tipo de documento ────────────────────────────────────────────────────
    tipo: str                               # 'unidad' | 'sesion'

    # ── Parámetros para Unidad Didáctica ─────────────────────────────────────
    area_curricular: str
    grado: str
    temas: str
    num_sesiones: int
    producto_final: str
    competencias: str                       # texto plano con competencias

    # ── Parámetros para Sesión de Aprendizaje ────────────────────────────────
    titulo_unidad: str
    titulo_sesion: str
    nivel: str                              # 'Primaria' | 'Secundaria'
    seccion: str                            # 'A', 'B', etc.
    duracion: str                           # '90 min', '2 horas', etc.
    metodologia: str                        # 'ABP', 'ERCA', 'Aula Invertida', etc.

    # ── Estado interno del pipeline ──────────────────────────────────────────
    contenido_generado: str                 # Salida cruda del GeneratorAgent
    errores_validacion: List[dict]          # Lista de {tipo, mensaje} del Validator
    puntaje_validacion: int                 # 0-100
    intentos_correccion: int               # Contador de loops de corrección
    contenido_final: str                    # Salida del FormatterAgent (resultado final)

    # ── Métricas ─────────────────────────────────────────────────────────────
    tokens_aprox: int
    duracion_ms: int


def estado_inicial_unidad(
    area_curricular: str,
    grado: str,
    temas: str = "",
    num_sesiones: int = 6,
    producto_final: str = "",
    competencias: str = "",
) -> EduGenState:
    """Construye el estado inicial para una generación de unidad didáctica."""
    return EduGenState(
        tipo="unidad",
        area_curricular=area_curricular,
        grado=str(grado),
        temas=temas or "",
        num_sesiones=num_sesiones,
        producto_final=producto_final or "",
        competencias=competencias or "",
        # Campos de sesión (vacíos)
        titulo_unidad="",
        titulo_sesion="",
        nivel="",
        seccion="",
        duracion="",
        metodologia="",
        # Estado interno
        contenido_generado="",
        errores_validacion=[],
        puntaje_validacion=0,
        intentos_correccion=0,
        contenido_final="",
        tokens_aprox=0,
        duracion_ms=0,
    )


def estado_inicial_sesion(
    titulo_unidad: str,
    titulo_sesion: str,
    nivel: str,
    grado: str,
    seccion: str,
    duracion: str,
    competencias: str = "",
    tema: str = "",
    metodologia: str = "",
) -> EduGenState:
    """Construye el estado inicial para una generación de sesión de aprendizaje."""
    return EduGenState(
        tipo="sesion",
        titulo_unidad=titulo_unidad or "",
        titulo_sesion=titulo_sesion or "",
        nivel=nivel or "Secundaria",
        grado=str(grado),
        seccion=seccion or "A",
        duracion=duracion or "90 min",
        metodologia=metodologia or "",
        competencias=competencias or "",
        temas=tema or "",
        # Campos de unidad (vacíos)
        area_curricular="",
        num_sesiones=0,
        producto_final="",
        # Estado interno
        contenido_generado="",
        errores_validacion=[],
        puntaje_validacion=0,
        intentos_correccion=0,
        contenido_final="",
        tokens_aprox=0,
        duracion_ms=0,
    )
