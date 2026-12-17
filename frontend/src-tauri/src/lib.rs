#[cfg(not(debug_assertions))]
use std::net::{SocketAddr, TcpStream};
use std::process::{Child, Command};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
#[cfg(not(debug_assertions))]
use std::time::Duration;
use tauri::{AppHandle, Emitter, LogicalSize, Manager, RunEvent, Size, WebviewWindow};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

#[cfg(desktop)]
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

#[cfg(target_os = "windows")]
const CREATE_NO_WINDOW: u32 = 0x08000000;

static CLICK_THROUGH_ENABLED: AtomicBool = AtomicBool::new(false);

struct BackendSidecar(Mutex<Option<Child>>);

#[cfg(not(debug_assertions))]
fn is_backend_running() -> bool {
    let addr: SocketAddr = "127.0.0.1:8000".parse().unwrap();
    TcpStream::connect_timeout(&addr, Duration::from_millis(250)).is_ok()
}

#[cfg(not(debug_assertions))]
fn spawn_bundled_backend() -> Option<Child> {
    if is_backend_running() {
        return None;
    }
    let exe_path = std::env::current_exe().ok()?;
    let exe_dir = exe_path.parent()?;

    // Tauri places bundled externalBin beside the main app executable as `lol-assistant-backend.exe`
    let candidates = [
        exe_dir.join("lol-assistant-backend.exe"),
        exe_dir.join("lol-assistant-backend-x86_64-pc-windows-msvc.exe"),
        exe_dir.join("lol-assistant-backend"),
    ];
    let backend_bin = candidates.into_iter().find(|p| p.is_file())?;

    let mut cmd = Command::new(backend_bin);
    #[cfg(target_os = "windows")]
    {
        cmd.creation_flags(CREATE_NO_WINDOW);
    }
    cmd.spawn().ok()
}

fn stop_bundled_backend(app: &AppHandle) {
    if let Some(state) = app.try_state::<BackendSidecar>() {
        if let Ok(mut guard) = state.0.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

fn apply_click_through(window: &WebviewWindow, ignore: bool) -> Result<bool, String> {
    window
        .set_ignore_cursor_events(ignore)
        .map_err(|e| format!("Failed to set ignore cursor events: {e}"))?;
    CLICK_THROUGH_ENABLED.store(ignore, Ordering::SeqCst);
    if !ignore {
        let _ = window.set_always_on_top(true);
    }
    let _ = window.emit("overlay-click-through-changed", ignore);
    Ok(ignore)
}

/// Enable or disable click-through (Ghost Mode) on the overlay window.
#[tauri::command]
fn set_click_through(window: WebviewWindow, ignore: bool) -> Result<bool, String> {
    apply_click_through(&window, ignore)
}

/// Read current native click-through state so React stays synced on reload.
#[tauri::command]
fn get_click_through() -> bool {
    CLICK_THROUGH_ENABLED.load(Ordering::SeqCst)
}

/// Toggle visibility of the overlay window (hide/show mid-game).
#[tauri::command]
fn toggle_overlay_visibility(window: WebviewWindow) -> Result<bool, String> {
    let visible = window
        .is_visible()
        .map_err(|e| format!("Failed reading window visibility: {e}"))?;
    if visible {
        window
            .hide()
            .map_err(|e| format!("Failed hiding window: {e}"))?;
        Ok(false)
    } else {
        window
            .show()
            .map_err(|e| format!("Failed showing window: {e}"))?;
        let _ = window.set_always_on_top(true);
        Ok(true)
    }
}

/// Adjust overlay height cleanly when collapsing to the minimal waiting pill vs full HUD.
#[tauri::command]
fn set_overlay_size(window: WebviewWindow, width: f64, height: f64) -> Result<(), String> {
    window
        .set_size(Size::Logical(LogicalSize { width, height }))
        .map_err(|e| format!("Failed resizing overlay window: {e}"))
}

/// Open the full Web Dashboard in the user's default browser (works standalone on port 8000!).
#[tauri::command]
fn open_web_dashboard(url: Option<String>) -> Result<(), String> {
    let target = url.unwrap_or_else(|| "http://127.0.0.1:8000".to_string());
    #[cfg(target_os = "windows")]
    {
        let mut cmd = Command::new("cmd");
        cmd.args(["/C", "start", "", &target])
            .creation_flags(CREATE_NO_WINDOW);
        cmd.spawn()
            .map_err(|e| format!("Failed opening browser: {e}"))?;
        Ok(())
    }
    #[cfg(not(target_os = "windows"))]
    {
        let _ = target;
        Ok(())
    }
}

/// Cleanly terminate bundled backend sidecar and exit the overlay app.
#[tauri::command]
fn exit_app(app: AppHandle) {
    stop_bundled_backend(&app);
    app.exit(0);
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let mut builder = tauri::Builder::default().manage(BackendSidecar(Mutex::new(None)));

    #[cfg(desktop)]
    {
        let alt_b = Shortcut::new(Some(Modifiers::ALT), Code::KeyB);
        let f8_key = Shortcut::new(None, Code::F8);
        let alt_h = Shortcut::new(Some(Modifiers::ALT), Code::KeyH);

        builder = builder.plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(move |app, shortcut, event| {
                    if event.state() != ShortcutState::Pressed {
                        return;
                    }
                    if let Some(window) = app.get_webview_window("main") {
                        if shortcut == &alt_b || shortcut == &f8_key {
                            let next = !CLICK_THROUGH_ENABLED.load(Ordering::SeqCst);
                            let _ = apply_click_through(&window, next);
                        } else if shortcut == &alt_h {
                            let _ = toggle_overlay_visibility(window);
                        }
                    }
                })
                .build(),
        );
    }

    let app = builder
        .setup(|app| {
            // In standalone release builds, automatically start the bundled Python backend sidecar
            #[cfg(not(debug_assertions))]
            {
                if let Some(child) = spawn_bundled_backend() {
                    if let Some(state) = app.try_state::<BackendSidecar>() {
                        if let Ok(mut guard) = state.0.lock() {
                            *guard = Some(child);
                        }
                    }
                }
            }

            if let Some(window) = app.get_webview_window("main") {
                let _ = window.set_always_on_top(true);
                let _ = apply_click_through(&window, false);
            }

            #[cfg(desktop)]
            {
                let gs = app.global_shortcut();
                let alt_b = Shortcut::new(Some(Modifiers::ALT), Code::KeyB);
                let f8_key = Shortcut::new(None, Code::F8);
                let alt_h = Shortcut::new(Some(Modifiers::ALT), Code::KeyH);
                let _ = gs.register(alt_b);
                let _ = gs.register(f8_key);
                let _ = gs.register(alt_h);
            }

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            set_click_through,
            get_click_through,
            toggle_overlay_visibility,
            set_overlay_size,
            open_web_dashboard,
            exit_app
        ])
        .build(tauri::generate_context!())
        .expect("error while building LoL Dynamic Build Assistant overlay");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            stop_bundled_backend(app_handle);
        }
    });
}
