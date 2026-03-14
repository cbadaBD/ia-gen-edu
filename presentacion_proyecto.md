# Arquitectura Técnica: Generador Educativo AI 🤖

## Core Architecture & RAG Workflow
El sistema utiliza una arquitectura de **Retrieval-Augmented Generation (RAG)** para asegurar que el contenido generado esté estrictamente alineado con los documentos oficiales del MINEDU.

```mermaid
graph TD
    User([Docente]) --> Inputs["Entradas: Área, Grado, Competencia, Metodología"]
    Inputs --> AppLogic[Lógica App / src/app/app.py]
    
    subgraph "Retrieval-Augmented Generation (RAG)"
        AppLogic --> QueryEnrich["Enriquecimiento de Query (Keywords + Grado + Área)"]
        QueryEnrich --> Search{Estrategia de Búsqueda}
        Search -->|"Híbrida (Vector + Keyword)"| BedrockKB[(Bedrock Knowledge Bases)]
        Search -->|"Fallback"| LocalJSON[(Local JSON / Currículo 2016)]
        
        BedrockKB --> Ranking[Ranking de Relevancia Score]
        LocalJSON --> Ranking
        
        Ranking --> ContextAssembly[Ensamblado de Contexto / Top-K]
    end
    
    subgraph "Reasoning & LLM Generation"
        ContextAssembly --> Prompt["Prompt Engineering: Role + Context + Constraints"]
        Prompt --> LLM[Claude 3: Opus / Haiku]
        LLM --> RawOutput[Salida Markdown / Texto Estructurado]
    end
    
    subgraph "Post-Processing & Export"
        RawOutput --> Cleansing["Limpieza de HTML & Viñetas / src/app/app.py"]
        Cleansing --> TableFix["Validación de Estructura de Tablas / src/app/docx_parsers.py"]
        TableFix --> DocGen["Generador DOCX / src/app/docx_generator.py"]
        DocGen --> OOXML[Estilos Institucionales & Fuentes]
    end
    
    OOXML --> FinalDoc([Archivo .docx Final])
```

---

## Technical Specifications

### 1. Prompt Engineering & LLM Orchestration
- **Modelos**: Uso de `anthropic.claude-3-opus` para tareas complejas y `claude-3-haiku` para sub-tareas rápidas.
- **Técnicas de Prompting**:
    - **Role Prompting**: "Eres un experto en educación peruana especializado en CNEB".
    - **Few-Shot / Structured Output**: Inyección de esquemas de tablas Markdown para garantizar compatibilidad con el parser.
    - **Constraint Satisfaction**: Filtrado estricto de valores institucionales (`VALORES_PERMITIDOS`) y enfoques transversales.

### 2. Retrieval-Augmented Generation (RAG)
- **Embeddings**: Uso de **Amazon Titan Text Embeddings** para vectorizar el Currículo Nacional.
- **Búsqueda Híbrida**: Implementación de búsqueda vectorial combinada con búsqueda por palabras clave para mejorar la precisión en términos técnicos pedagógicos.
- **Context Window**: Inyección dinámica de fragmentos (top-k) de resoluciones ministeriales y orientaciones pedagógicas.
- **Reactivity**: Gestión de estado en Streamlit para actualizaciones instantáneas de temas mediante mapeos JSON complejos (Competencia -> Capacidad -> Tema).

### 3. Data Engineering & Mapping
- **Mapeo Curricular**: Base de datos relacional de competencias, capacidades y desempeños extraída de los JSON oficiales del MINEDU.
- **Reactividad Dinámica**: Algoritmos de filtrado por RegEx para la selección instantánea de contenidos basada en la intersección de Área x Grado x Competencia.

### 4. Document Processing (OOXML)
- Conversión de tablas Markdown generadas por la IA a tablas nativas de Word utilizando `python-docx`.
- Formateo automatizado de estilos, alineación y fuentes institucionales directamente en el XML del documento.

---

## Stack Tecnológico
- **Language**: Python 3.9+
- **IA/ML**: Amazon Bedrock, Amazon Titan, Claude 3.
- **Search**: Bedrock Knowledge Bases / OpenSearch.
- **Backend/UI**: Streamlit.
- **Parser/Parser**: RegEx-based custom Markdown to XML parser.

---
*Transformando la planificación educativa con LLMs y RAG.*
