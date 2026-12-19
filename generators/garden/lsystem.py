"""A small stochastic L-system that grows twigs.

An L-system is a tiny grammar: start from an axiom, rewrite symbols with rules a
few times, then let a "turtle" walk the resulting string and draw it.

    F      step forward (draws a wood segment)
    + / -  turn right / left
    [ / ]  remember / restore the turtle (opens and closes a fork)
    A      a growing tip: rewritten while growing, a leaf once growth stops

Rules are chosen at random (with weights) from a seeded generator, so every twig
is a little different while the whole tree stays reproducible.

Technique after Aristid Lindenmayer (1968); the branching-tree idea is the same
one described in Alex Bespoyasov's "Generating Trees on Canvas using TypeScript and OOP".
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

AXIOM = "A"

# symbol -> ((weight, replacement), ...)
RULES = {
    "A": ((5, "F[+A][-A]"), (2, "F[+A]A"), (2, "F[-A]A"), (1, "FA")),
}


@dataclass
class Twig:
    # (x1, y1, x2, y2, depth) wood segments; depth 0 is the thickest
    segments: list = field(default_factory=list)
    # (x, y, heading_degrees) one entry per growing tip
    tips: list = field(default_factory=list)


def expand(iterations: int, rng: random.Random, axiom: str = AXIOM) -> str:
    """Rewrite the axiom `iterations` times, picking rules by weight."""
    program = axiom
    for _ in range(iterations):
        out = []
        for symbol in program:
            options = RULES.get(symbol)
            if not options:
                out.append(symbol)
                continue
            pick = rng.uniform(0, sum(weight for weight, _ in options))
            for weight, replacement in options:
                pick -= weight
                if pick <= 0:
                    out.append(replacement)
                    break
            else:
                out.append(options[-1][1])
        program = "".join(out)
    return program


def _wrap(angle: float) -> float:
    """Map any angle to the range [-180, 180)."""
    return (angle + 180.0) % 360.0 - 180.0


def draw(program: str, origin: tuple[float, float], heading: float, step: float,
         rng: random.Random, spread: float = 26.0, jitter: float = 9.0,
         decay: float = 0.8, pull: float = 0.07) -> Twig:
    """Walk the turtle over `program`.

    heading is in degrees, 0 = straight up, positive = clockwise (screen coords).
    decay shortens each nested branch; pull bends segments back towards the light.
    """
    x, y = origin
    stack: list[tuple[float, float, float, int]] = []
    depth = 0
    twig = Twig()
    for symbol in program:
        if symbol == "F":
            length = step * (decay ** depth) * rng.uniform(0.85, 1.15)
            radians = math.radians(heading)
            nx = x + math.sin(radians) * length
            ny = y - math.cos(radians) * length
            twig.segments.append((x, y, nx, ny, depth))
            x, y = nx, ny
            heading -= _wrap(heading) * pull
        elif symbol == "+":
            heading += spread + rng.uniform(-jitter, jitter)
        elif symbol == "-":
            heading -= spread + rng.uniform(-jitter, jitter)
        elif symbol == "[":
            stack.append((x, y, heading, depth))
            depth += 1
        elif symbol == "]":
            x, y, heading, depth = stack.pop()
        elif symbol == "A":
            twig.tips.append((x, y, heading))
    return twig


def grow(iterations: int, origin: tuple[float, float], heading: float,
         step: float, seed: int) -> Twig:
    """Convenience: expand and draw one twig from a seed."""
    rng = random.Random(seed)
    return draw(expand(iterations, rng), origin, heading, step, rng)
