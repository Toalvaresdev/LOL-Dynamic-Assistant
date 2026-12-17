import { isTauriRuntime } from "./tauriBridge";

const API_BASE =
  import.meta.env.VITE_API_URL || (isTauriRuntime() ? "http://127.0.0.1:8000" : "");

/**
 * Fetch unified Live or Simulated state (IDLE / CHAMP_SELECT_PICK / CHAMP_SELECT_LOCKED / IN_GAME).
 */
export async function fetchRecommendations({
  mode,
  mockPhase = "in_game",
  scenario = "jinx_vs_heal",
  gold = null,
  draftRole = "middle",
  draftChampion = "Ahri",
}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 4500);

  try {
    let url = `${API_BASE}/api/live-recommendations`;

    if (mode === "mock") {
      if (mockPhase === "lobby") {
        url = `${API_BASE}/api/mock-lobby`;
      } else if (
        mockPhase === "champ_ban" ||
        mockPhase === "champ_pick" ||
        mockPhase === "champ_locked"
      ) {
        const substate =
          mockPhase === "champ_locked"
            ? "locked"
            : mockPhase === "champ_ban"
              ? "ban"
              : "pick";
        const params = new URLSearchParams({
          substate,
          role: draftRole,
          champion: draftChampion,
        });
        url = `${API_BASE}/api/mock-champ-select?${params.toString()}`;
      } else {
        const params = new URLSearchParams({ scenario });
        if (gold !== null && gold !== undefined && !Number.isNaN(Number(gold))) {
          params.set("gold", String(Math.round(Number(gold))));
        }
        if (mockPhase === "min0") {
          params.set("game_time", "25");
          params.set("gold", "500");
        }
        url = `${API_BASE}/api/mock-recommendations?${params.toString()}`;
      }
    }

    const res = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return await res.json();
  } finally {
    clearTimeout(timeout);
  }
}

/**
 * Import recommended reactive rune page directly into the League Client via POST /api/apply-runes.
 */
export async function applyRunesToClient(runePage) {
  const res = await fetch(`${API_BASE}/api/apply-runes`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({
      page_name: runePage.page_name,
      primary_style_id: runePage.primary_tree_id,
      sub_style_id: runePage.sub_tree_id,
      selected_perk_ids: runePage.selected_perk_ids,
    }),
  });
  if (!res.ok) {
    return { ok: false, message: `Error HTTP ${res.status} al importar runas.` };
  }
  return await res.json();
}

/**
 * Fetch sorted list of all 173 champions for the Matchup & Build Explorer dropdowns.
 */
export async function fetchAllChampions() {
  const res = await fetch(`${API_BASE}/api/champions`, { headers: { Accept: "application/json" } });
  if (!res.ok) return [];
  return await res.json();
}

/**
 * Explore any champion's full build roadmap, situational items, reactive runes & matchup counters.
 */
export async function fetchChampionBuild({ champion, role = "middle", vs = "" }) {
  const params = new URLSearchParams({ champion, role });
  if (vs) params.set("vs", vs);
  const res = await fetch(`${API_BASE}/api/champion-build?${params.toString()}`, {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return await res.json();
}

/**
 * Read optional Groq AI settings status (never exposes full secret).
 */
export async function fetchAppSettings() {
  const res = await fetch(`${API_BASE}/api/settings`, {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

/**
 * Save or clear optional Groq API Key locally (hot-reloads AI Coach immediately).
 */
export async function saveAppSettings(groqApiKey) {
  const res = await fetch(`${API_BASE}/api/settings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ groq_api_key: groqApiKey || "" }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export function formatGameTime(seconds) {
  const safe = Math.max(0, Math.floor(seconds || 0));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function formatGold(value) {
  return Math.round(value || 0).toLocaleString("es-AR");
}

export const ARCHETYPE_DISPLAY = {
  AD_CARRY: {
    label: "AD CARRY",
    short: "AD CARRY",
    badge: "border-orange-400/50 bg-orange-500/15 text-orange-300",
  },
  AD_ASSASSIN: {
    label: "AD ASSASSIN",
    short: "ASSASSIN",
    badge: "border-rose-400/50 bg-rose-500/15 text-rose-300",
  },
  AD_BRUISER: {
    label: "AD BRUISER",
    short: "BRUISER",
    badge: "border-amber-400/50 bg-amber-500/15 text-amber-300",
  },
  AP_MAGE: {
    label: "AP MAGE",
    short: "AP MAGE",
    badge: "border-sky-400/50 bg-sky-500/15 text-sky-300",
  },
  AP_ASSASSIN: {
    label: "AP ASSASSIN",
    short: "AP ASSN",
    badge: "border-indigo-400/50 bg-indigo-500/15 text-indigo-300",
  },
  TANK: {
    label: "TANK",
    short: "TANK",
    badge: "border-yellow-400/50 bg-yellow-500/15 text-yellow-300",
  },
  ENCHANTER_SUPPORT: {
    label: "SUPPORT",
    short: "SUPPORT",
    badge: "border-emerald-400/50 bg-emerald-500/15 text-emerald-300",
  },
};
