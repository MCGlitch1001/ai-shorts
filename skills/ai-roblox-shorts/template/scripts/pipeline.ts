// Unified cross-platform pipeline runner (Windows, Linux, macOS).
//   npx tsx scripts/pipeline.ts projects/<name> check
//   npx tsx scripts/pipeline.ts projects/<name> storyboard [--final] [--remotion] [--gl=angle|swiftshader]
//   npx tsx scripts/pipeline.ts projects/<name> render [--draft] [--crf=16] [--remotion] [--gl=angle|swiftshader]
//   npx tsx scripts/pipeline.ts projects/<name> remux
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const TSX_BIN = path.resolve("node_modules/.bin", process.platform === "win32" ? "tsx.cmd" : "tsx");
const REMOTION_BIN = path.resolve("node_modules/.bin", process.platform === "win32" ? "remotion.cmd" : "remotion");

function findPython(): string {
  const candidates = process.platform === "win32"
    ? [".venv/Scripts/python.exe", ".venv/Scripts/python", "python", "py"]
    : [".venv/bin/python", ".venv/bin/python3", "python3", "python"];
  for (const c of candidates) {
    if (c.includes("/") && fs.existsSync(c)) return path.resolve(c);
    if (!c.includes("/")) return c;
  }
  return "python3";
}

function run(cmd: string, args: string[], label: string) {
  console.log(`\n=== ${label} ===`);
  execFileSync(cmd, args, { stdio: "inherit" });
}

function runTsx(script: string, args: string[], label: string) {
  if (fs.existsSync(TSX_BIN)) run(TSX_BIN, [script, ...args], label);
  else run(process.platform === "win32" ? "npx.cmd" : "npx", ["tsx", script, ...args], label);
}

function isStale(target: string, deps: string[]): boolean {
  if (!fs.existsSync(target)) return true;
  const tMtime = fs.statSync(target).mtimeMs;
  return deps.some((d) => fs.existsSync(d) && fs.statSync(d).mtimeMs > tMtime);
}

function ensureBuilt(projDir: string) {
  const finalJson = path.join(projDir, "final.json");
  const deps = ["story.json", "words.json", "cast.json", "retention.json", "script.txt"].map((f) => path.join(projDir, f));
  if (isStale(finalJson, deps)) {
    runTsx("scripts/build-video.ts", [projDir], "Build final.json (story/words changed)");
  } else {
    console.log(`[pipeline] ${finalJson} is up to date`);
    runTsx("scripts/preflight.ts", [projDir], "Pre-flight checks");
  }
}

function main() {
  const args = process.argv.slice(2);
  const positional = args.filter((a) => !a.startsWith("--"));
  const [projDir, cmd] = positional;
  if (!projDir || !cmd || !["check", "storyboard", "render", "remux"].includes(cmd)) {
    console.error("usage: npx tsx scripts/pipeline.ts projects/<name> <check|storyboard|render|remux> [flags]");
    process.exit(1);
  }

  const name = path.basename(path.resolve(projDir));
  const py = findPython();
  const useRemotion = args.includes("--remotion");
  const glFlag = args.find((a) => a.startsWith("--gl=")) ?? "--gl=auto";
  const crfFlag = args.find((a) => a.startsWith("--crf=")) ?? "--crf=16";
  const draftFlag = args.includes("--draft");
  const finalBoard = args.includes("--final");

  if (cmd === "check") {
    runTsx("scripts/build-video.ts", [projDir], "Build & Pre-flight");
    if (fs.existsSync(path.join(projDir, "retention.json"))) run(py, ["scripts/retention.py", "check", projDir], "Retention checks");
    return;
  }

  if (cmd === "remux") {
    const mp4 = path.join("out", `${name}.mp4`);
    const wav = path.join("public", "audio", `${name}.wav`);
    const outMp4 = path.join("out", `${name}_sfx.mp4`);
    if (!fs.existsSync(mp4)) throw new Error(`Missing ${mp4}`);
    if (!fs.existsSync(wav)) throw new Error(`Missing ${wav}`);
    run("ffmpeg", ["-y", "-i", mp4, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", outMp4], "Remux audio");
    return;
  }

  ensureBuilt(projDir);
  if (fs.existsSync(path.join(projDir, "retention.json"))) run(py, ["scripts/retention.py", "check", projDir], "Retention checks");

  if (cmd === "storyboard") {
    runTsx("scripts/storyboard.ts", [projDir, ...(finalBoard ? ["--final"] : [])], "Generate storyboard.json & beats.md");
    const boardDir = path.join("out", `${name}_board`);
    const boardImg = path.join("out", `${name}_storyboard.jpg`);
    fs.rmSync(boardDir, { recursive: true, force: true });

    if (useRemotion) {
      run(REMOTION_BIN, ["render", "src/index.ts", "Final", boardDir, `--props=${path.join(projDir, "storyboard.json")}`, "--sequence", "--image-format=jpeg", glFlag, "--concurrency=1", "--timeout=180000"], "Render storyboard (Remotion)");
    } else {
      runTsx("scripts/render-headless.ts", [path.join(projDir, "storyboard.json"), boardDir, "--sequence", ...(finalBoard ? [] : ["--draft"]), glFlag], "Render storyboard (Headless)");
    }

    run(py, ["scripts/board_sheet.py", projDir, boardDir, boardImg], "Build storyboard contact sheet");
    if (fs.existsSync("lab/target/profile.json")) {
      run(py, ["scripts/qa_score.py", "frames", boardDir, "lab/target/profile.json"], "QA score storyboard");
    }
    return;
  }

  if (cmd === "render") {
    const outMp4 = path.join("out", `${name}.mp4`);
    const finalJson = path.join(projDir, "final.json");
    if (useRemotion) {
      run(REMOTION_BIN, ["render", "src/index.ts", "Final", outMp4, `--props=${finalJson}`, glFlag, crfFlag, "--concurrency=2", "--timeout=180000"], "Render MP4 (Remotion)");
    } else {
      runTsx("scripts/render-headless.ts", [finalJson, outMp4, ...(draftFlag ? ["--draft"] : []), crfFlag, glFlag], "Render MP4 (Headless)");
    }
    if (fs.existsSync(path.join(projDir, "retention.json")))
      run(py, ["scripts/qa_audit.py", outMp4, "--final", finalJson], "Retention audit");
    return;
  }
}

main();
