package dev.sceneengine;

import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;

/**
 * While a scene is being filmed or exported, the game window ignores the keyboard and mouse, so someone who opens or
 * clicks the window by accident can't pause the world (Esc), turn the player, hit or place blocks, switch the held item,
 * or show the debug screen in a shot. The window title says it's filming and how to stop. The game works normally again
 * as soon as the run ends; `scene.py stop` still ends a run at any time.
 * The mixins InputLockKeys, InputLockMouse and InputLockTitle ask {@link #on()}.
 */
public final class InputLock {
	public static final String TITLE = "Scene Engine is filming: keyboard and mouse are off. Stop it with scene.py stop";

	private static boolean was;
	private static int keys, clicks, moves;

	/** Called by the mixins for each input they swallow; counted for the log line when the lock lifts. */
	public static void blocked(char kind) {
		if (kind == 'k') keys++; else if (kind == 'c') clicks++; else moves++;
	}

	/** true while a plan is recording or exporting (watch-folder mode), or for the whole of a -Dscene.plan run. */
	public static boolean on() {
		return Inbox.active() || System.getProperty("scene.plan") != null;
	}

	/** Every client tick: when the lock turns on or off, update the window title; when it turns on, let go of the mouse
	 *  and of any key that was being held, so nothing stays pressed for the whole scene. */
	static void tick(Minecraft mc) {
		boolean now = on();
		if (now == was) return;
		was = now;
		if (now) {
			keys = clicks = moves = 0;
			KeyMapping.releaseAll();
			if (mc.mouseHandler.isMouseGrabbed()) mc.mouseHandler.releaseMouse();
		}
		mc.updateTitle();
		if (now) SceneEngine.LOG.info("SceneEngine: keyboard and mouse locked while filming");
		else SceneEngine.LOG.info("SceneEngine: keyboard and mouse unlocked (ignored while filming: {} key presses, {} clicks or scrolls, {} mouse moves)",
			keys, clicks, moves);
	}

	private InputLock() {}
}
