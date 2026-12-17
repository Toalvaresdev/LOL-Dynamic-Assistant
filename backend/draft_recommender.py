"""Pre-Game Draft, Reactive Runes, Summoner Spells, Starter Items (500g) & Level 1 Skill Engine."""

from __future__ import annotations

from typing import Literal

from backend.ddragon import DataDragonService, _normalize_key
from backend.models import (
    ArchetypeTag,
    ChampionPoolEntry,
    ChampSelectSessionData,
    CounterPickEntry,
    DraftChampionPick,
    DraftRecommendationData,
    FullBuildRoadmap,
    LevelOneSkillPlan,
    RunePageRecommendation,
    StarterItemInfo,
    StarterPlan,
    SummonerSpellInfo,
    TeamDamageSplit,
)

# Role-based curated Season 2026 meta pools for Sub-state A (CHAMP_SELECT_PICK) & Lobby Hub
ROLE_CHAMPION_POOLS: dict[str, list[str]] = {
    "top": ["Darius", "Camille", "Ornn", "Aatrox", "Malphite", "Rumble", "KSante", "Shen", "Gwen", "Mordekaiser", "Jax"],
    "jungle": ["LeeSin", "JarvanIV", "Nocturne", "Amumu", "Vi", "Sejuani", "Lillia", "Pantheon", "Viego", "Diana"],
    "middle": ["Ahri", "Naafiri", "Fizz", "Syndra", "Orianna", "Hwei", "Galio", "Lissandra", "Lux", "Vex", "Viktor", "Talon"],
    "bottom": ["Kaisa", "Jinx", "Jhin", "Lucian", "Ezreal", "Xayah", "Caitlyn", "Ashe", "KogMaw", "Vayne"],
    "utility": ["Lulu", "Nautilus", "Leona", "Janna", "Lux", "Braum", "Morgana", "Thresh", "Alistar", "Soraka"],
}

# Recommended high-impact bans per assigned role (Season 2026 meta)
ROLE_DEFAULT_BANS: dict[str, list[tuple[str, str]]] = {
    "top": [
        ("Darius", "Abusivo en línea 1v1 y snowball masivo"),
        ("Aatrox", "Dominio de peleas en mid-game con mucha curación"),
        ("Malphite", "Anula composiciones AD y tiene R imparable"),
        ("Camille", "Demasiado pick potencial y daño verdadero"),
    ],
    "jungle": [
        ("Nocturne", "Presión global con R que castiga líneas sin visión"),
        ("Viego", "Resets peligrosos en peleas de equipo"),
        ("Amumu", "Iniciación en área muy fácil y doble Q de CC"),
        ("LeeSin", "Fuerte en invasiones y ganks tempranos"),
    ],
    "middle": [
        ("Malzahar", "Supresión punto-y-clic (R) y empuje infinito"),
        ("Syndra", "Burst a distancia y stun seguro en línea"),
        ("LeBlanc", "Alta movilidad y snowball temprano"),
        ("Fizz", "E esquiva combos y castiga errores en mid"),
        ("Yasuo", "Muro de Viento bloquea proyectiles clave"),
    ],
    "bottom": [
        ("Draven", "Presión extrema en línea y snowball por pasiva"),
        ("Caitlyn", "Rango dominante y control de placas temprano"),
        ("Lucian", "Tradeos muy explosivos desde nivel 2"),
        ("Kaisa", "Escala muy fuerte en mid y late game"),
    ],
    "utility": [
        ("Blitzcrank", "Un solo gancho decide peleas y objetivos"),
        ("Nautilus", "CC garantizado y presión constante en bot"),
        ("Lulu", "Polimorfia y escudos que anulan asesinos"),
        ("Morgana", "Escudo Negro anula composiciones de engage"),
    ],
}

# Direct counter bans when the player hovers a specific champion (championPickIntent)
HOVER_COUNTER_BANS: dict[str, list[tuple[str, str]]] = {
    "naafiri": [
        ("Malzahar", "Su R (supresión) te frena en seco al entrar"),
        ("Lissandra", "R y W punto-y-clic anulan tu engage"),
        ("Vex", "Su pasiva castiga todos tus saltos con W/E"),
        ("Syndra", "Su E corta tu entrada antes de llegar"),
    ],
    "talon": [
        ("Lissandra", "Te inmoviliza instantáneamente en peleas"),
        ("Malzahar", "Te empuja bajo torre y te corta el roaming"),
        ("Vex", "Castiga tu Q y tu movilidad en línea"),
    ],
    "zed": [
        ("Lissandra", "R anula completamente tu Marca de la Muerte"),
        ("Malzahar", "Supresión inmediata al salir de tu R"),
        ("Galio", "Demasiado tanque y CC contra tu combo"),
    ],
    "ahri": [
        ("Yasuo", "Muro de Viento bloquea tu Encanto (E) y Q"),
        ("Fizz", "Esquiva tu E con su salto y te burst-ea"),
        ("Syndra", "Te supera en rango y daño de línea"),
    ],
    "jinx": [
        ("Blitzcrank", "Sin movilidad, un gancho te saca de la partida"),
        ("Draven", "Te castiga muy duro antes de tu primer ítem"),
        ("Nautilus", "Engage imparable contra tiradores inmóviles"),
    ],
    "darius": [
        ("Vayne", "Te kitea sin dejarte cargar Sangrado"),
        ("Jax", "Su E bloquea tus básicos y tu W"),
        ("Yorick", "Su jaula te atrapa y te supera en splitpush"),
    ],
    "kaisa": [
        ("Draven", "Te niega farmeo antes de evolucionar Q"),
        ("Caitlyn", "Te supera mucho en rango en fase de líneas"),
        ("Nautilus", "Te castiga con CC cada vez que buscas trade"),
    ],
}

# Known strong counter matchups: enemy_key -> dict of strong counter picks + short reason
MATCHUP_COUNTERS: dict[str, dict[str, str]] = {
    "malzahar": {
        "talon": "Limpia oleadas rápido y supera el roaming de Malzahar",
        "yone": "E limpia presión y destruye a sus entes del vacío",
        "fizz": "Rompe escudo fácil y amenaza kill desde nivel 6",
        "katarina": "Presión de roaming y snowball en peleas de río",
        "twistedfate": "R castiga la poca movilidad de Malzahar",
        "lissandra": "Empata empuje y supera en peleas de equipo",
        "diana": "Escudo y burst rápido rompen la pasiva de Malzahar",
        "ekko": "Limpia oleada con Q y sobrevive a la R con Chronobreak",
        "galio": "Escudo mágico + empuje + R global anulan su presión",
        "syndra": "Supera en rango y limpia entes con una sola Q",
        "ahri": "Rompe pasiva fácil y domina rotaciones en mid-game",
        "lux": "Rango muy superior para romper escudo sin arriesgar",
    },
    "leona": {
        "janna": "buen disengage contra Leona",
        "morgana": "Escudo Negro anula el CC de Leona",
        "braum": "bloquea el all-in de Leona",
        "thresh": "E corta el gancho (E) de Leona en el aire",
        "xayah": "R esquiva el engage de Leona",
        "ezreal": "E escapa fácil del engage de Leona",
        "ahri": "movilidad y disengage contra Leona",
        "orianna": "controla la zona frente a Leona",
    },
    "nautilus": {
        "morgana": "Escudo Negro anula el gancho de Nautilus",
        "braum": "peel sólido contra Nautilus",
        "janna": "corta el engage de Nautilus",
        "lulu": "Polimorfia frena el all-in en bot",
        "xayah": "evita el engage con R",
    },
    "zed": {
        "lissandra": "R y CC punto-y-clic anulan a Zed",
        "galio": "tanque anti-asesinos y peel global",
        "ahri": "encanto y movilidad contra Zed",
        "malphite": "armadura masiva anula a Zed",
        "lulu": "Polimorfia neutraliza el burst de Zed",
        "diana": "gana intercambios cortos con escudo W",
        "ekko": "R neutraliza la Marca de la Muerte",
    },
    "yasuo": {
        "vex": "pasiva castiga todos los desplazamientos de Yasuo",
        "lissandra": "inmoviliza a Yasuo al instante",
        "malphite": "armadura + reducción de vel. ataque contra Yasuo",
        "darius": "domina el 1v1 cuerpo a cuerpo contra Yasuo",
        "galio": "W y armadura/daño en área frenan a Yasuo",
        "annie": "Stun instantáneo (W/R) atraviesa el Muro de Viento",
    },
    "naafiri": {
        "malzahar": "Supresión (R) frena en seco su entrada",
        "lissandra": "W y R castigan cuando salta encima",
        "vex": "Pasiva interrumpe su W en el aire",
        "galio": "Demasiado aguante y provocación contra su burst",
        "syndra": "E empuja a Naafiri y a sus perros",
    },
    "aatrox": {
        "darius": "gana intercambios largos contra Aatrox",
        "ornn": "aguanta línea y aporta engage superior",
        "camille": "esquiva las Q dulces con movilidad",
        "janna": "aleja a Aatrox en peleas de equipo",
        "lillia": "kitea fácilmente las Q de Aatrox",
    },
    "darius": {
        "ornn": "escala mejor y sobrevive línea contra Darius",
        "jax": "E bloquea el combo básico de Darius",
        "vayne": "kitea sin dejarle cargar Sangrado",
        "janna": "impide que Darius alcance a tus carries",
        "ashe": "ralentiza y kitea a Darius",
    },
    "syndra": {
        "galio": "mitiga el daño mágico de Syndra",
        "fizz": "E esquiva el combo y la R de Syndra",
        "ekko": "R anula el burst y presiona oleadas",
        "ahri": "esquiva esferas y presiona mapa",
        "katarina": "castiga cuando falla su E",
    },
    "malphite": {
        "lillia": "daño mágico por vida máxima derrite a Malphite",
        "mordekaiser": "domina línea contra Malphite con daño AP",
        "sylas": "roba la definitiva de Malphite",
        "galio": "anula su daño mágico y empuja línea",
        "orianna": "daño AP constante contra armadura",
    },
    "ahri": {
        "galio": "aguanta su combo y domina las peleas en río",
        "lissandra": "castiga su movilidad con R punto-y-clic",
        "syndra": "supera su rango y presión en línea",
        "yasuo": "Muro de Viento bloquea Encanto y Q",
        "vex": "castiga cada salto de su R",
    },
    "lux": {
        "fizz": "E esquiva su Q y la elimina al instante",
        "zed": "sombras evitan sus skillshots",
        "galio": "escudo mágico absorbe su poke",
        "blitzcrank": "castiga su falta de movilidad en bot",
        "nautilus": "all-in letal en cuanto falla la Q",
    },
    "blitzcrank": {
        "morgana": "Escudo Negro anula por completo el gancho",
        "leona": "si te jala, le inicias gratis a su ADC",
        "nautilus": "gana el all-in cuerpo a cuerpo si es jalado",
        "alistar": "agradece que lo acerquen a la backline",
        "ezreal": "E cancela el gancho si se sincroniza bien",
    },
    "caitlyn": {
        "jhin": "iguala rango y castiga con 4to disparo",
        "ashe": "inicia con R y la persigue con ralentización",
        "ezreal": "farmea seguro sin sufrir su poke",
        "nautilus": "engage largo castiga su poca movilidad",
    },
}

# Heavy poke & heavy CC sets for reactive runes / starter items / summoner spells
_POKE_CHAMPIONS = {"caitlyn", "lux", "xerath", "syndra", "ezreal", "brand", "karma", "soraka", "velkoz", "ziggs", "varus", "jayce", "teemo", "orianna", "ashe"}
_HIGH_CC_CHAMPIONS = {"leona", "nautilus", "amumu", "sejuani", "lissandra", "morgana", "malphite", "ornn", "thresh", "syndra", "ashe", "vi", "maokai", "annie", "veigar", "braum", "alistar"}
_ASSASSIN_DIVE_CHAMPIONS = {"zed", "talon", "yasuo", "yone", "katarina", "akali", "khazix", "rengar", "fizz", "vi", "aatrox", "darius", "irelia"}

# Summoner spells lookup: key -> (id, Spanish name, Data Dragon icon key)
SUMMONER_SPELLS: dict[str, tuple[int, str, str]] = {
    "flash": (4, "Destello", "SummonerFlash"),
    "ignite": (14, "Prender", "SummonerDot"),
    "teleport": (12, "Teleportar", "SummonerTeleport"),
    "heal": (7, "Curar", "SummonerHeal"),
    "barrier": (21, "Barrera", "SummonerBarrier"),
    "exhaust": (3, "Extenuar", "SummonerExhaust"),
    "cleanse": (1, "Limpiar", "SummonerBoost"),
    "smite": (11, "Castigo", "SummonerSmite"),
    "ghost": (6, "Fantasmal", "SummonerHaste"),
}

# Base rune templates per archetype (verified against live Patch 16.24.1 / 26.24 runesReforged.json):
# (primary_tree, keystone, [p1, p2, p3], sub_tree, [s1, s2], [sh1, sh2, sh3])
ARCHETYPE_RUNE_TEMPLATES: dict[ArchetypeTag, tuple[int, int, list[int], int, list[int], list[int]]] = {
    "AD_CARRY": (8000, 8008, [8009, 9104, 8014], 8200, [8233, 8236], [5005, 5008, 5011]),
    "AD_ASSASSIN": (8100, 8112, [8143, 8140, 8106], 8000, [9111, 8014], [5008, 5008, 5011]),
    "AD_BRUISER": (8000, 8010, [9111, 9104, 8299], 8400, [8473, 8451], [5005, 5008, 5011]),
    "AP_MAGE": (8200, 8229, [8226, 8210, 8237], 8300, [8345, 8347], [5008, 5008, 5011]),
    "AP_ASSASSIN": (8100, 8112, [8139, 8140, 8106], 8200, [8226, 8210], [5008, 5008, 5011]),
    "TANK": (8400, 8437, [8446, 8473, 8451], 8300, [8345, 8347], [5007, 5011, 5001]),
    "ENCHANTER_SUPPORT": (8200, 8214, [8226, 8210, 8237], 8400, [8473, 8453], [5007, 5008, 5011]),
}

# True Enchanter Supports (only these should default to Aery + Revitalize in utility role;
# Mage Supports like Neeko, Lux, Brand, Zyra, Vel'Koz, Xerath, Morgana keep AP_MAGE / Arcane Comet!)
_TRUE_ENCHANTER_CHAMPIONS = {
    "lulu", "soraka", "janna", "nami", "sona", "yuumi", "milio", "karma",
    "renata", "seraphine", "ivern", "taric", "bard",
}

# Burst Mages that run Electrocute (8112) in Mid instead of Arcane Comet
_BURST_ELECTROCUTE_MAGES = {
    "annie", "ahri", "leblanc", "zoe", "lissandra", "vex", "aurora", "sylas",
    "fizz", "ekko", "akali", "diana", "katarina", "elise", "nidalee",
}

# Playstyle labels by keystone ID so every Riot LCU / curated rune option gets a clear role tag
_KEYSTONE_PLAYSTYLE: dict[int, tuple[str, str]] = {
    8112: ("Burst / Asesino", "Burst rápido contra objetivos frágiles"),
    8128: ("Snowball / Cosecha", "Escala ejecutando objetivos bajos de vida"),
    9923: ("Tradeo Rápido", "3 ataques rápidos para dominar línea"),
    8010: ("Peleas Largas", "Mejor daño sostenido y curación contra tanques/luchadores"),
    8008: ("DPS Sostenido", "Máxima velocidad de ataque en peleas extendidas"),
    8005: ("Burst en Línea", "Amplifica daño en intercambios cortos"),
    8021: ("Sustain / Movilidad", "Aguanta líneas de poke con curación y velocidad"),
    8229: ("Poke / Control", "Desgaste constante a distancia en fase de líneas"),
    8992: ("Poke / Quemadura", "Daño prolongado por habilidades en línea y escaramuzas"),
    8214: ("Utilidad / Escudos", "Potencia escudos, curaciones y poke seguro"),
    8230: ("Movilidad / Escape", "Kitea y escapa de ganks o ralentizaciones"),
    8437: ("Línea Segura / Tanque", "Sustain y vida máxima en intercambios cuerpo a cuerpo"),
    8439: ("Engage / All-In", "Resistencias explosivas al iniciar con CC"),
    8465: ("Peel / Protector", "Escudo anti-burst para proteger a tu carry"),
    8369: ("Escala / Oro", "Genera oro extra y daño verdadero al golpear primero"),
    8351: ("Utilidad / CC", "Ralentización en área tras inmovilizar enemigos"),
}

# Complementary playstyle rune alternatives per archetype (ensures 2-3 selectable options always!)
ARCHETYPE_ALT_RUNES: dict[ArchetypeTag, list[tuple[int, int, list[int], int, list[int], list[int]]]] = {
    "AD_ASSASSIN": [
        (8100, 8112, [8143, 8140, 8106], 8000, [9111, 8014], [5008, 5008, 5011]),  # Electrocutar (Burst)
        (8200, 8229, [8226, 8210, 8237], 8000, [8017, 9105], [5008, 5008, 5001]),  # Brujería (Poke/Escala)
        (8000, 8010, [9111, 9105, 8017], 8100, [8143, 8106], [5008, 5008, 5001]),  # Conquistador (Anti-Tanques)
    ],
    "AD_BRUISER": [
        (8000, 8010, [9111, 9104, 8299], 8400, [8473, 8451], [5005, 5008, 5011]),  # Conquistador
        (8400, 8437, [8446, 8473, 8451], 8000, [9111, 9104], [5005, 5008, 5011]),  # Agarre del Perpetuo
    ],
    "AD_CARRY": [
        (8000, 8008, [8009, 9104, 8014], 8300, [8304, 8345], [5005, 5008, 5011]),  # Cadencia Letal
        (8000, 8005, [8009, 9103, 8014], 8200, [8233, 8236], [5005, 5008, 5011]),  # Estrategia Ofensiva
        (8000, 8021, [8009, 9103, 8014], 8200, [8233, 8236], [5005, 5008, 5011]),  # Sobre la Marcha
    ],
    "AP_MAGE": [
        (8200, 8229, [8226, 8210, 8237], 8300, [8345, 8347], [5008, 5008, 5011]),  # Cometa Arcano
        (8100, 8112, [8126, 8140, 8106], 8200, [8226, 8210], [5008, 5008, 5001]),  # Electrocutar
        (8200, 8230, [8226, 8210, 8236], 8300, [8345, 8347], [5008, 5008, 5001]),  # Cabalgatormentas
    ],
    "AP_ASSASSIN": [
        (8100, 8112, [8139, 8140, 8106], 8200, [8226, 8210], [5008, 5008, 5011]),  # Electrocutar
        (8200, 8229, [8226, 8210, 8237], 8300, [8345, 8347], [5008, 5008, 5001]),  # Cometa Arcano
        (8300, 8369, [8304, 8345, 8347], 8200, [8226, 8210], [5008, 5008, 5001]),  # Primer Golpe
    ],
    "TANK": [
        (8400, 8437, [8446, 8473, 8451], 8300, [8345, 8347], [5007, 5011, 5001]),  # Agarre del Perpetuo
        (8400, 8439, [8463, 8473, 8451], 8300, [8345, 8347], [5007, 5011, 5001]),  # Réplica
    ],
    "ENCHANTER_SUPPORT": [
        (8200, 8214, [8226, 8210, 8237], 8400, [8473, 8453], [5007, 5008, 5011]),  # Aery
        (8400, 8465, [8463, 8473, 8453], 8200, [8226, 8210], [5007, 5011, 5001]),  # Guardián
    ],
}

# Specific champion rune overrides verified against live Patch 26.24 meta (u.gg / Blitz)
CHAMPION_RUNE_OVERRIDES: dict[str, tuple[int, int, list[int], int, list[int], list[int]]] = {
    "annie": (8100, 8112, [8126, 8140, 8105], 8200, [8224, 8233], [5008, 5008, 5001]),
    "neeko": (8200, 8229, [8275, 8234, 8237], 8300, [8304, 8347], [5008, 5008, 5011]),
    "naafiri": (8100, 8112, [8143, 8140, 8106], 8000, [9111, 8014], [5008, 5008, 5011]),
    "zed": (8100, 8112, [8143, 8140, 8106], 8200, [8210, 8237], [5008, 5008, 5011]),
    "ahri": (8100, 8112, [8139, 8140, 8106], 8200, [8226, 8210], [5005, 5008, 5011]),
    "lux": (8200, 8229, [8226, 8210, 8237], 8100, [8126, 8106], [5008, 5008, 5011]),
    "syndra": (8200, 8229, [8226, 8210, 8237], 8300, [8345, 8347], [5008, 5008, 5011]),
    "jinx": (8000, 8008, [8009, 9103, 8014], 8300, [8304, 8345], [5005, 5008, 5011]),
    "kaisa": (8000, 8008, [8009, 9103, 8014], 8300, [8304, 8345], [5005, 5008, 5011]),
    "darius": (8000, 8010, [9111, 9104, 8299], 8400, [8473, 8451], [5005, 5008, 5011]),
    "aatrox": (8000, 8010, [9111, 9105, 8299], 8400, [8473, 8453], [5008, 5008, 5011]),
    "leona": (8400, 8439, [8463, 8473, 8451], 8300, [8345, 8347], [5007, 5011, 5001]),
    "nautilus": (8400, 8439, [8463, 8473, 8451], 8300, [8345, 8347], [5007, 5011, 5001]),
    "amumu": (8400, 8439, [8463, 8429, 8451], 8000, [9111, 9105], [5005, 5008, 5001]),
    "ornn": (8400, 8437, [8446, 8473, 8451], 8300, [8345, 8347], [5005, 5011, 5001]),
    "malphite": (8200, 8229, [8226, 8210, 8237], 8400, [8473, 8451], [5007, 5008, 5011]),
}

# Level 1 skill advice: champ_key -> (default_key, default_note, optional_safe_key_vs_threat, safe_note)
LEVEL_ONE_SKILL_MAP: dict[str, tuple[Literal["Q", "W", "E"], str, Literal["Q", "W", "E"] | None, str | None]] = {
    "jinx": ("Q", "Sube Q para controlar la oleada y pokear con cohetes", None, None),
    "kaisa": ("Q", "Sube Q para asegurar súbditos y tradeos cortos", None, None),
    "ezreal": ("Q", "Sube Q para farmear y pokear a distancia desde nivel 1", None, None),
    "ahri": ("Q", "Sube Q para empujar oleada y hostigar a distancia", "W", "Sube W para esquivar y tradear seguro contra melees"),
    "syndra": ("Q", "Sube Q para castigar cada súbdito enemigo", None, None),
    "orianna": ("Q", "Sube Q para zonificar con la bola desde nivel 1", "E", "Sube E para escudo y tradeos con básicos contra melee"),
    "lux": ("E", "Sube E para pokear en área y controlar la oleada", None, None),
    "darius": ("W", "Sube W para amenazar all-in nivel 1 con Sangrado", "Q", "Sube Q para farmear seguro y curarte contra poke"),
    "aatrox": ("Q", "Sube Q para presionar con los bordes dulces en nivel 1", None, None),
    "ornn": ("Q", "Sube Q para farmear seguro a distancia en nivel 1", None, None),
    "malphite": ("Q", "Sube Q para pokear y robar velocidad de movimiento", "W", "Sube W para intercambiar cuerpo a cuerpo"),
    "lulu": ("E", "Sube E para escudar a tu ADC o tradear con Pix", "Q", "Sube Q para empujar nivel 2 primero"),
    "janna": ("W", "Sube W para hostigar en línea y controlar arbustos", "Q", "Sube Q para cortar el engage nivel 1 de Leona/Nautilus"),
    "leona": ("Q", "Sube Q para aturdir en invasión o asegurar nivel 2", None, None),
    "amumu": ("W", "Sube W para limpiar campamentos en área más rápido", "Q", "Sube Q si haces invasión nivel 1"),
    "zed": ("Q", "Sube Q para farmear seguro a distancia antes de nivel 3", None, None),
}

ROLE_LABELS_ES = {
    "top": "Top",
    "jungle": "Jungla",
    "middle": "Mid",
    "bottom": "ADC",
    "utility": "Soporte",
}


class DraftRecommender:
    """Computes Sub-state A (Champion Picks) and Sub-state B (Runes, Spells, Starters & Lv.1)."""

    def __init__(self, ddragon: DataDragonService) -> None:
        self.ddragon = ddragon

    async def evaluate_champ_select(
        self,
        session: ChampSelectSessionData,
        riot_recommended_pages: list[dict] | None = None,
        favorite_picks: list[ChampionPoolEntry] | None = None,
        build_roadmap: FullBuildRoadmap | None = None,
    ) -> DraftRecommendationData:
        """Route Champ Select session into BAN, PICK, or LOCKED with Counters, Favorites & Damage Split."""
        favs = favorite_picks or []
        ally_split = self.compute_team_damage_split(
            [m.champion_id for m in session.my_team if m.champion_id > 0]
        )
        enemy_split = self.compute_team_damage_split(
            [m.champion_id for m in session.their_team if m.champion_id > 0]
        )

        # Detect enemy lane opponent (same assignedPosition if visible, else first visible enemy)
        role = (session.assigned_position or "middle").lower()
        lane_opp = next(
            (m for m in session.their_team if m.champion_id > 0 and m.assigned_position == role),
            None,
        ) or next((m for m in session.their_team if m.champion_id > 0), None)

        lane_opp_name = lane_opp.champion_name if lane_opp else ""
        lane_opp_icon = lane_opp.champion_icon_url if lane_opp else ""
        fav_keys = {_normalize_key(f.champion_id) for f in favs}
        counters = (
            self.build_matchup_counters(lane_opp_name, role=role, favorite_keys=fav_keys)
            if lane_opp_name
            else []
        )

        if session.my_champion_locked and session.my_champion_id > 0:
            locked = await self._build_locked_recommendation(
                session, riot_recommended_pages=riot_recommended_pages
            )
            return locked.model_copy(
                update={
                    "favorite_picks": favs,
                    "lane_opponent_name": lane_opp_name,
                    "lane_opponent_icon_url": lane_opp_icon,
                    "matchup_counters": counters,
                    "ally_damage_split": ally_split,
                    "enemy_damage_split": enemy_split,
                    "build_roadmap": build_roadmap,
                }
            )

        pick_data = self._build_pick_recommendation(session, favorite_keys=fav_keys)
        bans = self._build_ban_recommendations(session)

        return pick_data.model_copy(
            update={
                "substate": "BAN" if session.is_ban_phase else "PICK",
                "ban_recommendations": bans,
                "favorite_picks": favs,
                "lane_opponent_name": lane_opp_name,
                "lane_opponent_icon_url": lane_opp_icon,
                "matchup_counters": counters,
                "ally_damage_split": ally_split,
                "enemy_damage_split": enemy_split,
            }
        )

    def compute_team_damage_split(self, champion_keys: list[int]) -> TeamDamageSplit:
        """Estimate AD% vs AP% vs Utility/Other% damage profile for a team draft."""
        if not champion_keys:
            return TeamDamageSplit(ad_pct=50, ap_pct=40, other_pct=10)
        ad_sum = 0.0
        ap_sum = 0.0
        other_sum = 0.0
        for key in champion_keys:
            info = self.ddragon.get_champion_by_key(key)
            if not info:
                continue
            ad_sum += max(1.0, float(info.attack))
            ap_sum += max(1.0, float(info.magic))
            other_sum += 1.2 if ("Tank" in info.tags or "Support" in info.tags) else 0.5
        total = max(1.0, ad_sum + ap_sum + other_sum)
        ad_pct = int(round((ad_sum / total) * 100))
        ap_pct = int(round((ap_sum / total) * 100))
        other_pct = max(0, 100 - ad_pct - ap_pct)
        return TeamDamageSplit(ad_pct=ad_pct, ap_pct=ap_pct, other_pct=other_pct)

    def build_matchup_counters(
        self,
        enemy_champion_name: str,
        role: str = "middle",
        favorite_keys: set[str] | None = None,
    ) -> list[CounterPickEntry]:
        """Build Blitz-style Counter list (up to 8 picks) against a specific enemy champion."""
        favs = favorite_keys or set()
        ekey = _normalize_key(enemy_champion_name)
        enemy_info = self.ddragon.get_champion(enemy_champion_name)
        role_norm = (role or "middle").lower()
        if role_norm not in ROLE_CHAMPION_POOLS:
            role_norm = "middle"

        entries: list[CounterPickEntry] = []
        seen: set[str] = set()

        # 1. Explicit curated matchup counters first
        explicit = MATCHUP_COUNTERS.get(ekey, {})
        for idx, (cid, reason) in enumerate(explicit.items()):
            info = self.ddragon.get_champion(cid)
            if not info:
                continue
            norm = _normalize_key(info.id)
            if norm in seen:
                continue
            seen.add(norm)
            is_fav = norm in favs
            score = min(96, 86 - idx * 3 + (4 if is_fav else 0))
            tier = "S" if score >= 80 else ("A" if score >= 72 else "B")
            entries.append(
                CounterPickEntry(
                    champion_id=info.id,
                    champion_name=info.name,
                    icon_url=info.icon_url,
                    tier=tier,  # type: ignore[arg-type]
                    score=score,
                    is_favorite=is_fav,
                    reason=reason,
                )
            )

        # 2. Automatic trait-based counters for ANY of the 173 champions to fill up to 8 entries
        enemy_tags = set(enemy_info.comp_tags) if enemy_info else set()
        for cid in ROLE_CHAMPION_POOLS[role_norm]:
            if len(entries) >= 8:
                break
            info = self.ddragon.get_champion(cid)
            if not info:
                continue
            norm = _normalize_key(info.id)
            if norm in seen or norm == ekey:
                continue
            seen.add(norm)
            is_fav = norm in favs

            if "AP" in enemy_tags and norm in {"galio", "kassadin", "morgana", "lulu", "ornn"}:
                reason = f"Gran mitigación contra el daño AP de {enemy_champion_name}"
                score = 78
            elif "AD" in enemy_tags and norm in {"malphite", "ornn", "braum", "lissandra", "amumu"}:
                reason = f"Frena eficazmente el daño AD de {enemy_champion_name}"
                score = 78
            elif "ENGAGE" in enemy_tags and "PEEL" in info.comp_tags:
                reason = f"Buen peel/disengage frente al engage de {enemy_champion_name}"
                score = 76
            elif "TANK" in enemy_tags and norm in {"vayne", "lillia", "gwen", "mordekaiser", "darius", "brand", "orianna"}:
                reason = f"Derrite la vida/armadura de {enemy_champion_name}"
                score = 77
            else:
                reason = f"Matchup favorable y estable en {ROLE_LABELS_ES.get(role_norm, role_norm)}"
                score = 70

            if is_fav:
                score = min(92, score + 4)
            tier = "S" if score >= 80 else ("A" if score >= 73 else "B")
            entries.append(
                CounterPickEntry(
                    champion_id=info.id,
                    champion_name=info.name,
                    icon_url=info.icon_url,
                    tier=tier,  # type: ignore[arg-type]
                    score=score,
                    is_favorite=is_fav,
                    reason=reason,
                )
            )

        entries.sort(key=lambda e: (e.score, e.is_favorite), reverse=True)
        return entries[:8]

    # ------------------------------------------------------------------
    # BAN PHASE RECOMMENDATIONS
    # ------------------------------------------------------------------
    def _build_ban_recommendations(self, session: ChampSelectSessionData) -> list[DraftChampionPick]:
        role = (session.assigned_position or "middle").lower()
        if role not in ROLE_DEFAULT_BANS:
            role = "middle"

        blocked = {_normalize_key(b) for b in session.bans}
        # Never recommend banning a champion an ally is hovering or already picked!
        for ally_hover in session.ally_hover_names:
            blocked.add(_normalize_key(ally_hover))
        for m in session.my_team:
            if m.champion_name:
                blocked.add(_normalize_key(m.champion_name))

        candidates: list[tuple[str, str, str]] = []
        hover_key = _normalize_key(session.my_pick_intent_name)
        if hover_key and hover_key in HOVER_COUNTER_BANS:
            for champ_id, reason in HOVER_COUNTER_BANS[hover_key]:
                candidates.append((champ_id, f"Counter de {session.my_pick_intent_name}: {reason}", f"vs {session.my_pick_intent_name}"))

        for champ_id, reason in ROLE_DEFAULT_BANS[role]:
            candidates.append((champ_id, reason, f"Top ban {ROLE_LABELS_ES.get(role, role)}"))

        picks: list[DraftChampionPick] = []
        seen: set[str] = set()
        for champ_id, reason, short in candidates:
            if len(picks) >= 3:
                break
            info = self.ddragon.get_champion(champ_id)
            if not info:
                continue
            norm = _normalize_key(info.id)
            if norm in blocked or _normalize_key(info.name) in blocked or norm in seen:
                continue
            seen.add(norm)
            picks.append(
                DraftChampionPick(
                    rank=len(picks) + 1,
                    champion_id=info.id,
                    champion_key=info.key,
                    champion_name=info.name,
                    icon_url=info.icon_url,
                    archetype=info.primary_archetype,
                    role=ROLE_LABELS_ES.get(role, role),
                    comp_tags=info.comp_tags,
                    reason=reason,
                    short_reason=short,
                )
            )
        return picks

    def build_lobby_role_suggestions(self) -> dict[str, list[DraftChampionPick]]:
        """Generate Blitz-style meta pick suggestions per role for the Idle Lobby Hub."""
        out: dict[str, list[DraftChampionPick]] = {}
        for role, pool in ROLE_CHAMPION_POOLS.items():
            role_label = ROLE_LABELS_ES.get(role, role)
            picks: list[DraftChampionPick] = []
            for idx, cid in enumerate(pool[:6], start=1):
                info = self.ddragon.get_champion(cid)
                if not info:
                    continue
                tags_preview = " · ".join(info.comp_tags[:2]) if info.comp_tags else info.primary_archetype
                picks.append(
                    DraftChampionPick(
                        rank=idx,
                        champion_id=info.id,
                        champion_key=info.key,
                        champion_name=info.name,
                        icon_url=info.icon_url,
                        archetype=info.primary_archetype,
                        role=role_label,
                        comp_tags=info.comp_tags,
                        reason=f"Pick meta fuerte en {role_label} ({tags_preview})",
                        short_reason=tags_preview,
                    )
                )
            out[role] = picks
        return out

    # ------------------------------------------------------------------
    # SUB-STATE A: CHAMPION PICK RECOMMENDATIONS
    # ------------------------------------------------------------------
    def _build_pick_recommendation(
        self,
        session: ChampSelectSessionData,
        favorite_keys: set[str] | None = None,
    ) -> DraftRecommendationData:
        fav_keys = favorite_keys or set()
        role = (session.assigned_position or "middle").lower()
        if role not in ROLE_CHAMPION_POOLS:
            role = "middle"

        ally_champs = [
            info
            for m in session.my_team
            if (not m.is_local_player) and m.champion_id > 0 and (info := self.ddragon.get_champion_by_key(m.champion_id))
        ]
        enemy_champs = [
            info
            for m in session.their_team
            if m.champion_id > 0 and (info := self.ddragon.get_champion_by_key(m.champion_id))
        ]

        # 1. Detect team composition gaps
        ad_count = sum(1 for c in ally_champs if "AD" in c.comp_tags)
        ap_count = sum(1 for c in ally_champs if "AP" in c.comp_tags)
        tank_count = sum(1 for c in ally_champs if "TANK" in c.comp_tags)
        cc_count = sum(1 for c in ally_champs if "CC" in c.comp_tags or "ENGAGE" in c.comp_tags)
        peel_count = sum(1 for c in ally_champs if "PEEL" in c.comp_tags)

        enemy_has_dive = any(_normalize_key(c.id) in _ASSASSIN_DIVE_CHAMPIONS or "ENGAGE" in c.comp_tags for c in enemy_champs)
        enemy_ad_count = sum(1 for c in enemy_champs if "AD" in c.comp_tags and "AP" not in c.comp_tags)
        enemy_ap_count = sum(1 for c in enemy_champs if "AP" in c.comp_tags and "AD" not in c.comp_tags)
        enemy_tank_count = sum(1 for c in enemy_champs if "TANK" in c.comp_tags)
        enemy_poke_count = sum(1 for c in enemy_champs if "POKE" in c.comp_tags or _normalize_key(c.id) in _POKE_CHAMPIONS)

        needed_tags: set[str] = set()
        team_needs: list[str] = []

        if ap_count == 0 and ad_count >= 1:
            needed_tags.add("AP")
            team_needs.append("Falta daño AP")
        if ad_count == 0 and ap_count >= 2:
            needed_tags.add("AD")
            team_needs.append("Falta daño AD")
        if tank_count == 0 and role in {"top", "jungle", "utility"}:
            needed_tags.add("TANK")
            team_needs.append("Falta Frontline / Tanque")
        if cc_count <= 1:
            needed_tags.add("CC")
            team_needs.append("Falta CC / Iniciación")
        if enemy_has_dive and peel_count == 0:
            needed_tags.add("PEEL")
            team_needs.append("Conviene Peel / Disengage")
        if enemy_poke_count >= 2:
            needed_tags.add("ENGAGE")
            team_needs.append("Engage contra poke enemigo")
        if enemy_ad_count >= 3:
            team_needs.append("Enemigo Full AD (Armadura fuerte)")
        if enemy_ap_count >= 3:
            team_needs.append("Enemigo Full AP (MR fuerte)")
        if enemy_tank_count >= 2:
            team_needs.append("Enemigo con varios tanques")

        if not team_needs:
            team_needs.append("Composición equilibrada")

        # 2. Exclude already picked & banned champions
        unavailable = {_normalize_key(b) for b in session.bans}
        for c in ally_champs + enemy_champs:
            unavailable.add(_normalize_key(c.id))
            unavailable.add(_normalize_key(c.name))

        # 3. Score candidates for assigned role
        pool = ROLE_CHAMPION_POOLS[role]
        scored: list[tuple[float, DraftChampionPick]] = []

        for champ_id in pool:
            info = self.ddragon.get_champion(champ_id)
            if not info:
                continue
            norm_id = _normalize_key(info.id)
            if norm_id in unavailable or _normalize_key(info.name) in unavailable:
                continue

            score = 10.0
            reasons: list[str] = []
            short_parts: list[str] = []

            if "AP" in needed_tags and "AP" in info.comp_tags:
                score += 8.0
                reasons.append("Aporta daño AP que falta")
                short_parts.append("Daño AP")
            if "AD" in needed_tags and "AD" in info.comp_tags:
                score += 7.5
                reasons.append("Equilibra con daño AD")
                short_parts.append("Daño AD")
            if "TANK" in needed_tags and "TANK" in info.comp_tags:
                score += 8.0
                reasons.append("Aporta Frontline tanque")
                short_parts.append("Frontline")
            if "CC" in needed_tags and ("CC" in info.comp_tags or "ENGAGE" in info.comp_tags):
                score += 5.5
                reasons.append("añade CC e iniciación")
                short_parts.append("+CC")
            if "PEEL" in needed_tags and "PEEL" in info.comp_tags:
                score += 6.0
                reasons.append("buen peel/disengage")
                short_parts.append("Disengage")
            if "ENGAGE" in needed_tags and "ENGAGE" in info.comp_tags:
                score += 6.5
                reasons.append("iniciación fuerte contra poke enemigo")
                short_parts.append("Engage vs Poke")
            if enemy_ad_count >= 3 and norm_id in {"malphite", "ornn", "amumu", "sejuani", "braum", "leona", "lissandra"}:
                score += 8.0
                reasons.append("castiga composición rival Full AD")
                short_parts.append("Anti Full AD")
            if enemy_ap_count >= 3 and norm_id in {"galio", "morgana", "lulu", "ornn", "shen"}:
                score += 8.0
                reasons.append("gran resistencia contra composición Full AP")
                short_parts.append("Anti Full AP")
            if enemy_tank_count >= 2 and norm_id in {"vayne", "lillia", "gwen", "mordekaiser", "darius", "kaisa", "brand", "orianna"}:
                score += 7.5
                reasons.append("derrite la doble frontline enemiga")
                short_parts.append("Anti-Tanques")

            # Direct matchup counter bonuses against visible enemies
            for enemy in enemy_champs:
                ekey = _normalize_key(enemy.id)
                counter_note = MATCHUP_COUNTERS.get(ekey, {}).get(norm_id)
                if counter_note:
                    score += 9.0
                    reasons.append(counter_note)
                    short_parts.append(f"vs {enemy.name}")

            if norm_id in fav_keys:
                score += 5.5
                reasons.append("está en tus campeones favoritos")
                short_parts.append("Favorito")

            if not reasons:
                reasons.append(f"Pick sólido y seguro para {ROLE_LABELS_ES.get(role, role)}")
                short_parts.append("Pick seguro")

            reason_text = " + ".join(reasons[:2])
            reason_text = reason_text[0].upper() + reason_text[1:]
            short_reason = " · ".join(short_parts[:2])

            scored.append(
                (
                    score,
                    DraftChampionPick(
                        rank=1,
                        champion_id=info.id,
                        champion_key=info.key,
                        champion_name=info.name,
                        icon_url=info.icon_url,
                        archetype=info.primary_archetype,
                        role=ROLE_LABELS_ES.get(role, role),
                        comp_tags=info.comp_tags,
                        reason=reason_text,
                        short_reason=short_reason,
                    ),
                )
            )

        scored.sort(key=lambda pair: pair[0], reverse=True)
        top_picks: list[DraftChampionPick] = []
        for idx, (_, pick) in enumerate(scored[:6], start=1):
            top_picks.append(pick.model_copy(update={"rank": idx}))

        return DraftRecommendationData(
            substate="PICK",
            session=session,
            team_needs=team_needs[:3],
            pick_recommendations=top_picks,
        )

    # ------------------------------------------------------------------
    # SUB-STATE B: REACTIVE RUNES, SUMMONER SPELLS, STARTERS & LV.1 SKILL
    # ------------------------------------------------------------------
    async def _build_locked_recommendation(
        self,
        session: ChampSelectSessionData,
        riot_recommended_pages: list[dict] | None = None,
    ) -> DraftRecommendationData:
        champ = self.ddragon.get_champion_by_key(session.my_champion_id)
        if champ is None and session.my_champion_name:
            champ = self.ddragon.get_champion(session.my_champion_name)

        role = (session.assigned_position or "middle").lower()
        enemy_names = [m.champion_name for m in session.their_team if m.champion_name]

        archetype: ArchetypeTag = champ.primary_archetype if champ else "AD_CARRY"
        champ_norm = _normalize_key(champ.id if champ else session.my_champion_name)
        if role == "utility" and archetype != "TANK":
            if champ_norm in _TRUE_ENCHANTER_CHAMPIONS or (champ and champ.tags and champ.tags[0] == "Support"):
                archetype = "ENCHANTER_SUPPORT"
            else:
                archetype = "AP_MAGE"
        elif role == "middle" and champ_norm in _BURST_ELECTROCUTE_MAGES:
            archetype = "AP_ASSASSIN"

        rune_options = self.build_rune_options(
            champion_id=champ.id if champ else "Jinx",
            champion_name=champ.name if champ else (session.my_champion_name or "Campeón"),
            archetype=archetype,
            enemy_names=enemy_names,
            riot_recommended_pages=riot_recommended_pages,
        )
        rune_page = rune_options[0] if rune_options else None
        spells, spell_note = self.recommend_summoner_spells(role=role, archetype=archetype, enemy_names=enemy_names)
        starter_plan = await self.build_starter_plan(
            champion_id=champ.id if champ else "Jinx",
            archetype=archetype,
            role=role,
            enemy_names=enemy_names,
        )

        return DraftRecommendationData(
            substate="LOCKED",
            session=session,
            rune_page=rune_page,
            rune_options=rune_options,
            summoner_spells=spells,
            summoner_note=spell_note,
            starter_plan=starter_plan,
        )

    def build_rune_options(
        self,
        champion_id: str,
        champion_name: str,
        archetype: ArchetypeTag,
        enemy_names: list[str],
        riot_recommended_pages: list[dict] | None = None,
    ) -> list[RunePageRecommendation]:
        """Build 2-3 selectable playstyle rune pages ranked dynamically against visible enemies."""
        norm = _normalize_key(champion_id)

        # Collect candidate raw templates: (template_tuple, origin_label)
        raw_candidates: list[tuple[tuple[int, int, list[int], int, list[int], list[int]], str]] = []
        seen_keystones: set[int] = set()

        # 1. All unique official Riot LCU live-patch recommended pages (usually 2-3 playstyles!)
        for page_tuple in self._extract_all_riot_rune_pages(riot_recommended_pages):
            ks = page_tuple[1]
            if ks not in seen_keystones:
                seen_keystones.add(ks)
                raw_candidates.append((page_tuple, "Riot LCU"))

        # 2. Champion-specific curated meta page (if its keystone isn't already included)
        if norm in CHAMPION_RUNE_OVERRIDES:
            tpl = CHAMPION_RUNE_OVERRIDES[norm]
            if tpl[1] not in seen_keystones:
                seen_keystones.add(tpl[1])
                raw_candidates.append((tpl, "Meta Parche"))

        # 3. Complementary archetype playstyle options up to 3 distinct keystones
        for alt_tpl in ARCHETYPE_ALT_RUNES.get(archetype, []):
            if len(raw_candidates) >= 3:
                break
            if alt_tpl[1] not in seen_keystones:
                seen_keystones.add(alt_tpl[1])
                raw_candidates.append((alt_tpl, "Estilo alternativo"))

        if not raw_candidates:
            raw_candidates.append((ARCHETYPE_RUNE_TEMPLATES[archetype], "Estándar"))

        # Analyze visible enemy composition to rank which playstyle fits THIS match best
        tank_enemies = [
            n
            for n in enemy_names
            if (ci := self.ddragon.get_champion(n)) is not None and "TANK" in ci.comp_tags
        ]
        poke_enemies = [n for n in enemy_names if _normalize_key(n) in _POKE_CHAMPIONS]
        burst_enemies = [n for n in enemy_names if _normalize_key(n) in _ASSASSIN_DIVE_CHAMPIONS]
        cc_enemies = [n for n in enemy_names if _normalize_key(n) in _HIGH_CC_CHAMPIONS]
        squishy_count = max(0, len(enemy_names) - len(tank_enemies))

        scored_pages: list[tuple[float, RunePageRecommendation]] = []
        for idx, (tpl, origin) in enumerate(raw_candidates[:3]):
            page = self._materialize_reactive_rune_page(
                template=tpl,
                champion_name=champion_name,
                archetype=archetype,
                enemy_names=enemy_names,
                origin_label=origin,
                tank_count=len(tank_enemies),
                poke_enemies=poke_enemies,
                burst_enemies=burst_enemies,
                cc_enemies=cc_enemies,
            )

            ks = page.keystone.id
            score = 50.0 - idx * 2.5  # Slight preference for Riot/curated primary pick when lobby is empty
            matchup_reason = _KEYSTONE_PLAYSTYLE.get(ks, ("Estándar", "Opción sólida para tu campeón"))[1]

            if enemy_names:
                if ks == 8010:  # Conquistador
                    if len(tank_enemies) >= 2:
                        score += 18.0
                        matchup_reason = f"Óptima contra {len(tank_enemies)} tanques ({', '.join(tank_enemies[:2])})"
                    elif len(tank_enemies) == 0:
                        score -= 6.0
                        matchup_reason = "Mejor si el rival tiene luchadores/tanques largos"
                elif ks in {8112, 8128, 9923}:  # Electrocutar / Burst
                    if len(tank_enemies) <= 1 and squishy_count >= 2:
                        score += 15.0
                        matchup_reason = "Máximo burst contra equipo enemigo frágil"
                    elif len(tank_enemies) >= 2:
                        score -= 5.0
                        matchup_reason = "Burst para eliminar carries; pierde valor ante tanques"
                elif ks in {8229, 8992}:  # Cometa / Toque de la Muerte Ígnea
                    if len(poke_enemies) >= 1 or len(tank_enemies) == 1:
                        score += 11.0
                        matchup_reason = "Excelente desgaste y presión constante en línea"
                    else:
                        score += 7.0
                elif ks in {8021, 8437, 8465}:  # Fleet / Grasp / Guardian
                    if len(poke_enemies) >= 2 or len(burst_enemies) >= 2:
                        score += 13.0
                        matchup_reason = "Mayor supervivencia contra el poke/burst rival"
                elif ks == 8230:  # Phase Rush
                    if len(cc_enemies) >= 2:
                        score += 11.0
                        matchup_reason = "Gran movilidad para escapar del CC enemigo"

            scored_pages.append(
                (score, page.model_copy(update={"matchup_reason": matchup_reason}))
            )

        scored_pages.sort(key=lambda pair: pair[0], reverse=True)
        final_options: list[RunePageRecommendation] = []
        for idx, (_, p) in enumerate(scored_pages):
            final_options.append(p.model_copy(update={"recommended_for_match": idx == 0}))
        return final_options

    def build_reactive_runes(
        self,
        champion_id: str,
        champion_name: str,
        archetype: ArchetypeTag,
        enemy_names: list[str],
        riot_recommended_pages: list[dict] | None = None,
    ) -> RunePageRecommendation:
        options = self.build_rune_options(
            champion_id=champion_id,
            champion_name=champion_name,
            archetype=archetype,
            enemy_names=enemy_names,
            riot_recommended_pages=riot_recommended_pages,
        )
        return options[0]

    def _materialize_reactive_rune_page(
        self,
        template: tuple[int, int, list[int], int, list[int], list[int]],
        champion_name: str,
        archetype: ArchetypeTag,
        enemy_names: list[str],
        origin_label: str,
        tank_count: int,
        poke_enemies: list[str],
        burst_enemies: list[str],
        cc_enemies: list[str],
    ) -> RunePageRecommendation:
        primary_id, keystone_id, primary_ids, sub_id, sub_ids, shards = (
            template[0],
            template[1],
            list(template[2]),
            template[3],
            list(template[4]),
            list(template[5]),
        )

        adaptations: list[str] = []
        if origin_label:
            adaptations.append(origin_label)

        if len(cc_enemies) >= 2:
            shards[2] = 5013
            if sub_id == 8400 and len(sub_ids) >= 2:
                sub_ids[1] = 8242
            adaptations.append(f"Tenacidad vs CC ({', '.join(cc_enemies[:2])})")

        if len(poke_enemies) >= 2 or (poke_enemies and archetype in {"AD_BRUISER", "TANK"}):
            if primary_id == 8400 and len(primary_ids) >= 2:
                primary_ids[1] = 8444
            elif sub_id == 8400 and len(sub_ids) >= 1:
                sub_ids[0] = 8444
            if shards[2] != 5013:
                shards[2] = 5011
            adaptations.append(f"Segundo Aire vs {poke_enemies[0]}")
        elif burst_enemies and (primary_id == 8400 or sub_id == 8400):
            if primary_id == 8400 and len(primary_ids) >= 2:
                primary_ids[1] = 8473
            elif sub_id == 8400 and len(sub_ids) >= 1:
                sub_ids[0] = 8473
            adaptations.append(f"Coraza Ósea vs {burst_enemies[0]}")

        if primary_id == 8000 and tank_count >= 2 and len(primary_ids) >= 3:
            primary_ids[2] = 8017
            adaptations.append("Corte vs tanques")

        primary_tree = self.ddragon.get_rune_tree(primary_id)
        sub_tree = self.ddragon.get_rune_tree(sub_id)
        keystone_node = self.ddragon.get_rune(keystone_id, slot_type="keystone")
        playstyle_label = _KEYSTONE_PLAYSTYLE.get(keystone_id, ("Estándar", ""))[0]
        selected_perks = [keystone_id, *primary_ids, *sub_ids, *shards]

        return RunePageRecommendation(
            page_name=f"LoL Assistant: {champion_name} ({playstyle_label})",
            playstyle_label=playstyle_label,
            primary_tree_id=primary_id,
            primary_tree_name=primary_tree.name,
            primary_tree_icon=primary_tree.icon_url,
            sub_tree_id=sub_id,
            sub_tree_name=sub_tree.name,
            sub_tree_icon=sub_tree.icon_url,
            keystone=keystone_node,
            primary_runes=[self.ddragon.get_rune(rid, slot_type="primary") for rid in primary_ids],
            secondary_runes=[self.ddragon.get_rune(rid, slot_type="secondary") for rid in sub_ids],
            shards=[self.ddragon.get_rune(sid, slot_type="shard") for sid in shards],
            selected_perk_ids=selected_perks,
            adaptation_note=" · ".join(adaptations[:3]) if adaptations else "Página óptima para el matchup",
        )

    def _extract_all_riot_rune_pages(
        self,
        riot_pages: list[dict] | None,
    ) -> list[tuple[int, int, list[int], int, list[int], list[int]]]:
        """Parse all valid official Riot LCU recommended rune pages (usually 2-3 distinct keystones)."""
        if not riot_pages:
            return []

        valid_pages: list[tuple[int, int, list[int], int, list[int], list[int]]] = []
        for page in riot_pages:
            if not isinstance(page, dict):
                continue
            primary_id = int(page.get("primaryPerkStyleId") or page.get("primaryStyleId") or 0)
            sub_id = int(page.get("secondaryPerkStyleId") or page.get("subStyleId") or 0)
            raw_perks = page.get("perks") or page.get("selectedPerkIds") or []
            perk_ids: list[int] = []
            for p in raw_perks:
                if isinstance(p, dict) and p.get("id"):
                    perk_ids.append(int(p["id"]))
                elif isinstance(p, (int, str)) and str(p).isdigit():
                    perk_ids.append(int(p))
            if primary_id > 0 and sub_id > 0 and len(perk_ids) >= 9:
                valid_pages.append(
                    (primary_id, perk_ids[0], perk_ids[1:4], sub_id, perk_ids[4:6], perk_ids[6:9])
                )
        return valid_pages

    def recommend_summoner_spells(
        self,
        role: str,
        archetype: ArchetypeTag,
        enemy_names: list[str],
    ) -> tuple[list[SummonerSpellInfo], str]:
        cc_count = sum(1 for n in enemy_names if _normalize_key(n) in _HIGH_CC_CHAMPIONS)
        burst_count = sum(1 for n in enemy_names if _normalize_key(n) in _ASSASSIN_DIVE_CHAMPIONS)

        first = "flash"
        second = "teleport"
        note = "Destello + Teleportar para presión de mapa"

        if role == "jungle":
            second = "smite"
            note = "Castigo obligatorio para jungla y objetivos"
        elif role == "bottom":
            if cc_count >= 2:
                second = "cleanse"
                note = "Limpiar clave contra el alto CC enemigo"
            elif burst_count >= 2:
                second = "barrier"
                note = "Barrera para sobrevivir al burst asesino"
            else:
                second = "barrier"
                note = "Barrera para ganar 2v2 en bot"
        elif role == "utility":
            if burst_count >= 1:
                second = "exhaust"
                note = "Extenuar para frenar el burst enemigo"
            else:
                second = "ignite"
                note = "Prender para presión de kill y heridas graves"
        elif role == "middle":
            if cc_count >= 2:
                second = "cleanse"
                note = "Limpiar te salva de cadenas de CC"
            elif archetype in {"AP_ASSASSIN", "AD_ASSASSIN"}:
                second = "ignite"
                note = "Prender para maximizar presión de kill en línea"
            else:
                second = "teleport"
                note = "Teleportar para controlar oleadas y escalar"
        else:  # top
            second = "teleport"
            note = "Teleportar para tempo en línea y peleas de dragón"

        spells = []
        for key in (first, second):
            sid, name, icon_key = SUMMONER_SPELLS[key]
            spells.append(
                SummonerSpellInfo(
                    id=sid,
                    name=name,
                    icon_url=self.ddragon.get_summoner_icon_url(icon_key),
                )
            )
        return spells, note

    async def build_starter_plan(
        self,
        champion_id: str,
        archetype: ArchetypeTag,
        role: str,
        enemy_names: list[str],
    ) -> StarterPlan:
        """Build 500g starting item package + Level 1 skill recommendation (Min 0:00)."""
        enemy_keys = {_normalize_key(n) for n in enemy_names}
        has_poke = any(k in _POKE_CHAMPIONS for k in enemy_keys)
        has_heavy_melee = any(k in _ASSASSIN_DIVE_CHAMPIONS or k in {"darius", "aatrox", "leona", "nautilus"} for k in enemy_keys)

        items: list[StarterItemInfo] = []
        starter_note = "Salida estándar de 500g"

        if role == "jungle":
            pet_id = 1103 if archetype == "TANK" else (1102 if archetype in {"AP_MAGE", "AP_ASSASSIN"} else 1101)
            items = [self.ddragon.get_starter_item(pet_id, 1), self.ddragon.get_starter_item(2003, 1)]
            starter_note = "Mascota de jungla + Poción (500g)"
        elif role == "utility" or archetype == "ENCHANTER_SUPPORT":
            items = [self.ddragon.get_starter_item(3865, 1), self.ddragon.get_starter_item(2003, 2)]
            starter_note = "Atlas Mundial + 2 Pociones para soporte"
        elif archetype in {"TANK", "AD_BRUISER"} and has_poke:
            items = [self.ddragon.get_starter_item(1054, 1), self.ddragon.get_starter_item(2003, 1)]
            starter_note = "Escudo de Doran para aguantar el poke enemigo"
        elif archetype in {"AP_MAGE", "AP_ASSASSIN"}:
            items = [self.ddragon.get_starter_item(1056, 1), self.ddragon.get_starter_item(2003, 2)]
            starter_note = "Anillo de Doran + 2 Pociones para maná y daño AP"
        else:
            items = [self.ddragon.get_starter_item(1055, 1), self.ddragon.get_starter_item(2003, 1)]
            starter_note = "Espada de Doran + Poción para dominar intercambios"

        total_cost = sum(it.cost * it.count for it in items)

        # Level 1 Skill with official spell name & icon from Data Dragon
        norm = _normalize_key(champion_id)
        spells_map = await self.ddragon.get_champion_spells(champion_id)

        spec = LEVEL_ONE_SKILL_MAP.get(norm)
        if spec:
            default_key, default_note, alt_key, alt_note = spec
            if alt_key and alt_note and (has_poke if norm == "darius" else has_heavy_melee):
                chosen_key: Literal["Q", "W", "E"] = alt_key
                skill_note = alt_note
            else:
                chosen_key = default_key
                skill_note = default_note
        else:
            chosen_key = "Q"
            skill_note = "Sube Q en nivel 1 para controlar la oleada e intercambiar"

        spell_info = spells_map.get(chosen_key)
        level_one = LevelOneSkillPlan(
            key=chosen_key,
            spell_name=spell_info.name if spell_info else f"Habilidad {chosen_key}",
            icon_url=spell_info.icon_url if spell_info else self.ddragon.get_champion_icon_url(champion_id),
            note=skill_note,
        )

        return StarterPlan(
            items=items,
            total_cost=total_cost,
            note=starter_note,
            level_one_skill=level_one,
        )
