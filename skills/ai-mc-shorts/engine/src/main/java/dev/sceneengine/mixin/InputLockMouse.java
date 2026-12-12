package dev.sceneengine.mixin;

import dev.sceneengine.InputLock;
import net.minecraft.client.MouseHandler;
import net.minecraft.client.input.MouseButtonInfo;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.List;

/**
 * While filming, clicks, scrolling, mouse movement and dropped files in the game window are ignored, and the game never
 * captures the mouse pointer, so it can always be moved off the window (see InputLock).
 */
@Mixin(MouseHandler.class)
public abstract class InputLockMouse {
	@Inject(method = "onButton", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockButton(long window, MouseButtonInfo info, int action, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('c'); ci.cancel(); }
	}

	@Inject(method = "onScroll", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockScroll(long window, double x, double y, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('c'); ci.cancel(); }
	}

	@Inject(method = "onMove", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockMove(long window, double x, double y, double dx, double dy, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('m'); ci.cancel(); }
	}

	@Inject(method = "onDrop", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockDrop(long window, List<String> files, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('c'); ci.cancel(); }
	}

	@Inject(method = "grabMouse", at = @At("HEAD"), cancellable = true)
	private void sceneengine$noGrab(CallbackInfo ci) {
		if (InputLock.on()) ci.cancel();
	}
}
