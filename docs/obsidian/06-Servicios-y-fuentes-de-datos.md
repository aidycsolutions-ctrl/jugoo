# Servicios y fuentes de datos

| Servicio | Archivo | Fuente o integración |
| --- | --- | --- |
| Sistema | [`shell/servicios/sistema/system.py`](../../shell/servicios/sistema/system.py) | `/proc`, `/sys/class/hwmon`, `pci.ids` |
| Hyprland | [`shell/servicios/escritorio/hyprland.py`](../../shell/servicios/escritorio/hyprland.py) | IPC y comandos de Hyprland |
| Audio | [`shell/servicios/audio/audio.py`](../../shell/servicios/audio/audio.py) | PipeWire/WirePlumber mediante comandos o eventos |
| Visualizador | [`shell/servicios/audio/audio_visualizer.py`](../../shell/servicios/audio/audio_visualizer.py) | `pw-cat` y PCM |
| Red | [`shell/servicios/red/network.py`](../../shell/servicios/red/network.py) | NetworkManager |
| Bluetooth | [`shell/servicios/bluetooth/bluetooth.py`](../../shell/servicios/bluetooth/bluetooth.py) | BlueZ / `bluetoothd` vía D-Bus; archivos con OBEX (`obexd`) |
| Multimedia | [`shell/servicios/multimedia/media.py`](../../shell/servicios/multimedia/media.py) | MPRIS por D-Bus |
| Arte multimedia | [`shell/servicios/multimedia/media_artwork.py`](../../shell/servicios/multimedia/media_artwork.py) | URI/cache de carátulas |
| Notificaciones | [`shell/servicios/notificaciones/notifications.py`](../../shell/servicios/notificaciones/notifications.py) | `org.freedesktop.Notifications` |
| Energía | [`shell/servicios/energia/power.py`](../../shell/servicios/energia/power.py) | comandos de sesión |
| Bandeja | [`shell/servicios/bandeja/tray.py`](../../shell/servicios/bandeja/tray.py) | D-Bus StatusNotifierItem |
| Clima | [`shell/servicios/clima/servicio.py`](../../shell/servicios/clima/servicio.py) | MET Norway (pronóstico), Nominatim (nombres de lugar), GeoClue 2 (ciudad automática) |

## Conexión Wi-Fi

- En este fork `connect_wifi` va por `nmcli` (perfiles guardados, compartir y
  olvidar redes), no por el D-Bus de prime (`0d0f7ad`): al sincronizar se
  conserva `servicios/red/network.py` del fork y no se trae `test_wifi_connect.py`.
- La ventana de red sí es la de prime: solo necesita `wifi_connection_target` y
  `wifi_connection_error`. Si falla, vuelve a pedir la contraseña.
- Si había otra red conectada, se vuelve a ella; nunca al punto de acceso
  (`plan_wifi_restore_commands`, pruebas en `test_network_wifi_restore.py`).
- «Ver contraseña»: Jugoo no guarda ninguna copia. `pc_password_ok` comprueba la
  clave de sesión con `unix_chkpwd` (PAM) y solo entonces `wifi_password` pide a
  NetworkManager la que ya tiene (`GetSecrets`). Es un candado del panel:
  cualquier programa del usuario puede pedírsela a NetworkManager sin clave.
- `network_view` dice qué conexión está en uso (punto de acceso, cable o Wi-Fi):
  de ahí salen el icono de la barra y la pestaña con que se abre el panel.

## Clima

- La ciudad elegida en Configuración › Barra › Clima manda. Sin ciudad y con
  «Ubicación automática», GeoClue da la ciudad (precisión de ciudad). En
  Hyprland no hay agente de GeoClue: AidyCOS instala
  `/etc/geoclue/conf.d/90-jugoo.conf` con `[com.jugoo.Shell] system=true`.
- MET Norway se consulta cada 30 minutos como mucho (o cuando diga su
  `Expires`), con `If-Modified-Since` y coordenadas de 2 decimales. Es gratis
  también para uso comercial y exige un User-Agent con contacto
  (`shell/servicios/clima/http.py`).
- Nominatim solo se consulta al pulsar Buscar (su política prohíbe
  autocompletar) y para nombrar la ubicación automática.
- Caché: `~/.cache/waybar-shell/clima.json`. Sin red se muestra el último dato
  con su hora; pasadas 3 h el botón se atenúa.
- Sin hilos ni procesos residentes: un temporizador de GLib cada minuto y un
  hilo corto cuando toca consultar.

## Regla para añadir una métrica

1. Añade el campo al dataclass del servicio.
2. Añade su descubrimiento/lectura en el mismo servicio.
3. Devuélvelo en el snapshot principal.
4. Pinta el dato en el widget.
5. Añade o reutiliza una clase CSS.
6. Agrega una prueba con fuente falsa o mock.