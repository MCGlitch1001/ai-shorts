package dev.sceneengine;

import org.lwjgl.system.JNI;
import org.lwjgl.system.MemoryUtil;
import org.lwjgl.system.macosx.ObjCRuntime;

import java.nio.ByteBuffer;

/**
 * On a Mac, an app whose window is covered or in the background gets slowed down by the system ("App Nap"): the game
 * then ticks in bursts, plans wait minutes in the inbox, and recordings stutter. This tells macOS, through
 * NSProcessInfo's activity API, that the game is doing time-critical work the user asked for, for as long as it runs.
 * Does nothing on other systems.
 */
final class MacAwake {
	private static long activity;
	private static ByteBuffer reasonText;   // kept alive for the whole session

	static void begin() {
		if (activity != 0 || !System.getProperty("os.name", "").toLowerCase().contains("mac")) return;
		try {
			long send = ObjCRuntime.getLibrary().getFunctionAddress("objc_msgSend");
			long info = JNI.invokePPP(ObjCRuntime.objc_getClass("NSProcessInfo"), ObjCRuntime.sel_getUid("processInfo"), send);
			reasonText = MemoryUtil.memUTF8("Scene Engine: recording scenes");
			long reason = JNI.invokePPPP(ObjCRuntime.objc_getClass("NSString"), ObjCRuntime.sel_getUid("stringWithUTF8String:"),
				MemoryUtil.memAddress(reasonText), send);
			long userInitiated = 0x00FFFFFFL, latencyCritical = 0xFF00000000L;
			long a = JNI.invokePPJPP(info, ObjCRuntime.sel_getUid("beginActivityWithOptions:reason:"),
				userInitiated | latencyCritical, reason, send);
			activity = JNI.invokePPP(a, ObjCRuntime.sel_getUid("retain"), send);
			SceneEngine.LOG.info("SceneEngine: macOS App Nap is off while the game runs");
		} catch (Throwable t) {
			SceneEngine.LOG.warn("SceneEngine: could not turn off App Nap: {}", t.toString());
		}
	}
}
