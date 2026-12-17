import React, { useEffect, useState } from "react";
import { Bot, CheckCircle2, KeyRound, Settings, Trash2, X } from "lucide-react";
import { fetchAppSettings, saveAppSettings } from "../api";

export default function SettingsModal({ open, onClose }) {
  const [status, setStatus] = useState(null);
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState(null);

  useEffect(() => {
    if (!open) return;
    setFeedback(null);
    setApiKeyInput("");
    fetchAppSettings()
      .then((res) => setStatus(res))
      .catch(() => setStatus(null));
  }, [open]);

  if (!open) return null;

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      const res = await saveAppSettings(apiKeyInput.trim());
      setStatus(res);
      setApiKeyInput("");
      setFeedback({ ok: true, msg: res.message || "Configuración guardada" });
    } catch {
      setFeedback({ ok: false, msg: "No se pudo guardar (verifica que el backend esté activo)." });
    } finally {
      setSaving(false);
    }
  };

  const handleClear = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      const res = await saveAppSettings("");
      setStatus(res);
      setApiKeyInput("");
      setFeedback({ ok: true, msg: "Clave eliminada · usando modo determinístico (100% gratis)." });
    } catch {
      setFeedback({ ok: false, msg: "Error al quitar la clave." });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl border border-hud-border bg-hud-panel p-5 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-hud-border pb-3">
          <div className="flex items-center gap-2">
            <Settings className="h-4 w-4 text-hextech-gold" />
            <h2 className="text-sm font-extrabold uppercase tracking-wider text-hextech-goldLight">
              Ajustes · Coach IA Opcional
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-hud-border bg-obsidian p-1 text-slate-400 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 space-y-4">
          {/* Current Status Pill */}
          <div className="flex items-center justify-between rounded-xl border border-hud-border bg-obsidian/80 px-3 py-2.5 text-xs">
            <div className="flex items-center gap-2">
              <Bot
                className={`h-4 w-4 ${
                  status?.groq_enabled ? "text-emerald-400" : "text-slate-500"
                }`}
              />
              <div>
                <div className="font-bold text-white">
                  {status?.groq_enabled ? "Groq AI Coach Activo" : "Modo Determinístico (Sin Clave)"}
                </div>
                <div className="text-[10px] text-slate-400">
                  {status?.groq_enabled
                    ? `Modelo: ${status.active_model} · Clave: ${status.masked_key}`
                    : "Todas las builds, runas, timers y guías 1v1 funcionan gratis sin clave."}
                </div>
              </div>
            </div>
          </div>

          <form onSubmit={handleSave} className="space-y-3">
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-bold text-slate-200">
                <KeyRound className="h-3.5 w-3.5 text-hextech-cyan" />
                Clave API de Groq (Opcional)
              </label>
              <input
                type="password"
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                placeholder="gsk_..."
                className="w-full rounded-xl border border-hud-border bg-obsidian px-3 py-2 font-mono text-xs text-white placeholder-slate-500 outline-none focus:border-hextech-cyan"
              />
              <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">
                Se guarda únicamente en tu PC local (nunca se sube a GitHub). Puedes obtener una clave
                gratuita en{" "}
                <span className="font-mono text-hextech-cyan">console.groq.com/keys</span> para
                activar consejos en vivo y guías 1v1 personalizadas con IA.
              </p>
            </div>

            {feedback && (
              <div
                className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold ${
                  feedback.ok
                    ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                    : "border-rose-500/40 bg-rose-500/10 text-rose-300"
                }`}
              >
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>{feedback.msg}</span>
              </div>
            )}

            <div className="flex items-center justify-between gap-2 pt-1">
              {status?.has_groq_key ? (
                <button
                  type="button"
                  disabled={saving}
                  onClick={handleClear}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs font-bold text-rose-300 hover:bg-rose-500/20 disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Quitar clave
                </button>
              ) : (
                <span />
              )}

              <button
                type="submit"
                disabled={saving || !apiKeyInput.trim()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-hextech-cyan/50 bg-hextech-cyan/20 px-4 py-2 text-xs font-extrabold text-hextech-cyan transition hover:bg-hextech-cyan/30 disabled:opacity-50"
              >
                {saving ? "Guardando..." : "Guardar y Activar"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
