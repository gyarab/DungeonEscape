# Sound checklist

Every sound the game asks for, by its ID. The ID is the folder name under `ClaudeSounds` and the suggested filename stem (`<id>_01.ogg`, `<id>_02.ogg`, ...). The game picks a different variation on each repeat, varies footstep pitch slightly, pans and attenuates positional cues, and muffles sounds from another floor. A sound plays from the recording as soon as its review is approved; until then the game synthesizes a placeholder.

Status: **shipped** = approved and in `sounds/`; otherwise the review status from `ClaudeSounds/manifest.json`, or **missing** when no recording exists yet.

| ID | Trigger | Description | Variations | Mixing notes | Status |
|---|---|---|---|---|---|
| `achievement` | Achievement unlocked | Short chime | 1 | UI | shipped |
| `ambience_cave` | Cave and shrine floors | Rock ambience | 1 loop | Bed | shipped |
| `ambience_cellar` | Castle floors | Creaks, distant drips | 1 loop | Bed | shipped |
| `ambience_cistern` | Flooded Cistern | Water lapping, echo | 1 loop | Bed | shipped |
| `ambience_dungeon` | Dungeon floors | Dripping, distant wind | 1 loop | Bed | shipped |
| `ambience_service_off` | Service Wing, power off | Dead hum, drips | 1 loop | Bed | shipped |
| `ambience_service_on` | Service Wing powered; Foundry | Electrical hum, machinery | 1 loop | Bed | shipped |
| `ambience_tower` | Bell Tower | Wind, creaking beams | 1 loop | Bed | shipped |
| `breaker_on` | Breaker thrown; lift locks | Heavy switch clunk and hum | 1 | Loud | shipped |
| `bronze_unlock` | Locked shortcut opened | Heavy lock turning | 1 |  | shipped |
| `camera_off` | Camera feed closed | Monitor off | 1 |  | shipped |
| `camera_on` | Camera feed opened | Monitor power-up | 1 |  | shipped |
| `camera_switch` | Next camera; circuit switch; intercom | Relay click | 2 |  | shipped |
| `capture` | Explorer caught | Lunge and impact | 2 | Full volume, centre | shipped |
| `cave_collapse` | Passage collapses | Rockfall | 1 | Loud | shipped |
| `cistern_drain` | Basin drained | Water gurgle away | 1 |  | shipped |
| `claw_scratch` | Habit trap tell: watching the way back | Claws raking stone | 3 | Positional | designed |
| `climb_ladder` | Ladder climbed; cage descending | Hands and boots on rungs | 3 |  | shipped |
| `climb_tower` | Stairs climbed | Steps on stone stairs | 3 |  | shipped |
| `danger_loop` | Creature close | Pulsing tension loop | 1 loop | Volume rises with proximity | shipped |
| `decoy_start` | Decoy wound and released | Winding then release | 1 |  | shipped |
| `decoy_stop` | Decoy runs down | Winding down | 1 |  | shipped |
| `decoy_tick` | Decoy rolling | Even mechanical ticking | 1 loop | Positional | shipped |
| `door_wood` | A door opens | Wooden door creak | 3 | Positional | shipped |
| `draft_snuff` | A draft blows the torch out | Cold gust | 1 |  | shipped |
| `escape_success` | Explorer escapes | Door bursts open to fresh air | 1 |  | shipped |
| `false_latch` | Creature imitates a door latch | Latch click followed by a second scrape | 2 |  | designed |
| `gate_drop` | Gate trap drops on a creature | Iron gate crash | 1 | Loud | shipped |
| `hide_enter` | Into a wardrobe or locker | Door creak and close | 2 |  | shipped |
| `hide_exit` | Out of a hiding place | Door opening | 2 |  | shipped |
| `hunter_alert` | Hunter hears a noise | Short bark | 2 |  | designed |
| `hunter_intercept` | Hunter moves off to cut you off | Fast receding claw steps with a snort | 2 | Positional | designed |
| `hunter_step` | Hunter moves | Heavy clawed footfall | 4 | Positional, muffled below | shipped |
| `imitation_decoy` | Creature imitates a decoy | Decoy ticking with one uneven extra tick | 2 | Must stay distinguishable from decoy_tick | designed |
| `keeper_alert` | The Keeper hears you | Respirator hiss through a gas mask, a valve click | 2 | Positional, carries | designed |
| `keeper_intercept` | The Keeper moves to cut you off | A pipe dragged fast across concrete and steel | 2 | Positional | designed |
| `keeper_step` | The Keeper walking | Heavy rubber boot plus the dragged pipe grinding on the floor | 4 | Positional, footsteps bus | designed |
| `lantern_burn` | Held torch flame loop | Soft crackle loop | 1 loop | Quiet bed under everything | shipped |
| `lantern_down` | Torch set down | Wood on stone | 1 |  | shipped |
| `lantern_off` | Torch switched off | Gust snuffing flame | 2 |  | shipped |
| `lantern_on` | Torch lit (third flint strike catches) | Strikes and a whoosh | 2 | Close | shipped |
| `lantern_refill` | Spare oil poured in | Liquid glug | 1 |  | shipped |
| `lantern_sputter` | Torch runs out of oil | Sputter and die | 1 |  | shipped |
| `lantern_up` | Torch picked up | Lift and flare | 1 |  | shipped |
| `lift_crank` | Foundry lift crank ratchet | Ratchet clicks | 3 | Positional | designed |
| `lift_drop` | Lift dropped | Platform crashing down | 1 | Very loud | designed |
| `locker_check` | Creature rattles a hiding place | Door yanked and rattled | 3 | Loud near the player | shipped |
| `lurker_alert` | Lurker hears a noise | Wet hiss | 2 |  | designed |
| `lurker_intercept` | Lurker moves off to cut you off | Sliding retreat | 2 | Positional | designed |
| `lurker_step` | Lurker moves | Slow wet drag-step | 4 | Positional | shipped |
| `menu_loop` | Title screen | Dark ambient loop | 1 loop | Bed | shipped |
| `monster_ambush_breath` | Creature waiting in ambush or stakeout; Bell Tower ladder warning | Slow heavy breathing | 3 | Quiet, positional, must carry up a ladder shaft | shipped |
| `monster_breath` | Idle creature breathing | Rasping breath | 3 | Quiet | designed |
| `monster_growl` | Creature investigating | Low growl | 3 |  | shipped |
| `monster_spotted` | Creature sees the explorer | Sharp shriek | 3 | Loud, triggers camera shake | shipped |
| `monster_step_above` | Creature on the floor above | Muffled thud through the ceiling | 3 | Low-passed | shipped |
| `monster_step_below` | Creature on the floor below | Deep muffled footfall | 3 | Low-passed | shipped |
| `monster_step_water` | Creature wading | Large body pushing water | 3 | Positional | designed |
| `monster_wake` | Creature wakes when the key is taken | Rising roar | 2 | Loud, positional | shipped |
| `pickup_escape_key` | Gold key taken | Bright jingle | 1 |  | shipped |
| `pickup_fuse` | Fuse | Small metal click | 1 |  | shipped |
| `pickup_generic` | Other pickups, relic | Generic grab | 1 |  | shipped |
| `pickup_key` | Bronze key | Key jingle | 1 |  | shipped |
| `pickup_map` | Map fragment; reading a note | Paper rustle | 1 |  | shipped |
| `pickup_oil` | Oil flask | Slosh | 1 |  | shipped |
| `pickup_potion` | Potion | Glass clink | 1 |  | shipped |
| `pickup_stones` | Stones | Pebbles | 1 |  | shipped |
| `potion_invisibility` | Invisibility potion | Shimmer | 1 |  | shipped |
| `potion_speed` | Speed potion drunk | Gulp and rush | 1 |  | shipped |
| `pump_draining` | Pump running loop | Rhythmic thump | 1 loop |  | shipped |
| `pump_start` | Cistern pump started | Engine cough and start | 1 |  | shipped |
| `pump_stop` | Pump stops | Wind down | 1 |  | shipped |
| `relay_surge` | Archive relay tripped | Electrical crack and discharge | 1 | Very loud | designed |
| `secret_lever` | Lever pulled | Grinding lever | 1 |  | shipped |
| `secret_passage` | Secret wall slides | Stone grinding | 1 | Positional | shipped |
| `shutter_raise` | Shutter or transfer gate moves | Rattling steel shutter | 1 | Loud, positional | shipped |
| `sluice_open` | Sluice opens | Grinding gate | 1 | Positional | shipped |
| `stalker_retreat` | Creature backs away (Stalker) or fakes a retreat | Steps hurrying away; one dragging step at the end is the tell | 2 | Positional | shipped |
| `stamina_breath` | Out of breath | Gasping | 2 | Close | shipped |
| `step_sneak_damp` | Sneak on damp stone | Quiet wet press | 6 |  | shipped |
| `step_sneak_steel` | Sneak on steel | Muted tap | 6 |  | shipped |
| `step_sneak_stone` | Explorer sneaks on stone | Soft rolled step | 6 | Very quiet | shipped |
| `step_sprint_damp` | Run on damp stone | Splashy strike | 6 |  | shipped |
| `step_sprint_steel` | Run on steel | Clanging strike | 6 |  | shipped |
| `step_sprint_stone` | Explorer runs on stone | Fast heavier strike with scuff | 6 | Louder than walk | shipped |
| `step_walk_damp` | Walk on damp stone (Cistern) | Wet slap, light squelch | 6 |  | shipped |
| `step_walk_steel` | Walk on steel (Service Wing, Foundry; survivor limp) | Boot on steel plate, ringing tail | 6 |  | shipped |
| `step_walk_stone` | Explorer walks on stone | Leather boot on dry stone, unhurried | 6 | Close, centre, -12 dB; pitch jitter applied in game | shipped |
| `step_water` | Wading through water | Leg pushing through knee-deep water | 4 | Positional | shipped |
| `stone_impact` | Stone lands | Clatter on stone | 3 | Positional | shipped |
| `stone_throw` | Stone thrown | Whoosh | 2 |  | shipped |
| `tower_bell` | Bell rung | Large bell strike with long tail | 1 | Very loud, whole tower | shipped |
| `tower_bell_deeper` | Alternative bell | Deeper bell | 1 |  | shipped |
| `tower_loose_metal` | False alarm after the key | Loose metal clank in wind | 3 | Positional, random | shipped |
| `tower_rope` | Bell rope pulled | Rope creak | 1 |  | shipped |
| `ui_error` | Not possible | Dull buzz | 1 | UI | shipped |
| `ui_select` | Menu or tutorial step | Soft click | 1 | UI | shipped |
| `vault_break` | Vault latch broken | Metal latch shattering | 1 | Loud | designed |
| `wedge_break` | Wedge gives way; barricade falls | Splintering wood | 2 | Loud | shipped |
| `wedge_place` | Wedge jammed under a door; mirror set down | Wood scrape and knock | 2 |  | shipped |

**designed**: no recording yet; built from the approved recordings by `tools/design-sounds.py` (sox) and replaced automatically when an approved recording of the same ID arrives in ClaudeSounds.
