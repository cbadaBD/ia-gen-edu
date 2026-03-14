import boto3
import json
import os
import re
from botocore.exceptions import NoCredentialsError, ClientError

# Cargar variables de entorno desde .env si existe (solo en desarrollo local)
# En Docker, las variables se pasan directamente desde docker-compose.yml
try:
    from dotenv import load_dotenv
    # Intentar cargar .env solo si existe (no falla si no existe)
    import pathlib
    env_path = pathlib.Path(__file__).parent.parent.parent / '.env'
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
except (ImportError, Exception):
    # Si no hay dotenv o hay algún error, continuar (las variables pueden venir del sistema)
    pass

# Valores institucionales permitidos (solo estos deben aparecer en documentos generados)
VALORES_PERMITIDOS = [
    "Participación",
    "Respeto",
    "Solidaridad",
    "Conciencia crítica",
    "Compromiso ambiental",
    "Apertura y acogida",
    "Gratitud y donación",
    "Compasión y misericordia",
    "Cuidado y promoción de la vida",
    "Discernimiento y compromiso",
    "Encuentro personal con Jesucristo",
    "Caridad",
    "Experiencia comunitaria de la fe",
]

# Enfoques transversales permitidos (solo estos deben aparecer en documentos generados)
ENFOQUES_TRANSVERSALES_PERMITIDOS = [
    "Búsqueda de la excelencia: Superación personal.",
    "Enfoque ambiental: justicia y solidaridad.",
    "Enfoque de derecho: conciencia de derechos.",
    "Atención a la diversidad: respeto por las diferencias.",
    "Enfoque orientación al bien común: empatía y solidaridad.",
    "Enfoque de derecho: libertad y responsabilidad.",
    "Enfoque Ambiental: respeto a toda forma de vida, solidaridad planetaria y equidad intergeneracional.",
    "Enfoque intercultural: respeto a la identidad cultural y diálogo intercultural.",
]

def crear_cliente_bedrock():
    """
    Crea un cliente de Bedrock con manejo adecuado de credenciales.
    
    Returns:
        Cliente de bedrock-runtime configurado
        
    Raises:
        Exception: Si no se pueden encontrar las credenciales de AWS
    """
    # Verificar que las credenciales estén disponibles
    aws_access_key = (os.environ.get('AWS_ACCESS_KEY_ID') or os.environ.get('AWS_ACCESS_KEY') or '').strip()
    aws_secret_key = (os.environ.get('AWS_SECRET_ACCESS_KEY') or os.environ.get('AWS_SECRET_KEY') or '').strip()
    aws_session_token = (os.environ.get('AWS_SESSION_TOKEN') or '').strip() or None
    aws_region = (os.environ.get('AWS_REGION') or 'us-east-1').strip()
    aws_profile = (os.environ.get('AWS_PROFILE') or '').strip() or None
    
    # Si hay credenciales en variables de entorno, usarlas explícitamente
    if aws_access_key and aws_secret_key:
        try:
            client_kwargs = {
                'service_name': 'bedrock-runtime',
                'region_name': aws_region,
                'aws_access_key_id': aws_access_key,
                'aws_secret_access_key': aws_secret_key
            }
            
            # Agregar session token si está presente (para credenciales temporales)
            if aws_session_token:
                client_kwargs['aws_session_token'] = aws_session_token
            
            bedrock_runtime = boto3.client(**client_kwargs)
            # Validar que el cliente funcione intentando obtener credenciales
            try:
                bedrock_runtime._client_config.credentials
            except:
                pass  # Si no puede obtener credenciales aquí, se validará al usarlo
            return bedrock_runtime
        except Exception as e:
            error_msg = (
                f"❌ Error al crear cliente de Bedrock con credenciales explícitas: {str(e)}\n\n"
                "Verifica que:\n"
                "1. Las credenciales de AWS sean correctas\n"
                "2. Tengas permisos para usar Amazon Bedrock\n"
                "3. La región especificada sea correcta\n"
                "4. Bedrock esté habilitado en tu cuenta AWS\n"
            )
            raise Exception(error_msg)
    
    # Si no hay credenciales en variables de entorno, intentar usar perfil de AWS o credenciales por defecto
    try:
        # Si hay un perfil especificado, usarlo
        if aws_profile:
            session = boto3.Session(profile_name=aws_profile)
            # Validar que el perfil tenga credenciales antes de crear el cliente
            credentials = session.get_credentials()
            if not credentials:
                raise Exception(f"No se encontraron credenciales para el perfil '{aws_profile}'")
            bedrock_runtime = session.client(
                service_name='bedrock-runtime',
                region_name=aws_region
            )
        else:
            # Intentar usar credenciales por defecto de AWS (desde ~/.aws/credentials o IAM role)
            session = boto3.Session()
            # Validar que haya credenciales disponibles antes de crear el cliente
            credentials = session.get_credentials()
            if not credentials:
                raise Exception("No se encontraron credenciales de AWS en el sistema")
            bedrock_runtime = boto3.client(
                service_name='bedrock-runtime',
                region_name=aws_region
            )
        
        # Validar que el cliente tenga credenciales válidas intentando acceder a ellas
        try:
            # Intentar obtener las credenciales del cliente para validar que estén disponibles
            if hasattr(bedrock_runtime, '_client_config'):
                client_credentials = bedrock_runtime._client_config.credentials
                if not client_credentials:
                    # Si no hay credenciales en el cliente, intentar obtenerlas de la sesión
                    if not credentials:
                        raise Exception("No se pudieron obtener credenciales válidas del cliente")
        except AttributeError:
            # Si no tiene _client_config, verificar las credenciales de la sesión
            if not credentials:
                raise Exception("No se encontraron credenciales válidas")
        except Exception:
            # Si hay algún error al validar, verificar las credenciales de la sesión
            if not credentials:
                raise Exception("No se encontraron credenciales válidas")
        
        return bedrock_runtime
        
    except Exception as e:
        # Diagnosticar qué variables están disponibles
        env_vars = {k: ('Configurado' if v and v.strip() else 'Vacío o no configurado') 
                   for k, v in os.environ.items() if 'AWS' in k}
        env_info = "\n".join([f"  {k}: {v}" for k, v in env_vars.items()]) if env_vars else "  Ninguna variable AWS encontrada"
        
        error_msg = (
            "❌ Error: No se encontraron credenciales de AWS.\n\n"
            f"Variables de entorno detectadas:\n{env_info if env_info else '  Ninguna variable AWS encontrada'}\n\n"
            "Por favor, configura tus credenciales de una de las siguientes formas:\n\n"
            "1. Crear archivo .env en la raíz del proyecto con:\n"
            "   AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   AWS_REGION=us-east-1\n\n"
            "2. Configurar variables de entorno del sistema:\n"
            "   export AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   export AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   export AWS_REGION=us-east-1\n\n"
            "3. Configurar perfil de AWS (~/.aws/credentials):\n"
            "   aws configure\n\n"
            "4. Si usas Docker, asegúrate de que:\n"
            "   - El archivo .env existe en la raíz del proyecto\n"
            "   - docker-compose.yml tiene: env_file: - .env\n"
            "   - Las variables están en la sección environment:\n"
            "     environment:\n"
            "       - AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}\n"
            "       - AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}\n"
            "   - Reconstruye el contenedor: docker-compose down && docker-compose up --build\n\n"
            f"Error detallado: {str(e)}"
        )
        raise Exception(error_msg)

def limpiar_contenido_html(contenido):
    """
    Limpia etiquetas HTML y viñetas del contenido generado preservando el formato de tabla.
    
    Args:
        contenido: Texto que puede contener etiquetas HTML y viñetas
        
    Returns:
        Texto limpio sin etiquetas HTML ni viñetas, preservando formato de tabla
    """
    if not contenido:
        return contenido
    
    # Primero, proteger las líneas de tabla (que contienen |)
    lineas = contenido.split('\n')
    lineas_procesadas = []
    
    for linea in lineas:
        # Si es una línea de tabla, limpiar HTML y viñetas pero preservar estructura
        if '|' in linea:
            # Reemplazar <br> dentro de celdas con un marcador especial que luego se convertirá en salto de línea
            # Usamos un marcador temporal que no aparecerá en el texto normal
            linea = re.sub(r'<br\s*/?>', '\n', linea, flags=re.IGNORECASE)
            # Eliminar otras etiquetas HTML pero mantener el contenido
            linea = re.sub(r'<[^>]+>', '', linea)
            # Eliminar viñetas (•, -, *, →, etc.) al inicio de líneas dentro de celdas
            # Buscar viñetas seguidas de espacio dentro del contenido de la celda
            # Patrón: viñeta al inicio después de | o después de salto de línea dentro de la celda
            partes = linea.split('|')
            if len(partes) >= 3:  # Tiene al menos item | contenido |
                # Procesar el contenido (partes[1] es ITEM, partes[2] es CONTENIDO)
                if len(partes) > 2:
                    contenido_celda = partes[2]
                    # Eliminar viñetas al inicio de líneas dentro del contenido
                    contenido_celda = re.sub(r'^[\s]*[•\-\*→▪▫○●]\s*', '', contenido_celda, flags=re.MULTILINE)
                    # Eliminar viñetas en medio del texto (con espacio antes)
                    contenido_celda = re.sub(r'\s+[•\-\*→▪▫○●]\s+', ' ', contenido_celda)
                    contenido_celda = re.sub(r'\s+[•\-\*→▪▫○●]\s*', ' ', contenido_celda)
                    # Reconstruir la línea
                    partes[2] = contenido_celda
                    linea = '|'.join(partes)
            # Limpiar espacios múltiples pero preservar saltos de línea dentro de celdas
            # No reemplazar espacios múltiples si hay saltos de línea, para preservar la estructura
            if '\n' not in linea:
                linea = re.sub(r' +', ' ', linea)
            lineas_procesadas.append(linea)
        else:
            # Para líneas que no son tabla, reemplazar <br> con saltos de línea
            linea = re.sub(r'<br\s*/?>', '\n', linea, flags=re.IGNORECASE)
            # Reemplazar </p> con salto de línea
            linea = re.sub(r'</p>', '\n', linea, flags=re.IGNORECASE)
            # Reemplazar <p> con salto de línea
            linea = re.sub(r'<p[^>]*>', '\n', linea, flags=re.IGNORECASE)
            # Eliminar otras etiquetas HTML
            linea = re.sub(r'<[^>]+>', '', linea)
            # Eliminar viñetas
            linea = re.sub(r'^[\s]*[•\-\*→▪▫○●]\s*', '', linea)
            linea = re.sub(r'\s+[•\-\*→▪▫○●]\s+', ' ', linea)
            lineas_procesadas.append(linea)
    
    contenido = '\n'.join(lineas_procesadas)
    
    # Limpiar múltiples saltos de línea consecutivos (máximo 2) pero solo fuera de líneas de tabla
    lineas_finales = []
    for linea in contenido.split('\n'):
        if '|' in linea:
            # Líneas de tabla: mantener como están
            lineas_finales.append(linea)
        else:
            # Líneas normales: agregar solo si no es vacía
            if linea.strip():
                lineas_finales.append(linea.strip())
    
    return '\n'.join(lineas_finales)

def dividir_contenido_largo_en_filas(item, contenido):
    """
    Divide el contenido largo de una celda en múltiples filas.
    Si el contenido tiene saltos de línea, cada línea adicional se convierte en una nueva fila
    con un espacio en blanco en la columna ITEM para mantener la alineación.
    
    Args:
        item: Texto del item (columna izquierda)
        contenido: Texto del contenido (columna derecha), puede tener saltos de línea
        
    Returns:
        Lista de filas de tabla en formato [item, contenido]
    """
    if not contenido:
        return [[item, ""]]
    
    # Dividir el contenido por saltos de línea
    lineas_contenido = contenido.split('\n')
    filas = []
    
    # Primera fila: item + primera línea de contenido
    if lineas_contenido:
        filas.append([item, lineas_contenido[0].strip()])
        
        # Filas adicionales: espacio en blanco + líneas restantes de contenido
        for linea_restante in lineas_contenido[1:]:
            if linea_restante.strip():  # Solo agregar si la línea no está vacía
                filas.append([" ", linea_restante.strip()])  # Espacio en blanco en ITEM
    
    return filas if filas else [[item, ""]]


def asegurar_tabla_existe(contenido):
    """
    Verifica si el contenido tiene una tabla. Si no la tiene, intenta crear una
    envolviendo el contenido existente en formato de tabla.
    
    Args:
        contenido: Texto que debería contener una tabla
        
    Returns:
        Contenido con tabla garantizada
    """
    if not contenido:
        return contenido
    
    contenido_stripped = contenido.strip()
    
    # Verificar si ya tiene una tabla (buscar encabezado o separador)
    tiene_tabla = (
        '| ITEM | CONTENIDO |' in contenido_stripped or
        '|------|-----------|' in contenido_stripped or
        (contenido_stripped.startswith('|') and '|' in contenido_stripped[1:])
    )
    
    if tiene_tabla:
        return contenido
    
    # Si no tiene tabla, crear una envolviendo el contenido
    lineas = contenido_stripped.split('\n')
    
    # Buscar patrones comunes de items (palabras en mayúsculas o con **)
    items_detectados = []
    contenido_por_item = {}
    item_actual = None
    contenido_actual = []
    
    for linea in lineas:
        linea_stripped = linea.strip()
        if not linea_stripped:
            continue
        
        # Detectar si es un item (palabras en mayúsculas, con **, o que termina en :)
        es_item = (
            linea_stripped.startswith('**') and linea_stripped.endswith('**') or
            (linea_stripped.isupper() and len(linea_stripped.split()) <= 5) or
            (':' in linea_stripped and len(linea_stripped.split(':')[0].split()) <= 4)
        )
        
        if es_item and not item_actual:
            # Nuevo item detectado
            if item_actual:
                contenido_por_item[item_actual] = '\n'.join(contenido_actual)
            item_actual = linea_stripped.replace('**', '').replace(':', '').strip()
            items_detectados.append(item_actual)
            contenido_actual = []
        elif item_actual:
            contenido_actual.append(linea_stripped)
        else:
            # Contenido sin item asociado, crear item genérico
            if not items_detectados:
                item_actual = "CONTENIDO"
                items_detectados.append(item_actual)
            contenido_actual.append(linea_stripped)
    
    # Guardar último item
    if item_actual:
        contenido_por_item[item_actual] = '\n'.join(contenido_actual)
    
    # Si no se detectaron items estructurados, crear tabla simple con todo el contenido
    if not items_detectados:
        tabla = "| ITEM | CONTENIDO |\n|------|-----------|\n"
        tabla += f"| CONTENIDO | {contenido_stripped} |"
        return tabla
    
    # Construir tabla con items detectados
    tabla = "| ITEM | CONTENIDO |\n|------|-----------|\n"
    for item in items_detectados:
        contenido_item = contenido_por_item.get(item, "").strip()
        if contenido_item:
            tabla += f"| **{item}** | {contenido_item} |\n"
        else:
            tabla += f"| **{item}** | |\n"
    
    return tabla.strip()


def validar_y_corregir_formato_tabla(contenido):
    """
    Valida y corrige el formato de la tabla para asegurar que todo el contenido esté dentro de las celdas.
    Mueve agresivamente todo el contenido suelto dentro de las celdas correspondientes.
    También valida que ITEM esté siempre a la izquierda y CONTENIDO a la derecha.
    Si el contenido tiene saltos de línea, divide en múltiples filas con espacio en blanco en ITEM.
    
    Args:
        contenido: Texto que debería ser una tabla
        
    Returns:
        Contenido corregido con formato de tabla válido
    """
    if not contenido:
        return contenido
    
    # Primero validar y corregir el orden de las columnas
    contenido = validar_orden_columnas_tabla(contenido)
    
    lineas = contenido.split('\n')
    lineas_corregidas = []
    dentro_tabla = False
    ultima_fila_tabla_idx = -1
    contenido_suelto_actual = []
    
    i = 0
    while i < len(lineas):
        linea_original = lineas[i]
        linea = linea_original.strip()
        
        # Detectar inicio de tabla
        if '| ITEM | CONTENIDO |' in linea or '|------|-----------|' in linea:
            dentro_tabla = True
            # Procesar cualquier contenido suelto acumulado antes de la tabla
            if contenido_suelto_actual:
                contenido_suelto_actual = []  # Descartar contenido antes de la tabla
            lineas_corregidas.append(linea)
            i += 1
            continue
        
        # Si estamos dentro de la tabla
        if dentro_tabla:
            # Verificar si es una línea de tabla (tiene | y al menos 2 columnas)
            if '|' in linea:
                # Primero procesar contenido suelto acumulado convirtiéndolo en filas de tabla
                if contenido_suelto_actual:
                    contenido_combinado = '\n'.join(contenido_suelto_actual)
                    if contenido_combinado.strip():
                        # Dividir contenido largo en múltiples filas
                        filas = dividir_contenido_largo_en_filas(" ", contenido_combinado.strip())
                        for fila_item, fila_contenido in filas:
                            fila_tabla = f"| {fila_item} | {fila_contenido} |"
                            lineas_corregidas.append(fila_tabla)
                    contenido_suelto_actual = []
                
                # Verificar que tenga el formato correcto de tabla
                # Contar las barras | para verificar estructura
                num_barras = linea.count('|')
                if num_barras >= 2:
                    # Es una fila válida de tabla - extraer item y contenido
                    partes = linea.split('|')
                    if len(partes) >= 3:
                        item = partes[1].strip()
                        contenido_celda = partes[2].strip()
                        # Si el contenido tiene saltos de línea (detectados por \n en la cadena original),
                        # o si la línea no termina correctamente, puede ser contenido multi-línea
                        # Dividir contenido largo en múltiples filas si tiene saltos de línea
                        filas = dividir_contenido_largo_en_filas(item, contenido_celda)
                        for fila_item, fila_contenido in filas:
                            fila_tabla = f"| {fila_item} | {fila_contenido} |"
                            lineas_corregidas.append(fila_tabla)
                        ultima_fila_tabla_idx = len(lineas_corregidas) - 1
                    else:
                        # Formato incorrecto, mantener como está
                        lineas_corregidas.append(linea)
                        ultima_fila_tabla_idx = len(lineas_corregidas) - 1
                else:
                    # No es una fila válida, convertir en fila de tabla con item vacío
                    if linea:
                        # Dividir contenido largo en múltiples filas
                        filas = dividir_contenido_largo_en_filas(" ", linea)
                        for fila_item, fila_contenido in filas:
                            fila_tabla = f"| {fila_item} | {fila_contenido} |"
                            lineas_corregidas.append(fila_tabla)
                        ultima_fila_tabla_idx = len(lineas_corregidas) - 1
            else:
                # Línea sin |, puede ser continuación del contenido de la última celda
                # o contenido suelto que debe convertirse en fila de tabla
                if linea:  # Solo agregar si no está vacía
                    # Verificar si la última fila tiene contenido que puede continuarse
                    if (lineas_corregidas and 
                        lineas_corregidas[-1].startswith('|') and
                        ultima_fila_tabla_idx >= 0):
                        # Intentar agregar a la última fila como continuación del contenido
                        ultima_fila = lineas_corregidas[ultima_fila_tabla_idx]
                        partes_ultima = ultima_fila.split('|')
                        if len(partes_ultima) >= 3:
                            # Agregar como nueva fila con espacio en blanco en ITEM
                            fila_tabla = f"|  | {linea} |"
                            lineas_corregidas.append(fila_tabla)
                            ultima_fila_tabla_idx = len(lineas_corregidas) - 1
                        else:
                            # No se pudo parsear, crear nueva fila
                            filas = dividir_contenido_largo_en_filas(" ", linea)
                            for fila_item, fila_contenido in filas:
                                fila_tabla = f"| {fila_item} | {fila_contenido} |"
                                lineas_corregidas.append(fila_tabla)
                            ultima_fila_tabla_idx = len(lineas_corregidas) - 1
                    else:
                        # No hay última fila válida, crear nueva fila
                        filas = dividir_contenido_largo_en_filas(" ", linea)
                        for fila_item, fila_contenido in filas:
                            fila_tabla = f"| {fila_item} | {fila_contenido} |"
                            lineas_corregidas.append(fila_tabla)
                        ultima_fila_tabla_idx = len(lineas_corregidas) - 1
                    contenido_suelto_actual = []  # Ya se procesó
        else:
            # Contenido antes de la tabla, ignorar completamente
            pass
        
        i += 1
    
    # Procesar cualquier contenido suelto restante al final convirtiéndolo en filas de tabla
    if contenido_suelto_actual:
        for contenido_suelto in contenido_suelto_actual:
            if contenido_suelto.strip():
                # Dividir contenido largo en múltiples filas
                filas = dividir_contenido_largo_en_filas(" ", contenido_suelto.strip())
                for fila_item, fila_contenido in filas:
                    fila_tabla = f"| {fila_item} | {fila_contenido} |"
                    lineas_corregidas.append(fila_tabla)
    
    # Si no hay tabla detectada, retornar el contenido original
    if not dentro_tabla:
        return contenido
    
    # Asegurar que solo haya líneas de tabla en el resultado
    resultado_final = []
    for linea in lineas_corregidas:
        if '|' in linea or not linea.strip():
            resultado_final.append(linea)
        # Si hay una línea sin | después de la tabla, convertirla en fila de tabla con item vacío
        elif resultado_final and dentro_tabla and linea.strip():
            # Dividir contenido largo en múltiples filas
            filas = dividir_contenido_largo_en_filas(" ", linea.strip())
            for fila_item, fila_contenido in filas:
                fila_tabla = f"| {fila_item} | {fila_contenido} |"
                resultado_final.append(fila_tabla)
    
    resultado = '\n'.join(resultado_final)
    # Validar nuevamente el orden después de la corrección
    return validar_orden_columnas_tabla(resultado)

def extraer_titulo_unidad_didactica(contenido):
    """
    Extrae el título de la unidad didáctica de la tabla generada.
    
    Args:
        contenido: Contenido de la unidad didáctica en formato de tabla
        
    Returns:
        Título de la unidad didáctica o None si no se encuentra
    """
    if not contenido:
        return None
    
    lineas = contenido.split('\n')
    for linea in lineas:
        # Buscar la fila con TÍTULO DE LA UNIDAD DIDÁCTICA
        if 'TÍTULO' in linea.upper() and 'UNIDAD' in linea.upper() and '|' in linea:
            partes = linea.split('|')
            if len(partes) >= 3:
                # El título está en la segunda columna (índice 1)
                titulo = partes[1].strip()
                # Limpiar posibles etiquetas HTML o formato
                titulo = re.sub(r'<[^>]+>', '', titulo)
                titulo = re.sub(r'\*\*', '', titulo)
                titulo = titulo.strip()
                if titulo:
                    return titulo
        # También buscar directamente en el contenido de la celda
        if '| **TÍTULO' in linea.upper() or '| TÍTULO' in linea.upper():
            partes = linea.split('|')
            if len(partes) >= 3:
                titulo = partes[2].strip()
                titulo = re.sub(r'<[^>]+>', '', titulo)
                titulo = re.sub(r'\*\*', '', titulo)
                titulo = titulo.strip()
                if titulo:
                    return titulo
    
    return None

def extraer_competencias_unidad_didactica(contenido):
    """
    Extrae las competencias, capacidades y criterios de evaluación de la unidad didáctica.
    
    Args:
        contenido: Contenido de la unidad didáctica en formato de tabla
        
    Returns:
        Texto con competencias, capacidades y desempeños o None si no se encuentra
    """
    if not contenido:
        return None
    
    lineas = contenido.split('\n')
    dentro_competencias = False
    contenido_competencias = []
    
    for linea in lineas:
        # Buscar la sección de COMPETENCIAS (incluye COMPETENCIAS DE ÁREA, CAPACIDADES, CRITERIOS DE EVALUACIÓN)
        if 'COMPETENCIAS' in linea.upper() and ('CAPACIDADES' in linea.upper() or 'DESEMPEÑOS' in linea.upper() or 'CRITERIOS' in linea.upper()):
            dentro_competencias = True
            # Extraer contenido de esta línea si está presente
            if '|' in linea:
                partes = linea.split('|')
                if len(partes) >= 3:
                    contenido_celda = partes[2].strip() if len(partes) > 2 else (partes[1].strip() if len(partes) > 1 else '')
                    if contenido_celda and contenido_celda.upper() not in ['COMPETENCIAS', 'CAPACIDADES', 'DESEMPEÑOS', 'CRITERIOS', 'COMPETENCIAS DE ÁREA']:
                        contenido_competencias.append(contenido_celda)
            continue
        
        # Si estamos dentro de la sección de competencias, seguir extrayendo
        if dentro_competencias:
            if '|' in linea:
                partes = linea.split('|')
                # Si encontramos otro ítem (columna izquierda tiene contenido), salir
                if len(partes) >= 2:
                    item_col = partes[1].strip()
                    if item_col and item_col.upper() not in ['COMPETENCIAS', 'CAPACIDADES', 'DESEMPEÑOS', 'CRITERIOS'] and '**' in item_col:
                        break
                    # Si hay contenido en la columna derecha, agregarlo
                    if len(partes) >= 3:
                        contenido_celda = partes[2].strip()
                        if contenido_celda:
                            contenido_competencias.append(contenido_celda)
            elif linea.strip() and not linea.strip().startswith('|'):
                # Línea fuera de tabla, terminar
                break
    
    if contenido_competencias:
        # Unir todo el contenido de competencias
        texto_completo = ' '.join(contenido_competencias)
        # Limpiar etiquetas HTML
        texto_completo = re.sub(r'<[^>]+>', '', texto_completo)
        texto_completo = texto_completo.strip()
        if texto_completo:
            return texto_completo
    
    return None

def extraer_titulos_sesiones_unidad(contenido):
    """
    Extrae los títulos de las sesiones de aprendizaje de la unidad didáctica.
    
    Args:
        contenido: Contenido de la unidad didáctica en formato de tabla
        
    Returns:
        Lista de títulos de sesiones encontrados
    """
    titulos_sesiones = []
    if not contenido:
        return titulos_sesiones
    
    lineas = contenido.split('\n')
    dentro_secuencia = False
    
    for linea in lineas:
        # Buscar la sección de SECUENCIA DE SESIONES
        if 'SECUENCIA' in linea.upper() and 'SESION' in linea.upper():
            dentro_secuencia = True
            # Extraer títulos de esta línea si están presentes
            if '|' in linea:
                partes = linea.split('|')
                if len(partes) >= 3:
                    contenido_celda = partes[1].strip() if len(partes) > 1 else ''
                    # Buscar patrones como "Sesión 1: [título]" o "Sesión 1 - [título]"
                    matches = re.findall(r'Sesi[oó]n\s+\d+[:\-]\s*([^\n\.]+)', contenido_celda, re.IGNORECASE)
                    titulos_sesiones.extend([m.strip() for m in matches if m.strip()])
            continue
        
        # Si estamos dentro de la secuencia, buscar más títulos
        if dentro_secuencia and '|' in linea:
            partes = linea.split('|')
            if len(partes) >= 3:
                contenido_celda = partes[1].strip() if len(partes) > 1 else ''
                # Buscar patrones de sesiones
                matches = re.findall(r'Sesi[oó]n\s+\d+[:\-]\s*([^\n\.]+)', contenido_celda, re.IGNORECASE)
                titulos_sesiones.extend([m.strip() for m in matches if m.strip()])
    
    # Si no se encontraron en formato estructurado, buscar en todo el contenido
    if not titulos_sesiones:
        contenido_completo = '\n'.join(lineas)
        # Buscar patrones más flexibles
        matches = re.findall(r'Sesi[oó]n\s+\d+[:\-]\s*([^\n\.]+)', contenido_completo, re.IGNORECASE)
        titulos_sesiones = [m.strip() for m in matches if m.strip() and len(m.strip()) > 5]
    
    # Limpiar títulos: solo el nombre de la sesión, sin actividades, desempeños, tiempo, recursos (evita superar 255 chars en APIs)
    titulos_limpios = []
    for titulo in titulos_sesiones:
        titulo_limpio = re.sub(r'<[^>]+>', '', titulo)
        titulo_limpio = re.sub(r'\*\*', '', titulo_limpio)
        titulo_limpio = titulo_limpio.strip()
        # Quedarse solo con el título de la sesión; cortar en ", actividades", ", desempeños", ", tiempo", ", recursos"
        for sep in [', actividades', ', desempeños', ', tiempo', ', recursos', '; actividades', '; desempeños']:
            if sep in titulo_limpio:
                titulo_limpio = titulo_limpio.split(sep)[0].strip()
                break
        # Quitar coma o dos puntos finales
        titulo_limpio = titulo_limpio.rstrip('.,;')
        if titulo_limpio and len(titulo_limpio) > 5:
            titulos_limpios.append(titulo_limpio)
    
    return titulos_limpios

def validar_orden_columnas_tabla(contenido):
    """
    Valida y corrige el orden de las columnas en las tablas para asegurar que
    ITEM siempre esté a la izquierda y CONTENIDO a la derecha.
    Solo corrige tablas con formato | ITEM | CONTENIDO |, no afecta otras tablas.
    
    Args:
        contenido: Texto que contiene tablas en formato markdown
        
    Returns:
        Contenido con el orden de columnas corregido si es necesario
    """
    if not contenido:
        return contenido
    
    lineas = contenido.split('\n')
    lineas_corregidas = []
    orden_invertido_detectado = False
    dentro_tabla_item_contenido = False
    
    for linea in lineas:
        linea_stripped = linea.strip()
        
        # Solo procesar líneas que parecen ser filas de tabla (contienen |)
        if '|' in linea_stripped:
            # Dividir por | para obtener las partes
            partes_completas = linea_stripped.split('|')
            # Limpiar espacios en blanco pero mantener estructura
            partes = [p.strip() for p in partes_completas]
            
            # Verificar si es una tabla de formato | ITEM | CONTENIDO |
            if len(partes) >= 3:  # Al menos | col1 | col2 |
                primera_col = partes[1].upper() if len(partes) > 1 else ''
                segunda_col = partes[2].upper() if len(partes) > 2 else ''
                
                # Detectar si es una tabla de formato ITEM | CONTENIDO
                es_tabla_item_contenido = (
                    ('ITEM' in primera_col and 'CONTENIDO' in segunda_col) or
                    ('CONTENIDO' in primera_col and 'ITEM' in segunda_col) or
                    dentro_tabla_item_contenido
                )
                
                # Si es una tabla de formato ITEM | CONTENIDO, procesarla
                if es_tabla_item_contenido:
                    dentro_tabla_item_contenido = True
                    
                    # Detectar orden correcto en encabezado
                    if 'ITEM' in primera_col and 'CONTENIDO' in segunda_col:
                        orden_invertido_detectado = False
                    
                    # Detectar orden invertido en encabezado
                    elif 'CONTENIDO' in primera_col and 'ITEM' in segunda_col:
                        orden_invertido_detectado = True
                        # Invertir las primeras dos columnas de contenido
                        partes[1], partes[2] = partes[2], partes[1]
                    
                    # Detectar separador y verificar orden basado en longitud
                    elif all(c in '-: ' for c in primera_col) and all(c in '-: ' for c in segunda_col):
                        # Es un separador, verificar si está invertido
                        if orden_invertido_detectado or (len(primera_col) > len(segunda_col) and not ('ITEM' in primera_col or 'CONTENIDO' in primera_col)):
                            # Separador invertido, corregir
                            partes[1], partes[2] = partes[2], partes[1]
                            orden_invertido_detectado = False
                    
                    # Si detectamos orden invertido previamente y esta es una fila de datos
                    elif orden_invertido_detectado and len(partes) >= 3:
                        # Invertir las primeras dos columnas de contenido
                        partes[1], partes[2] = partes[2], partes[1]
                    
                    # Reconstruir la línea manteniendo el formato original
                    # Preservar espacios alrededor de las barras |
                    linea_corregida = '|'
                    for i, parte in enumerate(partes):
                        if i == 0:
                            continue  # Saltar la primera parte vacía antes del primer |
                        if parte:  # Solo agregar si hay contenido
                            linea_corregida += ' ' + parte + ' |'
                        else:
                            linea_corregida += ' |'
                    lineas_corregidas.append(linea_corregida)
                else:
                    # No es una tabla ITEM | CONTENIDO, mantenerla como está
                    lineas_corregidas.append(linea_stripped)
                    dentro_tabla_item_contenido = False
                    orden_invertido_detectado = False
            else:
                # Mantener la línea como está si no tiene el formato esperado
                lineas_corregidas.append(linea_stripped)
        else:
            # Líneas que no son tabla, mantenerlas como están
            # Si salimos de una tabla, resetear el estado
            dentro_tabla_item_contenido = False
            orden_invertido_detectado = False
            lineas_corregidas.append(linea_stripped)
    
    return '\n'.join(lineas_corregidas)

def limpieza_final_tabla(contenido):
    """
    Hace una pasada final más agresiva para asegurar que TODO el contenido esté dentro de las celdas.
    Elimina cualquier línea que no sea parte de la tabla.
    Si el contenido tiene saltos de línea, divide en múltiples filas con espacio en blanco en ITEM.
    
    Args:
        contenido: Texto que debería ser una tabla
        
    Returns:
        Contenido con solo líneas de tabla válidas
    """
    if not contenido:
        return contenido
    
    # Primero validar y corregir el orden de las columnas
    contenido = validar_orden_columnas_tabla(contenido)
    
    lineas = contenido.split('\n')
    lineas_finales = []
    dentro_tabla = False
    
    for linea in lineas:
        linea_stripped = linea.strip()
        
        # Detectar inicio de tabla
        if '| ITEM | CONTENIDO |' in linea_stripped or '|------|-----------|' in linea_stripped:
            dentro_tabla = True
            lineas_finales.append(linea_stripped)
            continue
        
        if dentro_tabla:
            # Solo incluir líneas que tengan | (son parte de la tabla)
            if '|' in linea_stripped:
                # Extraer item y contenido para dividir si es necesario
                partes = linea_stripped.split('|')
                if len(partes) >= 3:
                    item = partes[1].strip()
                    contenido_celda = partes[2].strip()
                    # Dividir contenido largo en múltiples filas si tiene saltos de línea
                    filas = dividir_contenido_largo_en_filas(item, contenido_celda)
                    for fila_item, fila_contenido in filas:
                        fila_tabla = f"| {fila_item} | {fila_contenido} |"
                        lineas_finales.append(fila_tabla)
                else:
                    # Mantener formato original si no se puede parsear
                    lineas_finales.append(linea_stripped)
            # Si no tiene | pero estamos dentro de la tabla, convertir en fila de tabla con item vacío
            elif linea_stripped:
                # Dividir contenido largo en múltiples filas con espacio en blanco en ITEM
                filas = dividir_contenido_largo_en_filas(" ", linea_stripped)
                for fila_item, fila_contenido in filas:
                    fila_tabla = f"| {fila_item} | {fila_contenido} |"
                    lineas_finales.append(fila_tabla)
    
    resultado = '\n'.join(lineas_finales)
    # Validar nuevamente el orden después de la limpieza
    return validar_orden_columnas_tabla(resultado)

# Función principal para generar programación curricular
def generar_programacion_curricular(grado_secundaria, competencia, capacidades, contenidos, num_iteraciones=3, contenido_referencia=None):
    """
    Genera una programación curricular completa para Ciencia y Tecnología 
    utilizando un modelo de lenguaje de Bedrock con técnica de auto-crítica
    y llamadas iterativas a la API.
    
    Args:
        grado_secundaria: Grado de secundaria (3, 4 o 5)
        competencia: Competencia principal
        capacidades: Capacidades específicas
        contenidos: Contenidos curriculares
        num_iteraciones: Número de iteraciones de mejora (default: 3)
        contenido_referencia: Contenido opcional de un archivo DOCX subido como referencia
    """
    try:
        bedrock_runtime = crear_cliente_bedrock()
       
        # --- PASO 1: Generar la programación inicial ---
        # Construir prompt con o sin referencia de archivo
        contexto_referencia = ""
        if contenido_referencia and len(contenido_referencia.strip()) > 0:
            # Limitar el tamaño del contenido de referencia para no exceder límites
            contenido_ref_limitado = contenido_referencia[:3000] if len(contenido_referencia) > 3000 else contenido_referencia
            contexto_referencia = f"""

DOCUMENTO DE REFERENCIA:
---
El usuario ha proporcionado un documento de referencia con información curricular. Úsalo como base para generar la programación, pero asegúrate de adaptarla a los requerimientos específicos indicados abajo.

CONTENIDO DEL DOCUMENTO DE REFERENCIA:
{contenido_ref_limitado}
---
"""
        
        enfoques_transversales_texto = '\n     '.join(ENFOQUES_TRANSVERSALES_PERMITIDOS)
        valores_texto = ', '.join(VALORES_PERMITIDOS)
        
        prompt_inicial = f"""
Actúa como especialista en programación curricular. Tu tarea es crear una tabla de programación educativa para estudiantes de {grado_secundaria}º de secundaria del área de Ciencia y Tecnología.

CRÍTICO: Debes generar SOLO tablas con formato estricto. TODO el contenido debe estar DENTRO de las celdas de las tablas. NO generes nada fuera de la estructura de tabla. NO agregues texto antes o después de las tablas.

{contexto_referencia}

INFORMACIÓN BASE:
---
GRADO: {grado_secundaria}º de secundaria
COMPETENCIA: {competencia}
CAPACIDADES: {capacidades}
CONTENIDOS: {contenidos}
---

INSTRUCCIONES PARA COMPLETAR:
1. Transcribe exactamente la COMPETENCIA y CAPACIDADES proporcionadas
2. Organiza los CONTENIDOS por bloques temáticos (Física, Química)
3. Genera DESEMPEÑOS específicos para {grado_secundaria}º de secundaria que sean:
   - Observables y medibles en el aula
   - Relacionados directamente con los contenidos
   - Apropiados para la edad de los estudiantes
   - Que reflejen las 5 capacidades de indagación científica
   - Entre 12-15 desempeños específicos
4. Crea CRITERIOS DE EVALUACIÓN que permitan medir cada desempeño (2-3 criterios por desempeño)
5. Propón INSTRUMENTOS DE EVALUACIÓN variados:
   - Rúbricas de indagación científica
   - Listas de cotejo para experimentos
   - Escalas de valoración para informes
   - Evaluaciones escritas
   - Portafolios de evidencias
   - Prácticas de laboratorio
6. Presenta todo en formato de tabla clara y organizada
7. Al final incluye secciones adicionales en formato de tabla:
   - COMPETENCIAS TRANSVERSALES (Se desenvuelve en entornos virtuales y Gestiona su aprendizaje)
   - ENFOQUES TRANSVERSALES: DEBES usar EXACTAMENTE y SOLO estos enfoques, sin agregar ni omitir ninguno:
     {enfoques_transversales_texto}
   - SECUENCIA DE 6 SESIONES DE APRENDIZAJE (con títulos y actividades principales)

CONSIDERACIONES IMPORTANTES:
- Los desempeños deben ser actuaciones específicas que demuestren progreso en el aprendizaje
- Considera la progresión del aprendizaje según el grado educativo
- Incluye aspectos de indagación científica apropiados para la edad
- Los instrumentos deben ser prácticos de implementar en el aula

FORMATO REQUERIDO - TABLA PRINCIPAL:
TU RESPUESTA DEBE COMENZAR EXACTAMENTE CON: | COMPETENCIA | CAPACIDADES | CONTENIDOS | DESEMPEÑOS | CRITERIOS DE EVALUACIÓN | INSTRUMENTOS DE EVALUACIÓN |

Para la tabla principal, usa este formato:
| COMPETENCIA | CAPACIDADES | CONTENIDOS | DESEMPEÑOS | CRITERIOS DE EVALUACIÓN | INSTRUMENTOS DE EVALUACIÓN |
|-------------|-------------|------------|------------|------------------------|---------------------------|
| [contenido] | [contenido] | [contenido] | [contenido] | [contenido] | [contenido] |

Cada fila debe estar en una línea separada, usando | para separar las columnas. Asegúrate de que todas las filas tengan el mismo número de columnas.

Para las secciones adicionales (COMPETENCIAS TRANSVERSALES, ENFOQUES TRANSVERSALES, SECUENCIA DE SESIONES), usa el formato de tabla:
IMPORTANTE: El formato debe ser EXACTAMENTE | ITEM | CONTENIDO | donde ITEM va a la IZQUIERDA y CONTENIDO a la DERECHA.

| ITEM | CONTENIDO |
|------|-----------|
| **COMPETENCIAS TRANSVERSALES** | [contenido completo dentro de esta celda] |
| **ENFOQUES TRANSVERSALES** | [incluir EXACTAMENTE los 8 enfoques indicados arriba, cada uno en una línea] |
| **SECUENCIA DE SESIONES DE APRENDIZAJE** | Sesión 1: [solo título siguiendo reglas: pregunta, frase nominal o verbo en 1ra persona plural]. Sesión 2: [solo título]. [continuar con todas las sesiones; solo títulos, sin actividades/desempeños/tiempo/recursos en esta celda] |

CRÍTICO: NUNCA inviertas el orden. ITEM siempre a la izquierda, CONTENIDO siempre a la derecha.

REGLAS ESTRICTAS DE FORMATO:
1. SOLO genera tablas con el formato exacto mostrado arriba
2. TODO el contenido debe estar dentro de las celdas de las tablas
3. NO generes títulos, subtítulos o contenido fuera de las tablas
4. NO uses etiquetas HTML (<br>, <p>, etc.)
5. NO uses viñetas (•, -, *, →, etc.) - SOLO texto plano dentro de las celdas
6. Para separar contenido dentro de una celda, usa saltos de línea reales
7. Para subsecciones dentro de una celda, usa texto plano con saltos de línea, NO listas con viñetas
8. Todas las secciones deben estar en formato de tabla
"""
        
        # Ajustar parámetros del modelo (formato Claude 3)
        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt_inicial
                }
            ],
            "temperature": 0.7,
            "top_p": 0.9
        })
       
        response = bedrock_runtime.invoke_model(
            body=body,
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            accept='application/json',
            contentType='application/json'
        )
        
        response_body = json.loads(response.get('body').read())
        # Claude 3 devuelve la respuesta en content[0].text
        ultima_programacion = response_body.get('content', [{}])[0].get('text', '')
        
        # Agregar logging para debug
        print(f"Respuesta inicial - Longitud: {len(ultima_programacion) if ultima_programacion else 0}")
        print(f"Primeros 500 caracteres: {ultima_programacion[:500] if ultima_programacion else 'None'}")
       
        # --- PASO 2: Bucle de mejora recursiva (llamadas iterativas) ---
        for i in range(num_iteraciones):
            criterios = [
                "Revisa la programación anterior y mejora la especificidad de los desempeños para que sean más observables y medibles en el contexto educativo. Cada desempeño debe describir claramente qué hará el estudiante.",
                "Analiza la coherencia entre contenidos, desempeños y criterios de evaluación. Verifica que cada criterio permita evaluar efectivamente el desempeño correspondiente y que estén perfectamente alineados.",
                "Revisa y mejora los instrumentos de evaluación para que sean variados, pertinentes y prácticos de implementar en el aula. Incluye tanto instrumentos formativos como sumativos."
            ]
            criterio_actual = criterios[i % len(criterios)]
           
            # El prompt de cada iteración incluye la programación anterior
            prompt_mejora = f"""
Eres un especialista en programación curricular y evaluación educativa. 

Aquí tienes la programación curricular que necesita mejoras:
---
{ultima_programacion}
---

Basándote en la programación anterior, genera una nueva y mejorada versión. Enfócate específicamente en: "{criterio_actual}"

CRÍTICO: Debes generar SOLO tablas con formato estricto. TODO el contenido debe estar DENTRO de las celdas de las tablas. NO generes nada fuera de la estructura de tabla.

MANTENER:
- El formato de tabla exacto con las 6 columnas para la tabla principal
- Todas las secciones adicionales en formato de tabla (competencias transversales, enfoques, sesiones)
- La estructura general del documento
- El formato de tabla con | ITEM | CONTENIDO | para secciones adicionales (ITEM a la IZQUIERDA, CONTENIDO a la DERECHA)
- NUNCA invertir el orden de las columnas: ITEM siempre a la izquierda, CONTENIDO siempre a la derecha

MEJORAR:
- La calidad pedagógica del contenido según el criterio especificado
- La pertinencia para estudiantes de {grado_secundaria}º de secundaria
- La claridad y precisión de los elementos a evaluar
- La viabilidad de implementación práctica

REGLAS ESTRICTAS:
1. SOLO genera tablas con el formato exacto
2. TODO el contenido debe estar dentro de las celdas de las tablas
3. NO generes títulos, subtítulos o contenido fuera de las tablas
4. NO uses etiquetas HTML
5. NO uses viñetas - SOLO texto plano dentro de las celdas

Conserva el formato de tabla completo y mejora la calidad del contenido educativo.
"""
           
            body_mejora = json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 4000,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt_mejora
                    }
                ],
                "temperature": 0.7,
                "top_p": 0.9
            })
           
            response_mejora = bedrock_runtime.invoke_model(
                body=body_mejora,
                modelId='anthropic.claude-3-sonnet-20240229-v1:0',
                accept='application/json',
                contentType='application/json'
            )
            
            response_body_mejora = json.loads(response_mejora.get('body').read())
            # Claude 3 devuelve la respuesta en content[0].text
            nueva_programacion = response_body_mejora.get('content', [{}])[0].get('text', '')
            
            # Verificar que la nueva respuesta sea válida antes de actualizar
            if nueva_programacion and len(nueva_programacion) > len(ultima_programacion) * 0.5:
                ultima_programacion = nueva_programacion
                print(f"Iteración {i+1} completada - Longitud: {len(ultima_programacion)}")
            else:
                print(f"Iteración {i+1} descartada - Respuesta incompleta")
                break
        
        # Limpiar etiquetas HTML del contenido generado
        contenido_limpiado = limpiar_contenido_html(ultima_programacion)
        
        # Validar y corregir formato de tabla
        contenido_corregido = validar_y_corregir_formato_tabla(contenido_limpiado)
        
        # Limpieza final agresiva para asegurar que todo esté dentro de las celdas
        contenido_final = limpieza_final_tabla(contenido_corregido)
           
        return contenido_final
        
    except NoCredentialsError as e:
        error_msg = (
            "❌ Error: No se encontraron credenciales de AWS.\n\n"
            "Por favor, configura tus credenciales de una de las siguientes formas:\n\n"
            "1. Crear archivo .env en la raíz del proyecto con:\n"
            "   AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   AWS_REGION=us-east-1\n\n"
            "2. Configurar variables de entorno del sistema:\n"
            "   export AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   export AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   export AWS_REGION=us-east-1\n\n"
            "3. Si usas Docker, asegúrate de que:\n"
            "   - El archivo .env existe en la raíz del proyecto\n"
            "   - docker-compose.yml tiene: env_file: - .env\n"
            "   - Las variables están en la sección environment\n"
            "   - Reconstruye el contenedor: docker-compose down && docker-compose up --build\n"
        )
        print(f"Error detallado: {error_msg}")
        return f"Error al generar la programación curricular: {error_msg}"
    except Exception as e:
        print(f"Error detallado: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return f"Error al generar la programación curricular: {e}"

def generar_resumen_comentarios(comentarios):
    """
    Genera un resumen de comentarios de clientes utilizando un modelo de lenguaje de Bedrock.
    """
    try:
        bedrock_runtime = crear_cliente_bedrock()
        
        # Formato de prompt para Claude 3
        prompt = f"""Actúa como un especialista de educación, experto en calidad educativa. Lee los siguientes comentarios de estudiantes sobre las sesiones y genera un resumen conciso que destaque las opiniones clave, tanto positivas como negativas.

--- Comentarios ---
{comentarios}
---

Resumen:"""

        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 500,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.5
        })

        response = bedrock_runtime.invoke_model(
            body=body,
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            accept='application/json',
            contentType='application/json'
        )

        response_body = json.loads(response.get('body').read())
        # Claude 3 devuelve la respuesta en content[0].text
        return response_body.get('content', [{}])[0].get('text', '')

    except NoCredentialsError as e:
        error_msg = (
            "❌ Error: No se encontraron credenciales de AWS.\n\n"
            "Por favor, configura tus credenciales de AWS en el archivo .env o como variables de entorno.\n"
        )
        return f"Error al generar el resumen: {error_msg}"
    except Exception as e:
        return f"Error al generar el resumen: {e}"


def mejorar_documento_con_instruccion(texto_documento: str, instruccion_usuario: str, tipo_documento: str = "documento") -> str:
    """
    Modifica o mejora un documento educativo según la instrucción del usuario.
    Usa Claude en Bedrock para aplicar los cambios solicitados.

    Args:
        texto_documento: Contenido actual del documento (texto plano o markdown).
        instruccion_usuario: Lo que el usuario pide (ej: "haz más breve la sección de criterios", "mejora el lenguaje").
        tipo_documento: Etiqueta para el modelo (ej: "unidad didáctica", "sesión de aprendizaje").

    Returns:
        El documento modificado/mejorado como string, o mensaje de error.
    """
    try:
        bedrock_runtime = crear_cliente_bedrock()
        prompt = f"""Eres un editor experto en documentos educativos del MINEDU Perú.

Tienes el siguiente {tipo_documento} (texto completo entre triple comillas):

\"\"\"
{texto_documento}
\"\"\"

INSTRUCCIONES DEL USUARIO:
{instruccion_usuario}

TAREA:
1. Aplica exactamente lo que pide el usuario al documento.
2. Conserva la estructura y formato del documento (tablas con | ITEM | CONTENIDO |, encabezados, etc.).
3. No agregues explicaciones ni comentarios: devuelve ÚNICAMENTE el documento modificado, de principio a fin.
4. Si el usuario pide "mejorar" sin detallar, mejora claridad, redacción y pertinencia pedagógica sin cambiar la estructura.

Responde solo con el documento completo modificado, sin texto antes ni después."""

        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 8000,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4,
            "top_p": 0.9
        })
        response = bedrock_runtime.invoke_model(
            body=body,
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            accept='application/json',
            contentType='application/json'
        )
        response_body = json.loads(response.get('body').read())
        nuevo_texto = response_body.get('content', [{}])[0].get('text', '').strip()
        if not nuevo_texto:
            return texto_documento
        return nuevo_texto
    except Exception as e:
        return f"[Error al mejorar el documento: {e}]. Documento original sin cambios."


def generar_unidad_didactica(area_curricular, grado, competencia_referencia=None, temas=None, num_sesiones=6):
    """
    Genera una unidad didáctica completa para un área curricular específica
    utilizando un modelo de lenguaje de Bedrock.
    
    Args:
        area_curricular: Área curricular (ej: Ciencia y Tecnología, Matemática, Comunicación)
        grado: Grado del nivel educativo (ej: 3, 4, 5)
        competencia_referencia: Competencia del Currículo Nacional a usar como referencia (opcional)
        temas: Temas o contenidos específicos a incluir en la unidad (opcional)
        num_sesiones: Número de sesiones de aprendizaje (mínimo 4, por defecto 6)
    """
    try:
        bedrock_runtime = crear_cliente_bedrock()
       
        # Construir contexto de competencia(s) si se proporciona(n)
        contexto_competencia = ""
        if competencia_referencia and competencia_referencia.strip():
            # Detectar si hay múltiples competencias (separadas por saltos de línea)
            competencias_lista = [c.strip() for c in competencia_referencia.split('\n') if c.strip()]
            es_multiple = len(competencias_lista) > 1
            
            if es_multiple:
                competencias_texto = '\n'.join([f"- {comp}" for comp in competencias_lista])
                contexto_competencia = f"""

COMPETENCIAS OBLIGATORIAS DEL CURRÍCULO NACIONAL (DEBES USAR SOLO ESTAS Y NINGUNA OTRA):
{competencias_texto}

⚠️ CRÍTICO Y OBLIGATORIO ⚠️
- DEBES trabajar EXCLUSIVAMENTE con estas {len(competencias_lista)} competencias seleccionadas arriba
- NO agregues otras competencias que no estén en la lista anterior
- NO inventes competencias adicionales
- NO uses competencias del área que no fueron seleccionadas
- En la sección "COMPETENCIAS DE ÁREA, CAPACIDADES, CRITERIOS DE EVALUACIÓN" debes listar SOLO estas competencias
- Las capacidades y criterios de evaluación DEBEN estar relacionados ÚNICAMENTE con estas competencias específicas
- Si hay múltiples competencias, trabaja con todas ellas pero NO agregues ninguna otra
"""
            else:
                contexto_competencia = f"""

═══════════════════════════════════════════════════════════════
COMPETENCIA OBLIGATORIA DEL CURRÍCULO NACIONAL
═══════════════════════════════════════════════════════════════
SOLO SE HA SELECCIONADO UNA (1) COMPETENCIA. DEBES USAR SOLO ESTA:

{competencia_referencia}

═══════════════════════════════════════════════════════════════
⚠️ CRÍTICO Y OBLIGATORIO - LEE CON ATENCIÓN ⚠️
═══════════════════════════════════════════════════════════════
- CONTADOR DE COMPETENCIAS: Se ha seleccionado EXACTAMENTE 1 (UNA) competencia
- DEBES trabajar EXCLUSIVAMENTE con esta ÚNICA competencia que aparece arriba
- NO agregues otras competencias que no sean esta
- NO inventes competencias adicionales
- NO uses otras competencias del área aunque sean relacionadas o del mismo área
- NO agregues competencias que "complementen" o "enriquezcan" la unidad
- NO agregues competencias "típicas" del área si no fueron seleccionadas
- En la sección "COMPETENCIAS DE ÁREA, CAPACIDADES, CRITERIOS DE EVALUACIÓN" debes listar EXACTAMENTE UNA SOLA competencia: la que aparece arriba
- Las capacidades y criterios de evaluación DEBEN estar relacionados ÚNICAMENTE con esta competencia específica
- Si el área tiene otras competencias, IGNÓRALAS completamente. Solo usa la competencia especificada arriba.

RECUERDA: Solo hay UNA competencia seleccionada. Usa SOLO esa. No agregues ninguna otra.
Si intentas agregar más competencias, estarás cometiendo un error grave.
═══════════════════════════════════════════════════════════════
"""
        else:
            # Si no se proporcionan competencias, la IA decide según el área y grado
            contexto_competencia = f"""

COMPETENCIAS A UTILIZAR:
No se han especificado competencias específicas. Debes seleccionar y trabajar con las competencias más apropiadas del Currículo Nacional de Educación Básica (CNEB) para el área de {area_curricular} en el grado {grado} de secundaria. 
Elige las competencias que mejor se alineen con el área curricular y el grado especificado, basándote en el Currículo Nacional vigente.
"""
        
        # Construir contexto de temas si se proporciona
        contexto_temas = ""
        if temas and temas.strip():
            contexto_temas = f"""

TEMAS ESPECÍFICOS A INCLUIR EN LA UNIDAD DIDÁCTICA:
{temas}

Estos temas deben ser desarrollados en la unidad didáctica. Asegúrate de que los contenidos, criterios de evaluación y sesiones estén relacionados con estos temas.
"""
        
        # Construir contexto de número de sesiones
        contexto_sesiones = f"""

NÚMERO DE SESIONES DE APRENDIZAJE:
La unidad didáctica debe tener EXACTAMENTE {num_sesiones} sesiones de aprendizaje.
En la sección "SECUENCIA DE SESIONES" debes incluir EXACTAMENTE {num_sesiones} sesiones, numeradas del 1 al {num_sesiones}.
"""
        
        valores_texto = ', '.join(VALORES_PERMITIDOS)
        enfoques_texto = '; '.join(ENFOQUES_TRANSVERSALES_PERMITIDOS)
        
        prompt = f"""
Actúa como especialista en diseño curricular. Tu tarea es crear una unidad didáctica completa para el área de {area_curricular} del grado {grado} de SECUNDARIA.

{contexto_competencia}
{contexto_temas}
{contexto_sesiones}

⚠️ CRÍTICO SOBRE EL ÁREA CURRICULAR ⚠️
El área curricular especificada es: {area_curricular}
DEBES generar contenido que sea EXCLUSIVAMENTE apropiado para esta área. 
- Si el área es "Comunicación": el contenido debe ser sobre lectura, escritura, expresión oral, comprensión de textos, etc.
- Si el área es "Ciencia y Tecnología": el contenido debe ser sobre ciencias naturales, experimentos, materia, energía, etc.
- Si el área es "Matemática": el contenido debe ser sobre números, álgebra, geometría, estadística, etc.
- Si el área es "Educación Física": el contenido debe ser sobre actividad física, deportes, salud, motricidad, etc.
- Y así sucesivamente según el área especificada.

NO generes contenido de otras áreas. El título, situación significativa, competencias, evidencias y sesiones DEBEN estar relacionados ÚNICAMENTE con el área de {area_curricular}.

{contexto_competencia}

⚠️ INSTRUCCIÓN CRÍTICA Y OBLIGATORIA ⚠️
DEBES GENERAR UNA TABLA EN FORMATO MARKDOWN. TU RESPUESTA DEBE COMENZAR INMEDIATAMENTE CON LA LÍNEA DE ENCABEZADO DE LA TABLA:

| ITEM | CONTENIDO |
|------|-----------|

Y CONTINUAR CON LAS FILAS DE DATOS. NO AGREGUES NINGÚN TEXTO ANTES DE ESTA LÍNEA. NO AGREGUES EXPLICACIONES, INTRODUCCIONES NI COMENTARIOS. EMPIEZA DIRECTAMENTE CON LA TABLA.

CRÍTICO: Debes generar SOLO una tabla con formato estricto. TODO el contenido debe estar DENTRO de las celdas de la tabla. NO generes nada fuera de la estructura de tabla. NO agregues texto antes o después de la tabla.

TU RESPUESTA DEBE COMENZAR EXACTAMENTE CON: | ITEM | CONTENIDO |
Y TERMINAR CON LA ÚLTIMA FILA DE LA TABLA. NADA MÁS.

CRÍTICO SOBRE EL ORDEN DE COLUMNAS:
- ITEM debe estar SIEMPRE a la IZQUIERDA (primera columna)
- CONTENIDO debe estar SIEMPRE a la DERECHA (segunda columna)
- NUNCA inviertas este orden: | CONTENIDO | ITEM | está INCORRECTO
- El formato correcto es: | ITEM | CONTENIDO |

FORMATO EXACTO REQUERIDO - Genera las tablas en este orden exacto:

PRIMERA TABLA - Título y secciones principales:

| ITEM | CONTENIDO |
|------|-----------|
| **TÍTULO DE LA UNIDAD DIDÁCTICA** | Título completo relacionado con el área de {area_curricular} |

SEGUNDA TABLA - II. SITUACIÓN SIGNIFICATIVA (TABLA SEPARADA):

| ITEM | CONTENIDO |
|------|-----------|
| **II. SITUACIÓN SIGNIFICATIVA** | Contexto real que conecta con la vida de los estudiantes. Situación significativa y relevante para estudiantes de {grado}° grado en el área de {area_curricular}. Todo el párrafo dentro de esta celda. |

TERCERA TABLA - III. PROPÓSITOS DE APRENDIZAJE (TABLA SEPARADA):

| ITEM | CONTENIDO |
|------|-----------|
| **III. PROPÓSITOS DE APRENDIZAJE** | 
Competencias: [listar competencias del área]
Capacidades: [listar capacidades relacionadas con las competencias]
Criterios de evaluación: [listar criterios que se desprenden de los estándares de aprendizaje]
Contenidos: [listar contenidos curriculares]
Evidencia de aprendizaje: [Verbo + contenido + condición - lo importante es que se demuestre que se ha logrado la competencia]
Instrumento de evaluación: [rúbrica, lista de cotejo u otro con niveles/indicadores]

TODO dentro de esta misma celda. Solo texto plano, sin viñetas. |

CUARTA TABLA - Otras secciones:

| ITEM | CONTENIDO |
|------|-----------|
| **EVIDENCIAS DE APRENDIZAJE** | Productos o acciones observables. Evidencia 1: [producto o acción observable que demuestre logro de competencia relacionado con el área de {area_curricular}]
Evidencia 2: [producto o acción observable]
Cada evidencia debe ser un producto o acción observable, relacionada con el área de {area_curricular} y demostrar el logro de la competencia.
Todo dentro de esta celda. |
| **INSTRUMENTOS DE EVALUACIÓN** | Rúbricas: [contenido completo de la rúbrica con todos los niveles]. Listas de cotejo: [contenido completo]. [Incluir otros instrumentos según corresponda: escalas de valoración, guías de observación, etc.]
Todo dentro de esta celda. |
| **VALORES Y ENFOQUES TRANSVERSALES** | Valores: DEBES usar SOLO estos 13 valores (sin agregar ni omitir): {valores_texto}. Con comportamientos observables para cada uno. Pueden incluir los valores de la matriz axiológica. Enfoques: DEBES usar SOLO estos 8 enfoques transversales (sin agregar ni omitir): {enfoques_texto}. Con comportamientos observables.
Todo dentro de esta celda. |
| **SECUENCIA DE SESIONES** | Para cada sesión incluir: Título, Criterio de evaluación y Principales actividades. Sesión 1: Título: [título siguiendo reglas: pregunta, frase nominal o verbo en 1ra persona plural]. Criterio de evaluación: [criterio específico]. Principales actividades: [actividades]. Sesión 2: Título: [título]. Criterio de evaluación: [criterio]. Principales actividades: [actividades]. [Continuar con EXACTAMENTE {num_sesiones} sesiones, numeradas del 1 al {num_sesiones}.]
Todas las sesiones relacionadas con el área de {area_curricular}.
Todo dentro de esta celda. |

QUINTA TABLA - COMPETENCIAS TRANSVERSALES (TABLA SEPARADA DE 3 COLUMNAS):

| Competencias transversales | Estándares de aprendizaje | Instrumento |
|----------------------------|---------------------------|-------------|
| Se desenvuelve en los entornos virtuales generados por las TIC. | [DEBES generar el estándar de aprendizaje completo y específico relacionado con esta competencia transversal. Debe ser un estándar del Currículo Nacional que corresponda al grado {grado} y que se relacione con el uso de TIC. Ejemplo: "Se desenvuelve en entornos virtuales cuando interactúa con herramientas digitales para comunicarse, investigar y crear contenidos, demostrando responsabilidad y seguridad digital."] | [DEBES generar el instrumento de evaluación completo y específico. Ejemplo: "Lista de cotejo para evaluar el uso responsable de herramientas TIC en actividades de aprendizaje" o "Rúbrica para evaluar la creación de contenidos digitales". Debe ser un instrumento concreto y aplicable.] |
| Gestiona su aprendizaje de manera autónoma. | [DEBES generar el estándar de aprendizaje completo y específico relacionado con esta competencia transversal. Debe ser un estándar del Currículo Nacional que corresponda al grado {grado} y que se relacione con la autonomía en el aprendizaje. Ejemplo: "Gestiona su aprendizaje cuando planifica sus actividades de estudio, monitorea su progreso, identifica sus fortalezas y dificultades, y busca estrategias para mejorar su desempeño."] | [DEBES generar el instrumento de evaluación completo y específico. Ejemplo: "Rúbrica para evaluar la planificación y autoevaluación del aprendizaje" o "Lista de cotejo para evaluar la autonomía en la gestión del aprendizaje". Debe ser un instrumento concreto y aplicable.] |

REGLAS ESTRICTAS DE FORMATO:
1. DEBES generar MÚLTIPLES TABLAS SEPARADAS en este orden exacto:
   - Primera tabla: TÍTULO DE LA UNIDAD DIDÁCTICA (1 fila)
   - Segunda tabla: II. SITUACIÓN SIGNIFICATIVA (1 fila, TABLA SEPARADA)
   - Tercera tabla: III. PROPÓSITOS DE APRENDIZAJE (1 fila, TABLA SEPARADA)
   - Cuarta tabla: EVIDENCIAS, INSTRUMENTOS, VALORES Y ENFOQUES, SECUENCIA DE SESIONES (múltiples filas)
   - Quinta tabla: COMPETENCIAS TRANSVERSALES (3 columnas, TABLA SEPARADA)
2. Cada tabla debe estar separada por al menos una línea en blanco
3. Cada fila debe tener exactamente: | **NOMBRE ITEM** | [contenido] | (excepto la tabla de 3 columnas)
4. TODO el contenido debe estar dentro de las celdas de la derecha
5. NO generes títulos, subtítulos o contenido fuera de las tablas
6. NO uses etiquetas HTML (<br>, <p>, etc.)
7. NO uses viñetas (•, -, *, →, etc.) - SOLO texto plano
8. Para separar contenido dentro de una celda, usa saltos de línea reales o puntos y comas
9. Para subsecciones dentro de una celda, usa texto plano con saltos de línea, NO listas con viñetas
10. COMPETENCIAS TRANSVERSALES debe ser una TABLA SEPARADA con 3 columnas después de todas las demás tablas
11. NO generes tablas anidadas dentro de las celdas de las tablas principales, solo usa texto con saltos de línea dentro de cada celda
12. El contenido debe ser completo y detallado, pero TODO dentro de la estructura de tabla
13. Usa solo texto plano, sin formato de listas, sin viñetas, sin guiones para listas
14. CRÍTICO: Cada tabla debe tener su propio encabezado | ITEM | CONTENIDO | y separador |------|-----------| antes de las filas de datos

INSTRUCCIONES DE CONTENIDO:
- El contenido DEBE ser apropiado para el área de {area_curricular} en {grado}° grado de educación básica (Perú)
- Basado en el Currículo Nacional de Educación Básica - MINEDU
- Lenguaje claro y profesional
- El título de la unidad, situación significativa, competencias, evidencias y sesiones DEBEN estar relacionados ÚNICAMENTE con el área de {area_curricular}
- Para PROPÓSITOS DE APRENDIZAJE: Estructura obligatoria dentro de la celda:
  * Competencias: Listar la competencia o competencias del área según el CNEB. Si arriba se especificó una competencia obligatoria, usa SOLO esa competencia. Si se especificaron múltiples, usa SOLO esas.
  * Capacidades: Listar todas las capacidades relacionadas con la competencia, cada una con su descripción completa en líneas separadas
  * Criterios de evaluación: Los criterios se desprenden de los estándares de aprendizaje. Listar los criterios que permitan evaluar el logro, cada uno en una línea separada
  * Contenidos: Listar los contenidos curriculares relacionados con el área
  * Evidencia de aprendizaje: Verbo + contenido + condición - lo importante es que se demuestre que se ha logrado la competencia
  * Instrumento de evaluación: Rúbrica, lista de cotejo u otro con niveles/indicadores
- Para COMPETENCIAS TRANSVERSALES: DEBES generar una TABLA SEPARADA después de la tabla principal con 3 columnas: "Competencias transversales" | "Estándares de aprendizaje" | "Instrumento". Incluir las dos competencias transversales obligatorias: "Se desenvuelve en los entornos virtuales generados por las TIC." y "Gestiona su aprendizaje de manera autónoma." Cada fila debe tener el estándar completo y el instrumento completo en sus respectivas columnas.
- Para VALORES Y ENFOQUES TRANSVERSALES: Usa SOLO los 13 valores y 8 enfoques indicados. Con comportamientos observables. Pueden incluir los valores de la matriz axiológica. Los valores son: {valores_texto}. Los enfoques son: {enfoques_texto}
- Para EVIDENCIAS DE APRENDIZAJE: Productos o acciones observables que demuestren el logro de la competencia del área de {area_curricular}
- Para INSTRUMENTOS DE EVALUACIÓN: Rúbricas, listas de cotejo, escalas de valoración, guías de observación, etc. Rúbricas completas con niveles de logro (Inicio, Proceso, Logrado, Destacado) apropiadas para el área de {area_curricular}
- Para SECUENCIA DE SESIONES: EXACTAMENTE {num_sesiones} sesiones. Para cada sesión incluir: Título, Criterio de evaluación y Principales actividades. Todo relacionado con el área de {area_curricular}.

REGLAS CRÍTICAS PARA LOS TÍTULOS DE LAS SESIONES:
El título de cada sesión debe comunicar la actividad principal relacionada con el área de {area_curricular} en función de los propósitos de aprendizaje planteados. 
Puede redactarse de las siguientes formas (elige la más apropiada para cada sesión):
1. En forma de pregunta relacionada con el área de {area_curricular}
2. En frase nominal relacionada con el área de {area_curricular}
3. Iniciando con verbo en primera persona del plural relacionado con el área de {area_curricular}

Cada título debe ser claro, específico y reflejar directamente el propósito de aprendizaje de esa sesión dentro del área de {area_curricular}.

REGLAS CRÍTICAS PARA LAS EVIDENCIAS DE APRENDIZAJE:
Las evidencias son productos o acciones observables que demuestran el logro de la competencia del área de {area_curricular}.
Cada evidencia debe ser un producto concreto o una acción observable que el estudiante produce o realiza.

EJEMPLO DE FORMATO CORRECTO PARA COMPETENCIAS TRANSVERSALES (tabla separada con 3 columnas):

| **Competencias transversales** | **Estándares de aprendizaje** | **Instrumento** |
|--------------------------------|-------------------------------|-----------------|
| Se desenvuelve en los entornos virtuales generados por las TIC. | Utiliza responsablemente las tecnologías de la información y comunicación para interactuar en entornos virtuales. | Lista de cotejo sobre el uso responsable de herramientas digitales. |
| Gestiona su aprendizaje de manera autónoma. | Monitorea y ajusta sus procesos de aprendizaje, utilizando estrategias que respondan a sus características y necesidades. | Rúbrica para evaluar la autorregulación del aprendizaje. |

Recuerda: La tabla de COMPETENCIAS TRANSVERSALES debe estar FUERA de la tabla principal, como una tabla separada después de la tabla principal.

⚠️ VERIFICACIÓN FINAL SOBRE COMPETENCIAS ⚠️
Antes de generar, verifica: Si arriba se especificó una competencia obligatoria, en la sección "PROPÓSITOS DE APRENDIZAJE" debes listar EXACTAMENTE esa competencia y ninguna otra. Si se especificaron múltiples competencias obligatorias, lista EXACTAMENTE esas y ninguna otra. NO agregues competencias adicionales por tu cuenta.
"""

        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.7,
            "top_p": 0.9
        })
       
        response = bedrock_runtime.invoke_model(
            body=body,
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            accept='application/json',
            contentType='application/json'
        )
        
        response_body = json.loads(response.get('body').read())
        contenido_generado = response_body.get('content', [{}])[0].get('text', '')
        
        # Limpiar etiquetas HTML del contenido generado
        contenido_limpiado = limpiar_contenido_html(contenido_generado)
        
        # Asegurar que existe una tabla (crear si no existe)
        contenido_con_tabla = asegurar_tabla_existe(contenido_limpiado)
        
        # Validar y corregir formato de tabla
        contenido_corregido = validar_y_corregir_formato_tabla(contenido_con_tabla)
        
        # Limpieza final agresiva para asegurar que todo esté dentro de las celdas
        contenido_final = limpieza_final_tabla(contenido_corregido)
        
        return contenido_final
        
    except NoCredentialsError as e:
        error_msg = (
            "❌ Error: No se encontraron credenciales de AWS.\n\n"
            "Por favor, configura tus credenciales de una de las siguientes formas:\n\n"
            "1. Crear archivo .env en la raíz del proyecto con:\n"
            "   AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   AWS_REGION=us-east-1\n\n"
            "2. Configurar variables de entorno del sistema:\n"
            "   export AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   export AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   export AWS_REGION=us-east-1\n\n"
            "3. Si usas Docker, asegúrate de que:\n"
            "   - El archivo .env existe en la raíz del proyecto\n"
            "   - docker-compose.yml tiene: env_file: - .env\n"
            "   - Las variables están en la sección environment\n"
            "   - Reconstruye el contenedor: docker-compose down && docker-compose up --build\n"
        )
        print(f"Error detallado: {error_msg}")
        return f"Error al generar la unidad didáctica: {error_msg}"
    except Exception as e:
        print(f"Error detallado: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return f"Error al generar la unidad didáctica: {e}"

def generar_sesion_aprendizaje(titulo_unidad, titulo_sesion, nivel, grado, seccion, duracion, competencias_unidad=None, tema=None, metodologia=None):
    """
    Genera una sesión de aprendizaje completa utilizando un modelo de lenguaje de Bedrock.
    
    Args:
        titulo_unidad: Título de la unidad didáctica
        titulo_sesion: Título de la sesión de aprendizaje
        nivel: Nivel educativo (Inicial, Primaria, Secundaria)
        grado: Grado del nivel
        seccion: Sección del grado
        duracion: Duración de la sesión
        competencias_unidad: Competencias, capacidades y criterios de la unidad didáctica (opcional)
        tema: Tema o contenido específico de la sesión (opcional)
        metodologia: Metodología o enfoque pedagógico (opcional)
    """
    try:
        # Límite 255 caracteres por propiedad (restricción de API); solo títulos, sin actividades/desempeños
        LIMITE_CHARS = 255
        if titulo_unidad and len(titulo_unidad) > LIMITE_CHARS:
            titulo_unidad = titulo_unidad[:LIMITE_CHARS - 3].rstrip() + "..."
        if titulo_sesion and len(titulo_sesion) > LIMITE_CHARS:
            titulo_sesion = titulo_sesion[:LIMITE_CHARS - 3].rstrip() + "..."

        bedrock_runtime = crear_cliente_bedrock()
       
        # Construir el texto de competencias para el prompt
        if competencias_unidad:
            texto_competencias = f"USAR EXACTAMENTE LAS COMPETENCIAS, CAPACIDADES Y CRITERIOS DE EVALUACIÓN DE LA UNIDAD DIDÁCTICA GENERADA ANTERIORMENTE: {competencias_unidad}"
        else:
            texto_competencias = "Competencia: [texto]. Capacidades: [capacidad 1], [capacidad 2]. Criterios de evaluación: Criterio 1: [descripción completa]. Criterio 2: [descripción completa]."
       
        prompt = f"""
Actúa como especialista en diseño de sesiones de aprendizaje. Tu tarea es crear una sesión de aprendizaje completa y detallada.

INFORMACIÓN DE LA SESIÓN:
- Título de la Unidad: {titulo_unidad}
- Título de la Sesión: {titulo_sesion}
- Nivel: {nivel}
- Grado: {grado}
- Sección: {seccion}
- Duración: {duracion}
{f'- Tema: {tema}' if tema else ''}
{f'- Metodología: {metodologia}' if metodologia else ''}

⚠️ INSTRUCCIÓN CRÍTICA Y OBLIGATORIA ⚠️
DEBES GENERAR UNA TABLA EN FORMATO MARKDOWN. TU RESPUESTA DEBE COMENZAR INMEDIATAMENTE CON LA LÍNEA DE ENCABEZADO DE LA TABLA:

| ITEM | CONTENIDO |
|------|-----------|

Y CONTINUAR CON LAS FILAS DE DATOS. NO AGREGUES NINGÚN TEXTO ANTES DE ESTA LÍNEA. NO AGREGUES EXPLICACIONES, INTRODUCCIONES NI COMENTARIOS. EMPIEZA DIRECTAMENTE CON LA TABLA.

CRÍTICO: Debes generar SOLO una tabla con formato estricto. TODO el contenido debe estar DENTRO de las celdas de la tabla. NO generes nada fuera de la estructura de tabla. NO agregues texto antes o después de la tabla.

TU RESPUESTA DEBE COMENZAR EXACTAMENTE CON: | ITEM | CONTENIDO |
Y TERMINAR CON LA ÚLTIMA FILA DE LA TABLA. NADA MÁS.

CRÍTICO SOBRE EL ORDEN DE COLUMNAS:
- ITEM debe estar SIEMPRE a la IZQUIERDA (primera columna)
- CONTENIDO debe estar SIEMPRE a la DERECHA (segunda columna)
- NUNCA inviertas este orden: | CONTENIDO | ITEM | está INCORRECTO
- El formato correcto es: | ITEM | CONTENIDO |

FORMATO EXACTO REQUERIDO - Copia este formato exactamente (sin agregar nada antes o después):

| ITEM | CONTENIDO |
|------|-----------|
| **DATOS INFORMATIVOS** | Área curricular, Grado y sección: {grado}° {seccion}, Nivel: {nivel}, Duración: {duracion}, Fecha de aplicación |
| **SITUACIÓN SIGNIFICATIVA** | Contexto real y motivador completo aquí. Todo el párrafo dentro de esta celda. |
| **PROPÓSITOS DE APRENDIZAJE** | Competencias: [listar]. Capacidades: [listar]. Criterios de evaluación: [listar]. Contenidos: [listar]. Evidencia de aprendizaje: [Verbo + contenido + condición - lo importante es que se demuestre que se ha logrado la competencia]. Instrumento de evaluación: [rúbrica, lista de cotejo u otro con niveles/indicadores]. {texto_competencias} TODO dentro de esta misma celda. Solo texto plano, sin viñetas. |
| **COMPETENCIAS TRANSVERSALES** | Capacidad transversal: [descripción]. Desempeño transversal: [desempeño observable]. TODO dentro de esta celda. Solo texto plano. |
| **ENFOQUE TRANSVERSAL** | Valor priorizado: [valor]. Valor operativo: [valor operativo]. Comportamientos observables: [descripción de comportamientos observables que evidencian el valor]. TODO dentro de esta celda. Solo texto plano. |
| **SECUENCIA DIDÁCTICA** | Inicio
Motivación: Se pide a los estudiantes que [actividad que motive según el tema].
Saberes previos: ¿Qué es …?
Problematización (conflicto cognitivo): Se realiza la siguiente pregunta ¿Las…?
Propósito y organización:
Se presenta el título de la sesión y el propósito: [propósito específico].
Se comparte los criterios de evaluación.
Se presenta el Reto: ¿Cómo [desafío que guíe la sesión]?
Se reflexiona según las respuestas de los estudiantes.
Los estudiantes se agrupan y [actividad de exploración o trabajo en equipo].
Desarrollo
Gestión y acompañamiento del desarrollo de las competencias (es necesario movilizar todas las capacidades).
Acercar nueva información: [descripción].
Construir el conocimiento: [descripción de actividades].
Aplicar: [descripción de aplicación].
Cierre
Conclusiones / Retroalimentación / Metacognición.
¿Qué se logró? [reflexión sobre lo aprendido].
Reflexionar, meta aprendizaje: [descripción].
Aplicar en una nueva situación cotidiana (transferencia): [descripción de cómo se aplica en contexto real].
TODO dentro de esta misma celda. |
| **MATERIALES Y RECURSOS** | Materiales para docente: [lista completa]
Materiales para estudiantes: [lista completa]
Recursos: [lista completa]
Todo dentro de esta celda. |
| **REFLEXIÓN SOBRE LA ACTIVIDAD** | Dificultades: [texto completo]
Mejoras: [texto completo]
Ajustes: [texto completo]
Todo dentro de esta celda. |

REGLAS ESTRICTAS DE FORMATO:
1. SOLO genera la tabla con el formato exacto mostrado arriba
2. Cada fila debe tener exactamente: | **NOMBRE ITEM** | [contenido] |
3. TODO el contenido debe estar dentro de las celdas de la derecha
4. NO generes títulos, subtítulos o contenido fuera de la tabla
5. NO uses etiquetas HTML (<br>, <p>, etc.)
6. NO uses viñetas (•, -, *, →, etc.) - SOLO texto plano
7. Para separar contenido dentro de una celda, usa saltos de línea reales o puntos y comas
8. Para subsecciones dentro de una celda, usa texto plano con saltos de línea, NO listas con viñetas
9. Para SECUENCIA DIDÁCTICA, usar Inicio, Desarrollo y Cierre (sin números). Inicio: Motivación, Saberes previos, Problematización, Propósito y organización. Desarrollo: Gestión y acompañamiento, Acercar nueva información, Construir el conocimiento, Aplicar. Cierre: Conclusiones/Retroalimentación/Metacognición, ¿Qué se logró?, Reflexionar meta aprendizaje, Aplicar en nueva situación. Todo dentro de la MISMA celda, separado por saltos de línea.
10. NO generes tablas anidadas, solo usa texto con saltos de línea dentro de cada celda
11. El contenido debe ser completo y detallado, pero TODO dentro de la estructura de tabla
12. Usa solo texto plano, sin formato de listas, sin viñetas, sin guiones para listas

INSTRUCCIONES DE CONTENIDO:
- La sesión debe ser apropiada para {nivel} - {grado}° grado, sección {seccion}
- Duración total: {duracion}
- Basada en el Currículo Nacional de Educación Básica - MINEDU Perú
{f'- TEMA ESPECÍFICO: La sesión debe desarrollarse en torno al tema: {tema}' if tema else ''}
{f'- METODOLOGÍA: Debes aplicar el enfoque pedagógico de {metodologia}. Las actividades y secuencia didáctica deben seguir esta metodología.' if metodologia else ''}
- Las actividades deben ser claras, secuenciales y prácticas
- Incluir tiempos aproximados para cada momento de la secuencia didáctica
- Considerar el contexto sociocultural de los estudiantes
- Promover el aprendizaje activo y participativo
- Incluir estrategias de atención a la diversidad
{"⚠️ CRÍTICO - PROPÓSITOS DE APRENDIZAJE: " + ("DEBES USAR EXACTAMENTE las competencias, capacidades y criterios de evaluación de la unidad didáctica en la sección PROPÓSITOS DE APRENDIZAJE. NO inventes competencias diferentes. La evidencia debe seguir Verbo + contenido + condición y demostrar el logro de la competencia." if competencias_unidad else "")}

ESTRUCTURA OBLIGATORIA PARA SECUENCIA DIDÁCTICA:
La secuencia didáctica DEBE seguir EXACTAMENTE este formato (Inicio, Desarrollo, Cierre):

Inicio
Motivación: Se pide a los estudiantes que [actividad que motive según el tema].
Saberes previos: ¿Qué es …?
Problematización (conflicto cognitivo): Se realiza la siguiente pregunta ¿Las…?
Propósito y organización:
Se presenta el título de la sesión y el propósito: [propósito específico].
Se comparte los criterios de evaluación.
Se presenta el Reto: ¿Cómo [desafío que guíe la sesión]?
Se reflexiona según las respuestas de los estudiantes.
Los estudiantes se agrupan y [actividad de exploración o trabajo en equipo].

Desarrollo
Gestión y acompañamiento del desarrollo de las competencias (es necesario movilizar todas las capacidades).
Acercar nueva información: [descripción].
Construir el conocimiento: [descripción de actividades].
Aplicar: [descripción de aplicación].

Cierre
Conclusiones / Retroalimentación / Metacognición.
¿Qué se logró? [reflexión sobre lo aprendido].
Reflexionar, meta aprendizaje: [descripción].
Aplicar en una nueva situación cotidiana (transferencia): [descripción de cómo se aplica en contexto real].

Recuerda: TODO debe estar dentro de la estructura de tabla, nada fuera. NO uses viñetas, solo texto plano.
"""

        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.7,
            "top_p": 0.9
        })
       
        response = bedrock_runtime.invoke_model(
            body=body,
            modelId='anthropic.claude-3-sonnet-20240229-v1:0',
            accept='application/json',
            contentType='application/json'
        )
        
        response_body = json.loads(response.get('body').read())
        contenido_generado = response_body.get('content', [{}])[0].get('text', '')
        
        # Limpiar etiquetas HTML del contenido generado
        contenido_limpiado = limpiar_contenido_html(contenido_generado)
        
        # Asegurar que existe una tabla (crear si no existe)
        contenido_con_tabla = asegurar_tabla_existe(contenido_limpiado)
        
        # Validar y corregir formato de tabla
        contenido_corregido = validar_y_corregir_formato_tabla(contenido_con_tabla)
        
        # Limpieza final agresiva para asegurar que todo esté dentro de las celdas
        contenido_final = limpieza_final_tabla(contenido_corregido)
        
        return contenido_final
        
    except NoCredentialsError as e:
        error_msg = (
            "❌ Error: No se encontraron credenciales de AWS.\n\n"
            "Por favor, configura tus credenciales de una de las siguientes formas:\n\n"
            "1. Crear archivo .env en la raíz del proyecto con:\n"
            "   AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   AWS_REGION=us-east-1\n\n"
            "2. Configurar variables de entorno del sistema:\n"
            "   export AWS_ACCESS_KEY_ID=tu_access_key\n"
            "   export AWS_SECRET_ACCESS_KEY=tu_secret_key\n"
            "   export AWS_REGION=us-east-1\n\n"
            "3. Si usas Docker, asegúrate de que:\n"
            "   - El archivo .env existe en la raíz del proyecto\n"
            "   - docker-compose.yml tiene: env_file: - .env\n"
            "   - Las variables están en la sección environment\n"
            "   - Reconstruye el contenedor: docker-compose down && docker-compose up --build\n"
        )
        print(f"Error detallado: {error_msg}")
        return f"Error al generar la sesión de aprendizaje: {error_msg}"
    except Exception as e:
        print(f"Error detallado: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return f"Error al generar la sesión de aprendizaje: {e}"
def generar_rubrica(titulo_sesion, producto_unidad, grado, area_curricular):
    """
    Genera una rúbrica de evaluación analítica basada en el título de la sesión y el producto de la unidad.
    """
    try:
        bedrock_runtime = crear_cliente_bedrock()
        
        # Construir el prompt para la rúbrica
        prompt = f"""
Actúa como un experto pedagogo especialista en evaluación por competencias.
Tu tarea es generar una RÚBRICA DE EVALUACIÓN ANALÍTICA detallada para la siguiente sesión de aprendizaje:

DATOS CONTEXTUALES:
- ÁREA: {area_curricular}
- GRADO: {grado}
- SESIÓN: {titulo_sesion}
- PRODUCTO A EVALUAR: {producto_unidad}

INSTRUCCIONES DE FORMATO:
1. La rúbrica debe estar en formato de TABLA MARKDOWN con las siguientes columnas exactas:
   | CATEGORÍA/CRITERIO | INICIO (C) | PROCESO (B) | LOGRO ESPERADO (A) | LOGRO DESTACADO (AD) |

2. Define al menos 4 criterios de evaluación relevantes para el producto mencionado.
3. Asegúrate de que los niveles de desempeño sean progresivos y descriptivos.

IMPORTANTE:
- Responde ÚNICAMENTE con la tabla markdown.
- No incluyas introducciones ni explicaciones adicionales.
"""

        # Configuración del modelo
        model_id = "anthropic.claude-3-haiku-20240307-v1:0"
        
        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 2000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.5,
            "top_p": 0.9,
        })

        response = bedrock_runtime.invoke_model(
            body=body,
            modelId=model_id,
            accept="application/json",
            contentType="application/json"
        )
        
        response_body = json.loads(response.get('body').read())
        contenido_generado = response_body.get('content', [{}])[0].get('text', '')
        
        return contenido_generado
        
    except Exception as e:
        print(f"Error generando rúbrica: {str(e)}")
        return f"Error al generar la rúbrica: {str(e)}"
