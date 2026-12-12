package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.FlowingFluid;
import net.minecraft.world.level.material.FluidState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** freezeFluids: water and lava don't spread. */
@Mixin(FlowingFluid.class)
public abstract class FluidFreeze {
	@Inject(method = "tick", at = @At("HEAD"), cancellable = true)
	private void sceneengine$freeze(ServerLevel level, BlockPos pos, BlockState blockState, FluidState fluidState, CallbackInfo ci) {
		if (WorldRules.freezeFluids) ci.cancel();
	}
}
