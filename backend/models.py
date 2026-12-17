"""Pydantic schemas for LoL Dynamic Build Assistant (Pre-Game Draft + Live In-Game)."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


CounterTag = Literal["HEALING", "ANTI_TANK", "VS_AD", "VS_AP", "TENACITY"]
ArchetypeTag = Literal[
    "AD_CARRY",
    "AD_ASSASSIN",
    "AD_BRUISER",
    "AP_MAGE",
    "AP_ASSASSIN",
    "TANK",
    "ENCHANTER_SUPPORT",
]
CompositionTag = Literal["AD", "AP", "TANK", "CC", "ENGAGE", "POKE", "PEEL"]
GameStatus = Literal["in_game", "waiting_for_game", "mock", "champ_select"]
AppPhase = Literal[
    "IDLE",
    "CHAMP_SELECT_BAN",
    "CHAMP_SELECT_PICK",
    "CHAMP_SELECT_LOCKED",
    "IN_GAME",
]


class ItemStats(BaseModel):
    ad: float = 0.0
    ap: float = 0.0
    armor: float = 0.0
    mr: float = 0.0
    health: float = 0.0
    attack_speed: float = 0.0
    crit_chance: float = 0.0
    lifesteal: float = 0.0
    omnivamp: float = 0.0
    lethality: float = 0.0
    armor_pen_pct: float = 0.0
    magic_pen_flat: float = 0.0
    magic_pen_pct: float = 0.0
    ability_haste: float = 0.0
    tenacity: float = 0.0
    heal_shield_power: float = 0.0
    move_speed: float = 0.0


class CatalogItem(BaseModel):
    id: int
    name: str
    gold_total: int
    gold_base: int
    purchasable: bool = True
    from_items: list[int] = Field(default_factory=list)
    into_items: list[int] = Field(default_factory=list)
    depth: int = 1
    is_boots: bool = False
    is_complete: bool = False
    is_support_item: bool = False
    is_universal_defensive: bool = False
    tags: list[str] = Field(default_factory=list)
    stats: ItemStats = Field(default_factory=ItemStats)
    counters: list[CounterTag] = Field(default_factory=list)
    archetypes: list[ArchetypeTag] = Field(default_factory=list)
    icon_url: str
    plaintext: str = ""
    description_clean: str = ""


class ChampionSpellInfo(BaseModel):
    key: Literal["Q", "W", "E"]
    spell_id: str
    name: str
    icon_url: str


class ChampionInfo(BaseModel):
    id: str
    key: int = 0
    name: str
    tags: list[str] = Field(default_factory=list)
    attack: int = 5
    magic: int = 5
    defense: int = 5
    primary_archetype: ArchetypeTag = "AD_CARRY"
    compatible_archetypes: list[ArchetypeTag] = Field(default_factory=lambda: ["AD_CARRY"])
    comp_tags: list[CompositionTag] = Field(default_factory=list)
    icon_url: str


class RuneNode(BaseModel):
    id: int
    name: str
    icon_url: str
    tree_id: int | None = None
    slot_type: str = "rune"  # tree | keystone | primary | secondary | shard


class RunePageRecommendation(BaseModel):
    page_name: str
    playstyle_label: str = "Estándar"
    recommended_for_match: bool = False
    matchup_reason: str = ""
    win_rate: float | None = None
    matches_count: int | None = None
    rank_tier: str = "Esmeralda+"
    primary_tree_id: int
    primary_tree_name: str
    primary_tree_icon: str
    sub_tree_id: int
    sub_tree_name: str
    sub_tree_icon: str
    keystone: RuneNode
    primary_runes: list[RuneNode] = Field(default_factory=list)
    secondary_runes: list[RuneNode] = Field(default_factory=list)
    shards: list[RuneNode] = Field(default_factory=list)
    selected_perk_ids: list[int] = Field(default_factory=list)
    adaptation_note: str = ""


class SummonerSpellInfo(BaseModel):
    id: int
    name: str
    icon_url: str


class StarterItemInfo(BaseModel):
    item_id: int
    name: str
    icon_url: str
    cost: int
    count: int = 1


class LevelOneSkillPlan(BaseModel):
    key: Literal["Q", "W", "E"]
    spell_name: str
    icon_url: str
    note: str


class StarterPlan(BaseModel):
    items: list[StarterItemInfo] = Field(default_factory=list)
    total_cost: int = 500
    note: str = ""
    level_one_skill: LevelOneSkillPlan


class DraftChampionPick(BaseModel):
    rank: int
    champion_id: str
    champion_key: int
    champion_name: str
    icon_url: str
    archetype: ArchetypeTag
    role: str
    comp_tags: list[CompositionTag] = Field(default_factory=list)
    reason: str
    short_reason: str


class ChampSelectMember(BaseModel):
    cell_id: int = 0
    champion_id: int = 0
    champion_name: str = ""
    champion_icon_url: str = ""
    assigned_position: str = ""
    is_local_player: bool = False


class ChampSelectSessionData(BaseModel):
    assigned_position: str = "middle"
    my_champion_id: int = 0
    my_champion_locked: bool = False
    is_ban_phase: bool = False
    my_pick_intent_id: int = 0
    my_pick_intent_name: str = ""
    ally_hover_names: list[str] = Field(default_factory=list)
    my_champion_name: str = ""
    my_champion_icon_url: str = ""
    my_team: list[ChampSelectMember] = Field(default_factory=list)
    their_team: list[ChampSelectMember] = Field(default_factory=list)
    bans: list[str] = Field(default_factory=list)


class BuildItemNode(BaseModel):
    item_id: int
    name: str
    icon_url: str
    cost: int = 0
    counters: list[CounterTag] = Field(default_factory=list)


class SkillOrderPlan(BaseModel):
    max_order: list[Literal["Q", "W", "E"]] = Field(default_factory=lambda: ["Q", "W", "E"])
    spells: list[ChampionSpellInfo] = Field(default_factory=list)
    levels_1_to_18: list[Literal["Q", "W", "E", "R"]] = Field(default_factory=list)


class FullBuildRoadmap(BaseModel):
    champion_id: str
    champion_name: str
    champion_icon_url: str
    role: str
    source: str = "curated"
    win_rate: float | None = None
    matches_count: int | None = None
    rank_tier: str = "Esmeralda+"
    opponent_name: str = ""
    matchup_adjustments: list[str] = Field(default_factory=list)
    starting_items: list[StarterItemInfo] = Field(default_factory=list)
    build_order: list[BuildItemNode] = Field(default_factory=list)
    completed_items: list[BuildItemNode] = Field(default_factory=list)
    situational_items: list[BuildItemNode] = Field(default_factory=list)
    skill_order: SkillOrderPlan | None = None


class MatchupGuide(BaseModel):
    my_champion: str
    my_champion_icon_url: str = ""
    opponent_champion: str
    opponent_icon_url: str = ""
    role: str = "middle"
    difficulty: Literal["FAVORABLE", "PAREJO", "DIFÍCIL"] = "PAREJO"
    win_rate: float | None = None
    matches_count: int | None = None
    lane_plan: str = ""
    key_ability_tip: str = ""
    item_timing_tip: str = ""
    power_spike_warning: str = ""
    source: Literal["groq_ai", "tactical_engine"] = "tactical_engine"


class CounterPickEntry(BaseModel):
    champion_id: str
    champion_name: str
    icon_url: str
    tier: Literal["S", "A", "B"] = "A"
    score: int = 75
    is_favorite: bool = False
    reason: str


class TeamDamageSplit(BaseModel):
    ad_pct: int = 50
    ap_pct: int = 40
    other_pct: int = 10


class ChampionPoolEntry(BaseModel):
    champion_id: str
    champion_name: str
    champion_icon_url: str
    games: int
    wins: int
    winrate: float
    avg_kda: float


class DraftRecommendationData(BaseModel):
    substate: Literal["BAN", "PICK", "LOCKED"]
    session: ChampSelectSessionData
    team_needs: list[str] = Field(default_factory=list)
    favorite_picks: list[ChampionPoolEntry] = Field(default_factory=list)
    lane_opponent_name: str = ""
    lane_opponent_icon_url: str = ""
    matchup_counters: list[CounterPickEntry] = Field(default_factory=list)
    ally_damage_split: TeamDamageSplit = Field(default_factory=TeamDamageSplit)
    enemy_damage_split: TeamDamageSplit = Field(default_factory=TeamDamageSplit)
    ban_recommendations: list[DraftChampionPick] = Field(default_factory=list)
    pick_recommendations: list[DraftChampionPick] = Field(default_factory=list)
    rune_page: RunePageRecommendation | None = None
    rune_options: list[RunePageRecommendation] = Field(default_factory=list)
    summoner_spells: list[SummonerSpellInfo] = Field(default_factory=list)
    summoner_note: str = ""
    starter_plan: StarterPlan | None = None
    build_roadmap: FullBuildRoadmap | None = None
    matchup_guide: MatchupGuide | None = None


class RankedQueueSummary(BaseModel):
    queue_label: str = "Ranked Solo"
    tier: str = "UNRANKED"
    division: str = ""
    lp: int = 0
    wins: int = 0
    losses: int = 0
    winrate: float = 0.0


class RecentMatchItem(BaseModel):
    item_id: int
    name: str
    icon_url: str


class RecentMatchSummary(BaseModel):
    game_id: int
    win: bool
    queue_name: str = "Ranked Solo"
    duration_seconds: int = 0
    champion_id: str
    champion_name: str
    champion_icon_url: str
    kills: int = 0
    deaths: int = 0
    assists: int = 0
    kda_ratio: float = 0.0
    cs: int = 0
    cs_per_min: float = 0.0
    gold_earned: int = 0
    gold_per_min: int = 0
    vision_score: int = 0
    damage_dealt: int = 0
    first_blood: bool = False
    items: list[RecentMatchItem] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class LobbyHubData(BaseModel):
    connected_to_client: bool = False
    summoner_name: str = ""
    summoner_level: int = 0
    profile_icon_url: str = ""
    ranked_solo: RankedQueueSummary | None = None
    recent_matches: list[RecentMatchSummary] = Field(default_factory=list)
    champion_pool: list[ChampionPoolEntry] = Field(default_factory=list)
    last_match_diagnosis: str = ""
    last_match_focus: str = ""
    role_suggestions: dict[str, list[DraftChampionPick]] = Field(default_factory=dict)


class ApplyRunesRequest(BaseModel):
    page_name: str = "LoL Assistant (Auto)"
    primary_style_id: int
    sub_style_id: int
    selected_perk_ids: list[int]


class PlayerItem(BaseModel):
    item_id: int
    name: str = ""
    icon_url: str = ""
    price: int = 0
    count: int = 1


class PlayerScores(BaseModel):
    kills: int = 0
    deaths: int = 0
    assists: int = 0
    creep_score: int = 0


class ActivePlayerStats(BaseModel):
    attack_damage: float = 0.0
    ability_power: float = 0.0
    armor: float = 0.0
    magic_resist: float = 0.0
    max_health: float = 0.0
    attack_speed: float = 0.0
    crit_chance: float = 0.0
    lifesteal: float = 0.0


class ActivePlayerData(BaseModel):
    summoner_name: str
    champion_name: str
    champion_id: str = ""
    champion_icon_url: str = ""
    champion_archetype: ArchetypeTag = "AD_CARRY"
    is_support_role: bool = False
    level: int = 1
    current_gold: float = 0.0
    team: str = "ORDER"
    scores: PlayerScores = Field(default_factory=PlayerScores)
    stats: ActivePlayerStats = Field(default_factory=ActivePlayerStats)
    inventory: list[PlayerItem] = Field(default_factory=list)


class EnemySummonerSpell(BaseModel):
    key: str  # e.g. "SummonerFlash", "SummonerTeleport", "SummonerDot"
    short_label: str  # "F", "TP", "IGN", "EXH", "HEAL", "BAR", "GH", "CLN", "SM"
    name: str
    icon_url: str
    base_cooldown: int
    effective_cooldown: int
    haste_bonus: int = 0
    has_ionian_boots: bool = False
    has_inspiration_tree: bool = False


class EnemyPlayerData(BaseModel):
    summoner_name: str
    champion_name: str
    champion_id: str = ""
    champion_icon_url: str = ""
    position: str = ""
    level: int = 1
    is_dead: bool = False
    scores: PlayerScores = Field(default_factory=PlayerScores)
    items: list[PlayerItem] = Field(default_factory=list)
    summoner_spells: list[EnemySummonerSpell] = Field(default_factory=list)
    feed_factor: float = 1.0
    threat_score: float = 0.0
    primary_threats: list[str] = Field(default_factory=list)


class ThreatProfile(BaseModel):
    ad_threat: float = Field(ge=0.0, le=10.0)
    ap_threat: float = Field(ge=0.0, le=10.0)
    healing_threat: float = Field(ge=0.0, le=10.0)
    tank_threat: float = Field(ge=0.0, le=10.0)
    cc_threat: float = Field(ge=0.0, le=10.0)
    dominant_threat: str = "AD"


class OwnedComponentInfo(BaseModel):
    item_id: int
    name: str
    icon_url: str
    gold_value: int


class RecommendedItem(BaseModel):
    rank: int
    item_id: int
    name: str
    icon_url: str
    total_cost: int
    effective_cost: int
    gold_needed: int
    status: str
    can_buy_now: bool
    is_component: bool = False
    builds_into: str | None = None
    builds_into_id: int | None = None
    owned_components: list[OwnedComponentInfo] = Field(default_factory=list)
    priority_score: float = Field(ge=0.0, le=100.0)
    counters: list[CounterTag] = Field(default_factory=list)
    archetypes: list[ArchetypeTag] = Field(default_factory=list)
    reason: str
    short_reason: str = ""


class ObjectiveTimer(BaseModel):
    key: Literal["DRAGON", "GRUBS", "HERALD", "BARON"]
    name: str
    seconds_until_spawn: int = 0
    status: Literal["UP", "SOON", "COUNTDOWN"] = "COUNTDOWN"
    alert_message: str = ""


class LiveTelemetry(BaseModel):
    objectives: list[ObjectiveTimer] = Field(default_factory=list)
    ally_dragons: int = 0
    enemy_dragons: int = 0
    objective_alert: str = ""
    ally_item_gold: int = 0
    enemy_item_gold: int = 0
    item_gold_diff: int = 0
    cs_per_min: float = 0.0
    cs_target: float = 7.0
    cs_diff: float = 0.0
    next_skill_key: Literal["Q", "W", "E", "R"] | None = None
    next_skill_name: str = ""
    next_skill_icon: str = ""
    trinket_reminder: str = ""
    ward_tip: str = ""


class LiveGameSnapshot(BaseModel):
    status: GameStatus
    game_time: float = 0.0
    game_mode: str = "CLASSIC"
    active_player: ActivePlayerData | None = None
    enemies: list[EnemyPlayerData] = Field(default_factory=list)
    allies: list[EnemyPlayerData] = Field(default_factory=list)
    my_inventory_ids: list[int] = Field(default_factory=list)
    events: list[dict] = Field(default_factory=list)


class EnemyMatchupBrief(BaseModel):
    champion_name: str
    champion_icon_url: str
    kda: str
    reason: str


class MatchAnalysis(BaseModel):
    game_stage: Literal["EARLY", "MID_GAME", "LATE_GAME"]
    game_stage_label: str
    team_state: Literal["VENTAJA", "PAREJO", "REMONTADA"]
    ally_kills: int = 0
    enemy_kills: int = 0
    power_diff: float = 0.0
    strong_against: list[EnemyMatchupBrief] = Field(default_factory=list)
    danger_from: list[EnemyMatchupBrief] = Field(default_factory=list)
    strongest_ally: str = ""
    build_focus: str = ""
    win_condition: str = ""


class RecommendationResponse(BaseModel):
    phase: AppPhase = "IDLE"
    status: GameStatus
    patch_version: str
    game_time: float = 0.0
    game_mode: str = "CLASSIC"
    detected_archetype: ArchetypeTag | None = None
    is_support_role: bool = False
    active_player: ActivePlayerData | None = None
    enemies: list[EnemyPlayerData] = Field(default_factory=list)
    threat_profile: ThreatProfile | None = None
    match_analysis: MatchAnalysis | None = None
    recommendations: list[RecommendedItem] = Field(default_factory=list)
    tactical_tip: str | None = None
    draft: DraftRecommendationData | None = None
    lobby: LobbyHubData | None = None
    starter_plan: StarterPlan | None = None
    build_roadmap: FullBuildRoadmap | None = None
    matchup_guide: MatchupGuide | None = None
    live_telemetry: LiveTelemetry | None = None
    show_starter_phase: bool = False
    scenario: str | None = None
    message: str | None = None
