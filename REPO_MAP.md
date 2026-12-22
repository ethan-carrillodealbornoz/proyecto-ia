# REPO_MAP — Jarvis Pro

**Mapa técnico y arquitectónico del repositorio**

Este documento describe la organización del código, las responsabilidades de sus componentes, los flujos principales y las relaciones entre subsistemas de Jarvis Pro.

Su objetivo es facilitar la navegación y comprensión del proyecto por parte de desarrolladores y agentes de IA.

> **Regla de mantenimiento:** este documento debe representar el código existente. No se deben documentar como implementadas funcionalidades que únicamente estén planificadas.

---

## 1. Visión general

Jarvis Pro es una aplicación de escritorio para administrar y coordinar modelos de inteligencia artificial locales y servicios especializados.

Su arquitectura se organiza alrededor de las siguientes áreas:

|Área|Responsabilidad|
|---|---|
|Aplicación principal|Arranque y coordinación general|
|Interfaz gráfica|Interacción con el usuario|
|Servicios|Gestión de servicios y procesos|
|Consola de IA|Interfaz de interacción con OpenCode|
|Orquestación|Coordinación de agentes y tareas|
|Modelos|Integración con motores de inferencia|
|Persistencia|Almacenamiento y recuperación de datos|
|Integraciones|Conexión con herramientas locales y externas|
|Seguridad|Autenticación, autorización y protección de comunicaciones|

## 2. Estructura del repositorio

El árbol siguiente es una guía de organización. Debe mantenerse sincronizado con los directorios y archivos realmente presentes en el repositorio.

```
proyecto-ia/
│
├── main.py
│
├── README.md
├── REPO_MAP.md
├── AGENTS.md
├── PROGRESO.md
├── CHANGELOG.md
├── LICENSE
│
├── ui/
│   └── [Componentes de interfaz]
│
├── [Módulos de servicios]
│   └── [Registro y gestión de servicios]
│
├── [Módulos de consola]
│   ├── console_window.py
│   ├── opencode_server.py
│   ├── session_manager.py
│   └── session_store.py
│
├── web/
│   └── [Frontend de la consola]
│
├── docs/
│   └── [Documentación técnica]
│
├── tests/
│   └── [Pruebas automatizadas]
│
└── graphify-out/
    └── [Grafo y artefactos de análisis]
```

**Nota:** los nombres entre corchetes son categorías descriptivas, no rutas que deban darse por existentes. Las rutas de los módulos de consola deben verificarse antes de utilizarlas como referencias de navegación.

## 3. Punto de entrada y ciclo de arranque

### `main.py`

Punto de entrada de la aplicación.

Responsabilidades arquitectónicas esperadas:

- Inicializar la aplicación.
    
- Preparar la configuración.
    
- Coordinar la inicialización de los componentes principales.
    
- Gestionar el ciclo de vida de la aplicación.
    
- Presentar la interfaz principal.
    

No debe convertirse en un segundo gestor de procesos o de sesiones si esas responsabilidades ya están delegadas a servicios especializados.

## 4. Subsistemas principales

### 4.1. Interfaz gráfica

Responsabilidad:

- Presentar la aplicación de escritorio.
    
- Gestionar ventanas y elementos de interacción.
    
- Comunicar las acciones del usuario a los servicios correspondientes.
    
- Mostrar estados, errores y resultados.
    

Principio arquitectónico:

La interfaz no debe asumir responsabilidades de infraestructura que correspondan a los servicios.

### 4.2. Gestión de servicios

Responsabilidad:

- Registrar los servicios disponibles.
    
- Administrar su ciclo de vida.
    
- Comprobar su disponibilidad.
    
- Coordinar su inicialización y cierre.
    
- Gestionar errores de arranque y terminación.
    

Debe existir una fuente de verdad para el estado y ciclo de vida de los servicios.

No deben introducirse mecanismos paralelos que puedan producir procesos duplicados o procesos huérfanos.

### 4.3. Consola de IA

La consola permite interactuar con la infraestructura de orquestación.

Componentes identificados en la arquitectura del proyecto:

|Componente|Responsabilidad|
|---|---|
|`console_window.py`|Integración de la consola en la aplicación|
|`opencode_server.py`|Comunicación con el servidor OpenCode|
|`session_manager.py`|Gestión del ciclo de vida de las sesiones|
|`session_store.py`|Persistencia de sesiones, si está implementado|
|`web/`|Recursos del frontend de la consola|

La ubicación física de cada archivo debe verificarse en el repositorio.

### 4.4. Orquestación multiagente

OpenCode proporciona la infraestructura de orquestación.

Responsabilidades:

- Recibir solicitudes.
    
- Coordinar al agente principal.
    
- Delegar tareas a agentes especializados.
    
- Gestionar herramientas y permisos.
    
- Recibir resultados.
    
- Comunicar el resultado a la interfaz.
    

Jarvis Pro debe integrar esta infraestructura, no replicar innecesariamente su sistema de agentes o ejecución de herramientas.

### 4.5. Modelos e inferencia

El subsistema de modelos integra motores de inferencia locales.

Componentes e integraciones relevantes:

- llama.cpp.
    
- Backends de aceleración compatibles.
    
- Modelos cuantizados.
    
- Configuración de contexto.
    
- Gestión de memoria RAM y VRAM.
    
- Supervisión de disponibilidad.
    

Las responsabilidades de carga y descarga deben coordinarse mediante el gestor de ciclo de vida correspondiente.

### 4.6. Integraciones multimodales

El proyecto contempla integraciones con herramientas especializadas, entre ellas ComfyUI y componentes de visión o generación de imágenes.

Cada integración debe:

- Mantener una interfaz definida.
    
- Gestionar sus propias dependencias.
    
- Informar de su disponibilidad.
    
- Controlar sus errores.
    
- Evitar bloquear la aplicación principal.
    
- Respetar los límites de recursos del equipo.
    

## 5. Flujos de comunicación

### 5.1. Solicitud a un agente

Flujo conceptual:

```mermaid
flowchart TD
    A[Usuario] --> B[Jarvis Pro]
    B --> C[Consola de IA]
    C --> D[Proxy autenticado]
    D --> E[Servidor OpenCode]
    E --> F[Agente orquestador]
    F --> G[Agentes especializados]
    G --> H[Herramientas]
    H --> I[Resultado]
    I --> E
    E --> D
    D --> C
    C --> B
```

Responsabilidades:

- Jarvis Pro administra la integración con la aplicación.
    
- El proxy controla la comunicación y la autenticación.
    
- OpenCode gestiona las sesiones y la ejecución de agentes.
    
- Los agentes utilizan las herramientas autorizadas.
    
- Los resultados regresan a la interfaz.
    

### 5.2. Ciclo de vida de un modelo

```mermaid
flowchart TD
    A[Solicitud de inicio] --> B[Gestor de modelos]
    B --> C[Comprobar configuración]
    C --> D[Comprobar recursos]
    D --> E[Iniciar motor]
    E --> F[Comprobar disponibilidad]
    F --> G[Modelo operativo]
    G --> H[Solicitud de parada]
    H --> I[Liberar recursos]
```

El flujo debe respetar los límites de memoria y evitar la ejecución de modelos innecesarios.

### 5.3. Sesiones y acceso remoto

La gestión de sesiones debe mantener una única fuente de verdad.

Principios:

- Las sesiones deben poder recuperarse después de una desconexión.
    
- La reconexión no debe crear sesiones duplicadas.
    
- Los eventos y el estado recuperado deben ser coherentes.
    
- Las operaciones pendientes deben conservar su contexto.
    
- Las decisiones de autorización deben corresponder a la operación original.
    
- Los reinicios y errores de red no deben producir estados inconsistentes.
    

El acceso remoto debe pasar por los mecanismos de autenticación y comunicación establecidos por Jarvis Pro.

## 6. Seguridad y límites de confianza

La arquitectura debe considerar como límites de confianza:

1. La interfaz de usuario.
    
2. El proxy de comunicación.
    
3. El servidor OpenCode.
    
4. Las herramientas ejecutadas por los agentes.
    
5. Los servicios locales.
    
6. Los servicios externos.
    
7. Las entradas y archivos proporcionados por el usuario.
    

Reglas:

- Los secretos deben proceder de mecanismos de configuración seguros.
    
- No se deben incrustar credenciales en el código.
    
- Los tokens no deben aparecer en logs ni URLs cuando pueda evitarse.
    
- Los servicios remotos deben exigir autenticación.
    
- Las operaciones sensibles deben validar permisos.
    
- Las entradas externas deben tratarse como datos no confiables.
    
- Las herramientas de ciberseguridad deben utilizarse únicamente en entornos autorizados.
    

## 7. Persistencia y datos

La persistencia debe estar separada de la interfaz y de la lógica de presentación.

Documentar para cada mecanismo de almacenamiento:

|Elemento|Información que debe identificarse|
|---|---|
|Sesiones|Ubicación, formato y ciclo de vida|
|Configuración|Valores predeterminados y sobrescrituras|
|Logs|Ubicación, rotación y política de privacidad|
|Cachés|Responsable y condiciones de invalidación|
|Datos temporales|Creación y limpieza|
|Artefactos|Generación y relación con el código|

No se deben documentar rutas locales personales ni incluir datos sensibles en ejemplos.

## 8. Dependencias y servicios externos

Registrar las dependencias según su responsabilidad:

|Dependencia|Función|
|---|---|
|Python|Entorno de ejecución|
|OpenCode|Orquestación multiagente|
|llama.cpp|Inferencia local|
|Vulkan|Aceleración compatible|
|ComfyUI|Flujos de generación de imágenes|
|Tailscale|Conectividad privada opcional|
|APIs externas|Integraciones opcionales|

La presencia de una integración no significa que sea obligatoria para ejecutar la aplicación.

Las versiones, requisitos y comandos de instalación deben documentarse en el manifiesto o en la documentación de instalación correspondiente.

## 9. Directorios y artefactos especiales

Es importante distinguir entre código fuente, configuración, datos y artefactos generados.

|Elemento|Clasificación|Tratamiento|
|---|---|---|
|Código Python|Fuente|Versionado|
|Frontend|Fuente|Versionado|
|Documentación|Documentación|Versionado|
|Pruebas|Fuente de validación|Versionado|
|`.env`|Configuración privada|No publicar|
|`graphify-out/`|Artefactos de análisis|Según política del proyecto|
|`build/`|Compilación|Normalmente generado|
|`dist/`|Distribución|Normalmente generado|
|`logs/`|Datos de ejecución|Normalmente local|
|Modelos IA|Datos externos|Normalmente no versionados|
|Cachés|Datos temporales|Normalmente no versionados|

La clasificación definitiva debe contrastarse con `.gitignore` y el estado real de Git.

### Graphify

El proyecto utiliza Graphify para analizar las relaciones entre archivos, módulos y dependencias.

Cuando existe un grafo válido, puede ayudar a:

- Comprender la arquitectura.
    
- Localizar definiciones y referencias.
    
- Seguir dependencias.
    
- Identificar impacto de cambios.
    
- Explorar flujos entre módulos.
    

Ubicación del grafo:

```
graphify-out/
```

El grafo es un artefacto de análisis, no una fuente de verdad superior al código fuente.

Las reglas de uso se encuentran en `AGENTS.md` y en la Skill de Graphify disponible en el entorno de desarrollo.

## 10. Pruebas y validación

Las pruebas deben cubrir, según las funcionalidades implementadas:

- Inicialización de la aplicación.
    
- Gestión de servicios.
    
- Arranque y cierre de procesos.
    
- Comunicación con OpenCode.
    
- Gestión y recuperación de sesiones.
    
- Persistencia.
    
- Autenticación y autorización.
    
- Comunicación remota.
    
- Integraciones con motores de inferencia.
    
- Gestión de errores y recursos.
    

No se debe considerar una prueba ejecutada si únicamente se ha inspeccionado su código.

Las limitaciones de entorno, dependencias no disponibles y pruebas pendientes deben quedar documentadas.

## 11. Convenciones de desarrollo

- Inspeccionar el código existente antes de modificarlo.
    
- Mantener los cambios pequeños y coherentes.
    
- Respetar las interfaces existentes.
    
- Separar interfaz, servicios, orquestación y persistencia.
    
- Reutilizar mecanismos existentes.
    
- Evitar dependencias innecesarias.
    
- Mantener compatibilidad con Windows.
    
- Gestionar errores de forma explícita.
    
- Evitar procesos duplicados y estados inconsistentes.
    
- No modificar archivos ajenos al objetivo de una tarea.
    

## 12. Documentación relacionada

|Documento|Responsabilidad|
|---|---|
|`README.md`|Presentación e instrucciones de uso|
|`REPO_MAP.md`|Arquitectura y navegación|
|`AGENTS.md`|Reglas de trabajo de los agentes|
|`PROGRESO.md`|Estado actual del desarrollo|
|`CHANGELOG.md`|Historial de cambios|
|`docs/`|Documentación técnica complementaria|

## 13. Mantenimiento de este mapa

Actualizar este documento cuando se produzcan cambios relevantes en:

- Estructura de directorios.
    
- Responsabilidades de módulos.
    
- Interfaces entre componentes.
    
- Flujos de comunicación.
    
- Gestión de sesiones.
    
- Ciclo de vida de servicios.
    
- Persistencia.
    
- Integraciones externas.
    
- Límites de seguridad.
    

No es necesario modificarlo por cada cambio menor de implementación.

**Principio fundamental:** REPO_MAP describe la arquitectura que existe actualmente, no la arquitectura que se desea construir.