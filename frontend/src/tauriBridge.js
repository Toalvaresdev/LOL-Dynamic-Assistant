/**
 * Safe Tauri v2 runtime bridge.
 * Global hotkeys (Alt+B, F8, Alt+H) are registered natively in Rust (src-tauri/src/lib.rs)
 * so React StrictMode re-renders or unfocused WebView states can NEVER drop the unlock shortcut.
 */

export function isTauriRuntime() {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

/**
 * Enable or disable Click-Through (Ghost Mode) via native Rust command (keeps Rust AtomicBool in sync).
 */
export async function setWindowClickThrough(ignore) {
  if (!isTauriRuntime()) return Boolean(ignore);
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    return await invoke("set_click_through", { ignore: Boolean(ignore) });
  } catch {
    try {
      const { getCurrentWindow } = await import("@tauri-apps/api/window");
      await getCurrentWindow().setIgnoreCursorEvents(Boolean(ignore));
      return Boolean(ignore);
    } catch {
      return false;
    }
  }
}

/**
 * Read current native click-through state on mount.
 */
export async function getWindowClickThrough() {
  if (!isTauriRuntime()) return false;
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    return Boolean(await invoke("get_click_through"));
  } catch {
    return false;
  }
}

/**
 * Listen for native Rust click-through toggle events (fired by Alt+B or F8).
 * Returns an async cleanup function.
 */
export async function listenClickThroughChanges(onChange) {
  if (!isTauriRuntime()) return () => {};
  try {
    const { listen } = await import("@tauri-apps/api/event");
    const unlisten = await listen("overlay-click-through-changed", (event) => {
      onChange?.(Boolean(event.payload));
    });
    return unlisten;
  } catch {
    return () => {};
  }
}

/**
 * Toggle visibility of the Tauri overlay window (hide/show).
 */
export async function toggleOverlayVisibility() {
  if (!isTauriRuntime()) return true;
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    return await invoke("toggle_overlay_visibility");
  } catch {
    return true;
  }
}

/**
 * Resize the overlay window cleanly when collapsing to the waiting pill vs expanded HUD.
 */
export async function resizeOverlayWindow(width, height) {
  if (!isTauriRuntime()) return;
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    await invoke("set_overlay_size", { width, height });
  } catch {
    // Ignore in browser
  }
}

/**
 * Open the full Web Dashboard (served by the bundled backend on http://127.0.0.1:8000) in default browser.
 */
export async function openWebDashboard(url = "http://127.0.0.1:8000") {
  if (!isTauriRuntime()) {
    window.open(url, "_blank", "noopener,noreferrer");
    return;
  }
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    await invoke("open_web_dashboard", { url });
  } catch {
    // Ignore if unavailable
  }
}

/**
 * Cleanly stop the bundled backend sidecar and exit the standalone overlay app.
 */
export async function exitOverlayApp() {
  if (!isTauriRuntime()) return;
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    await invoke("exit_app");
  } catch {
    // Ignore in browser
  }
}
