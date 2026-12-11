<!-- license: ODbL-1.0 -->
<!-- Written from eqoa-server's buff rules (internal/entity/buffline.go, procpick.go, hot.go, enchanter.go,
consumable.go, regen.go; tools/stacking_t277_20261122.py), as eqoaclassic.com runs them in December 2026. -->

# Buff stacking on Classic

## How buff stacking works
On Classic, buffs are grouped into lines: the ranks of one buff (Courage, Center, Daring and so on) are one line, and
only the best of a line counts on a character. A stronger rank landing on you takes the weaker one off. A weaker rank
cast on top of a stronger one doesn't take, and the caster is told in red. Recasting the same spell refreshes it.
Buffs from different lines all stack, so stats from different buffs add up.

The rule follows the players' Ability Stacking Guide written after Class Balancing (2006): buffs fall into four
categories, target (single target), self, group/AoE and form, and you can have one of each category for each stat.

## Do buffs from different classes stack
Yes. Each class's buffs are lines of their own, so a cleric's HP buff and a druid's HP buff both count, and so do a
shaman's and an alchemist's stat buffs. Only buffs from the same line replace each other.

## Do single target, self and group buffs stack
For most buffs, yes: a self buff and a group buff that raise the same stat both count, since they're different
categories. The exceptions are the cleric, druid, alchemist and shaman lines listed under "Buff stacking exceptions",
where a class's single and group forms are one line and only the best counts.

## Buff stacking exceptions
These follow the Ability Stacking Guide's exceptions:
1. Cleric and druid AC and HP buffs: a class's single target and group forms are one line, so they don't stack with
   each other, but they do stack with the other class's. The cleric's Courage to Order line and its group line (Group
   Courage to United Faith) are one line; the druid's Woodskin to Natureskin line and its group forms (Group Woodskin
   to Group Natureskin, Group Blessing, Vitae's Blessing) are one line.
2. Alchemist and shaman stat buffs: the same rule. The alchemist's Clever Thought and Focused Intent lines each go
   with their group forms; the shaman's Finesse and Tribal Toughness lines go with their group forms and Tribal Spirit.
   Concentration and Inspiration, the level 60 AoE Character Masteries, are lines of their own.
3. Enchanter power regen: the single target clarity line and the Empathy CM's group forms stack, one of each.
4. Form of the Master and Wolf's Instinct stack with self, target and group buffs.
5. Werehunter buffs: the tank and melee ones (Blessing of Valentina, Troka's Blessing) count as form buffs; the caster
   and priest ones (Blessing of Yazmina, Blessing of Luludja) count as self buffs.
6. The short 12 to 24 second AC buffs in the taunt paths are one line among themselves, so two taunts' AC don't add
   up, but they stack with self and group AC buffs.
7. Necromancer damage over time: every DoT on a creature ticks.
8. Lycan (were) buffs, racial Character Masteries and master class buffs stack with everything (Pure Heart, Nine
   Lives, Barkskin, Deathless, Living Stone, Leadership, Guided Meditation, Catnip and the were abilities).

## Do resist buffs stack
The cleric's poison and disease resist line (Endure Ailment to Consume Affliction) sits inside its all-resist line
(Elemental Ward to Mega's Clutch Ward). Both stay on: for a resist they share, only the stronger counts, and the other
resists of the all-resist buff still count. One that would add nothing over the other doesn't take.

## Do proc buffs and damage shields stack
Only one offensive proc buff works at a time: at each melee hit, only the top-ranked proc buff fires. The others stay
on (icon, timer and their stats) and start working again once the top one wears off. Ranking: Crusader's Aura first,
then a master class ability (your own before someone else's), then an epic proc, then the higher level, then the
stronger proc. A weapon's own proc is separate and stacks with a spell proc. Damage shields and other "when hit"
procs work the same way: only one at a time.

## Do heals over time and power regen buffs stack
Heals over time don't add up: with a stronger one on you, a weaker one does nothing; a stronger one replaces a weaker
one. The enchanter clarity line (Breeze, Intuition, Clarity, Lucidity, Tranquility, and the group Empathic forms) works
the same way, with two slots: one single target clarity and one Empathy CM group form can be on together. Mana Flow,
the Power Flow, Tide, Wave and Flood bursts and bard songs aren't part of the clarity line and add to it.

## Do food and drink buffs stack
You have one meal slot and one drink slot: a drink adds its power regen next to a meal's, and a new meal replaces the
old one. Food and drink take a 1 second cast with a 2 second recast, and their lasting buff ends the moment you make or
take a hostile action. They can be used in combat.

## Diminishing returns on PoT and HoT gear
Power over time (PoT) and health over time (HoT) on worn gear have diminishing returns: the item with the most PoT
counts in full, the second best counts at 40% (rounded down), and every further PoT item adds only 1, however much it
has. HoT gear works the same way. For example, three items of 25 PoT give 25 + 10 + 1 = 36 PoT, not 75. So past two
PoT items, extra PoT gear is almost wasted; pick gear for its other stats instead.

## How HP and power regen work
Every character regenerates on its own, ticking every 6 seconds: its base PoT is its maximum power divided by 50
(rounded down, at least 1), and its base HoT is its maximum hit points divided by 50. Gear (with the diminishing
returns above) and food and drink add to that. Each point of PoT is 1 power a tick, and each point of HoT is 1 hit
point a tick. Regen keeps ticking during a fight. Heals over time from spells and songs tick on their own and aren't
part of this.

## Do debuffs on creatures stack
Only the best of a debuff line counts on a creature: the five ranks of an arcane resist debuff like the Paralytic line
don't add up. Damage over time spells all tick.

## Do pet buffs stack
A pet keeps only the best of each buff line too.
