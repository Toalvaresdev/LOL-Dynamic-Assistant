import React from "react";
import { Bell, BellOff, Coins, Eye, Flame, Scale, TrendingUp } from "lucide-react";
import { formatGameTime, formatGold } from "../api";

export default function LiveTelemetryBar({
  telemetry,
  level,
  compact,
  soundEnabled,
  onToggleSound,
}) {
  if (!telemetry) return null;

  const goldPositive = telemetry.item_gold_diff >= 0;
  const csPositive = telemetry.cs_diff >= 0;
  const hasDragons = (telemetry.ally_dragons || 0) > 0 || (telemetry.enemy_dragons || 0) > 0;

  return (
    <section className="space-y-2.5 rounded-2xl border border-hud-border bg-hud-panel/90 p-3.5 shadow-lg">
      {/* Prominent Objective Alert Banner when an objective is spawning <= 60s or UP */}
      {telemetry.objective_alert && (
        <div className="flex items-center justify-between gap-2 rounded-xl border border-rose-400/50 bg-gradient-to-r from-rose-500/20 via-amber-500/15 to-transparent px-3 py-2 text-xs">
          <div className="flex items-center gap-2 font-bold text-amber-100">
            <Bell className="h-4 w-4 shrink-0 animate-bounce text-rose-300" />
            <span>{telemetry.objective_alert}</span>
          </div>
          {onToggleSound && (
            <button
              type="button"
              onClick={onToggleSound}
              title={soundEnabled ? "Silenciar alertas sonoras" : "Activar alertas sonoras"}
              className={`inline-flex shrink-0 items-center gap-1 rounded-lg border px-2 py-0.5 text-[10px] font-bold transition ${
                soundEnabled
                  ? "border-emerald-400/50 bg-emerald-500/15 text-emerald-300"
                  : "border-slate-700 bg-slate-900/80 text-slate-400 hover:text-slate-200"
              }`}
            >
              {soundEnabled ? <Bell className="h-3 w-3" /> : <BellOff className="h-3 w-3" />}
              {soundEnabled ? "Sonido ON" : "Silencio"}
            </button>
          )}
        </div>
      )}

      {/* Row 1: Objective Timers + Team Item Value Difference + Live CS/min + Next Skill */}
      <div className={`grid gap-3 ${compact ? "grid-cols-1" : "grid-cols-1 md:grid-cols-12"}`}>
        {/* Objective Timers (Dragon / Grubs / Herald / Baron) */}
        <div className={`flex flex-wrap items-center gap-2 ${compact ? "" : "md:col-span-5"}`}>
          {telemetry.objectives?.map((obj) => {
            const isSoon = obj.status === "SOON";
            const isUp = obj.status === "UP";
            return (
              <div
                key={obj.key}
                title={obj.alert_message || obj.name}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-bold ${
                  isSoon
                    ? "animate-pulse border-rose-400/70 bg-rose-500/20 text-rose-200"
                    : isUp
                      ? "border-amber-400/60 bg-amber-500/15 text-amber-200"
                      : "border-hud-border bg-obsidian/80 text-slate-300"
                }`}
              >
                <Flame
                  className={`h-3.5 w-3.5 ${
                    obj.key === "BARON"
                      ? "text-fuchsia-400"
                      : obj.key === "HERALD" || obj.key === "GRUBS"
                        ? "text-purple-400"
                        : "text-orange-400"
                  }`}
                />
                <span>{obj.name}</span>
                <span className="font-mono font-extrabold">
                  {isUp ? "VIVO" : formatGameTime(obj.seconds_until_spawn)}
                </span>
              </div>
            );
          })}

          {hasDragons && (
            <span className="rounded-lg border border-orange-500/30 bg-orange-500/10 px-2 py-1 font-mono text-[10px] font-bold text-orange-200">
              DRK {telemetry.ally_dragons}-{telemetry.enemy_dragons}
            </span>
          )}

          {!telemetry.objective_alert && onToggleSound && (
            <button
              type="button"
              onClick={onToggleSound}
              title={soundEnabled ? "Alertas sonoras activas" : "Alertas sonoras silenciadas"}
              className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[10px] font-bold transition ${
                soundEnabled
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-hud-border bg-obsidian/80 text-slate-500 hover:text-slate-300"
              }`}
            >
              {soundEnabled ? <Bell className="h-3 w-3" /> : <BellOff className="h-3 w-3" />}
            </button>
          )}
        </div>

        {/* Item Value Difference (Blitz-style) */}
        <div
          className={`flex items-center justify-between gap-2 rounded-xl border border-hud-border bg-obsidian/80 px-3 py-1.5 ${
            compact ? "" : "md:col-span-4"
          }`}
        >
          <div className="flex items-center gap-1.5 text-[11px] font-bold text-slate-400">
            <Scale className="h-3.5 w-3.5 text-hextech-gold" />
            <span>Oro en Ítems</span>
          </div>
          <div className="flex items-center gap-2 font-mono text-xs">
            <span className="text-sky-300">{formatGold(telemetry.ally_item_gold)}</span>
            <span className="text-slate-600">vs</span>
            <span className="text-rose-300">{formatGold(telemetry.enemy_item_gold)}</span>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-extrabold ${
                goldPositive
                  ? "bg-emerald-500/20 text-emerald-300"
                  : "bg-rose-500/20 text-rose-300"
              }`}
            >
              {goldPositive ? "+" : ""}
              {formatGold(telemetry.item_gold_diff)}g
            </span>
          </div>
        </div>

        {/* CS/min Benchmark + Next Skill to Level */}
        <div
          className={`flex items-center justify-between gap-2 ${
            compact ? "" : "md:col-span-3"
          }`}
        >
          {telemetry.cs_per_min > 0 && (
            <div className="flex items-center gap-1.5 rounded-xl border border-hud-border bg-obsidian/80 px-2.5 py-1.5 font-mono text-xs">
              <TrendingUp
                className={`h-3.5 w-3.5 ${csPositive ? "text-emerald-400" : "text-amber-400"}`}
              />
              <span className="font-bold text-white">{telemetry.cs_per_min}</span>
              <span className="text-[10px] text-slate-400">CS/m</span>
              <span
                className={`text-[10px] font-extrabold ${
                  csPositive ? "text-emerald-300" : "text-amber-300"
                }`}
              >
                ({csPositive ? "+" : ""}
                {telemetry.cs_diff})
              </span>
            </div>
          )}

          {telemetry.next_skill_key && (
            <div
              title={`Nivel ${level}: ${telemetry.next_skill_name}`}
              className="flex items-center gap-1.5 rounded-xl border border-hextech-cyan/40 bg-hextech-cyan/10 px-2.5 py-1.5"
            >
              <span className="text-[10px] font-bold text-hextech-cyan">Niv.{level}</span>
              <span className="flex h-5 w-5 items-center justify-center rounded bg-hextech-cyan font-mono text-xs font-black text-slate-950">
                {telemetry.next_skill_key}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Row 2: Ward Guidance & Lv.9 Trinket Reminder */}
      {(telemetry.ward_tip || telemetry.trinket_reminder) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-hud-border/70 pt-2 text-[11px]">
          {telemetry.ward_tip && (
            <div className="flex items-center gap-1.5 text-slate-300">
              <Eye className="h-3.5 w-3.5 shrink-0 text-hextech-gold" />
              <span>{telemetry.ward_tip}</span>
            </div>
          )}
          {telemetry.trinket_reminder && (
            <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/50 bg-amber-500/15 px-2.5 py-0.5 font-bold text-amber-200">
              <Coins className="h-3 w-3" />
              {telemetry.trinket_reminder}
            </span>
          )}
        </div>
      )}
    </section>
  );
}
