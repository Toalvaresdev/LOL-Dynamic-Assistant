"""Optional Groq AI Tactical Coach with auto model discovery, smart caching & safe fallback."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from backend.models import (
    ActivePlayerData,
    EnemyPlayerData,
    MatchAnalysis,
    MatchupGuide,
    RecentMatchSummary,
    RecommendedItem,
)
from backend.paths import get_effective_groq_api_key, mask_secret, save_user_config

try:
    from groq import AsyncGroq
except ImportError:  # pragma: no cover - safe fallback if groq is not installed
    AsyncGroq = None  # type: ignore[assignment]

logger = logging.getLogger("lol_assistant.tactical_coach")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env")

# Prefer fast non-reasoning models first; reasoning models (gpt-oss / qwen3) are supported with extra tokens.
PREFERRED_GROQ_MODELS = [
    "llama-3.1-8b-instant",
    "llama-3.3-70b-versatile",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-16e-instruct",
    "gemma2-9b-it",
    "llama3-8b-8192",
    "openai/gpt-oss-20b",
    "qwen/qwen3-32b",
]
_EXCLUDED_MODEL_SUBSTRINGS = ("whisper", "tts", "guard", "embed", "moderation", "playai", "orpheus", "compound")
_REASONING_MODEL_HINTS = ("gpt-oss", "qwen3", "deepseek-r1")

GROQ_TIMEOUT_SECONDS = 3.5
MAX_CACHE_ENTRIES = 128

SYSTEM_PROMPT = (
    "Eres un coach Challenger de League of Legends. "
    "Responde ÚNICAMENTE en español, en una sola frase táctica y directa de MÁXIMO 20 palabras, "
    "sin saludos, sin comillas ni listas. "
    "Combina el ítem #1 recomendado con el momento de la partida (Mid/Late Game), contra quién estamos fuertes y a quién vigilar. "
    "Ejemplo: Mid-game parejo: arma Verdugo ya contra Aatrox/Soraka y castiga a Cho'Gath sin regalar racha a Sylas."
)


def _clean_tip(raw_text: str, fallback: str) -> str:
    text = (raw_text or "").strip()
    if "</think>" in text:
        text = text.split("</think>", 1)[-1].strip()
    text = text.strip('"').strip("'").replace("\n", " ")
    text = " ".join(text.split())
    if not text:
        return fallback
    words = text.split(" ")
    if len(words) > 22:
        text = " ".join(words[:20]).rstrip(",;:") + "."
    return text


class TacticalCoach:
    """Generates short AI tactical tips via Groq with automatic model discovery & rate-limit cache."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        resolved_key = api_key if api_key is not None else get_effective_groq_api_key()
        self.api_key = (resolved_key or "").strip()
        self.model = (model or os.getenv("GROQ_MODEL") or PREFERRED_GROQ_MODELS[0]).strip()
        self._model_resolved = False
        self._cache: dict[str, str] = {}
        self._postgame_cache: dict[int, tuple[str, str]] = {}
        self._matchup_cache: dict[tuple[str, str, str], MatchupGuide] = {}
        self._inflight_locks: dict[str, asyncio.Lock] = {}
        self._resolve_lock = asyncio.Lock()
        self._client: Any = None
        self._init_client()

    def _init_client(self) -> None:
        self._client = None
        self._model_resolved = False
        if self.api_key and AsyncGroq is not None:
            try:
                self._client = AsyncGroq(api_key=self.api_key, timeout=GROQ_TIMEOUT_SECONDS)
                logger.info("Groq TacticalCoach enabled (initial model=%s).", self.model)
            except Exception as exc:
                logger.warning("Could not initialize AsyncGroq client: %s", exc)
                self._client = None
        else:
            logger.info("Groq TacticalCoach running in deterministic fallback mode (no API key).")

    async def reconfigure(self, api_key: str) -> dict[str, Any]:
        """Persist optional Groq API key locally and hot-reload the Groq client without restarting."""
        cleaned = (api_key or "").strip()
        save_user_config({"groq_api_key": cleaned})
        self.api_key = cleaned
        self.model = (os.getenv("GROQ_MODEL") or PREFERRED_GROQ_MODELS[0]).strip()
        self._cache.clear()
        self._postgame_cache.clear()
        self._matchup_cache.clear()
        self._init_client()

        if self._client is not None:
            await self.resolve_available_model(force=True)
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        return {
            "groq_enabled": self._client is not None,
            "has_groq_key": bool(self.api_key),
            "masked_key": mask_secret(self.api_key),
            "active_model": self.model if self._client is not None else "",
        }

    @property
    def is_enabled(self) -> bool:
        return self._client is not None

    @staticmethod
    def _is_reasoning_model(model_id: str) -> bool:
        low = model_id.lower()
        return any(hint in low for hint in _REASONING_MODEL_HINTS)

    async def resolve_available_model(self, force: bool = False) -> str | None:
        """Query Groq /models once to pick the fastest active chat model available to this API key."""
        if not self._client:
            return None
        if self._model_resolved and not force:
            return self.model

        async with self._resolve_lock:
            if self._model_resolved and not force:
                return self.model
            try:
                models_resp = await asyncio.wait_for(self._client.models.list(), timeout=3.0)
                available_ids = [
                    str(m.id)
                    for m in getattr(models_resp, "data", []) or []
                    if getattr(m, "id", None)
                ]
                chat_ids = [
                    mid
                    for mid in available_ids
                    if not any(bad in mid.lower() for bad in _EXCLUDED_MODEL_SUBSTRINGS)
                ]
                if not chat_ids:
                    logger.warning("No chat models returned by Groq API; disabling Groq tips.")
                    self._client = None
                    return None

                if self.model in chat_ids and not force:
                    self._model_resolved = True
                    return self.model

                for preferred in PREFERRED_GROQ_MODELS:
                    if preferred in chat_ids:
                        if preferred != self.model:
                            logger.info("Switched Groq model from '%s' to available '%s'.", self.model, preferred)
                        self.model = preferred
                        self._model_resolved = True
                        return self.model

                self.model = chat_ids[0]
                self._model_resolved = True
                logger.info("Auto-selected available Groq chat model: '%s'.", self.model)
                return self.model
            except Exception as exc:
                logger.warning("Could not list Groq models (%s); keeping '%s'.", exc, self.model)
                self._model_resolved = True
                return self.model

    @staticmethod
    def build_state_hash(
        my_champion: str,
        top_item: RecommendedItem,
        top_enemy_champion: str,
        game_time: float,
    ) -> str:
        """Cache signature: top_1_item_id + can_buy_now + top_enemy_champion + (game_minute // 2)."""
        game_minute = int(max(0.0, game_time) // 60)
        bucket_2min = game_minute // 2
        raw_key = f"{my_champion}|{top_item.item_id}|{top_item.can_buy_now}|{top_enemy_champion}|{bucket_2min}"
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:20]

    async def get_tactical_tip(
        self,
        active_player: ActivePlayerData | None,
        enemies: list[EnemyPlayerData],
        recommendations: list[RecommendedItem],
        game_time: float,
        match_analysis: MatchAnalysis | None = None,
    ) -> str | None:
        """Return cached or freshly generated 15-word tactical tip, falling back safely on error."""
        if not active_player or not recommendations:
            return None

        top_item = recommendations[0]
        fallback_tip = top_item.reason

        if not self._client:
            return fallback_tip

        top_enemies = sorted(enemies, key=lambda e: e.threat_score, reverse=True)[:2]
        top_enemy_name = top_enemies[0].champion_name if top_enemies else "enemigo"

        state_hash = self.build_state_hash(
            my_champion=active_player.champion_name,
            top_item=top_item,
            top_enemy_champion=top_enemy_name,
            game_time=game_time,
        )

        cached = self._cache.get(state_hash)
        if cached is not None:
            return cached

        lock = self._inflight_locks.setdefault(state_hash, asyncio.Lock())
        async with lock:
            if state_hash in self._cache:
                return self._cache[state_hash]

            if not self._model_resolved:
                await self.resolve_available_model()
                if not self._client:
                    self._store_cache(state_hash, fallback_tip)
                    return fallback_tip

            payload = {
                "mi_campeon": active_player.champion_name,
                "arquetipo": active_player.champion_archetype,
                "kda_propio": f"{active_player.scores.kills}/{active_player.scores.deaths}/{active_player.scores.assists}",
                "oro_actual": int(active_player.current_gold),
                "minuto": int(max(0.0, game_time) // 60),
                "item_recomendado_1": {
                    "nombre": top_item.name,
                    "costo_efectivo": top_item.effective_cost,
                    "comprable_ahora": top_item.can_buy_now,
                    "oro_faltante": top_item.gold_needed,
                    "contramedidas": top_item.counters,
                },
                "contexto_global": (
                    {
                        "fase": match_analysis.game_stage,
                        "estado_equipo": match_analysis.team_state,
                        "marcador_kills": f"{match_analysis.ally_kills}-{match_analysis.enemy_kills}",
                        "fuertes_contra": [s.champion_name for s in match_analysis.strong_against],
                        "peligros_principales": [f"{d.champion_name} ({d.kda})" for d in match_analysis.danger_from],
                        "aliado_fuerte": match_analysis.strongest_ally,
                    }
                    if match_analysis
                    else None
                ),
                "enemigos_peligrosos": [
                    {
                        "campeon": e.champion_name,
                        "kda": f"{e.scores.kills}/{e.scores.deaths}/{e.scores.assists}",
                        "items_clave": [it.name for it in e.items[:3]],
                    }
                    for e in top_enemies
                ],
            }

            tip = await self._call_groq_with_retry(payload, fallback_tip)
            self._store_cache(state_hash, tip)
            self._inflight_locks.pop(state_hash, None)
            return tip

    async def _create_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens_normal: int,
        max_tokens_reasoning: int,
        timeout: float,
    ) -> Any:
        """Call Groq chat.completions.create safely across old and new `groq` SDK versions."""
        is_reasoning = self._is_reasoning_model(self.model)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "messages": messages,
        }
        if is_reasoning:
            # Reasoning models (e.g. openai/gpt-oss-20b) need headroom for hidden thought tokens.
            # Pass reasoning_effort via extra_body so older `groq` SDK versions don't raise TypeError.
            kwargs["max_completion_tokens"] = max_tokens_reasoning
            kwargs["extra_body"] = {"reasoning_effort": "low"}
        else:
            kwargs["max_tokens"] = max_tokens_normal

        try:
            return await asyncio.wait_for(
                self._client.chat.completions.create(**kwargs),
                timeout=timeout,
            )
        except TypeError:
            # Fallback for very old SDK versions that don't accept max_completion_tokens
            kwargs.pop("max_completion_tokens", None)
            kwargs["max_tokens"] = max_tokens_reasoning if is_reasoning else max_tokens_normal
            return await asyncio.wait_for(
                self._client.chat.completions.create(**kwargs),
                timeout=timeout,
            )
        except Exception as exc:
            # If the specific model rejects reasoning_effort via API 400, retry once without extra_body
            if "extra_body" in kwargs and "reasoning_effort" in str(exc).lower():
                kwargs.pop("extra_body", None)
                return await asyncio.wait_for(
                    self._client.chat.completions.create(**kwargs),
                    timeout=timeout,
                )
            raise

    async def _call_groq_with_retry(self, payload: dict[str, Any], fallback_tip: str) -> str:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]
        for attempt in range(2):
            try:
                completion = await self._create_completion(
                    messages=messages,
                    temperature=0.35,
                    max_tokens_normal=60,
                    max_tokens_reasoning=220,
                    timeout=GROQ_TIMEOUT_SECONDS,
                )
                content = completion.choices[0].message.content if completion.choices else ""
                cleaned = _clean_tip(content or "", fallback="")
                if cleaned:
                    logger.info("Groq tactical tip OK (%s): %s", self.model, cleaned)
                    return cleaned
                logger.warning("Groq model '%s' returned empty content; using deterministic fallback.", self.model)
                return fallback_tip
            except asyncio.TimeoutError:
                logger.warning("Groq tactical tip timed out (>%.1fs); using deterministic fallback.", GROQ_TIMEOUT_SECONDS)
                return fallback_tip
            except Exception as exc:
                err_str = str(exc)
                if attempt == 0 and ("model_not_found" in err_str or "404" in err_str):
                    logger.warning("Groq model '%s' unavailable; auto-discovering active model...", self.model)
                    next_model = await self.resolve_available_model(force=True)
                    if next_model and self._client:
                        continue
                logger.warning("Groq tactical tip failed (%s); using deterministic fallback.", exc)
                return fallback_tip
        return fallback_tip

    def _store_cache(self, key: str, value: str) -> None:
        if len(self._cache) >= MAX_CACHE_ENTRIES:
            oldest_key = next(iter(self._cache))
            self._cache.pop(oldest_key, None)
        self._cache[key] = value


    async def analyze_last_match(self, match: RecentMatchSummary | None) -> tuple[str, str]:
        """Generate a cached post-game coaching diagnosis (what failed + focus for next match)."""
        if match is None:
            return "", ""

        cached = self._postgame_cache.get(match.game_id)
        if cached is not None:
            return cached

        # Clean deterministic fallback built from real match metrics
        result_word = "Victoria" if match.win else "Derrota"
        if match.issues:
            det_diag = (
                f"{result_word} con {match.champion_name} ({match.kills}/{match.deaths}/{match.assists}, "
                f"{match.cs_per_min} CS/m): punto a corregir -> {', '.join(match.issues[:2])}."
            )
            det_focus = f"Próxima partida: enfócate en corregir '{match.issues[0]}'."
        else:
            det_diag = (
                f"{result_word} sólida con {match.champion_name} ({match.kills}/{match.deaths}/{match.assists}, "
                f"{match.cs_per_min} CS/m, {match.gold_per_min} GPM)."
            )
            det_focus = "Mantén este ritmo de farmeo y convierte tu ventaja temprana en objetivos."

        if not self._client:
            self._postgame_cache[match.game_id] = (det_diag, det_focus)
            return det_diag, det_focus

        if not self._model_resolved:
            await self.resolve_available_model()
            if not self._client:
                self._postgame_cache[match.game_id] = (det_diag, det_focus)
                return det_diag, det_focus

        postgame_prompt = (
            "Eres un coach Challenger de League of Legends analizando la última partida del jugador. "
            "Responde ÚNICAMENTE en español y en JSON válido con exactamente dos claves: "
            '{"diagnostico": "máx 24 palabras explicando qué hizo bien y qué falló", '
            '"foco": "máx 14 palabras con el ajuste concreto para la próxima partida"}. '
            "Sin markdown ni texto extra."
        )
        summary_payload = {
            "resultado": result_word,
            "campeon": match.champion_name,
            "cola": match.queue_name,
            "duracion_min": round(match.duration_seconds / 60.0, 1),
            "kda": f"{match.kills}/{match.deaths}/{match.assists}",
            "cs_por_min": match.cs_per_min,
            "oro_por_min": match.gold_per_min,
            "vision": match.vision_score,
            "items": [i.name for i in match.items],
            "fortalezas_detectadas": match.strengths,
            "fallos_detectados": match.issues,
        }

        try:
            completion = await self._create_completion(
                messages=[
                    {"role": "system", "content": postgame_prompt},
                    {"role": "user", "content": json.dumps(summary_payload, ensure_ascii=False)},
                ],
                temperature=0.3,
                max_tokens_normal=120,
                max_tokens_reasoning=280,
                timeout=4.5,
            )
            raw = (completion.choices[0].message.content if completion.choices else "") or ""
            if "</think>" in raw:
                raw = raw.split("</think>", 1)[-1].strip()
            start = raw.find("{")
            end = raw.rfind("}")
            if start != -1 and end != -1 and end > start:
                parsed = json.loads(raw[start : end + 1])
                diag = str(parsed.get("diagnostico") or det_diag).strip()
                focus = str(parsed.get("foco") or det_focus).strip()
                logger.info("Groq post-game diagnosis OK (%s) for match %s.", self.model, match.game_id)
                self._postgame_cache[match.game_id] = (diag, focus)
                return diag, focus
        except Exception as exc:
            logger.warning("Post-game Groq analysis fallback used (%s).", exc)

        self._postgame_cache[match.game_id] = (det_diag, det_focus)
        return det_diag, det_focus

    async def get_matchup_guide(
        self,
        my_champion: str,
        my_champion_icon_url: str,
        opponent_champion: str,
        opponent_icon_url: str,
        role: str,
        my_archetype: str,
        opponent_tags: list[str] | None = None,
        matchup_adjustments: list[str] | None = None,
        win_rate: float | None = None,
        matches_count: int | None = None,
    ) -> MatchupGuide:
        """Generate a cached 1v1 laning & build guide (e.g. Ahri vs Sylas) using Groq AI + tactical fallback."""
        cache_key = (my_champion.lower(), opponent_champion.lower(), (role or "middle").lower())
        cached = self._matchup_cache.get(cache_key)
        if cached is not None:
            # Refresh WR/matches if newly discovered without re-calling Groq
            if win_rate is not None and cached.win_rate is None:
                cached = cached.model_copy(update={"win_rate": win_rate, "matches_count": matches_count})
                self._matchup_cache[cache_key] = cached
            return cached

        opp_low = opponent_champion.lower().replace(" ", "").replace("'", "")
        opp_tags_set = set(opponent_tags or [])
        adjustments = matchup_adjustments or []

        # High-quality deterministic fallback tailored to champion traits & matchup adjustments
        is_healer = opp_low in {
            "sylas", "aatrox", "vladimir", "warwick", "briar", "swain", "irelia", "fiora", "mundo", "drmundo"
        }
        is_assassin = "Assassin" in opp_tags_set or opp_low in {
            "zed", "talon", "fizz", "leblanc", "katarina", "akali", "qiyana", "naafiri", "ekko", "yasuo", "yone"
        }
        is_tank = "Tank" in opp_tags_set

        if is_healer:
            det_plan = f"Haz trades cortos contra {opponent_champion} y evita peleas extendidas donde se cure."
            det_ability = f"Guarda tu habilidad de CC/escape para cortar el engage directo de {opponent_champion}."
            det_spike = f"Respeta el nivel 3 y el nivel 6 de {opponent_champion}; su all-in con curación voltea duelos."
        elif is_assassin:
            det_plan = f"Castiga con rango niveles 1-2 y controla la oleada cerca de tu torre antes de nivel 3."
            det_ability = f"No gastes tu CC/movilidad para farmear; guárdalo para cuando {opponent_champion} salte."
            det_spike = f"Cuidado extremo al nivel 6 y cuando {opponent_champion} complete su 1er ítem de burst."
        elif is_tank:
            det_plan = f"Aplica presión constante en early, prioriza farmeo perfecto y rota antes que {opponent_champion}."
            det_ability = f"Esquiva el CC principal de {opponent_champion} antes de comprometer tu combo completo."
            det_spike = f"Al nivel 6 {opponent_champion} habilita ganks fáciles para su jungla; mantén visión en río."
        else:
            det_plan = f"Busca prioridad de oleada en niveles 1-3 y castiga cuando {opponent_champion} gaste habilidades en súbditos."
            det_ability = f"Juega alrededor de los enfriamientos clave de {opponent_champion} antes de tradear fuerte."
            det_spike = f"Vigila el nivel 6 y el primer ítem completo de {opponent_champion} en escaramuzas de río."

        det_item = (
            adjustments[0]
            if adjustments
            else f"Completa tu 1er ítem núcleo y adapta tus botas/defensa según el daño de {opponent_champion}."
        )
        difficulty: str = "PAREJO"
        if win_rate is not None:
            if win_rate >= 52.0:
                difficulty = "FAVORABLE"
            elif win_rate <= 48.0:
                difficulty = "DIFÍCIL"

        fallback_guide = MatchupGuide(
            my_champion=my_champion,
            my_champion_icon_url=my_champion_icon_url,
            opponent_champion=opponent_champion,
            opponent_icon_url=opponent_icon_url,
            role=(role or "middle").lower(),
            difficulty=difficulty,  # type: ignore[arg-type]
            win_rate=win_rate,
            matches_count=matches_count,
            lane_plan=det_plan,
            key_ability_tip=det_ability,
            item_timing_tip=det_item,
            power_spike_warning=det_spike,
            source="tactical_engine",
        )

        if not self._client:
            self._matchup_cache[cache_key] = fallback_guide
            return fallback_guide

        if not self._model_resolved:
            await self.resolve_available_model()
            if not self._client:
                self._matchup_cache[cache_key] = fallback_guide
                return fallback_guide

        prompt = (
            "Eres un coach Challenger de League of Legends explicando un enfrentamiento 1v1 en línea. "
            "Responde ÚNICAMENTE en español y en JSON válido con exactamente 5 claves: "
            '{"dificultad": "FAVORABLE" | "PAREJO" | "DIFÍCIL", '
            '"plan_linea": "máx 18 palabras sobre cómo jugar niveles 1-5 y tradear", '
            '"habilidad_clave": "máx 18 palabras sobre qué habilidad guardar o esquivar en este 1v1 exacto", '
            '"ajuste_compra": "máx 18 palabras sobre qué ítem/componente temprano conviene contra este rival", '
            '"pico_peligro": "máx 16 palabras sobre el nivel o poder peligroso del rival a respetar"}. '
            "Sé ultra específico para ambos campeones. Sin markdown ni texto extra."
        )
        user_payload = {
            "mi_campeon": my_champion,
            "mi_arquetipo": my_archetype,
            "rival_linea": opponent_champion,
            "rol": role,
            "etiquetas_rival": list(opp_tags_set),
            "ajustes_motor": adjustments[:2],
        }

        try:
            completion = await self._create_completion(
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                ],
                temperature=0.3,
                max_tokens_normal=200,
                max_tokens_reasoning=420,
                timeout=4.5,
            )
            raw = (completion.choices[0].message.content if completion.choices else "") or ""
            if "</think>" in raw:
                raw = raw.split("</think>", 1)[-1].strip()
            start = raw.find("{")
            end = raw.rfind("}")
            if start != -1 and end != -1 and end > start:
                parsed = json.loads(raw[start : end + 1])
                raw_diff = str(parsed.get("dificultad", difficulty)).upper().strip()
                if raw_diff not in {"FAVORABLE", "PAREJO", "DIFÍCIL"}:
                    raw_diff = difficulty
                guide = MatchupGuide(
                    my_champion=my_champion,
                    my_champion_icon_url=my_champion_icon_url,
                    opponent_champion=opponent_champion,
                    opponent_icon_url=opponent_icon_url,
                    role=(role or "middle").lower(),
                    difficulty=raw_diff,  # type: ignore[arg-type]
                    win_rate=win_rate,
                    matches_count=matches_count,
                    lane_plan=str(parsed.get("plan_linea") or det_plan).strip(),
                    key_ability_tip=str(parsed.get("habilidad_clave") or det_ability).strip(),
                    item_timing_tip=str(parsed.get("ajuste_compra") or det_item).strip(),
                    power_spike_warning=str(parsed.get("pico_peligro") or det_spike).strip(),
                    source="groq_ai",
                )
                logger.info("Groq 1v1 matchup guide OK (%s): %s vs %s", self.model, my_champion, opponent_champion)
                self._matchup_cache[cache_key] = guide
                return guide
        except Exception as exc:
            logger.warning("Groq 1v1 matchup guide fallback used (%s).", exc)

        self._matchup_cache[cache_key] = fallback_guide
        return fallback_guide
