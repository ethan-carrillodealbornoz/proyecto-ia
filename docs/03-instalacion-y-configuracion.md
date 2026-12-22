# Instalación y configuración

## 1. Alcance

Esta guía describe el proceso general. Los comandos definitivos de instalación deben coincidir con los manifiestos y scripts versionados.

## 2. Requisitos

- Windows: versión mínima **pendiente de confirmar**.
- Python: versión indicada por el manifiesto del proyecto, **pendiente de confirmar**.
- Git.
- Dependencias Python declaradas por el proyecto.
- Espacio de almacenamiento suficiente para código, dependencias, cachés y modelos.
- GPU compatible solo para los motores y configuraciones que requieran aceleración.

OpenCode, llama.cpp, ComfyUI, Tailscale y proveedores externos pueden ser dependencias opcionales según las funciones que se habiliten.

## 3. Obtener el código

```bash
git clone https://github.com/ethan-carrillodealbornoz/proyecto-ia.git
cd proyecto-ia
```

## 4. Entorno Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Instalar dependencias usando el manifiesto oficial del repositorio. **No asumir que `requirements.txt` es instalable** si contiene únicamente comentarios o instrucciones.

## 5. Configuración privada

Si existe `.env.example`:

```powershell
Copy-Item .env.example .env
```

Reglas:
- No rellenar valores con credenciales reales en archivos versionados.
- No compartir `.env` en incidencias ni capturas.
- Usar placeholders en documentación.
- Mantener los permisos de archivos privados adecuados al sistema operativo.

## 6. Servicios opcionales

Configurar cada servicio siguiendo su documentación oficial y los adaptadores existentes en Jarvis Pro. No instalar integraciones que no se vayan a utilizar.

## 7. Primer arranque

El punto de entrada conocido del proyecto es `main.py`. Comando de referencia:

```powershell
python main.py
```

Confirmar en una instalación limpia que este comando sigue siendo válido y que no requiere pasos previos adicionales.

## 8. Verificación posterior

- La aplicación inicia sin excepciones.
- La interfaz principal se muestra.
- Los servicios opcionales aparecen con estados correctos.
- La consola solo está accesible a través del mecanismo previsto.
- Los modelos no se inician innecesariamente.
- No aparecen secretos en consola ni logs.

## 9. Desinstalación

Documentar por separado:
- Código clonado.
- Entorno virtual.
- Modelos descargados.
- Configuración privada.
- Datos de sesiones.
- Logs y cachés.
- Servicios externos instalados.

No borrar datos persistentes sin que el usuario confirme que desea eliminarlos.
