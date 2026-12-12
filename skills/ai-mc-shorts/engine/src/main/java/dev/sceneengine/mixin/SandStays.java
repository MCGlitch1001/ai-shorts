package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.FallingBlock;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** freezeFluids: sand, gravel and concrete powder stay where they're placed. */
@Mixin(FallingBlock.class)
public abstract class SandStays {
	@Inject(method = "tick", at = @At("HEAD"), cancellable = true)
	private void sceneengine$stay(BlockState state, ServerLevel level, BlockPos pos, RandomSource random, CallbackInfo ci) {
		if (WorldRules.freezeFluids) ci.cancel();
	}
}
