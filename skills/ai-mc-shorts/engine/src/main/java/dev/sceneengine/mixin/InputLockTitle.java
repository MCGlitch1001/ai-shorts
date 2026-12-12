package dev.sceneengine.mixin;

import dev.sceneengine.InputLock;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** While filming, the window title says so and how to stop (see InputLock). Nothing is drawn in the picture itself. */
@Mixin(Minecraft.class)
public abstract class InputLockTitle {
	@Inject(method = "createTitle", at = @At("HEAD"), cancellable = true)
	private void sceneengine$filmingTitle(CallbackInfoReturnable<String> cir) {
		if (InputLock.on()) cir.setReturnValue(InputLock.TITLE);
	}
}
