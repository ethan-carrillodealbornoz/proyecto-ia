# Acceso móvil a Jarvis Pro vía Tailscale

Guía breve para acceder a la consola web de Jarvis Pro desde un móvil, sin abrir puertos a internet.

## 1. Qué es Tailscale y por qué se usa

Tailscale crea una red privada virtual (VPN) cifrada punto a punto entre tus dispositivos (tu "tailnet"). Cada equipo recibe una IP estable del rango `100.x.y.z`. Ventaja para este proyecto: el móvil alcanza la consola de Jarvis Pro en el PC **sin exponer ningún puerto a internet** — el tráfico viaja cifrado dentro de la tailnet, y solo los dispositivos con tu cuenta pueden conectar.

En este PC, Tailscale **v1.106.6** está instalado en `C:\Program Files\Tailscale\tailscale.exe`.

## 2. En el PC: iniciar sesión y obtener la IP tailnet

Abre PowerShell y ejecuta (la primera vez pedirá iniciar sesión en el navegador):

```powershell
& "C:\Program Files\Tailscale\tailscale.exe" up
& "C:\Program Files\Tailscale\tailscale.exe" ip -4
```

`tailscale up` asocia el equipo a tu cuenta; `tailscale ip -4` muestra la IP tailnet del PC (formato `100.x.y.z`). Anótala: se usa en el paso 4.

## 3. En el móvil: instalar y conectar

1. Instala **Tailscale** desde Play Store (Android) o App Store (iOS).
2. Inicia sesión con **la misma cuenta** que usaste en el PC.
3. Activa el interruptor de conexión (VPN). El móvil aparecerá en la lista de dispositivos de tu tailnet.

## 4. Abrir la consola web de Jarvis Pro

Por defecto la consola escucha solo en loopback y en un puerto efímero (ver `src\jarvis_pro\config.py`: `CONSOLE_HOST=127.0.0.1`, `CONSOLE_PORT=0`). Para acceso estable desde el móvil, fija puerto e interfaz antes de arrancar, por ejemplo en el `.env` de la raíz del repo o como variables de entorno:

```text
JARVIS_CONSOLE_HOST=0.0.0.0
JARVIS_CONSOLE_PORT=8765
JARVIS_CONSOLE_TOKEN=tu-token-secreto
```

Arranca Jarvis Pro y abre en el navegador del móvil:

```text
http://100.x.y.z:8765/?token=tu-token-secreto
```

Sustituyendo `100.x.y.z` por la IP tailnet del paso 2. El token es obligatorio para las peticiones remotas (header `X-Jarvis-Token` o query `?token=`); si no se fija, se autogenera al abrir la consola y solo quien vea el log puede conocerlo.

## 5. Notas

- El PC debe estar **encendido y con Jarvis Pro ejecutándose**: `.venv\Scripts\python.exe src\jarvis_pro\main.py`.
- **MagicDNS / ACL** son opcionales: con MagicDNS activado puedes usar el nombre del equipo en vez de la IP `100.x.y.z`; las ACL permiten restringir qué dispositivos acceden.
- El **firewall de Windows** puede pedir permiso en el primer arranque: autoriza la conexión en redes privadas (o añade una regla para el puerto elegido).

## 6. Pendiente

- [ ] Ejecutar `tailscale up` con tu cuenta (el binario está instalado, pero la sesión aún no está iniciada).