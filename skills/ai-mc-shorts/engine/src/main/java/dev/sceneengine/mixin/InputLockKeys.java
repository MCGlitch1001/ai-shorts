package dev.sceneengine.mixin;

import dev.sceneengine.InputLock;
import net.minecraft.client.KeyboardHandler;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.PreeditEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** While filming, key presses and typed text in the game window are ignored (see InputLock). */
@Mixin(KeyboardHandler.class)
public abstract class InputLockKeys {
	@Inject(method = "keyPress", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockKey(long window, int action, KeyEvent event, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('k'); ci.cancel(); }
	}

	@Inject(method = "charTyped", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockChar(long window, CharacterEvent event, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('k'); ci.cancel(); }
	}

	@Inject(method = "textInput", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockText(long window, String text, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('k'); ci.cancel(); }
	}

	@Inject(method = "textEditing", at = @At("HEAD"), cancellable = true)
	private void sceneengine$lockEditing(long window, PreeditEvent event, CallbackInfo ci) {
		if (InputLock.on()) { InputLock.blocked('k'); ci.cancel(); }
	}
}
