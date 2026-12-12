// Exercises src/headless/retentionText.ts with a recording canvas context. Node 22.18+ reads the TypeScript directly.
import assert from "node:assert/strict";
import { drawOverlays, drawRetentionCaption, popScale, retentionCaptions } from "../template/src/headless/retentionText.ts";

const words = "but in a world of 900 stars".split(" ").map((w, i) => ({ w, t: i * 0.36, end: i * 0.36 + 0.3 }));
const caps = retentionCaptions(words, 30, (w) => w.toLowerCase());
assert.deepEqual(caps.map((c) => c.w), ["but", "in a", "world", "of 900", "stars"]);
assert.equal(caps[0].f, 0);
assert.equal(caps[0].a, 0); // a twist word is accented
assert.equal(caps[3].a, 1); // so is the number
assert.ok(caps.every((c, i) => !i || c.f > caps[i - 1].f));
assert.deepEqual([popScale(0), popScale(1), popScale(2)], [0.72, 1.12, 1]);

const calls = [];
const ctx = new Proxy({}, {
  get: (t, k) => k in t ? t[k] : k === "measureText" ? (s) => ({ width: s.length * 20 }) : (...args) => calls.push([k, ...args]),
  set: (t, k, v) => { t[k] = v; return true; },
});
drawRetentionCaption(ctx, caps, 100, 720, 960, "@me");
const texts = calls.filter((c) => c[0] === "fillText");
assert.deepEqual(texts.map((c) => c[1]), ["stars", "@me"]);
assert.ok(Math.abs(texts[0][3] - 0.63 * 960) < 1, "caption centred at 63 %");
assert.ok(texts[1][3] > texts[0][3], "handle below the caption");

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
