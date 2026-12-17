/**
 * Tauri v2 beforeDevCommand helper:
 * - If Vite is ALREADY running on port 5173 (e.g. from iniciar-web.bat), exits cleanly (0)
 *   so Tauri immediately attaches to http://localhost:5173 without "Port 5173 is already in use".
 * - Otherwise launches `npm run dev` normally.
 */
const net = require("net");
const { spawn } = require("child_process");

function isPortOpen(port) {
  return new Promise((resolve) => {
    const socket = net.createConnection({ host: "localhost", port });
    socket.once("connect", () => {
      socket.destroy();
      resolve(true);
    });
    socket.once("error", () => {
      socket.destroy();
      resolve(false);
    });
    socket.setTimeout(600, () => {
      socket.destroy();
      resolve(false);
    });
  });
}

(async () => {
  const alreadyRunning = await isPortOpen(5173);
  if (alreadyRunning) {
    console.log("[Tauri] Vite ya esta corriendo en http://localhost:5173 — reutilizando servidor.");
    process.exit(0);
  }

  const isWin = process.platform === "win32";
  const child = spawn(isWin ? "npm.cmd" : "npm", ["run", "dev"], {
    stdio: "inherit",
    shell: isWin,
  });

  child.on("exit", (code) => process.exit(code ?? 0));
})();
