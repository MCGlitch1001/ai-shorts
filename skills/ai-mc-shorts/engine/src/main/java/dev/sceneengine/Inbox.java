package dev.sceneengine;

import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.TitleScreen;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Instant;
import java.util.Comparator;
import java.util.stream.Stream;

/**
 * Watch-folder mode (no -Dscene.plan): the buyer starts their normal Fabric instance once, and the mod runs every plan
 * file dropped into <game dir>/scene-engine/inbox/, one at a time, while the game sits on the title screen:
 *   fresh world -> record -> back to the title screen -> copy the replay -> open it -> export the cameras -> done.
 * Outputs go to <game dir>/scene-engine/out/<plan name>/ (replay.zip, log.json, <camera>.mp4, status.json); the plan
 * file moves to running/ while it runs, then to done/ or failed/. status.json says where it is, so whoever wrote the
 * plan only has to wait for "state": "done".
 * File names choose the step: <x>.json = record + export, <x>.record.json = record only (stops after the replay is
 * saved), <x>.export.json = export only (from out/<plan name>/replay.zip, which must exist). A file named QUIT in the
 * inbox closes the game once it's idle.
 */
final class Inbox {
	enum State { IDLE, RECORD, LEAVE_RECORD, COPY, EXPORT, LEAVE_EXPORT }

	static Path root, inbox, running, done, failed, outRoot;
	private static State state = State.IDLE;
	private static int wait = 0;
	private static Path current;
	private static Plan plan;
	private static Path out;
	private static long startedMs;
	private static long lastZipSize = -1;
	private static boolean flashback;
	private static boolean recordOnly;

	static void init(boolean fb) throws Exception {
		flashback = fb;
		root = FabricLoader.getInstance().getGameDir().resolve("scene-engine");
		inbox = root.resolve("inbox"); running = root.resolve("running"); done = root.resolve("done");
		failed = root.resolve("failed"); outRoot = root.resolve("out");
		for (Path p : new Path[]{inbox, running, done, failed, outRoot}) Files.createDirectories(p);
		// tools/scene.py finds the game on Windows by this file (macOS: by the scene.home mark on the command line)
		Path pidFile = root.resolve("game.pid");
		Files.writeString(pidFile, Long.toString(ProcessHandle.current().pid()));
		Runtime.getRuntime().addShutdownHook(new Thread(() -> {
			try { Files.deleteIfExists(pidFile); } catch (Exception ignored) {}
		}, "scene-engine-pid"));
		// a plan left in running/ by a crash goes back to the inbox
		try (Stream<Path> s = Files.list(running)) {
			for (Path p : s.filter(f -> f.toString().endsWith(".json")).toList())
				Files.move(p, inbox.resolve(p.getFileName()), StandardCopyOption.REPLACE_EXISTING);
		}
		SceneEngine.LOG.info("SceneEngine: watching {} for plans", inbox);
	}

	static boolean active() { return state != State.IDLE; }

	static void tick(Minecraft mc) {
		try {
			switch (state) {
				case IDLE -> {
					if (mc.level == null && mc.gui.screen() instanceof TitleScreen && ++wait % 40 == 0) {
						if (Files.exists(inbox.resolve("QUIT"))) {
							Files.delete(inbox.resolve("QUIT"));
							SceneEngine.LOG.info("SceneEngine: inbox: QUIT found, closing the game");
							mc.stop();
							return;
						}
						pickNext();
					}
				}
				case RECORD, EXPORT -> Director.clientTick(mc);
				case LEAVE_RECORD -> { if (atTitle(mc)) { state = State.COPY; wait = 0; lastZipSize = -1; } }
				case COPY -> copyReplay(mc);
				case LEAVE_EXPORT -> { if (atTitle(mc)) finish(true, null); }
			}
		} catch (Exception e) {
			SceneEngine.LOG.error("SceneEngine: inbox run failed", e);
			fail(mc, e.toString());
		}
	}

	private static boolean atTitle(Minecraft mc) {
		if (mc.level != null) return false;
		if (!(mc.gui.screen() instanceof TitleScreen)) {
			if (mc.gui.screen() == null) mc.gui.setScreen(new TitleScreen());
			return false;
		}
		return ++wait > 20;
	}

	private static void pickNext() throws Exception {
		Path next;
		try (Stream<Path> s = Files.list(inbox)) {
			next = s.filter(f -> f.toString().endsWith(".json")).min(Comparator.comparing(Path::toString)).orElse(null);
		}
		if (next == null) return;
		current = Files.move(next, running.resolve(next.getFileName()), StandardCopyOption.REPLACE_EXISTING);
		try {
			plan = Plan.load(current);
		} catch (Exception e) {
			out = outRoot.resolve(current.getFileName().toString().replaceFirst("(\\.record|\\.export)?\\.json$", ""));
			Files.createDirectories(out);
			finish(false, "could not read the plan: " + e.getMessage());
			return;
		}
		out = outRoot.resolve(plan.name);
		Files.createDirectories(out);
		String file = current.getFileName().toString();
		recordOnly = file.endsWith(".record.json");
		startedMs = System.currentTimeMillis();
		if (file.endsWith(".export.json")) {
			if (!flashback) { finish(false, "Flashback is not installed: nothing to export with"); return; }
			if (!Files.exists(out.resolve("replay.zip")) || !Files.exists(out.resolve("log.json"))) {
				finish(false, "export only, but out/" + plan.name + "/ has no replay.zip and log.json: record it first");
				return;
			}
			status("exporting", null);
			SceneEngine.LOG.info("SceneEngine: inbox: exporting plan '{}' from {}", plan.name, file);
			Director.reset(plan, "export", out);
			state = State.EXPORT;
			return;
		}
		for (String f : new String[]{"log.json", "replay.zip"}) Files.deleteIfExists(out.resolve(f));
		status("recording", null);
		SceneEngine.LOG.info("SceneEngine: inbox: running plan '{}' from {}", plan.name, current.getFileName());
		Director.reset(plan, "record", out);
		state = State.RECORD;
	}

	/** Called by Director.quit when a record or export run ends (instead of quitting the game). */
	static void onFinished(Minecraft mc, String why) {
		if (mc.gui.hud.isHidden()) mc.gui.hud.toggle();   // the export hides the HUD: give it back
		if (why.startsWith("error") || why.contains("failed")) { fail(mc, why); return; }
		mc.disconnectWithSavingScreen();
		mc.gui.setScreen(new TitleScreen());
		wait = 0;
		if (state == State.RECORD) {
			if (!flashback) { status("done", "Flashback is not installed: only the log was written"); state = State.LEAVE_EXPORT; return; }
			status("saving replay", null);
			state = State.LEAVE_RECORD;
		} else if (state == State.EXPORT) {
			state = State.LEAVE_EXPORT;
		}
	}

	/** Flashback writes the replay zip in the background: wait for the newest one to stop growing, then copy it. */
	private static void copyReplay(Minecraft mc) throws Exception {
		if (++wait % 20 != 0) return;
		Path folder = FlashbackBridge.replayFolder();
		Path zip;
		try (Stream<Path> s = Files.list(folder)) {
			zip = s.filter(f -> f.toString().endsWith(".zip") && f.toFile().lastModified() >= startedMs - 2000)
				.max(Comparator.comparingLong(f -> f.toFile().lastModified())).orElse(null);
		}
		if (zip == null) {
			if (wait > 20 * 60) fail(mc, "no replay was saved");
			return;
		}
		long size = Files.size(zip);
		if (size != lastZipSize || size == 0) { lastZipSize = size; return; }
		// moved, not copied: Flashback's own folder would otherwise fill up with one replay per take
		Files.move(zip, out.resolve("replay.zip"), StandardCopyOption.REPLACE_EXISTING);
		if (recordOnly) { finish(true, null); return; }
		status("exporting", null);
		Director.reset(plan, "export", out);
		state = State.EXPORT;
	}

	private static void fail(Minecraft mc, String why) {
		if (mc.level != null) { mc.disconnectWithSavingScreen(); mc.gui.setScreen(new TitleScreen()); }
		try { finish(false, why); } catch (Exception e) { SceneEngine.LOG.error("SceneEngine: inbox cleanup failed", e); state = State.IDLE; }
	}

	private static void finish(boolean ok, String error) throws Exception {
		if (current != null && Files.exists(current))
			Files.move(current, (ok ? done : failed).resolve(current.getFileName()), StandardCopyOption.REPLACE_EXISTING);
		status(ok ? "done" : "failed", error);
		SceneEngine.LOG.info("SceneEngine: inbox: plan {} {}", current == null ? "?" : current.getFileName(), ok ? "done" : "failed: " + error);
		state = State.IDLE;
		wait = 0;
		current = null;
	}

	private static void status(String s, String note) {
		try {
			JsonObject o = new JsonObject();
			o.addProperty("plan", plan != null ? plan.name : String.valueOf(current));
			o.addProperty("state", s);
			o.addProperty("updated", Instant.now().toString());
			if (note != null) o.addProperty(s.equals("failed") ? "error" : "note", note);
			JsonArray files = new JsonArray();
			if (out != null && Files.isDirectory(out)) try (Stream<Path> f = Files.list(out)) {
				f.map(p -> p.getFileName().toString()).filter(n -> !n.equals("status.json")).sorted().forEach(files::add);
			}
			o.add("files", files);
			Files.writeString(out.resolve("status.json"), new GsonBuilder().setPrettyPrinting().create().toJson(o));
		} catch (Exception e) {
			SceneEngine.LOG.warn("SceneEngine: could not write status: {}", e.toString());
		}
	}
}
