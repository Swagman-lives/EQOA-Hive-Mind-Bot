<!-- license: ODbL-1.0 -->
<!-- Written from eqoa-server's stat and combat rules (internal/entity/stats.go, offence.go, defence.go, gear.go,
proc.go, weaponproc.go, workbook.go, workbookmore.go, mastery.go, regen.go, elemental.go), as eqoaclassic.com runs
them in December 2026. Damage and resist sections give the public built-in formulas; the live server can tune them
privately. -->

# Stats and mods on Classic

## What STR (strength) does
STR (Strength) raises your melee damage, mostly the top of your hit range and a little the least you hit for. Part of power for warriors, paladins and shadow knights. Spells and abilities "based on STR" scale with it.

## What STA (stamina) does
STA (Stamina) raises your maximum hit points (see "How max HP is worked out"). Part of power for warriors, paladins, shadow knights, monks, bards, shamans and necromancers.

## What AGI (agility) does
AGI (Agility) lowers how hard creatures' melee hits you (it lowers the top of their hit), along with AC. It doesn't make you dodge hits. Part of power for rangers, bards, rogues and magicians.

## What DEX (dexterity) does
DEX (Dexterity) raises the bottom of your melee hit range, so your hits are more consistent; raises the top of your ranged (bow and thrown) damage; and raises your weapon's own proc chance. It doesn't help your defence. Part of power for rangers, monks, rogues, druids and wizards.

## What WIS (wisdom) does
WIS (Wisdom) every 7 points of WIS adds 1 to all six of your resists; raises how consistent your ranged hits are. Part of power for druids, shamans, clerics and alchemists.

## What INT (intelligence) does
INT (Intelligence) raises the chance your proc buffs fire: 25% plus 1% for every 10 INT. Part of power for magicians, necromancers, enchanters, wizards and alchemists.

## What CHA (charisma) does
CHA (Charisma) makes charm, lull and other spells that change a creature's behaviour last longer. Part of power for clerics and enchanters. Spells "based on CHA" scale with it.

## Which stats give power for each class
Each class's maximum power comes from two stats, a main one and a second one:
- Warrior, Paladin, Shadow Knight: STA, then STR.
- Ranger, Rogue: DEX, then AGI.
- Monk: DEX, then STA.
- Bard: AGI, then STA.
- Druid: WIS, then DEX.
- Shaman: WIS, then STA.
- Cleric: WIS, then CHA.
- Magician: INT, then AGI.
- Necromancer: INT, then STA.
- Enchanter: INT, then CHA.
- Wizard: INT, then DEX.
- Alchemist: INT, then WIS.

## How max power is calculated from stats
Maximum power = (28 + main stat / 10 + second stat / 20) x level, rounded down, using your class's two power stats.
For example, a level 50 wizard with 250 INT and 150 DEX has (28 + 25 + 7.5) x 50 = 3,025 power. Items and buffs that
add power directly come on top.

## How max HP is calculated from STA (stamina)
Maximum hit points = (HP factor + STA / 11) x level, rounded down. The HP factor is your class's:
- Tanks (Warrior, Paladin, Shadow Knight): 24.
- Melee (Ranger, Monk, Bard, Rogue): 16.
- Priests (Druid, Shaman, Cleric): 13.
- Casters (Magician, Necromancer, Enchanter, Wizard, Alchemist): 10.
For example, a level 60 warrior with 300 STA has (24 + 27.3) x 60 = 3,076 HP. Items' and buffs' own HP come on top,
and HP Factor masteries raise the factor (about 60 HP at level 60 per point).

## Starting stats by class and race
A new character's stats are 60 in each, plus its race's bonuses and its class's, plus 20 points you spend at creation.
Class bonuses (each class gets +15 and +10 to its two power stats, and minuses elsewhere):
- Warrior: +15 STA, +10 STR, -5 WIS, -10 INT, -10 CHA.
- Ranger: +15 DEX, +10 AGI, -5 WIS, -10 INT, -10 CHA.
- Paladin: +15 STA, +10 STR, -5 WIS, -10 INT, -10 CHA.
- Shadow Knight: +15 STA, +10 STR, -10 WIS, -5 INT, -10 CHA.
- Monk: +15 DEX, +10 STA, -5 WIS, -10 INT, -10 CHA.
- Bard: +15 AGI, +10 STA, -5 STR, -10 WIS, -10 INT.
- Rogue: +15 DEX, +10 AGI, -10 WIS, -10 INT, -5 CHA.
- Druid: +15 WIS, +10 DEX, -10 STA, -10 AGI, -5 INT.
- Shaman: +15 WIS, +10 STA, -10 STR, -5 DEX, -10 INT.
- Cleric: +15 WIS, +10 CHA, -5 AGI, -10 DEX, -10 INT.
- Magician: +15 INT, +10 AGI, -10 STR, -5 DEX, -10 CHA.
- Necromancer: +15 INT, +10 STA, -10 AGI, -5 WIS, -10 CHA.
- Enchanter: +15 INT, +10 CHA, -10 STR, -10 STA, -5 WIS.
- Wizard: +15 INT, +10 DEX, -5 STA, -10 WIS, -10 CHA.
- Alchemist: +15 INT, +10 WIS, -10 STR, -5 AGI, -10 CHA.
Race bonuses (each race's add up to 35):
- Human and Froglok: +5 to every stat.
- Elf: +10 DEX, +10 WIS, +5 INT, +10 CHA.
- Dark Elf: +5 STA, +10 DEX, +5 WIS, +15 INT.
- Gnome: +10 AGI, +10 DEX, +15 INT.
- Dwarf: +10 STR, +10 STA, +5 DEX, +10 WIS.
- Troll and Ogre: +20 STR, +15 STA.
- Barbarian: +15 STR, +10 STA, +5 DEX, +5 INT.
- Halfling: +10 STA, +10 AGI, +15 DEX.
- Erudite: +5 DEX, +10 WIS, +20 INT.

## Stat caps
Each stat counts up to 350, or 400 from level 46. Stat cap masteries raise a stat's cap. Resists count up to 315
(the most that counts, not immunity).

## Offensive mods and defensive mods (OFF MOD and DEF MOD)
OFF MOD and DEF MOD come from Character Masteries and some buffs.
- OFF MOD: each point makes your melee treat the creature you're fighting as one level lower, so its defence takes
  less off your hits. In short, it raises your relative level as an attacker.
- DEF MOD: each point makes a creature's melee on you count as if it were one level lower, so it hits you softer. In
  short, it raises your relative level as a defender.
They only change melee: not the creature's level for experience, con or spells. Training dummies ignore them.

## Damage formula: how melee, ranged and spell damage work and are calculated
This is the server's public, built-in formula. eqoaclassic.com can tune damage with a private formula on top of it,
so live numbers may differ; the exact tuning isn't public.

Melee: each hit is a random whole number between a low end and a high end, each as likely.
- D is your weapon's damage (DMG) times what its condition is worth; two-handed weapons count 21.5% more.
- High end: about 0.9 x D, plus 0.196 x STR, plus your archetype's offset, minus the creature's defence.
- Low end: a share of D that grows with DEX ((0.1657 + 0.001135 x DEX) x D), plus the offset, minus the same defence,
  never above the high end. So STR mostly raises the top, and DEX raises the bottom, making hits more consistent.
- Floor: you never hit for less than about 0.104 x DMG (x1.05 two-handed) plus 0.02 x STR.
- The creature's defence grows with its level. Casters lose more to it than tanks and melee classes, and a caster's
  hits sit lower overall. OFF MOD counts the creature as that many levels lower, so its defence takes less off.
- Monks fighting bare-handed roll on a hand-to-hand damage that grows with level: about 92 at level 10, 188 at 20,
  284 at 30, 379 at 40, 475 at 50 and 571 at 60.

Ranged (bows and thrown): the same formula with DEX in place of STR (raising the top) and WIS in place of DEX (raising
the bottom).

Spells: a damage spell does its listed figure, plus any "Increase N% based on STAT" share of the caster's stat (see
"How spells scale with stats"), then the target's resist takes its share off (see "How resists work").

## How defence against creatures works
This is the server's public, built-in formula; the live server may tune it privately. A creature's melee hit on you is
a random whole number up to a top figure. Your AC and your AGI each take a fixed amount off that top: about 0.12 per
point of AC, and a per-point AGI amount that depends on your archetype (tank, melee, priest or caster). AGI doesn't let
you dodge: every hit of a round still lands. DEX doesn't help defence. DEF MOD makes the creature hit as if it were
that many levels lower.

## How proc chance works
- Proc buffs (spells that give you a chance to proc): 25% a hit, plus 1% for every 10 INT, up to 100%. A proc that
  states its own chance keeps it. Only one offensive proc buff works at a time (see buff stacking).
- A weapon's own proc: 3% a hit, plus 1% for every 20 DEX, up to 25%, unless the weapon states its own chance (for
  example Katana of Severing's 10%). Weapon procs hit for their full figure and stack with a spell proc.

## Resist cap: 315, not immunity
The resist cap is 315 for each resist (poison, disease, fire, cold, lightning, arcane); more does nothing. 315 is the
cap, not immunity and not a 100% chance to resist: you're never immune, and a spell always does at least 1.

## How resists work: the resist formula
Every 7 WIS adds 1 to all six resists, which count up to the 315 cap.

This is the server's public, built-in formula; eqoaclassic.com chooses its resist settings and can tune them
privately, so live results may differ:
- By default a resist cuts every hit of that element: you take the damage x (350 - resist) / 350. At 0 resist you
  take it all, at 175 half, and at the 315 cap 10% (a 90% cut).
- The server can instead make a resist a chance: it holds resist/350 of the time (90% at 315), taking its cut, and
  otherwise the spell lands in full or partly.
- Some bosses (Lord Nagafen, for one) have a set share of their spells that land in full whatever your resist.
- A resist below 0 (from debuffs) makes spells hit you harder.

## How spells scale with stats
A spell or ability whose effect says "Increase N% based on STAT" adds N% of the caster's stat to its figure: Kick's
"Increase 50% based on STR" adds half the user's STR to its damage, a charm "based on CHA" lasts longer with more CHA.
Each spell's entry shows its effect line, including the stat it scales with.
