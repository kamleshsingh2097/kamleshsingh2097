"""The ingredients a visitor can toss into the hearthfire, and what each one does to the flames.

Every ingredient is a fixed entry in this table, so a visitor can only ever pick from the
list: nothing a visitor types is ever drawn or run.
"""

from __future__ import annotations

from dataclasses import dataclass

POT_SIZE = 5            # the fire remembers this many ingredients; the oldest burns away


@dataclass(frozen=True)
class Ingredient:
    key: str
    label: str
    word: str                      # how the fire is described: "The fire burns <word>"
    effect: str                    # short line printed on the jar
    flame: tuple[str, str, str]    # outer, middle and inner flame colours
    height: float = 1.0            # how tall its flame grows
    sparks: int = 0                # extra sparks it throws
    coals: float = 0.0             # how much it cools the fire (0 = not at all)
    calm: float = 1.0              # >1 makes its flame flicker slower


INGREDIENTS: dict[str, Ingredient] = {i.key: i for i in (
    Ingredient("copper-dust", "copper dust", "emerald", "emerald flames",
               ("#1FAE7C", "#4FE3A8", "#C9FFE8")),
    Ingredient("moonpetal", "moonpetal", "violet", "pale violet flames",
               ("#8C6FD1", "#B999F2", "#EBDDFF")),
    Ingredient("pinecone", "pinecone", "bright", "bright sparks",
               ("#FF8A1F", "#FFC845", "#FFF3B0"), sparks=9),
    Ingredient("silverleaf", "silverleaf", "white-gold", "white-gold flames",
               ("#E8C766", "#FFF0B5", "#FFFFFF")),
    Ingredient("frostroot", "frostroot", "ice-blue", "ice-blue flames",
               ("#3B9BD6", "#7CC8EE", "#E3F6FF")),
    Ingredient("dragon-scale", "dragon scale", "crimson", "a tall crimson flame",
               ("#B3262F", "#E5483F", "#FFB49A"), height=1.25),
    Ingredient("elderwood", "elderwood", "amber", "a calm amber glow",
               ("#B8691C", "#D9923A", "#F2C27A"), height=0.9, calm=1.8),
    Ingredient("spring-water", "spring water", "cool", "cools it to coals",
               ("#6B8FB0", "#9FBBD3", "#DCE9F5"), height=0.0, coals=0.9),
)}

ORDER = list(INGREDIENTS)       # the order they sit on the shelf


def parse(name: str) -> str | None:
    """Turn 'Copper Dust', 'copper_dust' or 'copper-dust' into a known key, or None."""
    key = " ".join(name.lower().replace("_", " ").replace("-", " ").split()).replace(" ", "-")
    return key if key in INGREDIENTS else None
