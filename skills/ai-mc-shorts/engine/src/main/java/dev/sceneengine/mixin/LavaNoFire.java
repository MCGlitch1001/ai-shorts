package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.material.FluidState;
import net.minecraft.world.level.material.LavaFluid;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** freezeFluids: lava lights no fires. */
@Mixin(LavaFluid.class)
public abstract class LavaNoFire {
	@Inject(method = "randomTick", at = @At("HEAD"), cancellable = true)
	private void sceneengine$noFire(ServerLevel level, BlockPos pos, FluidState fluidState, RandomSource random, CallbackInfo ci) {
		if (WorldRules.freezeFluids) ci.cancel();
	}
}
