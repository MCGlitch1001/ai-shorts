package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.world.entity.ExperienceOrb;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** orbsMerge false: XP orbs don't merge when they touch. */
@Mixin(ExperienceOrb.class)
public abstract class OrbsStayApart {
	@Inject(method = "scanForMerges", at = @At("HEAD"), cancellable = true)
	private void sceneengine$apart(CallbackInfo ci) {
		if (!WorldRules.orbsMerge) ci.cancel();
	}
}
