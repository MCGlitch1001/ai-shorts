package dev.sceneengine;

import com.google.gson.JsonObject;

/**
 * Optional changes to how the world behaves during a scene, from the plan's "rules" block. All off by default.
 *   "freezeFluids": true      water and lava stay exactly where they're placed (no spreading, no obsidian/cobble from
 *                             mixing, lava lights no fires) and sand/gravel/concrete powder don't fall
 *   "deadPlayerStays": true   a player who dies does the death "poof" but the body stays (invisible) in the world, so
 *                             the recording keeps getting the area round it (dropped XP and items stay on film)
 *   "orbsMerge": false        XP orbs don't merge into one when they touch (for piles of orbs)
 *   "fallingSync": N          falling blocks send their position every N ticks (default: the game's 20). Under heavy
 *                             load corrections make them jump in the replay; a big N lets the client draw the whole fall
 *   "waterSpecks": false      no ambient specks under water (close to the lens they read as dark squares)
 * Rules apply while a plan is staged or recorded, and are switched off between plans.
 */
public final class WorldRules {
	public static volatile boolean freezeFluids = false, deadPlayerStays = false, orbsMerge = true, waterSpecks = true;
	public static volatile int fallingSync = 0;

	static void apply(JsonObject o) {
		off();
		if (o == null) return;
		if (o.has("freezeFluids")) freezeFluids = o.get("freezeFluids").getAsBoolean();
		if (o.has("deadPlayerStays")) deadPlayerStays = o.get("deadPlayerStays").getAsBoolean();
		if (o.has("orbsMerge")) orbsMerge = o.get("orbsMerge").getAsBoolean();
		if (o.has("waterSpecks")) waterSpecks = o.get("waterSpecks").getAsBoolean();
		if (o.has("fallingSync")) fallingSync = o.get("fallingSync").getAsInt();
	}

	static void off() { freezeFluids = false; deadPlayerStays = false; orbsMerge = true; waterSpecks = true; fallingSync = 0; }
}
