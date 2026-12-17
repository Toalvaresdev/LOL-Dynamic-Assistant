import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Clock,
  Compass,
  Crosshair,
  Download,
  Flame,
  History,
  Layers,
  Sparkles,
  Star,
  Trophy,
} from "lucide-react";
import {
  applyRunesToClient,
  fetchAllChampions,
  fetchChampionBuild,
  formatGameTime,
} from "../api";
import BuildRoadmapCard from "./BuildRoadmapCard";
import ChampionSearchSelect from "./ChampionSearchSelect";
import MatchupGuideCard from "./MatchupGuideCard";

const ROLE_TABS = [
  { id: "top", label: "Top" },
  { id: "jungle", label: "Jungla" },
  { id: "middle", label: "Mid" },
  { id: "bottom", label: "ADC" },
  { id: "utility", label: "Supp" },
];

const TIER_STYLES = {
  S: "bg-hextech-gold text-obsidian",
  A: "bg-hextech-cyan/25 text-hextech-cyan border border-hextech-cyan/50",
  B: "bg-slate-800 text-slate-300",
};

export default function LobbyHub({ lobby, compact }) {
  const [activeTab, setActiveTab] = useState("overview"); // overview | explorer
  const [selectedRole, setSelectedRole] = useState("middle");

  // Interactive Build & Counter Explorer state (all 173 champions)
  const [allChamps, setAllChamps] = useState([]);
  const [expChamp, setExpChamp] = useState("Galio");
  const [expRole, setExpRole] = useState("middle");
  const [expVs, setExpVs] = useState("Malzahar");
  const [expData, setExpData] = useState(null);
  const [expLoading, setExpLoading] = useState(false);
  const [expError, setExpError] = useState("");
  const [expRuneIdx, setExpRuneIdx] = useState(0);
  const [runeMsg, setRuneMsg] = useState("");

  useEffect(() => {
    fetchAllChampions().then((list) => {
      if (Array.isArray(list) && list.length > 0) setAllChamps(list);
    });
  }, []);

  useEffect(() => {
    if (activeTab !== "explorer") return;
    let cancelled = false;
    setExpLoading(true);
    setExpError("");
    setExpRuneIdx(0);
    setRuneMsg("");
    fetchChampionBuild({ champion: expChamp, role: expRole, vs: expVs })
      .then((res) => {
        if (!cancelled) {
          if (res?.ok) {
            setExpData(res);
          } else {
            setExpError(res?.error || "No se pudo cargar la build del campeón.");
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setExpError(`Error al consultar build (${err?.message || "backend"}).`);
        }
      })
      .finally(() => {
        if (!cancelled) setExpLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeTab, expChamp, expRole, expVs]);

  const handleOpenInExplorer = (champId, role = selectedRole) => {
    setExpChamp(champId);
    setExpRole(role);
    setActiveTab("explorer");
  };

  const expRuneOptions =
    expData?.rune_options?.length > 0
      ? expData.rune_options
      : expData?.rune_page
        ? [expData.rune_page]
        : [];
  const expActiveRune = expRuneOptions[expRuneIdx] || expRuneOptions[0] || null;

  const handleImportExplorerRunes = async () => {
    if (!expActiveRune) return;
    const res = await applyRunesToClient(expActiveRune);
    setRuneMsg(res.message || (res.ok ? "Runas importadas." : "No se pudo importar."));
  };

  if (!lobby) return null;

  const ranked = lobby.ranked_solo;
  const rolePicks = lobby.role_suggestions?.[selectedRole] || [];
  const lastMatch = lobby.recent_matches?.[0];

  return (
    <section className="space-y-4">
      {/* Top Sub-Navigation Tabs: Overview vs Build & Counter Explorer */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-hud-border bg-hud-panel/90 px-3.5 py-2.5">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setActiveTab("overview")}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-extrabold transition ${
              activeTab === "overview"
                ? "bg-hextech-gold/20 text-hextech-goldLight"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <History className="h-3.5 w-3.5" />
            Resumen e Historial
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("explorer")}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-extrabold transition ${
              activeTab === "explorer"
                ? "bg-hextech-cyan/20 text-hextech-cyan"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Layers className="h-3.5 w-3.5" />
            Explorador de Builds y Counters
          </button>
        </div>

        <span className="text-[11px] text-slate-400">
          Haz clic en cualquier campeón para ver su Build Completa y Counters
        </span>
      </div>

      {/* TAB 2: INTERACTIVE BUILD & COUNTER EXPLORER (Blitz-style) */}
      {activeTab === "explorer" ? (
        <div className="space-y-4">
          {/* Champion + Role + VS Enemy Searchable Selectors */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-hextech-cyan/35 bg-hud-panel/95 p-3.5 shadow-lg">
            <div className="flex flex-wrap items-center gap-2.5">
              <label className="text-xs font-bold text-slate-400">Campeón:</label>
              <ChampionSearchSelect
                champions={allChamps}
                value={expChamp}
                onChange={setExpChamp}
                valueField="id"
                placeholder="Buscar campeón..."
                accent="gold"
              />

              <select
                value={expRole}
                onChange={(e) => setExpRole(e.target.value)}
                className="rounded-xl border border-hud-border bg-obsidian px-2.5 py-1.5 text-xs font-bold text-slate-200 outline-none focus:border-hextech-cyan"
              >
                {ROLE_TABS.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label}
                  </option>
                ))}
              </select>

              <span className="font-mono text-xs font-black text-rose-400">VS</span>

              <ChampionSearchSelect
                champions={allChamps}
                value={expVs}
                onChange={setExpVs}
                valueField="name"
                placeholder="Buscar rival..."
                allowEmpty
                emptyLabel="Sin rival específico"
                accent="rose"
              />
            </div>

            {expData?.rune_page && (
              <button
                type="button"
                onClick={handleImportExplorerRunes}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-400/50 bg-emerald-500/20 px-3 py-1.5 text-xs font-extrabold text-emerald-300 hover:bg-emerald-500/30"
              >
                <Download className="h-3.5 w-3.5" />
                Importar Runas al Cliente
              </button>
            )}
          </div>

          {runeMsg && (
            <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-2 text-xs font-semibold text-emerald-300">
              {runeMsg}
            </div>
          )}

          {expError && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs font-semibold text-rose-300">
              {expError}
            </div>
          )}

          {expLoading && !expData ? (
            <div className="rounded-2xl border border-hud-border bg-hud-panel p-8 text-center text-sm text-slate-400">
              Cargando build meta y counters del parche...
            </div>
          ) : expData ? (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              {/* Left Sidebar: Counters vs Rival */}
              <aside className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg lg:col-span-4">
                <div className="mb-3 flex items-center gap-2 border-b border-hud-border/80 pb-2">
                  <Crosshair className="h-4 w-4 text-rose-400" />
                  <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">
                    Counters de {expData.counter_target}
                  </h3>
                </div>
                <div className="space-y-1.5">
                  {expData.matchup_counters?.map((c) => (
                    <button
                      type="button"
                      key={c.champion_id}
                      onClick={() => setExpChamp(c.champion_id)}
                      className="flex w-full items-center justify-between gap-2 rounded-xl border border-hud-border/80 bg-obsidian/75 px-2.5 py-1.5 text-left transition hover:border-hextech-gold/50"
                    >
                      <div className="flex min-w-0 items-center gap-2">
                        <img
                          src={c.icon_url}
                          alt={c.champion_name}
                          className="h-8 w-8 shrink-0 rounded-lg border border-slate-700 object-cover"
                        />
                        <div className="min-w-0">
                          <div className="flex items-center gap-1">
                            <span className="truncate text-xs font-bold text-white">
                              {c.champion_name}
                            </span>
                            {c.is_favorite && (
                              <Star className="h-3 w-3 shrink-0 fill-hextech-gold text-hextech-gold" />
                            )}
                          </div>
                          <p className="truncate text-[10px] text-slate-400">{c.reason}</p>
                        </div>
                      </div>
                      <span
                        className={`shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-black ${
                          TIER_STYLES[c.tier] || TIER_STYLES.A
                        }`}
                      >
                        {c.tier}
                      </span>
                    </button>
                  ))}
                </div>
              </aside>

              {/* Right Column: 1v1 Matchup Guide + Full Build Roadmap + Situational + Skill Order 1-18 */}
              <div className="space-y-4 lg:col-span-8">
                {expData.matchup_guide && (
                  <MatchupGuideCard guide={expData.matchup_guide} compact={compact} />
                )}
                <BuildRoadmapCard roadmap={expData.build_roadmap} compact={compact} />

                {/* Selectable Playstyle Runes Preview */}
                {expActiveRune && (
                  <div className="space-y-3 rounded-2xl border border-hud-border bg-hud-panel/95 p-4">
                    {expRuneOptions.length > 1 && (
                      <div className="flex flex-wrap gap-2">
                        {expRuneOptions.map((opt, idx) => (
                          <button
                            key={`exp-rune-${opt.keystone.id}-${idx}`}
                            type="button"
                            onClick={() => setExpRuneIdx(idx)}
                            className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1 text-xs font-bold transition ${
                              idx === expRuneIdx
                                ? "border-hextech-gold bg-hextech-gold/15 text-hextech-goldLight"
                                : "border-hud-border bg-obsidian text-slate-300 hover:border-slate-600"
                            }`}
                          >
                            <img src={opt.keystone.icon_url} alt={opt.keystone.name} className="h-5 w-5" />
                            <span>{opt.keystone.name}</span>
                            <span className="text-[10px] font-normal text-slate-400">
                              ({opt.playstyle_label})
                            </span>
                          </button>
                        ))}
                      </div>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2.5">
                        <img
                          src={expActiveRune.keystone.icon_url}
                          alt={expActiveRune.keystone.name}
                          className="h-10 w-10 rounded-full border border-hextech-gold/70 bg-obsidian"
                        />
                        <div>
                          <div className="text-xs font-extrabold text-white">
                            {expActiveRune.keystone.name} ({expActiveRune.primary_tree_name} +{" "}
                            {expActiveRune.sub_tree_name})
                          </div>
                          <div className="text-[11px] text-hextech-cyan">
                            {expActiveRune.matchup_reason || expActiveRune.adaptation_note}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {expActiveRune.primary_runes.map((r) => (
                          <img
                            key={r.id}
                            src={r.icon_url}
                            alt={r.name}
                            title={r.name}
                            className="h-7 w-7 rounded-full border border-slate-700"
                          />
                        ))}
                        <span className="text-slate-600">|</span>
                        {expActiveRune.secondary_runes.map((r) => (
                          <img
                            key={r.id}
                            src={r.icon_url}
                            alt={r.name}
                            title={r.name}
                            className="h-7 w-7 rounded-full border border-slate-700"
                          />
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </div>
      ) : (
        /* TAB 1: OVERVIEW & MATCH HISTORY */
        <div className={`grid gap-4 ${compact ? "grid-cols-1" : "grid-cols-1 lg:grid-cols-12"}`}>
          {/* LEFT COLUMN: Profile + Ranked + Champion Pool + Meta Picks */}
          <div className={`space-y-4 ${compact ? "" : "lg:col-span-4"}`}>
            <div className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg">
              <div className="flex items-center gap-3">
                <div className="relative shrink-0">
                  <img
                    src={lobby.profile_icon_url}
                    alt={lobby.summoner_name}
                    className="h-14 w-14 rounded-2xl border-2 border-hextech-gold/70 object-cover shadow-hextech"
                  />
                  <span className="absolute -bottom-1.5 -right-1.5 rounded-md border border-hextech-gold/50 bg-obsidian px-1.5 py-0.5 font-mono text-[10px] font-bold text-hextech-goldLight">
                    {lobby.summoner_level}
                  </span>
                </div>
                <div className="min-w-0">
                  <h2 className="truncate text-base font-extrabold text-white">
                    {lobby.summoner_name || "Invocador"}
                  </h2>
                  <p className="text-[11px] font-semibold text-emerald-300">
                    Cliente de LoL conectado · En Lobby
                  </p>
                </div>
              </div>

              {ranked && (
                <div className="mt-4 rounded-xl border border-hud-border bg-obsidian/80 p-3">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                      <Trophy className="h-3.5 w-3.5 text-hextech-gold" />
                      {ranked.queue_label}
                    </span>
                    <span className="font-mono text-xs font-extrabold text-hextech-goldLight">
                      {ranked.lp} LP
                    </span>
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="text-lg font-extrabold text-white">
                      {ranked.tier === "UNRANKED"
                        ? "Sin Clasificar"
                        : `${ranked.tier} ${ranked.division}`.trim()}
                    </span>
                    <span className="font-mono text-xs text-slate-300">
                      {ranked.wins}W - {ranked.losses}L ({ranked.winrate}%)
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full ${
                        ranked.winrate >= 50 ? "bg-emerald-400" : "bg-sky-400"
                      }`}
                      style={{ width: `${Math.min(100, Math.max(5, ranked.winrate))}%` }}
                    />
                  </div>
                </div>
              )}
            </div>

            {lobby.champion_pool?.length > 0 && (
              <div className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg">
                <div className="mb-2.5 flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-slate-200">
                  <Flame className="h-4 w-4 text-orange-400" />
                  Tu Pool Favorito Reciente
                </div>
                <div className="space-y-2">
                  {lobby.champion_pool.map((c) => (
                    <button
                      type="button"
                      key={c.champion_id}
                      onClick={() => handleOpenInExplorer(c.champion_id, selectedRole)}
                      className="flex w-full items-center justify-between rounded-xl border border-hud-border/80 bg-obsidian/70 px-2.5 py-1.5 text-left transition hover:border-hextech-gold/50"
                    >
                      <div className="flex items-center gap-2">
                        <img
                          src={c.champion_icon_url}
                          alt={c.champion_name}
                          className="h-8 w-8 rounded-lg border border-slate-700 object-cover"
                        />
                        <div>
                          <div className="text-xs font-bold text-white">{c.champion_name}</div>
                          <div className="font-mono text-[10px] text-slate-400">
                            {c.games} {c.games === 1 ? "partida" : "partidas"} · {c.avg_kda} KDA
                          </div>
                        </div>
                      </div>
                      <span
                        className={`font-mono text-xs font-extrabold ${
                          c.winrate >= 55
                            ? "text-emerald-300"
                            : c.winrate >= 45
                              ? "text-slate-200"
                              : "text-rose-300"
                        }`}
                      >
                        {c.winrate}% WR
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg">
              <div className="mb-2.5 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-hextech-goldLight">
                  <Sparkles className="h-4 w-4 text-hextech-gold" />
                  Picks Meta por Línea
                </span>
              </div>

              <div className="mb-3 grid grid-cols-5 gap-1">
                {ROLE_TABS.map((rt) => (
                  <button
                    key={rt.id}
                    type="button"
                    onClick={() => setSelectedRole(rt.id)}
                    className={`rounded-lg py-1 text-[11px] font-bold transition ${
                      selectedRole === rt.id
                        ? "bg-hextech-gold/25 text-hextech-goldLight"
                        : "bg-obsidian text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {rt.label}
                  </button>
                ))}
              </div>

              <div className="grid grid-cols-2 gap-2">
                {rolePicks.map((pick) => (
                  <button
                    type="button"
                    key={pick.champion_id}
                    onClick={() => handleOpenInExplorer(pick.champion_id, selectedRole)}
                    className="flex items-center gap-2 rounded-xl border border-hud-border/80 bg-obsidian/75 p-2 text-left transition hover:border-hextech-gold/50"
                  >
                    <img
                      src={pick.icon_url}
                      alt={pick.champion_name}
                      className="h-9 w-9 shrink-0 rounded-lg border border-slate-700 object-cover"
                    />
                    <div className="min-w-0 leading-tight">
                      <div className="truncate text-xs font-bold text-white">
                        {pick.champion_name}
                      </div>
                      <div className="mt-0.5 truncate font-mono text-[9px] font-semibold text-hextech-cyan">
                        {pick.short_reason}
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* RIGHT COLUMN: AI Post-Game Diagnosis + Recent Match History */}
          <div className={`space-y-4 ${compact ? "" : "lg:col-span-8"}`}>
            {lastMatch && lobby.last_match_diagnosis && (
              <div className="rounded-2xl border border-hextech-cyan/40 bg-gradient-to-br from-hextech-cyan/[0.11] via-hud-panel to-hud-panel p-4 shadow-lg">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Bot className="h-4 w-4 text-hextech-cyan" />
                    <h3 className="text-xs font-extrabold uppercase tracking-wider text-hextech-cyan">
                      Análisis de tu Última Partida ({lastMatch.champion_name})
                    </h3>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase ${
                      lastMatch.win
                        ? "bg-emerald-500/20 text-emerald-300"
                        : "bg-rose-500/20 text-rose-300"
                    }`}
                  >
                    {lastMatch.win ? "Victoria" : "Derrota"} · {lastMatch.kills}/{lastMatch.deaths}/
                    {lastMatch.assists}
                  </span>
                </div>

                <p className="mt-2.5 text-sm leading-relaxed text-slate-100">
                  {lobby.last_match_diagnosis}
                </p>

                {lobby.last_match_focus && (
                  <div className="mt-2.5 flex items-center gap-2 rounded-xl border border-hextech-gold/35 bg-obsidian/70 px-3 py-2 text-xs text-hextech-goldLight">
                    <Compass className="h-3.5 w-3.5 shrink-0 text-hextech-gold" />
                    <span>
                      <strong>Próxima partida:</strong> {lobby.last_match_focus}
                    </span>
                  </div>
                )}
              </div>
            )}

            <div className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-hextech-gold" />
                  <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-200">
                    Historial Reciente y Diagnóstico
                  </h3>
                </div>
                <span className="text-[11px] text-slate-400">
                  Al entrar a Selección de Campeones cambia solo
                </span>
              </div>

              {lobby.recent_matches?.length > 0 ? (
                <div className="space-y-2.5">
                  {lobby.recent_matches.map((m) => (
                    <article
                      key={m.game_id}
                      className={`rounded-xl border border-hud-border/80 border-l-4 p-3 transition ${
                        m.win
                          ? "border-l-sky-400 bg-sky-500/[0.06]"
                          : "border-l-rose-500 bg-rose-500/[0.06]"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex items-center gap-3">
                          <img
                            src={m.champion_icon_url}
                            alt={m.champion_name}
                            className="h-11 w-11 rounded-xl border border-slate-700 object-cover"
                          />
                          <div>
                            <div className="flex items-center gap-2">
                              <span
                                className={`text-xs font-extrabold uppercase ${
                                  m.win ? "text-sky-300" : "text-rose-300"
                                }`}
                              >
                                {m.win ? "Victoria" : "Derrota"}
                              </span>
                              <span className="text-xs font-bold text-white">{m.champion_name}</span>
                              <span className="text-[11px] text-slate-400">· {m.queue_name}</span>
                              <span className="inline-flex items-center gap-1 font-mono text-[11px] text-slate-400">
                                <Clock className="h-3 w-3" />
                                {formatGameTime(m.duration_seconds)}
                              </span>
                            </div>

                            <div className="mt-1 flex flex-wrap items-center gap-3 font-mono text-xs">
                              <span className="font-extrabold text-white">
                                {m.kills}/{m.deaths}/{m.assists}
                                <span className="ml-1.5 text-[11px] font-semibold text-slate-400">
                                  ({m.kda_ratio} KDA)
                                </span>
                              </span>
                              <span className="text-slate-300">
                                {m.cs} CS <span className="text-slate-500">({m.cs_per_min}/m)</span>
                              </span>
                              <span className="text-hextech-gold">{m.gold_per_min} GPM</span>
                              <span className="text-slate-400">{m.vision_score} Visión</span>
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-1">
                          {m.items.map((it, idx) => (
                            <img
                              key={`${it.item_id}-${idx}`}
                              src={it.icon_url}
                              alt={it.name}
                              title={it.name}
                              className="h-7 w-7 rounded-md border border-slate-700 object-cover"
                            />
                          ))}
                        </div>
                      </div>

                      {(m.strengths?.length > 0 || m.issues?.length > 0) && (
                        <div className="mt-2.5 flex flex-wrap gap-1.5 border-t border-hud-border/60 pt-2">
                          {m.strengths?.map((st) => (
                            <span
                              key={st}
                              className="inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-bold text-emerald-300"
                            >
                              <CheckCircle2 className="h-3 w-3" />
                              {st}
                            </span>
                          ))}
                          {m.issues?.map((iss) => (
                            <span
                              key={iss}
                              className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[10px] font-bold text-amber-300"
                            >
                              <AlertTriangle className="h-3 w-3" />
                              {iss}
                            </span>
                          ))}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              ) : (
                <p className="py-6 text-center text-sm text-slate-400">
                  No se encontraron partidas recientes en el cliente todavía.
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
