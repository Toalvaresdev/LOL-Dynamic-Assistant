import React from "react";
import {
  Coins,
  FlaskConical,
  Layers,
  Maximize2,
  Minimize2,
  Radio,
  Settings,
  Shield,
  WifiOff,
  Clock,
} from "lucide-react";
import { ARCHETYPE_DISPLAY, formatGameTime, formatGold } from "../api";

export default function HeaderBar({
  data,
  mode,
  onModeChange,
  compact,
  onToggleCompact,
  onOpenHudPreview,
  onOpenSettings,
  backendError,
}) {
  const player = data?.active_player;
  const status = data?.status || "waiting_for_game";
  const patch = data?.patch_version || "—";
  const archetypeKey = data?.detected_archetype || player?.champion_archetype || "AD_CARRY";
  const archMeta = ARCHETYPE_DISPLAY[archetypeKey] || {
    label: archetypeKey,
    badge: "border-slate-700 bg-slate-800 text-slate-300",
  };

  const statusBadge = () => {
    if (backendError) {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-xs font-semibold text-rose-300">
          <WifiOff className="h-3.5 w-3.5" />
          Backend Offline
        </span>
      );
    }
    if (mode === "mock") {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-hextech-cyan/40 bg-hextech-cyan/10 px-2.5 py-1 text-xs font-semibold text-hextech-cyan">
          <FlaskConical className="h-3.5 w-3.5" />
          Simulación Activa
        </span>
      );
    }
    if (status === "in_game") {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-xs font-semibold text-emerald-300">
          <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
          Conectado a LoL
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/35 bg-amber-500/10 px-2.5 py-1 text-xs font-semibold text-amber-300">
        <Radio className="h-3.5 w-3.5 animate-pulse" />
        Esperando Partida
      </span>
    );
  };

  return (
    <header className="rounded-2xl border border-hud-border bg-hud-panel/90 p-3.5 shadow-lg backdrop-blur-md">
      {/* Row 1: Brand, status pill, mode toggle, HUD preview & compact toggle */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-hextech-gold/40 bg-gradient-to-br from-hextech-gold/20 to-hextech-cyan/10 text-hextech-gold shadow-hextech">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-extrabold tracking-wide text-hextech-goldLight sm:text-base">
                LoL Dynamic Build Assistant
              </h1>
              <span className="rounded-md border border-hud-border bg-obsidian/80 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-400">
                v{patch}
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Motor táctico en tiempo real · Arquetipo dinámico + Data Dragon
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {statusBadge()}

          {/* Live / Mock Switch */}
          <div className="flex rounded-xl border border-hud-border bg-obsidian p-0.5 text-xs font-semibold">
            <button
              type="button"
              onClick={() => onModeChange("live")}
              className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 transition ${
                mode === "live"
                  ? "bg-emerald-500/20 text-emerald-300 shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Radio className="h-3.5 w-3.5" />
              En Vivo
            </button>
            <button
              type="button"
              onClick={() => onModeChange("mock")}
              className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 transition ${
                mode === "mock"
                  ? "bg-hextech-cyan/20 text-hextech-cyan shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <FlaskConical className="h-3.5 w-3.5" />
              Simulación
            </button>
          </div>

          {/* Preview HUD Overlay button (in Web Browser) */}
          {onOpenHudPreview && (
            <button
              type="button"
              onClick={onOpenHudPreview}
              title="Vista compacta tipo Overlay HUD (340px)"
              className="inline-flex items-center gap-1.5 rounded-xl border border-hud-border bg-obsidian px-2.5 py-1.5 text-xs font-semibold text-hextech-cyan transition hover:border-hextech-cyan/50"
            >
              <Layers className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Vista HUD</span>
            </button>
          )}

          {/* Compact Mode Toggle */}
          <button
            type="button"
            onClick={onToggleCompact}
            title={compact ? "Cambiar a vista completa" : "Modo compacto (2do monitor)"}
            className="inline-flex items-center gap-1.5 rounded-xl border border-hud-border bg-obsidian px-2.5 py-1.5 text-xs font-semibold text-slate-300 transition hover:border-hextech-gold/50 hover:text-hextech-goldLight"
          >
            {compact ? <Maximize2 className="h-3.5 w-3.5" /> : <Minimize2 className="h-3.5 w-3.5" />}
            <span className="hidden sm:inline">{compact ? "Expandir" : "Compacto"}</span>
          </button>

          {/* Optional Groq AI Settings */}
          {onOpenSettings && (
            <button
              type="button"
              onClick={onOpenSettings}
              title="Ajustes · Clave Groq IA opcional"
              className="inline-flex items-center gap-1 rounded-xl border border-hud-border bg-obsidian p-1.5 text-slate-300 transition hover:border-hextech-cyan/60 hover:text-hextech-cyan"
            >
              <Settings className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Row 2: Active Player Bar */}
      {player && (
        <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 border-t border-hud-border/80 pt-3.5">
          <div className="flex items-center gap-3">
            <div className="relative">
              <img
                src={player.champion_icon_url}
                alt={player.champion_name}
                className="h-12 w-12 rounded-xl border-2 border-hextech-gold/60 object-cover shadow-hextech"
              />
              <span className="absolute -bottom-1.5 -right-1.5 rounded-md border border-hextech-gold/50 bg-obsidian px-1.5 py-0.5 font-mono text-[10px] font-bold text-hextech-goldLight">
                {player.level}
              </span>
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-base font-bold text-white">{player.champion_name}</span>
                <span
                  className={`rounded-md border px-2 py-0.5 font-mono text-[10px] font-extrabold uppercase tracking-wider ${archMeta.badge}`}
                >
                  {archMeta.label}
                </span>
                {data?.is_support_role && (
                  <span className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-bold text-emerald-300">
                    Atlas Mundial
                  </span>
                )}
              </div>
              <div className="mt-0.5 flex items-center gap-2.5 text-xs text-slate-400">
                <span>{player.summoner_name}</span>
                <span className="text-slate-600">•</span>
                <span className="font-mono font-semibold text-slate-200">
                  {player.scores.kills}/{player.scores.deaths}/{player.scores.assists}
                </span>
                <span className="text-slate-600">•</span>
                <span className="font-mono text-slate-400">{player.scores.creep_score} CS</span>
                {data?.game_time > 0 && (
                  <>
                    <span className="text-slate-600">•</span>
                    <span className="inline-flex items-center gap-1 font-mono text-slate-300">
                      <Clock className="h-3 w-3 text-slate-400" />
                      {formatGameTime(data.game_time)}
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {!compact && player.inventory?.length > 0 && (
              <div className="flex items-center gap-1.5 rounded-xl border border-hud-border bg-obsidian/80 px-2.5 py-1.5">
                <span className="mr-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  Inventario
                </span>
                {player.inventory.map((item, idx) => (
                  <img
                    key={`${item.item_id}-${idx}`}
                    src={item.icon_url}
                    alt={item.name}
                    title={`${item.name} (${item.price}g)`}
                    className="h-7 w-7 rounded-md border border-slate-700 object-cover transition hover:scale-110 hover:border-hextech-gold"
                  />
                ))}
              </div>
            )}

            <div className="flex items-center gap-2.5 rounded-xl border border-hextech-gold/45 bg-gradient-to-r from-hextech-gold/15 via-hextech-gold/10 to-transparent px-4 py-2 shadow-hextech">
              <Coins className="h-5 w-5 text-hextech-gold" />
              <div className="leading-tight">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-hextech-gold/80">
                  Oro Disponible
                </div>
                <div className="font-mono text-lg font-extrabold tabular-nums text-hextech-goldLight">
                  {formatGold(player.current_gold)}{" "}
                  <span className="text-xs font-semibold text-hextech-gold">g</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
