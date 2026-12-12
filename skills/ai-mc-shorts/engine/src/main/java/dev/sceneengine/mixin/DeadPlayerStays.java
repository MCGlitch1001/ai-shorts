package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * deadPlayerStays: normally a dead player is removed after the one-second death animation, and from then on the game
 * stops sending the area to the recording (dropped XP and items vanish from the replay). Here the body does the usual
 * poof and turns invisible, but stays.
 */
@Mixin(LivingEntity.class)
public abstract class DeadPlayerStays {
	@Inject(method = "tickDeath", at = @At("HEAD"), cancellable = true)
	private void sceneengine$stay(CallbackInfo ci) {
		LivingEntity self = (LivingEntity) (Object) this;
		if (!(self instanceof ServerPlayer) || !WorldRules.deadPlayerStays) return;
		self.deathTime++;
		if (self.deathTime == 20) { self.level().broadcastEntityEvent(self, (byte) 60); self.setInvisible(true); }
		ci.cancel();
	}
}
