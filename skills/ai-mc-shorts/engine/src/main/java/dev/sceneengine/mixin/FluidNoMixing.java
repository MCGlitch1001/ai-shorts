package dev.sceneengine.mixin;

import dev.sceneengine.WorldRules;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.LiquidBlock;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** freezeFluids: lava touching water stays lava (no surprise obsidian or cobblestone). */
@Mixin(LiquidBlock.class)
public abstract class FluidNoMixing {
	@Inject(method = "shouldSpreadLiquid", at = @At("HEAD"), cancellable = true)
	private void sceneengine$noMixing(Level level, BlockPos pos, BlockState state, CallbackInfoReturnable<Boolean> cir) {
		if (WorldRules.freezeFluids) cir.setReturnValue(true);
	}
}
