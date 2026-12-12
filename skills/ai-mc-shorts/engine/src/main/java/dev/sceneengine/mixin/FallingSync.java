package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EntityTypes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** fallingSync: how often falling blocks send their position (the client draws the fall in between). */
@Mixin(EntityType.class)
public abstract class FallingSync {
	@Inject(method = "updateInterval", at = @At("HEAD"), cancellable = true)
	private void sceneengine$interval(CallbackInfoReturnable<Integer> cir) {
		if (WorldRules.fallingSync > 0 && (Object) this == EntityTypes.FALLING_BLOCK) cir.setReturnValue(WorldRules.fallingSync);
	}
}
