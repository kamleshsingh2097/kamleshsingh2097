# Credits and notices

## Commit-tree generator

The commit tree in this profile is built on top of the open generator in
[Marie-Lynne Block's profile repository](https://github.com/MarieLynneBlock/MarieLynneBlock).
Her README invites people to fork it and make it their own, and I'm grateful she shared it.

**What comes from her work** (adapted, with the original design kept):

- `generators/garden/tree.py` - how limbs, the trunk, twig fans, foliage, hills and the
  aurora line are drawn
- `generators/garden/lsystem.py` - the grammar, the turtle and the season palettes
- the shape of the small helpers in `generators/theme.py` (`Theme`, `svg_open`, `text`)

**What I added or replaced:**

- `generators/garden/history.py` - my own history fetcher: it works in season windows, counts
  public commits, and also reads my private contribution counts (counts only, never
  repository names)
- the cyan "fireflies" that show private work, and the rule that private activity counts for a
  quarter of its weight when sizing a limb
- the nightly and toolbox workflows, the toolbox graphic, the README, and the tests

Her repository has no licence file, so I asked her directly. She replied (December 2026) that I
am welcome to use it and that a reference is always nice, and she pointed out that L-systems are
a well-known mathematical technique. This file is that reference. If she ever prefers different
wording, I will change it.

## Name banner

The look of the name banner takes visual inspiration from the header in Marie-Lynne Block's
profile. `generators/header` draws my own hearth-themed version of it.

## Technique

The branching grammar follows Alex Bespoyasov's article
[Generating Trees on Canvas using TypeScript and OOP](https://bespoyasov.me/blog/generating-trees-on-canvas-using-typescript-and-oop/),
the same article her generator cites.

## Hearth artwork

`generators/brazier/base1200.png`, the painted clearing behind the hearth, is AI-generated art
made with Google Gemini. I resized it and removed the Gemini sparkle mark. The animated hearth
images are drawn from it by my renderer, which adds the fire, smoke and rune colours in code.

## Relic shelf artwork

`assets/relics/*.webp`, the animated shelf above the projects, is cut from an AI-generated video
made with Google Gemini. `generators/shelf/build.py` crops the five relics, crossfades each
loop, replaces the garbled plaque lettering with real text and covers the Gemini sparkle mark.

## Ingredient card artwork

`assets/cards/*.webp`, the eight clickable cards under the hearth, are cut from an AI-generated
video made with Google Gemini. `generators/cards/build.py` crops the cards, keeps each border and
its lettering still, loops the artwork forward and back, and covers the Gemini sparkle marks.

## Colours

[Nord](https://www.nordtheme.com), a public colour scheme.
