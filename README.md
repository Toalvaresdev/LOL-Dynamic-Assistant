# LoL Dynamic Build Assistant

Asistente en tiempo real para **League of Legends** con **Overlay transparente click-through (Tauri v2)** y **Dashboard Web completo sin anuncios**.

Lee únicamente las APIs oficiales locales de Riot (`127.0.0.1:2999` Live Client Data API + LCU API local + Data Dragon), 100% seguro con Riot Vanguard.

---

## Descargar y Usar (Windows — Sin instalar Python ni Node)

1. Ve a la pestaña **Releases** de este repositorio y descarga el instalador **`LoL Dynamic Build Assistant_x64-setup.exe`**.
2. Ejecuta el instalador *(si Windows SmartScreen muestra advertencia por no tener firma comercial, haz clic en **Más información → Ejecutar de todas formas**)*.
3. Abre la app y entra a League of Legends:
   - **En Lobby:** muestra tu perfil, rango, últimas partidas, diagnóstico y **Explorador de Builds y Counters** (173 campeones).
   - **En Champ Select:** recomendaciones de **Ban**, **Pick** (counters + composición AD/AP) y al bloquear: **Runas Reactivas** (importables en 1 clic), hechizos, ítem inicial, habilidad Nivel 1, **Guía 1v1** y Ruta Completa de Build.
   - **En Partida:** recomendaciones dinámicas en tiempo real según oro disponible, amenazas enemigas y rival directo de línea, **Timers de Objetivos** (Dragón, Larvas, Heraldo, Barón con alertas sonoras), **Tracker de Hechizos Enemigos** y diferencia de oro en ítems.
4. **Atajos del Overlay:**
   - **`F8`** o **`Alt + B`**: bloquear/desbloquear modo Fantasma (*click-through*).
   - **`Alt + H`**: ocultar/mostrar el overlay.
   - Botón **🌐** en el overlay: abre el **Dashboard Web completo** en tu navegador (`http://127.0.0.1:8000`).

### Coach IA Opcional (Gratis con Groq)
La aplicación funciona al 100% **sin ninguna clave API**. Si quieres activar consejos en vivo y guías 1v1 personalizadas con IA:
1. Crea una clave gratuita en [console.groq.com/keys](https://console.groq.com/keys).
2. Abre el Dashboard Web → haz clic en el ícono **⚙️ (Ajustes)** arriba a la derecha y pega tu clave. Se guarda solo localmente en tu PC.

---

## Desarrollo Local (Para programadores)

### Requisitos
- Python 3.11+
- Node.js 18+
- Rust + Visual Studio Build Tools (solo para compilar el Overlay Tauri)

### Ejecutar en modo desarrollo
- **Modo Web:** doble clic en `iniciar-web.bat`
- **Modo Overlay (Tauri):** doble clic en `iniciar-overlay.bat`

### Compilar el Instalador Standalone (`.exe`)
Doble clic en **`compilar-instalador.bat`**. Genera el instalador completo en:
`frontend\src-tauri\target\release\bundle\nsis\`
