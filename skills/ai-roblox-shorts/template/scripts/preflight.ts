// Pre-flight mathematical checks on final.json before spending GPU time rendering.
//   npx tsx scripts/preflight.ts projects/<name> [--strict]
// Catches issues documented in lab/lessons.md:
//   - Close-up chin below 62% of frame height (covered by captions) or head cropped at top
//   - Close-up push-in > 10% (crops head on last frame)
//   - Key light behind actor relative to camera (silhouetted subject)
//   - Night flame shots with bloom.strength > 0.35 (white-out discs)
//   - Shots > 1.5s with frozen faces (no talk & single expression) or zero motion
import fs from "node:fs";
import path from "node:path";
import * as THREE from "three";
import { evalCamera } from "../src/engine/camera/eval";
import { looks } from "../src/engine/looks";
import type { ShotsFile, ShotSpec } from "../src/schema/shots";

export interface PreflightIssue {
  shotId: string;
  severity: "warn" | "error";
  code: string;
  message: string;
}

const actorPosAt = (a: ShotSpec["actors"][number], f: number): [number, number] => {
  const pathPts = a.path && a.path.length > 1 ? a.path : null;
  if (!pathPts) return [a.pos[0], a.pos[1]];
  let x = pathPts[0].pos[0], z = pathPts[0].pos[1];
  for (let i = 1; i < pathPts.length; i++) {
    const p = pathPts[i - 1], q = pathPts[i];
    const u = q.f === p.f ? 1 : Math.min(1, Math.max(0, (f - p.f) / (q.f - p.f)));
    x = p.pos[0] + (q.pos[0] - p.pos[0]) * u;
    z = p.pos[1] + (q.pos[1] - p.pos[1]) * u;
    if (u < 1) break;
  }
  return [x, z];
};

const screenY = (cam: THREE.PerspectiveCamera, wx: number, wy: number, wz: number): number => {
  const v = new THREE.Vector3(wx, wy, wz).project(cam);
  return (1 - v.y) * 0.5; // 0 = top, 1 = bottom
};

export function runPreflight(file: ShotsFile, chinLimit = 0.62): PreflightIssue[] {
  const issues: PreflightIssue[] = [];
  const aspect = file.width / file.height;

  for (const s of file.shots) {
    const cam = new THREE.PerspectiveCamera(s.camera.fov ?? 47, aspect, 0.3, 30000);
    const look = looks.get(s.look);
    const over = (s.lookOverrides ?? {}) as Record<string, any>;
    const keyFrom: [number, number, number] = over?.lights?.key?.from ?? look.lights.key.from;
    const bloomStrength: number = over?.post?.bloom?.strength ?? look.post.bloom.strength;

    // 1. Check close-up push-in percentage
    const keys = s.camera.keys;
    const k0 = keys[0], k1 = keys[keys.length - 1];
    const d0 = Math.hypot(k0.pos[0] - k0.target[0], k0.pos[1] - k0.target[1], k0.pos[2] - k0.target[2]);
    const d1 = Math.hypot(k1.pos[0] - k1.target[0], k1.pos[1] - k1.target[1], k1.pos[2] - k1.target[2]);
    if (Math.min(d0, d1) < 8.5 && d0 > 0.01 && (1 - d1 / d0) > 0.10) {
      issues.push({
        shotId: s.id,
        severity: "warn",
        code: "closeup-pushin",
        message: `close-up push-in is ${Math.round((1 - d1 / d0) * 100)}% (keep <= 8% so the last frame holds the head)`,
      });
    }

    // 2. Check actor framing at start and end of shot
    const checkFrames = s.frames > 1 ? [0, s.frames - 1] : [0];
    for (const f of checkFrames) {
      evalCamera(cam, s.camera, f, 0);
      cam.updateMatrixWorld();
      for (const a of s.actors) {
        const [ax, az] = actorPosAt(a, f);
        const dist = Math.hypot(cam.position.x - ax, cam.position.y - 4.5, cam.position.z - az);
        if (dist < 11) {
          const chinY = screenY(cam, ax, 4.0, az);
          const topY = screenY(cam, ax, 5.2, az);
          if (chinY > chinLimit) {
            issues.push({
              shotId: s.id,
              severity: "warn",
              code: "caption-on-face",
              message: `${a.character} chin at ${Math.round(chinY * 100)}% frame height at f=${f} (keep <= ${Math.round(chinLimit * 100)}% to clear captions)`,
            });
            break;
          }
          if (topY < 0.03) {
            issues.push({
              shotId: s.id,
              severity: "warn",
              code: "head-cropped",
              message: `${a.character} head top at ${Math.round(topY * 100)}% frame height at f=${f} (risks cropping top of head)`,
            });
            break;
          }
        }
      }
    }

    // 3. Key light behind subject check (silhouette risk)
    evalCamera(cam, s.camera, 0, 0);
    const camToTargetX = k0.target[0] - cam.position.x;
    const camToTargetZ = k0.target[2] - cam.position.z;
    const cLen = Math.hypot(camToTargetX, camToTargetZ);
    const kLen = Math.hypot(keyFrom[0], keyFrom[2]);
    if (cLen > 0.01 && kLen > 0.01 && s.actors.length > 0) {
      // key.from points FROM target TOWARD light; camToTarget points FROM camera TOWARD target.
      // If dot(camToTarget, keyFrom) > 0.45, the light is behind the target relative to the camera.
      const dot = (camToTargetX * keyFrom[0] + camToTargetZ * keyFrom[2]) / (cLen * kLen);
      if (dot > 0.45) {
        issues.push({
          shotId: s.id,
          severity: "warn",
          code: "backlit-silhouette",
          message: `key light (${keyFrom.join(", ")}) is behind the subject relative to camera (silhouette risk)`,
        });
      }
    }

    // 4. Night flame bloom check
    const hasFlame = (s.vfx ?? []).some((v) => v.type === "flame");
    if (hasFlame && (s.look === "NIGHT_EMBER" || s.look === "FIRE_WARM") && bloomStrength > 0.35) {
      issues.push({
        shotId: s.id,
        severity: "warn",
        code: "flame-bloom",
        message: `flame vfx with ${s.look} has bloom.strength=${bloomStrength} (cap at 0.35 to avoid white-outs)`,
      });
    }

    // 5. Frozen face / static shot check (> 1.5s)
    if (s.frames > 45) {
      for (const a of s.actors) {
        if ((a.faces?.length ?? 0) <= 1 && !(a.talk && a.talk.length > 0)) {
          issues.push({
            shotId: s.id,
            severity: "warn",
            code: "frozen-face",
            message: `${a.character} has <=1 expression and no talk in a ${(s.frames / 30).toFixed(2)}s shot`,
          });
          break;
        }
      }
    }
  }
  return issues;
}

if (process.argv[1]?.endsWith("preflight.ts")) {
  const dir = process.argv[2];
  if (!dir) { console.error("usage: npx tsx scripts/preflight.ts projects/<name> [--strict]"); process.exit(1); }
  const strict = process.argv.includes("--strict");
  const fin = JSON.parse(fs.readFileSync(path.join(dir, "final.json"), "utf8"));
  const issues = runPreflight(fin.shots);
  if (issues.length === 0) {
    console.log(`preflight: ok (${fin.shots.shots.length} shots checked, 0 warnings)`);
  } else {
    for (const i of issues) console.warn(`[preflight:${i.severity}] shot ${i.shotId} (${i.code}): ${i.message}`);
    console.log(`preflight: ${issues.length} warning(s) across ${fin.shots.shots.length} shots`);
    if (strict) process.exit(1);
  }
}
