[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

# Jarvis Pro

**Local Multi-Agent AI Harness**

Jarvis Pro es una plataforma de escritorio para administrar, ejecutar y coordinar modelos de inteligencia artificial locales y servicios especializados desde un entorno unificado.

Su objetivo es proporcionar una infraestructura modular para trabajar con modelos locales, orquestación multiagente, herramientas multimodales y servicios de IA, priorizando el control local, la privacidad, la eficiencia de recursos y la extensibilidad.

> **Estado del proyecto:** En desarrollo activo. Algunas funcionalidades pueden ser experimentales o depender de servicios externos.

---

## Características principales

- **Gestión de modelos locales:** administración del ciclo de vida de motores y modelos de IA.
    
- **Orquestación multiagente:** integración con OpenCode para coordinar agentes especializados.
    
- **Inferencia local:** integración con llama.cpp y backends de aceleración compatibles, incluido Vulkan.
    
- **Consola de IA:** interfaz para interactuar con el sistema de orquestación.
    
- **Acceso remoto privado:** posibilidad de acceder a la consola desde otros dispositivos mediante una red privada y autenticación.
    
- **Integración multimodal:** infraestructura para conectar herramientas de visión, generación de imágenes y otros servicios especializados.
    
- **Integración con ComfyUI:** conexión con flujos de trabajo de generación de imágenes.
    
- **Arquitectura modular:** separación entre interfaz, servicios, orquestación, persistencia e integraciones.
    

La disponibilidad concreta de cada característica depende de su estado de implementación y de los servicios configurados.

## Arquitectura general

Jarvis Pro actúa como capa de administración y coordinación entre el usuario, los servicios locales y los motores de IA.

``` mermaid
flowchart TD
    U[Usuario] --> J[Jarvis Pro]
    J --> UI[Interfaz de escritorio]
    J --> S[Gestión de servicios]
    J --> C[Consola de IA]

    C --> P[Proxy autenticado]
    P --> O[OpenCode]
    O --> A[Orquestador y agentes]
    A --> T[Herramientas especializadas]

    S --> L[llama.cpp]
    S --> M[Modelos locales]
    T --> I[Integraciones externas y locales]
    T --> W[ComfyUI]
```

OpenCode proporciona la capa de orquestación de agentes, mientras que Jarvis Pro mantiene la responsabilidad de administrar su integración con la aplicación y los servicios asociados.

## Requisitos

### Entorno

- Windows: [VERSIÓN MÍNIMA POR VERIFICAR].
    
- Python: [VERSIÓN POR VERIFICAR].
    
- Git.
    
- Dependencias Python indicadas por el proyecto.
    
- Recursos de hardware adecuados para los modelos que se quieran ejecutar.
    

### Servicios opcionales

Según las funcionalidades que se quieran utilizar:

- llama.cpp para inferencia local.
    
- OpenCode para orquestación multiagente.
    
- ComfyUI para generación de imágenes.
    
- Tailscale u otra solución de red privada para acceso remoto.
    
- Servicios externos de IA o APIs, cuando se habiliten integraciones que los requieran.
    

### Hardware

Los requisitos de memoria RAM, VRAM y almacenamiento dependen del tamaño, cuantización, contexto y configuración de los modelos.

No existe un requisito universal de GPU: algunas funciones pueden ejecutarse con CPU, mientras que los modelos de mayor tamaño pueden necesitar aceleración por hardware.

## Instalación

### 1. Clonar el repositorio

```
git clone https://github.com/ethan-carrillodealbornoz/proyecto-ia.git
cd proyecto-ia
```

### 2. Preparar el entorno Python

```
python -m venv .venv
```

Activar el entorno en PowerShell:

```
.\.venv\Scripts\Activate.ps1
```

O en Git Bash:

```
source .venv/Scripts/activate
```

### 3. Instalar dependencias

Consultar primero las instrucciones y dependencias oficiales del proyecto.

```
python -m pip install --upgrade pip
```

[POR VERIFICAR: completar el comando de instalación cuando exista un manifiesto de dependencias reproducible y validado.]

### 4. Configurar el entorno

Si existe una plantilla `.env.example`, copiarla:

```
Copy-Item .env.example .env
```

Configurar únicamente las variables necesarias para los servicios que se quieran utilizar.

**Importante:** `.env` puede contener credenciales y datos privados. No debe publicarse ni incluirse en commits.

### 5. Preparar servicios y modelos

Instalar y configurar por separado los servicios externos o locales que se quieran integrar.

Las rutas de modelos, ejecutables y directorios de datos deben configurarse mediante los mecanismos previstos por el proyecto, no mediante rutas personales incrustadas en el código.

## Ejecución

El punto de entrada de la aplicación es:

```
main.py
```

Comando de ejecución:

```
python main.py
```

[POR VERIFICAR: confirmar el comando de inicio, las dependencias previas y el comportamiento de arranque en una instalación limpia.]

## Configuración

Jarvis Pro puede depender de variables de entorno y archivos de configuración para adaptar sus servicios al entorno de ejecución.

La configuración debe documentar, como mínimo:

|Configuración|Propósito|
|---|---|
|Host de la consola|Dirección de escucha del servicio|
|Puerto de la consola|Puerto utilizado por la interfaz remota|
|Token de autenticación|Protección del acceso|
|Rutas de modelos|Ubicación de los modelos locales|
|Configuración de llama.cpp|Parámetros del motor de inferencia|
|Configuración de OpenCode|Integración y orquestación de agentes|
|Credenciales externas|Acceso a integraciones que las necesiten|

Los nombres exactos de las variables deben consultarse en la configuración implementada.

### Integraciones externas

Jarvis Pro está diseñado con una filosofía local-first, pero determinadas integraciones pueden comunicarse con servicios externos.

Antes de habilitar una integración, debe conocerse:

- Qué datos transmite.
    
- A qué proveedor se envían.
    
- Qué credenciales necesita.
    
- Si existe una alternativa local.
    
- Qué información se registra en logs.
    

No se debe asumir que todas las operaciones son completamente locales.

## Seguridad y privacidad

La seguridad es una parte fundamental de la arquitectura.

Recomendaciones:

- No publicar archivos `.env`, claves API, tokens ni certificados privados.
    
- No exponer servicios de administración directamente a Internet.
    
- Utilizar autenticación para la consola y los servicios remotos.
    
- Restringir los puertos mediante firewall.
    
- Preferir redes privadas como Tailscale para el acceso remoto.
    
- No registrar credenciales ni tokens en logs.
    
- Validar las entradas y los permisos de las operaciones.
    
- Mantener las herramientas de ciberseguridad limitadas a entornos autorizados.
    

La dirección de escucha `0.0.0.0` permite conexiones a través de las interfaces de red disponibles. Su utilización debe acompañarse de controles de autenticación y restricciones de acceso adecuadas.

## Desarrollo

Para contribuir al desarrollo:

1. Revisar `AGENTS.md` antes de modificar el proyecto.
    
2. Consultar `REPO_MAP.md` para comprender la arquitectura.
    
3. Inspeccionar el estado actual del repositorio antes de modificar archivos.
    
4. Mantener los cambios pequeños y coherentes con las interfaces existentes.
    
5. Evitar duplicar gestores de procesos, sesiones o servicios.
    
6. Ejecutar las pruebas disponibles.
    
7. Documentar las limitaciones y las pruebas que no se hayan podido ejecutar.
    

La documentación técnica adicional se encuentra en `docs/`, cuando corresponda.

## Pruebas y validación

El proyecto debe validarse mediante las pruebas automatizadas disponibles y comprobaciones específicas de sus integraciones.

Las áreas que requieren especial atención incluyen:

- Arranque y cierre de la aplicación.
    
- Gestión de procesos y servicios.
    
- Disponibilidad de motores de inferencia.
    
- Comunicación con OpenCode.
    
- Persistencia y recuperación de sesiones.
    
- Autenticación y acceso remoto.
    
- Comunicación entre la interfaz y el backend.
    
- Gestión de errores y desconexiones.
    

[POR VERIFICAR: añadir los comandos de pruebas reales cuando se haya confirmado la estructura de tests.]

No se debe considerar una funcionalidad validada únicamente porque el código exista.

## Documentación del proyecto

|Archivo|Propósito|
|---|---|
|`README.md`|Presentación, instalación y uso|
|`REPO_MAP.md`|Estructura y arquitectura del repositorio|
|`AGENTS.md`|Instrucciones y reglas para agentes|
|`PROGRESO.md`|Estado actual y objetivos de desarrollo|
|`CHANGELOG.md`|Historial de cambios|
|`docs/`|Documentación técnica y funcional|

## Contribuciones

Las contribuciones deben respetar la arquitectura, las convenciones y las medidas de seguridad del proyecto.

Antes de proponer cambios importantes:

- Revisar las interfaces afectadas.
    
- Identificar las dependencias existentes.
    
- Evitar introducir dependencias innecesarias.
    
- Mantener la compatibilidad con el entorno Windows.
    
- Añadir o actualizar pruebas cuando corresponda.
    
- Actualizar la documentación afectada.
    

---

**Jarvis Pro — Local Multi-Agent AI Harness**

Una plataforma modular para administrar y coordinar inteligencia artificial local.