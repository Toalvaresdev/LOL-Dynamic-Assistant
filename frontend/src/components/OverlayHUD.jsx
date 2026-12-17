import React, { useState } from "react";
import {
  Bell,
  BellOff,
  Bot,
  Check,
  CheckCircle2,
  Coins,
  Copy,
  Download,
  FlaskConical,
  Ghost,
  Globe,
  LayoutDashboard,
  Lock,
  Radio,
  Unlock,
  X,
  AlertCircle,
} from "lucide-react";
import { ARCHETYPE_DISPLAY, applyRunesToClient, formatGameTime, formatGold } from "../api";
import {
  buildChatSpellCallout,
  formatSpellCountdown,
  makeSpellTimerKey,
  sortEnemiesByLane,
} from "../utils/liveTrackers";

const HUD_THREATS = [
  { key: "ad_threat", label: "AD", bar: "bg-orange-400" },
  { key: "ap_threat", label: "AP", bar: "bg-sky-400" },
  { key: "healing_threat", label: "HEAL", bar: "bg-emerald-400" },
  { key: "tank_threat", label: "TANK", bar: "bg-yellow-400" },
];

const MOCK_PHASES = [
  { id: "champ_ban", label: "Ban" },
  { id: "champ_pick", label: "Pick" },
  { id: "champ_locked", label: "Runas" },
  { id: "in_game", label: "Partida" },
];

const MOCK_SCENARIOS = [
  { id: "jinx_vs_heal", label: "Jinx AD" },
  { id: "kaisa_ap_hybrid", label: "Kai'Sa AP" },
  { id: "lulu_support", label: "Lulu Supp" },
  { id: "ahri_vs_tanks", label: "Ahri AP" },
  { id: "darius_vs_ap_cc", label: "Darius" },
];

export default function OverlayHUD({
  data,
  mode,
  onModeChange,
  mockPhase,
  onMockPhaseChange,
  scenario,
  onScenarioChange,
  mockGold,
  onGoldChange,
  clickThrough,
  onToggleClickThrough,
  backendError,
  isTauri,
  onExitHudPreview,
  onOpenWebDashboard,
  onExitApp,
  spellTimers = {},
  nowMs = Date.now(),
  onToggleSpell,
  onAdjustSpell,
  soundEnabled = true,
  onToggleSound,
}) {
  const [runeFeedback, setRuneFeedback] = useState(null);
  const [hudRuneIdx, setHudRuneIdx] = useState(0);
  const [copiedHudSpells, setCopiedHudSpells] = useState(false);

  const phase = data?.phase || "IDLE";
  const player = data?.active_player;
  const threat = data?.threat_profile;
  const recs = data?.recommendations || [];
  const draft = data?.draft;
  const tacticalTip = data?.tactical_tip;
  const starterPlan = data?.starter_plan || draft?.starter_plan;

  const hudRuneOptions =
    draft?.rune_options?.length > 0
      ? draft.rune_options
      : draft?.rune_page
        ? [draft.rune_page]
        : [];
  const activeHudRune = hudRuneOptions[hudRuneIdx] || hudRuneOptions[0] || null;

  const archetypeKey = data?.detected_archetype || player?.champion_archetype || "AD_CARRY";
  const archMeta = ARCHETYPE_DISPLAY[archetypeKey] || {
    label: archetypeKey,
    short: archetypeKey,
    badge: "border-slate-600 bg-slate-800/80 text-slate-200",
  };

  const handleImportRunes = async () => {
    if (!activeHudRune) return;
    setRuneFeedback({ ok: null, msg: "Importando..." });
    try {
      const res = await applyRunesToClient(activeHudRune);
      setRuneFeedback({ ok: res.ok, msg: res.ok ? "Runas aplicadas" : res.message });
    } catch {
      setRuneFeedback({ ok: false, msg: "Error de conexión" });
    }
  };

  const isWaitingCollapsed = mode === "live" && (backendError || phase === "IDLE");

  // 1. Minimal discrete waiting pill (IDLE in Live Mode)
  if (isWaitingCollapsed) {
    return (
      <div className="p-1.5">
        <div
          data-tauri-drag-region
          className={`flex items-center justify-between gap-2 rounded-full border px-3 py-2 shadow-2xl backdrop-blur-md transition ${
            clickThrough
              ? "border-hextech-cyan/40 bg-slate-950/60"
              : "border-slate-700/60 bg-slate-950/80"
          }`}
        >
          <div data-tauri-drag-region className="flex min-w-0 items-center gap-2">
            <span
              className={`h-2 w-2 shrink-0 rounded-full ${
                backendError ? "bg-rose-400" : "animate-pulse bg-amber-400"
              }`}
            />
            <span
              data-tauri-drag-region
              className="truncate text-[11px] font-semibold text-slate-200"
            >
              {backendError
                ? "LoL Assistant: Backend offline..."
                : "LoL Assistant: Esperando partida..."}
            </span>
          </div>

          <div className="flex shrink-0 items-center gap-1">
            {!clickThrough && (
              <button
                type="button"
                onClick={() => onModeChange("mock")}
                title="Abrir Modo Simulación"
                className="inline-flex items-center gap-1 rounded-full border border-hextech-cyan/40 bg-hextech-cyan/15 px-2 py-0.5 text-[10px] font-bold text-hextech-cyan hover:bg-hextech-cyan/25"
              >
                <FlaskConical className="h-3 w-3" />
                Sim
              </button>
            )}
            <button
              type="button"
              onClick={onToggleClickThrough}
              title="Alternar Click-Through (Alt+B)"
              className={`inline-flex items-center gap-1 rounded-full border px-1.5 py-0.5 font-mono text-[9px] font-bold ${
                clickThrough
                  ? "border-hextech-cyan/50 bg-hextech-cyan/20 text-hextech-cyan"
                  : "border-slate-700 bg-slate-900/80 text-slate-300"
              }`}
            >
              {clickThrough ? <Lock className="h-2.5 w-2.5" /> : <Unlock className="h-2.5 w-2.5" />}
              Alt+B
            </button>
            {!isTauri && onExitHudPreview && (
              <button
                type="button"
                onClick={onExitHudPreview}
                title="Volver al Dashboard Web"
                className="rounded-full border border-slate-700 bg-slate-900/80 p-1 text-slate-300 hover:text-white"
              >
                <LayoutDashboard className="h-3 w-3" />
              </button>
            )}
            {isTauri && !clickThrough && onOpenWebDashboard && (
              <button
                type="button"
                onClick={onOpenWebDashboard}
                title="Abrir Dashboard Web completo y Ajustes"
                className="rounded-full border border-slate-700 bg-slate-900/80 p-1 text-hextech-cyan hover:border-hextech-cyan/60 hover:text-white"
              >
                <Globe className="h-3 w-3" />
              </button>
            )}
            {isTauri && !clickThrough && onExitApp && (
              <button
                type="button"
                onClick={onExitApp}
                title="Cerrar LoL Dynamic Build Assistant"
                className="rounded-full border border-slate-700 bg-slate-900/80 p-1 text-slate-400 hover:border-rose-500/60 hover:text-rose-300"
              >
                <X className="h-3 w-3" />
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="p-1.5">
      <div
        className={`flex flex-col gap-2 rounded-xl border p-2.5 shadow-2xl backdrop-blur-md transition ${
          clickThrough
            ? "border-hextech-cyan/40 bg-slate-950/65"
            : "border-slate-700/60 bg-slate-950/75"
        }`}
      >
        {/* Top Draggable Bar */}
        <div
          data-tauri-drag-region
          className="flex cursor-move items-center justify-between gap-2 border-b border-slate-800/80 pb-2"
        >
          <div data-tauri-drag-region className="flex min-w-0 items-center gap-2">
            {phase === "IN_GAME" && player?.champion_icon_url ? (
              <>
                <img
                  src={player.champion_icon_url}
                  alt={player.champion_name}
                  className="h-7 w-7 shrink-0 rounded-lg border border-hextech-gold/60 object-cover"
                />
                <span
                  className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-extrabold ${archMeta.badge}`}
                >
                  {archMeta.short}
                </span>
              </>
            ) : phase === "CHAMP_SELECT_LOCKED" && draft?.session?.my_champion_icon_url ? (
              <>
                <img
                  src={draft.session.my_champion_icon_url}
                  alt={draft.session.my_champion_name}
                  className="h-7 w-7 shrink-0 rounded-lg border border-hextech-gold/60 object-cover"
                />
                <span className="truncate font-mono text-[10px] font-extrabold text-hextech-goldLight">
                  {draft.session.my_champion_name} · PRE-GAME
                </span>
              </>
            ) : (
              <span className="rounded border border-hextech-gold/40 bg-hextech-gold/15 px-2 py-0.5 font-mono text-[10px] font-extrabold text-hextech-goldLight">
                DRAFT · {(draft?.session?.assigned_position || "MID").toUpperCase()}
              </span>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-1.5">
            {phase === "IN_GAME" && player && (
              <div
                data-tauri-drag-region
                className="flex items-center gap-1 rounded-lg border border-hextech-gold/40 bg-hextech-gold/10 px-2 py-0.5"
              >
                <Coins className="h-3.5 w-3.5 text-hextech-gold" />
                <span className="font-mono text-xs font-extrabold tabular-nums text-hextech-goldLight">
                  {formatGold(player.current_gold)}
                </span>
              </div>
            )}

            <button
              type="button"
              onClick={onToggleClickThrough}
              title="Alternar Click-Through (Alt+B)"
              className={`inline-flex items-center gap-1 rounded-lg border px-1.5 py-1 font-mono text-[9px] font-bold ${
                clickThrough
                  ? "border-hextech-cyan/60 bg-hextech-cyan/20 text-hextech-cyan"
                  : "border-slate-700 bg-slate-900/90 text-slate-300 hover:border-hextech-gold/60"
              }`}
            >
              {clickThrough ? <Lock className="h-3 w-3" /> : <Unlock className="h-3 w-3" />}
              Alt+B
            </button>

            {!isTauri && onExitHudPreview && (
              <button
                type="button"
                onClick={onExitHudPreview}
                title="Volver al Dashboard Web"
                className="rounded-lg border border-slate-700 bg-slate-900/90 p-1 text-slate-300 hover:text-white"
              >
                <LayoutDashboard className="h-3 w-3" />
              </button>
            )}
            {isTauri && !clickThrough && onOpenWebDashboard && (
              <button
                type="button"
                onClick={onOpenWebDashboard}
                title="Abrir Dashboard Web completo y Ajustes (puerto 8000)"
                className="rounded-lg border border-slate-700 bg-slate-900/90 p-1 text-hextech-cyan hover:border-hextech-cyan/60 hover:text-white"
              >
                <Globe className="h-3 w-3" />
              </button>
            )}
            {isTauri && !clickThrough && onExitApp && (
              <button
                type="button"
                onClick={onExitApp}
                title="Cerrar aplicación"
                className="rounded-lg border border-slate-700 bg-slate-900/90 p-1 text-slate-400 hover:border-rose-500/60 hover:text-rose-300"
              >
                <X className="h-3 w-3" />
              </button>
            )}
          </div>
        </div>

        {/* PHASE: CHAMP_SELECT_BAN */}
        {phase === "CHAMP_SELECT_BAN" && draft && (
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-[10px] font-extrabold uppercase text-rose-300">
              <span>Top 3 Bans Recomendados</span>
              {draft.session?.my_pick_intent_name && (
                <span className="rounded bg-rose-500/20 px-1.5 py-0.5 text-[9px]">
                  vs {draft.session.my_pick_intent_name}
                </span>
              )}
            </div>
            {draft.ban_recommendations?.map((ban) => (
              <div
                key={`hud-ban-${ban.champion_id}`}
                className="flex items-center gap-2.5 rounded-lg border border-rose-500/40 bg-rose-500/[0.09] px-2 py-1.5"
              >
                <div className="relative shrink-0">
                  <img
                    src={ban.icon_url}
                    alt={ban.champion_name}
                    className="h-9 w-9 rounded-md border border-rose-400/70 object-cover"
                  />
                  <span className="absolute -left-1 -top-1 rounded bg-rose-500 px-1 font-mono text-[8px] font-black text-white">
                    B{ban.rank}
                  </span>
                </div>
                <div className="min-w-0 flex-1 leading-tight">
                  <div className="truncate text-xs font-extrabold text-white">
                    {ban.champion_name}
                  </div>
                  <p className="mt-0.5 truncate text-[10px] text-rose-100/85" title={ban.reason}>
                    {ban.reason}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* PHASE: CHAMP_SELECT_PICK */}
        {phase === "CHAMP_SELECT_PICK" && draft && (
          <div className="space-y-1.5">
            <div className="flex flex-wrap gap-1">
              {draft.team_needs?.map((need) => (
                <span
                  key={need}
                  className="rounded bg-hextech-cyan/15 px-1.5 py-0.5 text-[9px] font-bold text-hextech-cyan"
                >
                  {need}
                </span>
              ))}
            </div>
            {draft.pick_recommendations?.map((pick) => (
              <div
                key={pick.champion_id}
                className={`flex items-center gap-2.5 rounded-lg border px-2 py-1.5 ${
                  pick.rank === 1
                    ? "border-hextech-gold/45 bg-hextech-gold/[0.09]"
                    : "border-slate-800/90 bg-slate-900/70"
                }`}
              >
                <div className="relative shrink-0">
                  <img
                    src={pick.icon_url}
                    alt={pick.champion_name}
                    className="h-9 w-9 rounded-md border border-hextech-gold/60 object-cover"
                  />
                  <span className="absolute -left-1 -top-1 rounded bg-hextech-gold px-1 font-mono text-[8px] font-black text-slate-950">
                    {pick.rank}
                  </span>
                </div>
                <div className="min-w-0 flex-1 leading-tight">
                  <div className="flex items-center justify-between gap-1">
                    <span className="truncate text-xs font-extrabold text-white">
                      {pick.champion_name}
                    </span>
                    <span className="font-mono text-[9px] font-bold text-hextech-cyan">
                      {pick.short_reason}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-[10px] text-slate-300" title={pick.reason}>
                    {pick.reason}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* PHASE: CHAMP_SELECT_LOCKED */}
        {phase === "CHAMP_SELECT_LOCKED" && activeHudRune && (
          <div className="space-y-2">
            {/* Runes Strip */}
            <div className="rounded-lg border border-slate-800 bg-slate-900/75 p-2">
              {hudRuneOptions.length > 1 && (
                <div className="mb-1.5 flex items-center gap-1">
                  {hudRuneOptions.map((opt, idx) => (
                    <button
                      key={`hud-opt-${opt.keystone.id}-${idx}`}
                      type="button"
                      onClick={() => {
                        setHudRuneIdx(idx);
                        setRuneFeedback(null);
                      }}
                      className={`flex flex-1 items-center justify-center gap-1 rounded border px-1 py-0.5 text-[9px] font-bold transition ${
                        idx === hudRuneIdx
                          ? "border-hextech-gold bg-hextech-gold/20 text-hextech-goldLight"
                          : "border-slate-700 bg-slate-950/70 text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      <img src={opt.keystone.icon_url} alt={opt.keystone.name} className="h-3.5 w-3.5" />
                      <span className="truncate">{opt.playstyle_label.split(" /")[0]}</span>
                    </button>
                  ))}
                </div>
              )}

              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <img
                    src={activeHudRune.keystone.icon_url}
                    alt={activeHudRune.keystone.name}
                    className="h-8 w-8 rounded-full border border-hextech-gold/70 bg-slate-950"
                  />
                  <div className="leading-tight">
                    <div className="text-[11px] font-extrabold text-white">
                      {activeHudRune.keystone.name}
                    </div>
                    <div className="text-[9px] text-hextech-cyan">
                      {activeHudRune.primary_tree_name} + {activeHudRune.sub_tree_name}
                    </div>
                  </div>
                </div>

                {/* Summoner Spells mini icons */}
                <div className="flex items-center gap-1">
                  {draft.summoner_spells?.map((sp) => (
                    <img
                      key={sp.id}
                      src={sp.icon_url}
                      alt={sp.name}
                      title={sp.name}
                      className="h-6 w-6 rounded border border-slate-700"
                    />
                  ))}
                </div>
              </div>

              {/* Minor runes + shards icons row */}
              <div className="mt-2 flex items-center justify-between gap-1 border-t border-slate-800/80 pt-1.5">
                <div className="flex items-center gap-1">
                  {activeHudRune.primary_runes.map((r) => (
                    <img
                      key={r.id}
                      src={r.icon_url}
                      alt={r.name}
                      title={r.name}
                      className="h-5 w-5 rounded-full border border-slate-700"
                    />
                  ))}
                  <span className="mx-0.5 text-slate-600">|</span>
                  {activeHudRune.secondary_runes.map((r) => (
                    <img
                      key={r.id}
                      src={r.icon_url}
                      alt={r.name}
                      title={r.name}
                      className="h-5 w-5 rounded-full border border-slate-700"
                    />
                  ))}
                </div>
                <div className="flex items-center gap-1">
                  {activeHudRune.shards.map((sh, i) => (
                    <img
                      key={`${sh.id}-${i}`}
                      src={sh.icon_url}
                      alt={sh.name}
                      title={sh.name}
                      className="h-4 w-4 rounded-full bg-slate-950"
                    />
                  ))}
                </div>
              </div>

              <button
                type="button"
                onClick={handleImportRunes}
                className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-lg border border-emerald-400/50 bg-emerald-500/20 py-1.5 text-[11px] font-extrabold text-emerald-300 transition hover:bg-emerald-500/30"
              >
                <Download className="h-3.5 w-3.5" />
                Importar Runas al Cliente
              </button>

              {runeFeedback && (
                <div
                  className={`mt-1.5 flex items-center gap-1 text-[10px] font-semibold ${
                    runeFeedback.ok === true
                      ? "text-emerald-300"
                      : runeFeedback.ok === false
                        ? "text-amber-300"
                        : "text-slate-300"
                  }`}
                >
                  {runeFeedback.ok === true ? (
                    <CheckCircle2 className="h-3 w-3 shrink-0" />
                  ) : (
                    <AlertCircle className="h-3 w-3 shrink-0" />
                  )}
                  <span className="truncate">{runeFeedback.msg}</span>
                </div>
              )}
            </div>

            {/* Compact Starter (Min 0:00) + Big Lv.1 Skill Key */}
            {starterPlan && (
              <div className="flex items-center justify-between gap-2 rounded-lg border border-hextech-gold/35 bg-slate-900/75 px-2.5 py-2">
                <div className="min-w-0">
                  <div className="text-[9px] font-extrabold uppercase tracking-wider text-hextech-gold">
                    Arranque Min 0:00 ({starterPlan.total_cost}g)
                  </div>
                  <div className="mt-1 flex items-center gap-1.5">
                    {starterPlan.items.map((it, idx) => (
                      <div key={`${it.item_id}-${idx}`} className="relative">
                        <img
                          src={it.icon_url}
                          alt={it.name}
                          title={it.name}
                          className="h-8 w-8 rounded border border-slate-600"
                        />
                        {it.count > 1 && (
                          <span className="absolute -bottom-1 -right-1 rounded bg-slate-950 px-1 font-mono text-[8px] font-bold text-white">
                            x{it.count}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* Big Lv.1 Skill Badge */}
                <div className="flex items-center gap-2 rounded-lg border border-hextech-cyan/40 bg-hextech-cyan/10 px-2 py-1.5">
                  <div className="text-right leading-tight">
                    <div className="text-[8px] font-bold uppercase text-hextech-cyan">Nivel 1</div>
                    <div className="max-w-[76px] truncate text-[10px] font-bold text-white">
                      {starterPlan.level_one_skill.spell_name}
                    </div>
                  </div>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-hextech-cyan font-mono text-base font-black text-slate-950 shadow">
                    {starterPlan.level_one_skill.key}
                  </div>
                </div>
              </div>
            )}

            {/* Compact 1v1 Matchup Tip in Locked Champ Select */}
            {draft.matchup_guide && (
              <div className="rounded-lg border border-hextech-cyan/35 bg-hextech-cyan/[0.08] px-2 py-1.5 text-[9px] leading-snug text-slate-200">
                <div className="flex items-center justify-between gap-1 font-bold text-hextech-cyan">
                  <span>
                    1v1 vs {draft.matchup_guide.opponent_champion} ({draft.matchup_guide.difficulty})
                  </span>
                  {draft.matchup_guide.win_rate != null && (
                    <span className="font-mono text-emerald-300">
                      {draft.matchup_guide.win_rate.toFixed(1)}% WR
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-slate-200">{draft.matchup_guide.key_ability_tip || draft.matchup_guide.lane_plan}</p>
              </div>
            )}
          </div>
        )}

        {/* PHASE: IN_GAME */}
        {phase === "IN_GAME" && (
          <>
            {/* First 90s Starter Reminder */}
            {data?.show_starter_phase && starterPlan && (
              <div className="flex items-center justify-between gap-2 rounded-lg border border-hextech-cyan/40 bg-hextech-cyan/10 px-2 py-1.5">
                <div className="flex items-center gap-1.5">
                  {starterPlan.items.map((it, i) => (
                    <img
                      key={`${it.item_id}-${i}`}
                      src={it.icon_url}
                      alt={it.name}
                      title={it.name}
                      className="h-7 w-7 rounded border border-hextech-cyan/50"
                    />
                  ))}
                  <span className="text-[10px] font-bold text-white">Salida 500g</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="text-[9px] font-bold uppercase text-hextech-cyan">Lv.1</span>
                  <span className="flex h-6 w-6 items-center justify-center rounded bg-hextech-cyan font-mono text-xs font-black text-slate-950">
                    {starterPlan.level_one_skill.key}
                  </span>
                </div>
              </div>
            )}

            {/* Compact Objective Timers + Alerts + Gold Diff + Next Skill Strip */}
            {data?.live_telemetry && (
              <div className="space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-1 rounded-lg border border-slate-800/80 bg-slate-900/70 px-2 py-1 font-mono text-[9px]">
                  <div className="flex items-center gap-1">
                    {data.live_telemetry.objectives?.slice(0, 3).map((obj) => (
                      <span
                        key={obj.key}
                        className={`rounded px-1 py-0.5 font-extrabold ${
                          obj.status === "SOON"
                            ? "animate-pulse bg-rose-500/25 text-rose-200"
                            : obj.status === "UP"
                              ? "bg-amber-500/20 text-amber-200"
                              : "text-slate-300"
                        }`}
                      >
                        {obj.key === "DRAGON"
                          ? "DRK"
                          : obj.key === "BARON"
                            ? "BAR"
                            : obj.key === "GRUBS"
                              ? "LRV"
                              : "HER"}{" "}
                        {obj.status === "UP" ? "VIVO" : formatGameTime(obj.seconds_until_spawn)}
                      </span>
                    ))}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`font-extrabold ${
                        data.live_telemetry.item_gold_diff >= 0 ? "text-emerald-300" : "text-rose-300"
                      }`}
                    >
                      {data.live_telemetry.item_gold_diff >= 0 ? "+" : ""}
                      {formatGold(data.live_telemetry.item_gold_diff)}g
                    </span>
                    {data.live_telemetry.next_skill_key && (
                      <span className="rounded bg-hextech-cyan px-1 py-0.5 font-black text-slate-950">
                        {data.live_telemetry.next_skill_key}
                      </span>
                    )}
                    {!clickThrough && onToggleSound && (
                      <button
                        type="button"
                        onClick={onToggleSound}
                        title={soundEnabled ? "Alertas sonoras activas" : "Silenciado"}
                        className={`rounded p-0.5 ${
                          soundEnabled ? "text-emerald-300" : "text-slate-500"
                        }`}
                      >
                        {soundEnabled ? <Bell className="h-3 w-3" /> : <BellOff className="h-3 w-3" />}
                      </button>
                    )}
                  </div>
                </div>

                {data.live_telemetry.objective_alert && (
                  <div className="flex items-center gap-1.5 rounded-lg border border-rose-400/50 bg-rose-500/15 px-2 py-1 text-[9px] font-bold text-amber-100">
                    <Bell className="h-3 w-3 shrink-0 text-rose-300" />
                    <span className="truncate">{data.live_telemetry.objective_alert}</span>
                  </div>
                )}
              </div>
            )}

            {/* Compact Enemy Summoner Spell Tracker (1-click when unlocked; visible live in Ghost Mode) */}
            {data?.enemies?.some((e) => e.summoner_spells?.length > 0) && (() => {
              const ordered = sortEnemiesByLane(data.enemies);
              const activeCallout = buildChatSpellCallout(ordered, spellTimers, nowMs, data.game_time || 0);
              return (
                <div className="space-y-1 rounded-lg border border-slate-800/80 bg-slate-900/65 px-2 py-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[8px] font-bold uppercase tracking-wider text-slate-400">
                      Hechizos Enemigos {!clickThrough ? "(Clic = CD)" : ""}
                    </span>
                    {activeCallout && !clickThrough && (
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            await navigator.clipboard.writeText(activeCallout);
                            setCopiedHudSpells(true);
                            setTimeout(() => setCopiedHudSpells(false), 1500);
                          } catch {}
                        }}
                        className="inline-flex items-center gap-0.5 rounded bg-hextech-cyan/15 px-1.5 py-0.5 text-[8px] font-bold text-hextech-cyan hover:bg-hextech-cyan/25"
                      >
                        {copiedHudSpells ? <Check className="h-2.5 w-2.5" /> : <Copy className="h-2.5 w-2.5" />}
                        {copiedHudSpells ? "Copiado" : "Chat"}
                      </button>
                    )}
                  </div>
                  <div className="grid grid-cols-5 gap-1">
                    {ordered.map((enemy) => (
                      <div
                        key={enemy.champion_id || enemy.champion_name}
                        className="flex flex-col items-center gap-1 rounded bg-slate-950/75 p-1"
                      >
                        <img
                          src={enemy.champion_icon_url}
                          alt={enemy.champion_name}
                          title={enemy.champion_name}
                          className="h-5 w-5 rounded border border-slate-700 object-cover"
                        />
                        <div className="flex items-center gap-0.5">
                          {(enemy.summoner_spells || []).map((sp, idx) => {
                            const tKey = makeSpellTimerKey(enemy, sp, idx);
                            const entry = spellTimers[tKey];
                            const remSec = entry ? Math.max(0, Math.ceil((entry.expiresAtMs - nowMs) / 1000)) : 0;
                            const isOnCd = remSec > 0;
                            return (
                              <button
                                key={tKey}
                                type="button"
                                onClick={() => onToggleSpell && onToggleSpell(enemy, sp, idx)}
                                title={
                                  isOnCd
                                    ? `${enemy.champion_name} ${sp.name}: ${formatSpellCountdown(remSec)} (Clic: reiniciar)`
                                    : `${enemy.champion_name} ${sp.name} (${sp.effective_cooldown}s)`
                                }
                                className={`relative h-5 w-5 overflow-hidden rounded border ${
                                  isOnCd ? "border-rose-400" : "border-emerald-500/40"
                                }`}
                              >
                                <img
                                  src={sp.icon_url}
                                  alt={sp.name}
                                  className={`h-full w-full object-cover ${isOnCd ? "opacity-25 grayscale" : ""}`}
                                />
                                {isOnCd && (
                                  <span className="absolute inset-0 flex items-center justify-center font-mono text-[7px] font-black text-rose-200">
                                    {remSec >= 60 ? `${Math.ceil(remSec / 60)}m` : remSec}
                                  </span>
                                )}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })()}

            {/* Compact Mid/Late Match Balance Strip */}
            {data?.match_analysis && (
              <div className="flex items-center justify-between gap-1.5 rounded-lg border border-slate-800/80 bg-slate-900/65 px-2 py-1 text-[9px]">
                <span className="font-mono font-extrabold text-hextech-goldLight">
                  {data.match_analysis.game_stage === "LATE_GAME"
                    ? "LATE"
                    : data.match_analysis.game_stage === "MID_GAME"
                      ? "MID"
                      : "EARLY"}{" "}
                  · {data.match_analysis.team_state}
                </span>
                {data.match_analysis.strong_against?.length > 0 && (
                  <span className="truncate text-emerald-300">
                    Fuerte vs {data.match_analysis.strong_against.map((s) => s.champion_name).join("/")}
                  </span>
                )}
              </div>
            )}

            {/* Mini Threat Bars */}
            {threat && (
              <div className="grid grid-cols-4 gap-1.5 rounded-lg border border-slate-800/80 bg-slate-900/60 px-2 py-1.5">
                {HUD_THREATS.map((t) => {
                  const val = Number(threat[t.key] ?? 0);
                  const pct = Math.min(100, Math.max(4, val * 10));
                  return (
                    <div key={t.key} className="space-y-1">
                      <div className="flex items-center justify-between font-mono text-[9px] font-bold">
                        <span className="text-slate-400">{t.label}</span>
                        <span className={val >= 7.0 ? "text-rose-300" : "text-slate-200"}>
                          {val.toFixed(1)}
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-950/90">
                        <div
                          className={`h-full rounded-full transition-all duration-300 ${t.bar}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Top 3 Recommended Items + Groq Tactical Tip under #1 */}
            <div className="space-y-1.5">
              {recs.map((rec) => (
                <div key={`${rec.item_id}-${rec.rank}`} className="space-y-1">
                  <div
                    className={`flex items-center gap-2.5 rounded-lg border px-2 py-1.5 ${
                      rec.can_buy_now
                        ? "border-emerald-500/45 bg-emerald-500/[0.11]"
                        : "border-slate-800/90 bg-slate-900/70"
                    }`}
                  >
                    <div className="relative shrink-0">
                      <img
                        src={rec.icon_url}
                        alt={rec.name}
                        className={`h-9 w-9 rounded-md border object-cover ${
                          rec.can_buy_now ? "border-emerald-400" : "border-slate-600"
                        }`}
                      />
                      <span
                        className={`absolute -left-1 -top-1 rounded px-1 font-mono text-[8px] font-extrabold ${
                          rec.rank === 1
                            ? "bg-hextech-gold text-slate-950"
                            : "bg-slate-800 text-slate-300"
                        }`}
                      >
                        {rec.rank}
                      </span>
                    </div>

                    <div className="min-w-0 flex-1 leading-tight">
                      <div className="flex items-center gap-1">
                        <span className="truncate text-xs font-bold text-white" title={rec.name}>
                          {rec.name}
                        </span>
                        {rec.is_component && (
                          <span className="shrink-0 rounded bg-hextech-cyan/15 px-1 py-0.5 font-mono text-[8px] font-bold text-hextech-cyan">
                            T2
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 truncate text-[10px] font-medium text-slate-300" title={rec.reason}>
                        {rec.short_reason || rec.reason}
                      </p>
                    </div>

                    <div className="shrink-0 text-right font-mono leading-tight">
                      {rec.can_buy_now ? (
                        <>
                          <div className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-extrabold text-emerald-300">
                            YA
                          </div>
                          <div className="mt-0.5 text-[10px] font-bold text-emerald-200">
                            {formatGold(rec.effective_cost)}g
                          </div>
                        </>
                      ) : (
                        <>
                          <div className="text-[9px] font-semibold uppercase text-slate-400">Falta</div>
                          <div className="text-[11px] font-extrabold text-hextech-gold">
                            {formatGold(rec.gold_needed)}g
                          </div>
                        </>
                      )}
                    </div>
                  </div>

                  {/* Subtle Tactical Tip badge directly under Item #1 (only if distinct from reason) */}
                  {rec.rank === 1 && tacticalTip && tacticalTip.trim() !== rec.reason.trim() && (
                    <div className="flex items-start gap-1.5 rounded-lg border border-hextech-cyan/30 bg-hextech-cyan/[0.08] px-2 py-1 text-[10px] leading-snug text-hextech-goldLight">
                      <Bot className="mt-0.5 h-3 w-3 shrink-0 text-hextech-cyan" />
                      <span className="italic">{tacticalTip}</span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        )}

        {/* Compact Mock Controls (only in Simulation + Interactive) */}
        {mode === "mock" && !clickThrough && (
          <div className="space-y-1.5 rounded-lg border border-hextech-cyan/25 bg-hextech-cyan/[0.06] px-2 py-1.5">
            <div className="grid grid-cols-4 gap-1">
              {MOCK_PHASES.map((mp) => (
                <button
                  key={mp.id}
                  type="button"
                  onClick={() => onMockPhaseChange(mp.id)}
                  className={`rounded py-0.5 text-[9px] font-bold transition ${
                    mockPhase === mp.id
                      ? "bg-hextech-cyan/25 text-hextech-cyan"
                      : "bg-slate-950/70 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {mp.label}
                </button>
              ))}
            </div>

            {mockPhase === "in_game" && (
              <div className="flex items-center justify-between gap-1">
                <select
                  value={scenario}
                  onChange={(e) => onScenarioChange(e.target.value)}
                  className="max-w-[110px] rounded border border-slate-700 bg-slate-950 px-1 py-0.5 text-[10px] font-semibold text-slate-200 outline-none"
                >
                  {MOCK_SCENARIOS.map((sc) => (
                    <option key={sc.id} value={sc.id}>
                      {sc.label}
                    </option>
                  ))}
                </select>
                <div className="flex items-center gap-1">
                  {[800, 1350, 3200].map((g) => (
                    <button
                      key={g}
                      type="button"
                      onClick={() => onGoldChange(g)}
                      className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-bold ${
                        mockGold === g
                          ? "bg-hextech-gold/25 text-hextech-goldLight"
                          : "bg-slate-900 text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      {g}g
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Footer Strip */}
        <div className="flex items-center justify-between border-t border-slate-800/80 pt-1 text-[9px] text-slate-400">
          {clickThrough ? (
            <span className="inline-flex items-center gap-1 font-semibold text-hextech-cyan">
              <Ghost className="h-3 w-3" />
              Fantasma · F8 o Alt+B para desbloquear
            </span>
          ) : (
            <>
              <button
                type="button"
                onClick={() => onModeChange(mode === "live" ? "mock" : "live")}
                className="inline-flex items-center gap-1 rounded border border-slate-700/80 bg-slate-900/80 px-1.5 py-0.5 font-semibold text-slate-300 hover:text-white"
              >
                {mode === "live" ? (
                  <>
                    <Radio className="h-2.5 w-2.5 text-emerald-400" />
                    En Vivo
                  </>
                ) : (
                  <>
                    <FlaskConical className="h-2.5 w-2.5 text-hextech-cyan" />
                    Simulación
                  </>
                )}
              </button>
              <span className="font-mono text-slate-500">F8 / Alt+B Fantasma · Alt+H</span>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
