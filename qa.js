'use strict';
// Q&A content. Every answer is derived from the decompiled game code (libil2cpp, Ghidra) — `refs` lists the methods.
// Notation: STR/DMG/DEF/DEX/VIT = totals of the corresponding CommonStats FloatParameterSet; rand(a,b) = UnityEngine.Random.Range.
// Update QA_VERSION only after re-checking the answers against the new APK's code.
// 1.8.926: libil2cpp.so and global-metadata.dat are byte-identical to 1.8.914, and none of the items/effects quoted below changed.
window.QA_VERSION = '1.8.926';
window.QA = [
// ---------------------------------------------------------------- damage
{ id: 'damage', cat: 'Damage', q: 'How is attack damage calculated (STR, DMG, DEF, DEX)?', refs: ['Judgement.Judge', 'Judgement.mathDamage', 'Judgement.mathDamageRecovery'], a: `
<p>Every hit runs the same pipeline:</p>
<ol>
<li><b>Raw</b> = rand(STR × 0.5, STR) + DMG. On a Special Attack: × <code>specialDamageAmp</code>.</li>
<li><b>Mitigation</b> = max(0, target DEF − your DEX).</li>
<li><b>Damage</b> = max(<b>1</b>, Raw − Mitigation). There is always at least 1 damage.</li>
<li>Final-damage modifiers run (e.g. the target's "Reduces damage taken by X% of Defense" items), then the target's HP is reduced.</li>
<li>Reflect / leech are applied, then on-hit / on-kill item effects fire.</li>
</ol>
<p>Weapon damage <code>low–high</code> is stored as +low plus a random +rand(0, high−low) that is <b>re-rolled on every hit</b>; the same is true for armor with a DEF range (<code>defenseLow/High</code>).</p>
<p>There is <b>no hit/miss roll and no critical hit</b> anywhere in the damage code. Enemies use exactly the same formula against you.</p>
<p>Base stats: Sword STR 6 / DEX 6 / VIT 100, Axe STR 8 / DEX 4 / VIT 120, Dagger STR 4 / DEX 8 / VIT 80 (<code>SwordMasterInitial</code> etc.).</p>` },

{ id: 'dex', cat: 'Damage', q: 'What does DEX do? What does DEF do?', refs: ['Judgement.mathDamageRecovery'], a: `
<p>DEX is read in exactly one place: it cancels the defender's DEF point for point (armor penetration). DEX above the target's DEF does nothing extra.</p>
<p>DEF subtracts a flat amount from every hit you take: max(0, DEF − attacker DEX). Hits can't go below 1.</p>
<p>DEF also reduces reflect damage you take (see Reflect) and scales the "Reduces damage taken by X% of Defense" items.</p>` },

{ id: 'luck', cat: 'Damage', q: 'What does Luck do?', refs: ['ItemController.doEquip'], a: `
<p>Nothing. No game code ever reads the <code>luck</code> stat (not damage, not drops). No item in the item table has a Luck value either.</p>
<p>Trivia: <code>doEquip</code> checks <code>item.reflect &lt; 0</code> instead of <code>item.luck &lt; 0</code> before applying negative luck, so negative Luck would never be applied anyway.</p>` },

{ id: 'special', cat: 'Damage', q: 'How do Special Attacks work (damage, area, cooldown)?', refs: ['PlayerController.doSpecial', 'PlayerController.mathInternalSpecialCharge', 'PlayerController.doAreaAttack'], a: `
<ul>
<li><b>Damage</b>: a normal hit with raw damage × <code>specialDamageAmp</code> (base Sword 1.5, Axe 3, Dagger 3; items add flat, e.g. +0.3).</li>
<li><b>Sword</b>: hits every live enemy in a circle around you (radius from attack range × <code>specialAtkDistAmp</code>).</li>
<li><b>Dagger</b>: same area hit, but centered on the target's position.</li>
<li><b>Axe</b>: one hit on its target, timed to the swing.</li>
<li>Each enemy hit is a full hit: leech/reflect apply and on-hit effects fire. Effects marked "normal attacks only" don't fire.</li>
<li><b>Cooldown</b>: base value 720 for every class. Values are converted to seconds × 0.0416, rounded, so 720 → <b>30 s</b>. Item "special" values are on the same scale: −72 → −3 s, −360 → −15 s, +120 → +5 s.</li>
<li>The cooldown can't be shorter than your attack swing time (and a minimum set on the player).</li>
<li>If total cooldown ≤ 0 ("No Delay" buffs multiply it by 0), the special is always ready.</li>
</ul>` },

{ id: 'stacking', cat: 'Stats', q: 'How do flat bonuses, % boosts and reductions stack?', refs: ['FloatParameterSet.mathTotal', 'FloatParameterSet.addBoost'], a: `
<p>Every stat is a <code>FloatParameterSet</code>:</p>
<pre>total = addToTotal + max(1, Π boost/100) × (base + item adds − item reduces + random adds + kill/EXP-based)
total = total × Π clamp(reduction/100, 0, 1)
total = max(total, lower limits)</pre>
<ul>
<li>Equipment stats are flat adds to the base part.</li>
<li>Buffs call <code>addBoost(n)</code>:
  <ul>
  <li>n ≥ 100 is a <b>multiplier</b> on the base part. Several buffs multiply: 130% × 120% = ×1.56.</li>
  <li>n &lt; 100 is a <b>reduction</b> of the whole total, e.g. 57% Heal Speed, or 0% Special = "No Delay".</li>
  </ul></li>
<li>A boost multiplier below 1 is ignored (max(1, …)), so only "reduction" entries can lower a stat.</li>
</ul>` },

{ id: 'growth', cat: 'Stats', q: 'How do "grows with kills / EXP" item stats work?', refs: ['FloatParameterSet.mathBasedOnXXXTotal', 'CommonStats.init'], a: `
<p>Items with <code>xxx_killOn</code> / <code>xxx_expOn</code> add value × clamp(counter ÷ (value × per), 0, 1), where per is <code>xxx_killMax</code> / <code>xxx_expMax</code>.</p>
<p>That is a linear ramp from 0 to the full value, reached at |value × per| kills/EXP. Example: <code>strength_expOn 10, expMax 20000</code> = +1 STR per 20,000 EXP, full +10 at 200,000 EXP. If per is missing (0), the full value applies as soon as the counter is above 0.</p>
<p>The counter is your character's <b>lifetime</b> EXP or kill count (each stat links to <code>stats.experience</code> / <code>stats.kill</code>), not the amount since equipping. A late-found growth item is immediately as strong as your history allows.</p>
<p>The death-penalty EXP loss lowers it.</p>` },

{ id: 'speed', cat: 'Stats', q: 'Attack speed (attackTime), move speed and range', refs: ['PlayerController.mathAttackSwingTime', 'PlayerController.mathAttackDistance', 'CommonStats.get_dTriglavSpeed'], a: `
<ul>
<li><b>attackTime</b> is in 1/30 s. With t = total: if t &lt; 8, t += (8 − t)² / 20. Swing time = t / 30 s.
  <ul>
  <li>Base: Sword 18 (0.60 s), Axe 25 (0.83 s), Dagger 10 (0.34 s).</li>
  <li>An item <code>attackTime −1</code> is one tick faster. Below 8 the gain shrinks (diminishing returns).</li>
  </ul></li>
<li><b>Move speed</b>: base Sword 5.7 / Axe 5.4 / Dagger 6.0.
  <ul>
  <li>Items add on the same scale: +0.3 ≈ +5% for a Sword.</li>
  <li>Internally everything is × 30 (fixed step 1/60 s ×2).</li>
  </ul></li>
<li><b>Range</b>: attack distance = max(2, range) + weapon base range. Item <code>range</code> adds flat.</li>
<li>Enemies have a hard minimum attackTime of 5.</li>
</ul>` },

// ---------------------------------------------------------------- defense
{ id: 'reflect', cat: 'Defense', q: 'How is Damage Reflection calculated? How does it interact with Leech?', refs: ['Judgement.mathReflectAndLeech'], a: `
<p>After a hit lands, with <i>dealt</i> = damage actually removed (capped at the defender's remaining HP):</p>
<pre>reflect = max(0, defender.reflect × dealt − max(0, attacker.DEF − defender.DEX))
attacker HP += attacker.leech × dealt − reflect</pre>
<ul>
<li>Reflect and leech are fractions: 0.3 = 30%.</li>
<li>Reflect is <b>reduced by the attacker's DEF</b> (offset by the reflector's DEX), like a normal hit, but it has no minimum of 1.</li>
<li>Reflect and leech cancel each other. Only the net amount is applied, as one change to the attacker's HP.</li>
<li>If the attacker's HP reaches 0 this way, it's a "reflect kill". Items like "Restores X% of Vitality per kill by Damage Reflection" trigger on it.</li>
<li><b>Not</b> applied to: splash/lightning/fire hits, thrown weapons and projectiles using the "amp" formula, traps.</li>
</ul>` },

{ id: 'leech', cat: 'Defense', q: 'How does Leech work?', refs: ['Judgement.mathReflectAndLeech'], a: `
<ul>
<li>Heal = leech × damage actually dealt. Overkill doesn't count: dealt is capped at the target's remaining HP.</li>
<li>The target's reflect is subtracted from it (see Reflect).</li>
<li>Applies on normal hits, special attacks and double-attack hits.</li>
<li>Does <b>not</b> apply to splash/lightning/fire/mimic or thrown-weapon hits.</li>
<li>Negative leech (some items have −0.01/−0.02) damages you on every hit.</li>
</ul>` },

{ id: 'absorb', cat: 'Defense', q: 'How do "Reduces damage taken by X% of Defense" items work?', refs: ['ItemAddonSubProc_DamageReduce.doSubProc', 'ItemAddonEquip_Proc_DamageMathFinal'], a: `
<p>If an incoming hit is greater than 6: damage = max(6, damage − DEF × rand(min%, max%)).</p>
<p>Example: <code>equip_absorb_damage5</code> = 4–5% of DEF. With 200 DEF it removes 8–10 damage per hit.</p>
<ul>
<li>Runs after the normal DEF mitigation.</li>
<li>Uses the "force" event, so it applies to <b>every</b> damage source: enemy hits, projectiles, traps.</li>
<li>Several such items each apply in turn.</li>
</ul>` },

{ id: 'traps', cat: 'Defense', q: 'Trap / floor damage', refs: ['Judgement.Judge(DamageBase)', 'TrapBase.doAttack', 'MineController.doHit'], a: `
<ul>
<li>Trap/mine damage (<code>DamageBase</code>) is a flat <code>damage</code> plus <code>percentDamage</code>% of your max VIT.</li>
<li>It <b>ignores DEF</b> entirely.</li>
<li>Final-damage items (absorb) still apply, and on-damage-taken effects still fire.</li>
</ul>` },

// ---------------------------------------------------------------- procs
{ id: 'procs', cat: 'Item effects', q: 'How do "% chance on attack / per kill" effects trigger?', refs: ['ItemAddonEquip_Proc_Attack.OnJudgementJudgeEvent', 'Judgement.Judge'], a: `
<ul>
<li>Each hit that raises a "judge event" rolls rand(0,100) ≤ procPercent once per effect.</li>
<li>Judge events come only from <b>your normal attacks and Special Attacks</b>.</li>
<li><b>No</b> judge event: splash/lightning hits, thrown weapons, double-attack extra hits. These can't chain into more procs.</li>
<li>Filters:
  <ul>
  <li>"normal attacks only" / "Special Attack only" (<code>attackType</code>).</li>
  <li>"per kill" (<code>procType 1</code>) only fires if that hit brought the target to 0 HP.</li>
  </ul></li>
<li>"per kill by Damage Reflection" (<code>procType 2</code>) fires when an enemy dies from your reflect.</li>
</ul>` },

{ id: 'splash', cat: 'Item effects', q: 'How much damage do splash / lightning / fire / mimic effects do?', refs: ['ItemAddonSubProc_DirectLongRangeAttack.doAttack', 'Judgement.Judge(defender, attacker, isSpecial, damageAmp)'], a: `
<p>They all use <code>ItemAddonSubProc_DirectLongRangeAttack</code>:</p>
<ol>
<li>Pick up to <b>N random</b> live enemies within radius R of <b>you</b>. Splash variants skip the enemy you just hit.</li>
<li>Each takes: max(1, rand(STR×0.5, STR) + DMG − max(0, DEF − your DEX)) × <b>amp</b>. It's a fresh roll per target, not a copy of your hit.</li>
</ol>
<p>Parameters by type:</p>
<ul>
<li>Splash (<code>equip_attackSplash</code>): 100%, normal attacks, R 90, 4 targets, ×0.5.</li>
<li>Lightning: X% chance, normal attacks, R 250, 1 target, ×1.0.</li>
<li>Fire (<code>equip_attackToFire</code>): 100%, R 200, 1 target, ×1.0.</li>
<li>Mimic: X%, R 250, 1 target, ×1.2.</li>
<li>Special splash (Falling Stars): Special Attack only, R 130, 4 targets, ×1.0 with Special amp.</li>
</ul>
<p>These hits trigger no other effects, no reflect and no leech. Kills give EXP and kill count. Exact numbers per item are on each item page.</p>` },

{ id: 'missile', cat: 'Item effects', q: 'Thrown weapons / projectiles ("throw a weapon to a nearby enemy")', refs: ['ItemAddonSubProc_MissileLauncher.doLaunch', 'MissileController.doHit'], a: `
<ul>
<li>Throws at up to <code>targetCountMax + (Projectiles − 1)</code> random live enemies within range of you, usually skipping the current target. "All projectiles +1" items add 1.</li>
<li>Each hit: max(1, raw − mitigation) × <code>damageAmp</code> (usually 1.0).</li>
<li>No reflect, leech or on-hit effects. Kills give EXP and kill count.</li>
</ul>` },

{ id: 'double', cat: 'Item effects', q: 'Double attack: is the second hit full damage? Does it give EXP?', refs: ['ItemAddonSubProc_MoreAttack.doSubProc'], a: `
<ul>
<li>"X% chance to attack twice" adds one more complete normal hit on the same target: a new damage roll, DEF applies, reflect and leech apply.</li>
<li>It runs with <code>isJudgeEvent = false</code>, so it can't trigger other on-hit effects.</li>
<li>If the <b>extra</b> hit kills the target, the game calls no <code>addExperience</code> and no kill-count increment: <b>no EXP, and the kill doesn't count</b> for kill-based stats. Drops still happen.</li>
</ul>` },

{ id: 'charge', cat: 'Item effects', q: '"Nth attack triggers…" and "Taking X damage triggers…" (charge effects)', refs: ['ItemAddonSubProc_ProcCountToSubProc', 'ItemAddonSubProc_MoreAttackOrProcByCharge'], a: `
<ul>
<li><b>Count type</b>: every qualifying trigger adds 1. At the class threshold (e.g. Sword 30 / Axe 20 / Dagger 40 hits) the buff fires and the counter resets.</li>
<li><b>Damage type</b>: adds the damage dealt, or damage taken, to a pool. When the pool reaches X (or X% of your max VIT), the buff fires and the pool resets.</li>
<li>Buffs from one item don't stack with themselves. Re-triggering replaces the running boost.</li>
</ul>` },

{ id: 'sacd', cat: 'Item effects', q: 'Special Attack cooldown reduction per kill', refs: ['ItemAddonSubProc_chargeSpecial', 'PlayerController.addSpecialCharged'], a: `
<ul>
<li>"Reduces the Special Attack cooldown by N sec per kill" adds N seconds of progress to the current cooldown.</li>
<li>"chance to reset" variants add 180 s, which is always a full reset.</li>
</ul>` },

{ id: 'juice', cat: 'Item effects', q: 'What does Enigmatic Juice do?', refs: ['ItemController.doEquip', 'TriggerToItemAndFlagAndAction.actionProc', 'TriggerToRemoveItemByItemIDAndFlagAndAction.actionProc', 'ItemLiblary.getShopItems', 'Gatekeeper.requestNewsStock'], a: `
<p>Two different items are both called Enigmatic Juice (internal name <code>Juice</code>):</p>
<table><tr><th>Item</th><th>Description</th><th>When drunk</th><th>How to get it</th></tr>
<tr><td><a href="#/item/x00_019"><code>x00_019</code></a></td><td>Smells strange...</td><td>+500 EXP</td><td>Seasonal bonus roll (Christmas, Valentine's, April Fools', Halloween, festival, anniversary)</td></tr>
<tr><td><a href="#/item/x00_010"><code>x00_010</code></a></td><td>Handle with care.</td><td>+100,000 gold and +100,000 EXP</td><td>Only from a hidden shop on 10F (see below)</td></tr></table>
<p><b>Drinking</b> (<code>sa_experience</code>, <code>sa_gold</code>): the amounts are added as-is. Your EXP gain bonus (<code>experienceIncomeAmp</code>) does <b>not</b> apply. There are no character levels: EXP only feeds the <a href="#/qa/growth">"grows with EXP"</a> item stats, and the death penalty takes 10% of it.</p>
<p><b>Hand-ins at Gilbeez's house</b> (<code>grasslands01_house</code>):</p>
<ul>
<li><code>FloorParts/QUEST_enigma</code>: walk in carrying an Enigmatic Juice (either one) <b>and</b> a Yohgen (<code>Frog</code>, <a href="#/item/x01_178"><code>x01_178</code></a>).
  <ul>
  <li>Both are removed and a chest opens: 99% <code>ALLRARE</code>, otherwise one of the ten <code>gamble_*003</code> lists (≈ 0.1% each).</li>
  <li>It sets <code>WF1.b6</code>, the same work flag as <code>QUEST_mantle</code>. So it works once per visit, and doing either one closes the other until you leave the floor.</li>
  </ul></li>
<li><code>Characters/QUEST_bab</code>: walk up to Gilbeez carrying the <code>x00_019</code> juice.
  <ul>
  <li>The juice is <b>not</b> removed.</li>
  <li>Gilbeez is swapped for <code>garage_bab</code>, a different sprite with the same shop settings (rank 188, 10 random items). This is cosmetic only.</li>
  <li>It's a work flag (<code>WF22.b13</code>), so it resets when you leave the floor.</li>
  </ul></li>
</ul>
<p><b>Where <code>x00_010</code> comes from</b>: no drop list or chest has it. The only shop is behind <code>floor10</code> <code>FloorParts/TESTER_door</code>.</p>
<ul>
<li>That door uses <code>isRemixFlag</code>, so it opens only while <code>Universe.isEnableMixJuice</code> is on.</li>
<li>The flag is set only after the game's server accepts a coupon code (Quick Guide panel). It isn't saved, so it lasts until the app is closed.</li>
<li>Inside, a Gilbeez shop (rank 998–999, Other/Potion) always stocks <code>x00_010</code> for 1,000 gold.</li>
</ul>` },

// ---------------------------------------------------------------- healing
{ id: 'orb', cat: 'Healing', q: 'How fast does the Healing Orb (resting) heal?', refs: ['PlayerController.doHeal', 'PlayerController.healProc'], a: `
<ul>
<li>HP is stored as a fraction of max VIT. Resting adds (Δt ÷ Heal Speed) to that fraction.</li>
<li>So 0 → full always takes <b>Heal Speed seconds</b>: base 15 s, <b>regardless of max VIT</b>.</li>
<li>Only while not moving, not attacking and not detected by enemies.</li>
<li>"Healing Orb speed X%" effects multiply Heal Speed by X%. Lower is faster: 57% → 8.6 s.</li>
</ul>` },

{ id: 'regen', cat: 'Healing', q: 'How does "Restores Vitality over time by X% of damage taken" work?', refs: ['ItemAddonSubProc_Heal.doSubProc', 'ItemAddonSubProc_Heal.healProc'], a: `
<ol>
<li>Each hit you take of at least 6 damage adds X% of it to a heal pool.</li>
<li>The pool is capped at <code>totalHealLimitPercent</code>% of max VIT (20% for the common versions).</li>
<li>The pool drains into your HP at <code>healPerSec</code> HP/s (5/s for most versions).</li>
<li>When your HP reaches full, the <b>rest of the pool is thrown away</b>.</li>
</ol>
<p><b>Stacking</b>: every equipped item creates its own copy of the effect (<code>ItemController.createAddon</code> instantiates the addon prefab), with its own pool, cap and 5 HP/s drain. With n such items, a hit feeds all n pools, and they heal at up to n × 5 HP/s in total.</p>` },

{ id: 'killheal', cat: 'Healing', q: 'Heal per kill / heal per special kill', refs: ['ItemAddonSubProc_Heal.doSubProc'], a: `
<p>Heal = flat <code>heal</code> + <code>healPercent</code>% of max VIT + <code>healByPercentDamage</code>% of the triggering damage. It's instant when <code>healPerSec</code> = 0, capped at full HP.</p>
<p>Examples: <code>equip_killToHeal4</code> heals 4% of max VIT per kill. "per kill by Special Attack" needs the kill to come from a Special Attack.</p>` },

{ id: 'potion', cat: 'Healing', q: 'Consumables that restore Vitality', refs: ['ItemController.doEquip'], a: `
<ul>
<li><code>sa_vitality_charge</code> is a flat HP change applied when the item is used. It's capped at max HP; at full HP the rest is wasted.</li>
<li>The game tests the change first. If it would bring HP to 0, it plays the death sequence instead (<code>playerWillDead</code>).</li>
</ul>` },

{ id: 'enemyregen', cat: 'Healing', q: 'Do enemies regenerate?', refs: ['EnemyController.regenerateProc'], a: `
<ul>
<li>Enemies with a Heal Speed regenerate like the Healing Orb: full HP in Heal Speed seconds.</li>
<li>Some are set to stop regenerating while they have a target.</li>
<li>A negative Heal Speed makes an enemy lose HP over time instead.</li>
</ul>` },

// ---------------------------------------------------------------- vitality / death
{ id: 'vitfraction', cat: 'Vitality & death', q: 'Does changing max VIT (equip/unequip) change my current HP?', refs: ['FloatParameterSet.getCharged'], a: `
<ul>
<li>Yes, proportionally. Current HP is stored as a <b>fraction</b> of max VIT, and displayed HP = max VIT × fraction.</li>
<li>At 50% HP with 200 max (100 HP), equipping +100 VIT gives 150/300.</li>
<li>Removing it goes back to 100/200. Equipment swaps neither heal nor hurt you in %.</li>
</ul>` },

{ id: 'vitzero', cat: 'Vitality & death', q: 'Can −VIT equipment push Vitality below 0 and kill me?', refs: ['CommonStats.init', 'FloatParameterSet.mathTotal', 'Judgement.Judge'], a: `
<ul>
<li><b>No.</b> Max VIT has a hard floor of <b>0.1</b> (<code>vitality.totalUnderLimit = 0.1</code>, set in <code>CommonStats.init</code>).</li>
<li>Your HP fraction is untouched, so you never die from equipping.</li>
<li>You'd be at ≤ 0.1 HP, and every hit does at least 1 damage, so the next hit kills.</li>
<li>Death is only checked when HP actually drops (damage, reflect, a consumable).</li>
</ul>` },

{ id: 'death', cat: 'Vitality & death', q: 'What happens when I die? Puppets ("dies in place of you only once") and the death penalty', refs: ['PlayerController.onChangeVitalityCharge', 'UIInventoryController.getPuppetScapegoat', 'PlayerController.doDeathPenalty'], a: `
<p>When your HP reaches 0, the game looks for a Puppet-type item in your inventory that isn't currently in use. It always picks <i>Master's Puppet</i> (internal name <code>Princess</code>) if you have one; otherwise the last matching slot.</p>
<ul>
<li><b>With a puppet</b>: it's destroyed and you revive. You lose <b>10% of gold and 10% of EXP</b>, unless that puppet has <code>isNonDeathPenalty</code> (e.g. O'Mud's Mercy).</li>
<li><b>Without a puppet</b>: the character dies for real.</li>
</ul>` },

{ id: 'scaling', cat: 'Enemies', q: 'Do enemies get stronger on deeper floors / in loops?', refs: ['CommonStats.commonBoostUp', 'MultiFloorLoopController'], a: `
<ul>
<li>Enemy stats are fixed per prefab; normal floors don't scale them.</li>
<li>Exception: the multi-floor loop areas (The Boundary <code>floor43c_*</code>) or a forced boost level. There each stat with a <code>*_boostupRate</code> is multiplied by (100 + rate × level)%.</li>
</ul>` },

{ id: 'exp', cat: 'Enemies', q: 'How is EXP gained?', refs: ['PlayerController.addExperience'], a: `
<ul>
<li>EXP = enemy EXP × your <code>experienceIncomeAmp</code> total. Items add flat (+0.1 = +10%).</li>
<li>Granted for kills by normal/special hits, splash/lightning and thrown weapons.</li>
<li><b>Not</b> granted for kills by a double-attack extra hit.</li>
</ul>` },

// ---------------------------------------------------------------- records
{ id: 'records', cat: 'Records', q: 'Do the character records (items sold, poisons drunk, deaths, …) affect anything?', refs: ['CharacterRecordData', 'ItemController.checkRecord', 'FlagAction_RecordCheckToAction', 'MultiFloorLoopController.incPhase'], a: `
<p>Almost never. <code>CharacterRecordData</code> has 78 counters (<code>sellItems</code>, <code>usePoison</code>, <code>bananaEat</code>, <code>death</code>, <code>storageIn</code>, <code>gamble</code>, <code>item_Splendid*</code>, …). Game code only ever <b>increments</b> them; nothing reads them to decide anything, and there are no achievements or leaderboards.</p>
<p>The only way a record gates content is the scene component <code>FlagAction_RecordCheckToAction</code>. It can check 13 of them (boss kills and <code>kekkaichiClearedPhaseMax</code>), but scenes actually use only two:</p>
<ul>
<li><b><code>kekkaichiClearedPhaseMax</code></b> (highest phase cleared in The Boundary loop), 52 checks:
<ul>
<li><code>floor43</code>: highest phase &gt; 19 → the Doppel event switches from lvl2 to lvl3.</li>
<li><code>floor43b</code>: highest phase &lt; 4 → <code>QUEST_replacement</code> is hidden (you need ≥ 4).</li>
<li><code>floor43c</code>: highest phase &gt; 20 / 40 / … / 200 → unlocks the matching phase-jump points.</li>
<li><code>underworld01</code>–<code>07c</code>, <code>underworld09</code>: the <code>EVENT_UW</code> spawn tier is lvl1 (&lt; 29), lvl2 (&gt; 29), lvl3 (&gt; 59), lvl4 (&gt; 79). The checks are strict, so with exactly 29 neither lvl1 nor lvl2 matches.</li>
</ul></li>
<li><b><code>scarabQueenKill</code></b>: on <code>floor38</code>, <code>_ogre_grim</code> in <code>QUEST_uber_scaraboid</code> is disabled while the count is 0, so it appears only after you've killed a Scarab Queen.</li>
</ul>
<p>Lifetime kills and EXP are not part of these records. They are separate counters that drive the growth stats on equipment.</p>` },

// ---------------------------------------------------------------- drops
{ id: 'droprate', cat: 'Drops', q: 'How are monster drops decided?', refs: ['EnemyController.doDrop', 'CustomItemDropperForMob.doCustonDrop', 'CustomItemDropperForBoss.doCustonDrop', 'ItemDropController.dropRoll', 'ItemDropController.dropRollProc'], a: `
<p>Each kill makes <b>at most one</b> drop. Which tables are rolled depends on the monster:</p>
<ol>
<li><b>Own dropper</b> (<code>CustomItemDropperForMob</code> / <code>ForBoss</code>): roll the monster's own lists.
  <ul><li>If that roll gives nothing <b>and</b> the dropper has <code>isUseCommonDrop</code>, roll the <b>floor common drop</b> as well (see next question). Most normal monsters work like this: a tiny chance at their own lists, and the floor's table the rest of the time.</li>
  <li>Bosses (<code>ForBoss</code>) can have a flag condition: while it holds (typically "this boss hasn't been killed yet") they give a fixed item, e.g. a floor key, instead of rolling their lists.</li></ul></li>
<li><b>No dropper</b>: <code>isFixedDrop</code> → always that item; otherwise roll the floor common drop.</li>
</ol>
<p>One roll of a table: pick one list by weight → it gives something only if rand×100 ≤ its <code>notEmpty</code> % → pick a uniform entry of that list. So</p>
<p><b>P(item) = Σ over lists: weight / total weight × notEmpty % × (copies of the item in the list / list length)</b>.</p>
<p>A monster with <code>isUseCommonDrop</code>: P(item) = P<sub>own</sub>(item) + P(own roll gives nothing) × P<sub>floor common</sub>(item). This site's "P per kill" numbers use exactly these formulas (without the seasonal bonus roll below).</p>` },

{ id: 'floorcommon', cat: 'Drops', q: 'What is the "floor common drop"? Can every monster on the floor drop it?', refs: ['StageRoot.itemDropper', 'EnemyController.doDrop', 'CustomItemDropperForMob.doCustonDrop', 'MultiFloorLoopController.setupItemDropList'], a: `
<p>Every floor scene has one <code>StageRoot</code> with one drop table: the <b>floor common drop</b>. It is <b>not</b> rolled by every monster. Only these use it:</p>
<ul>
<li>monsters without their own dropper (every kill), and</li>
<li>monsters whose own dropper has <code>isUseCommonDrop</code>, but only on kills where their own roll gives nothing.</li>
</ul>
<p>Examples (v1.8.926):</p>
<ul>
<li><b>12F Skeleton</b>: own list <code>skeletons</code> drops 0.1% of the time, so in 99.9% of kills it rolls 12F's common drop. Items like <code>x003</code> really do drop on 12F.</li>
<li><b>11F Drone</b>: has <code>isUseCommonDrop</code>, but all its own lists have notEmpty 100%, so its own roll <b>always</b> gives something and the floor common drop is never reached. The Drone can't drop Cilia of Gold even though 11F's common drop (<code>x009</code>) contains it.</li>
<li><b>11F festival NPCs</b> have no dropper, so they always roll 11F's common drop.</li>
</ul>
<p>On a floor page the floor common drop is shown once, above the monster groups, with the monsters that roll it. The Drop column shows the share of each monster's kills that reach it, and each group's "items droppable" table already includes it. If no monster on the floor can reach it, it is labelled <b>UNUSED</b>.</p>
<p><b>Loop floors</b> (<code>floor43c_*</code>): <code>MultiFloorLoopController</code> replaces the floor common drop at runtime depending on the loop boost level. The site only shows the scene's default table there.</p>` },

{ id: 'seasonal', cat: 'Drops', q: 'Seasonal bonus drops (New Year, Halloween, Christmas…)', refs: ['ItemDropController.dropRoll', 'ItemDropController.initSeasonalItemList', 'UIEventCardController.getCurrentEventData', 'UIEventCardController.getSeasonalItemDropList'], a: `
<p>During a seasonal event, every drop-table roll that gives nothing (a monster's own lists or the floor common drop) gets a second roll on that season's list. The current event is the seasonal event of today's date if there is one, otherwise the daily event card. It doesn't count once that event card is completed or before you have cleared the floor it requires.</p>
<p>Dates and the chance of the bonus roll giving something (v1.8.926, game clock):</p>
<table><tr><th>Event</th><th>Dates</th><th>Bonus roll</th></tr>
<tr><td>newyear</td><td>1/1–1/5</td><td>2%</td></tr><tr><td>lunar</td><td>2/5–2/10</td><td>1.5%</td></tr>
<tr><td>valentine</td><td>2/12–2/19</td><td>1.2%</td></tr><tr><td>aprilfool</td><td>4/1</td><td>1.2%</td></tr>
<tr><td>anniversary</td><td>6/12–6/18</td><td>0.1%</td></tr><tr><td>festival</td><td>8/13–8/20</td><td>0.1%</td></tr>
<tr><td>pumpkin</td><td>10/24–10/31</td><td>1%</td></tr><tr><td>xmas</td><td>12/19–12/25</td><td>1.5%</td></tr></table>
<p>For example, at Christmas an empty roll has a 1.5% chance to give Gift Box or Enigmatic Juice. Most seasonal lists hold event goodies; April Fools' also has joke equipment (Butter Knife, Frying Pan, Bus Stop, …). Each item page lists the seasons whose bonus list contains it. The per-kill numbers elsewhere on this site leave the bonus roll out.</p>` },

{ id: 'findgear', cat: 'Drops', q: 'How do I find where to farm a specific item?', refs: ['EnemyController.doDrop', 'CustomItemDropperForMob.doCustonDrop'], a: `
<ol>
<li>Search the item name in the top search box and open the item page.</li>
<li><b>Dropped by monsters</b> lists every monster that can drop it, with <b>P per kill</b> and <b>≈ kills</b> (= 1 / P, the average number of kills). "Via floor common drop" names the floor whose common drop gives it, because that monster rolls it only on that floor. "Appears on" lists the floors where the monster spawns.</li>
<li>Open the floor and find the monster under <b>Monsters by condition</b>. The group heading tells you what is needed for it to appear: <span class="badge free">no condition</span> means it's always there. Other badges are event cards (<code>event card pumpkin</code>), story flags (<code>F50[b0=1]</code> = reached 50F), items you must carry, or quests (<code>QUEST_…</code>).</li>
<li>Also check <b>Chests</b> on the item page (P per chest open) and <b>Seasonal bonus roll</b>.</li>
</ol>
<p>How many kills to expect: with P per kill <i>p</i>, after <i>n</i> kills the chance of having at least one is 1 − (1 − <i>p</i>)<sup><i>n</i></sup>. ≈ kills (1/<i>p</i>) gives about 63%; for 90%, plan about 2.3 / <i>p</i> kills.</p>
<p>Limits: the site only sees monsters placed in scenes and prefabs. Monsters created purely by code (some events, exchanges, shops) are not included.</p>` },

{ id: 'floorloot', cat: 'Drops', q: 'I have no specific target. How do I see what a floor can drop?', refs: ['EnemyController.doDrop', 'StageRoot.itemDropper'], a: `
<ol>
<li>Open <b>Floors</b> and pick the floor.</li>
<li>Under <b>Monsters by condition</b>, each group is one set of conditions. Start with <span class="badge free">no condition</span>: those monsters are always there. Other groups need an event, a story flag, an item or a quest (see the badges), and "summoned by" monsters belong to the group of the monster that summons them.</li>
<li>Expand <b>items droppable under these conditions</b> under a group: every item those monsters can drop while that group is active, sorted by the best P per kill, and who drops it. This already includes the floor common drop for monsters that reach it.</li>
<li>The Drop column shows how each monster drops: "own dropper" lists, "+ floor common in X% of kills", "floor common (every kill)" or a fixed item. Bosses may give a fixed item (e.g. a key) until a flag is set.</li>
<li><b>Chests with own drop lists</b> at the bottom of the floor page are separate from monster drops.</li>
</ol>` },

// ---------------------------------------------------------------- quests
{ id: 'handin', cat: 'Quests', q: 'What do I get for handing an item to a QUEST_ NPC (e.g. QUEST_golden_scarab)?', refs: ['TriggerToItemAndFlagAndAction.actionProc', 'TreasuryBoxController.Start', 'TreasuryBoxController.open'], a: `
<p>Most hand-ins are a scene component <code>TriggerToItemAndFlagAndAction</code>: when you walk in carrying every item in <code>itemNameAry</code>, it removes them (unless <code>isNotRemove</code>), sets its flags and runs its actions. The reward is usually a hidden chest child (<code>(off)</code>) that the actions switch on. There are two kinds:</p>
<ul>
<li><b>Fixed chest</b> (<code>TreasuryBoxController</code> only): <code>open</code> returns its <code>itemID</code> as-is, so it always gives that one item. There is no roll, even when the object is named <code>_Treasure_random</code>. With <code>isGold</code> and an empty <code>itemID</code> it gives gold instead.</li>
<li><b>Random chest</b> (with a <code>TreasuryBoxSelfDropper</code>, empty <code>itemID</code>): rolls its own drop lists. These appear on the floor page under <b>Chests with own drop lists</b>.</li>
</ul>
<p><b>Fixed chests are not shown anywhere else on this site</b>: neither the floor page nor the item page lists them.</p>
<p>Example: <code>floor27</code> <code>Characters/QUEST_golden_scarab</code></p>
<ul>
<li>Takes 1 <b>Golden Scarab</b> (<code>GoldScarab</code>, <code>x02_280</code>), sets <code>WF27[b12=1]</code>, opens <code>_Treasure_random(off)</code> and force-saves.</li>
<li>That chest is fixed: <code>itemID = x01_170</code> → always <b>Adamant Scarab</b> (Freshy, DEF +4).</li>
<li>While <code>WF27.b12</code> is set, a <code>FlagCheckToAction</code> turns off the NPC's collider and quest popup, so it's once per visit. It's a work flag, so it resets when you leave the floor; bring another Golden Scarab to do it again.</li>
<li>Golden Scarab drops from the <code>scarab_*2</code> lists (caterpillar, common, fairy, needler, queen) and <code>puppet002</code>.</li>
<li>Adamant Scarab in turn is what <code>QUEST_scarab</code> on <code>floor10</code> and <code>grasslands03</code> takes. Those reward chests are random (banana / freshy01 / puppet002 / CARD_shard … lists, shown on the floor page).</li>
</ul>` },
];
