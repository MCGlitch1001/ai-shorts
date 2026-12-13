// Exercises src/headless/overlays.ts with a recording canvas context. Node 22.18+ reads the TypeScript directly.
import assert from "node:assert/strict";
import { blockCaptions, drawBlockCaption } from "../template/src/headless/blockFont.ts";
import { drawOverlays } from "../template/src/headless/overlays.ts";
import { findCutOff, fontMeasure } from "../template/src/headless/framecheck.ts";
import { fileURLToPath } from "node:url";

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
// blocky captions: up to three words, ending at punctuation, key words coloured
const said = "You never have to. Extraordinarily complicated machinery here".split(" ");
const caps = blockCaptions(said.map((w, i) => ({ shown: w.toLowerCase().replace(/\./g, ""), spoken: w, f: i * 10 })), { Never: "g" });
assert.deepEqual(caps.map((c) => c.w), ["you never have", "to", "extraordinarily", "complicated", "machinery here"]);
assert.deepEqual(caps[0].c, ["w", "g", "w"]);
const fills = [];
const pen = { save() {}, restore() {}, fillRect(x, y, w, h) { fills.push([this.fillStyle, x, y, w, h]); } };
drawBlockCaption(pen, caps, 0, 720, 960);
assert.ok(fills.some((f) => f[0] === "#5AE65A") && fills.some((f) => f[0] === "#FFFFFF"), "white and green letters");
assert.equal(Math.max(...fills.filter((f) => f[0] === "#FFFFFF").map((f) => f[2] + f[4])), 682, "baseline");
for (const i of [0, 2]) { // a short caption and a very long word both stay inside the frame
  fills.length = 0;
  drawBlockCaption(pen, caps, i * 10 + (i ? 30 : 0), 720, 960);
  assert.ok(fills.every((f) => f[1] >= 0 && f[1] + f[3] <= 720), "inside the frame");
}
// the frame check: normal graphics pass, text too wide for the frame is named
const measure = fontMeasure(fileURLToPath(new URL("../template/public/fonts/Poppins-Bold.ttf", import.meta.url)));
assert.ok(measure("WWWW", 72) > measure("iiii", 72) * 2, "real glyph widths");
const check = (list) => findCutOff(list.map((o) => ({ name: () => o.kind, draw: (c, f) => drawOverlays(c, [o], f, 720, 960) })), 60, 720, 960, measure);
assert.deepEqual(check(overlays), []);
const long = check([{ ...base, kind: "hud_flash", text: "THIS IS FAR TOO LONG TO FIT ON SCREEN" }]);
assert.ok(long[0].sides.left > 0 && long[0].sides.right > 0, "too wide");
assert.ok(check([{ ...base, kind: "prohibited_badge", x: 40 }])[0].sides.left > 0, "too close to the edge");
console.log("ok");
