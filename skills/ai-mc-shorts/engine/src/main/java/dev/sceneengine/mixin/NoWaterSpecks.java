package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.core.BlockPos;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.material.FluidState;
import net.minecraft.world.level.material.WaterFluid;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** waterSpecks false: no ambient specks under water. */
@Mixin(WaterFluid.class)
public abstract class NoWaterSpecks {
	@Inject(method = "animateTick", at = @At("HEAD"), cancellable = true)
	private void sceneengine$noSpecks(Level level, BlockPos pos, FluidState state, RandomSource random, CallbackInfo ci) {
		if (!WorldRules.waterSpecks) ci.cancel();
	}
}
