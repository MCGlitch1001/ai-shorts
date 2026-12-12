package dev.sceneengine.mixin;

import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** "slow" windows: the server books its next tick at the old speed before running the current one, while the client
 *  switches speed as soon as the change reaches it. Re-booking the next tick at the new speed keeps the two in step,
 *  so switching speed doesn't record a few empty ticks (a short freeze of everything moving). */
@Mixin(MinecraftServer.class)
public interface ServerTickClock {
	@Accessor("nextTickTimeNanos") long sceneengine$nextTick();
	@Accessor("nextTickTimeNanos") void sceneengine$setNextTick(long nanos);
}
