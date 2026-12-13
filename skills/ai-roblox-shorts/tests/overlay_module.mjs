// Exercises src/headless/overlays.ts with a recording canvas context. Node 22.18+ reads the TypeScript directly.
import assert from "node:assert/strict";
import { drawOverlays } from "../template/src/headless/overlays.ts";

const calls = [];
const ctx = new Proxy({}, {
  get: (t, k) => k in t ? t[k] : k === "measureText" ? (s) => ({ width: s.length * 20 }) : (...args) => calls.push([k, ...args]),
  set: (t, k, v) => { t[k] = v; return true; },
});
const base = { f0: 0, frames: 60 };
const overlays = [
  { ...base, kind: "hud_flash", text: "UPGRADE" },
  { ...base, kind: "prohibited_badge", label: "no" },
  { ...base, kind: "graphic_diagram", items: [{ label: "hands", value: 1 }, { label: "basket", value: 9 }] },
  { ...base, kind: "graphic_diagram", style: "flow", items: [{ label: "rope" }, { label: "house" }] },
  { ...base, kind: "day_night_timelapse", days: 3 },
];
for (const o of overlays) {
  calls.length = 0;
  drawOverlays(ctx, [o], 30, 720, 960);
  assert.ok(calls.length > 3, `${o.kind} draws`);
  calls.length = 0;
  drawOverlays(ctx, [o], 90, 720, 960);
  assert.equal(calls.length, 0, `${o.kind} ends`);
}
console.log("ok");
