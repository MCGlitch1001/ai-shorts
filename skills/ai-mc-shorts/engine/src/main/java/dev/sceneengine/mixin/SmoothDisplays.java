package dev.sceneengine.mixin;

import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.world.entity.Display;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Smooth props at any frame rate. Two things in the game stop display entities from gliding in a 30 fps replay export:
 * 1. A glide only restarts when the "start interpolation" value CHANGES. Props send the same value (0) every tick, so
 *    after the first update the game never restarts the glide and each new pose just snaps in at the tick.
 *    Here every new pose restarts it.
 * 2. Each glide starts from wherever the last DRAWN frame left it. At 60+ fps that's about where the prop really was;
 *    at 30 fps it varies, so motion stutters. Here each glide starts from where the prop was exactly at this tick.
 */
@Mixin(Display.class)
public abstract class SmoothDisplays {
	@Shadow private float lastProgress;
	@Shadow private boolean updateStartTick;
	@Shadow protected boolean updateRenderState;
	@Shadow public abstract float calculateInterpolationProgress(float partialTick);

	@Inject(method = "onSyncedDataUpdated", at = @At("TAIL"))
	private void sceneengine$restartGlide(EntityDataAccessor<?> key, CallbackInfo ci) {
		if (this.updateRenderState) this.updateStartTick = true;
	}

	@Inject(method = "tick", at = @At("HEAD"))
	private void sceneengine$fromFullPose(CallbackInfo ci) {
		if (this.updateRenderState) this.lastProgress = this.calculateInterpolationProgress(0.0f);   // the pose at this tick
	}
}
