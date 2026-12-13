// Two-line output for the render commands: a live progress bar, and one line for warnings and errors.
// Everything the steps print goes to a log file instead.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ERROR = /\bFAIL(ED)?\b|\bfailed\b|Traceback|\b\w*Error\b|\bERROR\b/;
const WARN = /\bWARN(ING)?\b|fall(ing)? back|^- shot \S+ \(/;   // preflight lists its warnings as "- shot <id> (<code>)"
const SUMMARY = /^(QA|AUDIT)\b.*(: OK|PASS|\d+ FAIL)|^Traceback/;       // repeats, not new issues
const FRAMES = /(?:(\d+)\/(\d+) frames|Rendered (\d+)\/(\d+))/;   // render-headless.ts, Remotion

export class Display {
  private errors: string[] = [];
  private warnings: string[] = [];
  private lastLine = "";
  private fraction = 0;
  private label = "starting";
  private drawn = false;
  private shotsDone = 0;
  private shotEnds: number[] = [];   // the frame each shot ends on
  private readonly t0 = Date.now();
  private readonly tty = !!process.stdout.isTTY && process.env.TERM !== "dumb";
  private readonly timer: NodeJS.Timeout | undefined;

  private readonly title: string;
  private readonly logPath: string;

  constructor(title: string, logPath: string) {
    this.title = title;
    this.logPath = logPath;
    fs.mkdirSync(path.dirname(logPath), { recursive: true });
    fs.writeFileSync(logPath, "");
    if (this.tty) this.timer = setInterval(() => this.draw(), 500);
  }

  /** Shot lengths in frames, so the bar can count the shots rendered. */
  setShots(frames: number[]) {
    let end = 0;
    this.shotEnds = frames.map((f) => (end += f));
    this.shotsDone = 0;
  }

  /** Run one step; `from` and `to` are the part of the whole bar it covers. */
  run(cmd: string, args: string[], label: string, from: number, to: number): Promise<void> {
    this.label = label;
    this.fraction = Math.max(this.fraction, from);
    this.line(`=== ${label} ===`);
    this.draw();
    return new Promise((resolve, reject) => {
      const child = spawn(cmd, args, { stdio: ["ignore", "pipe", "pipe"], env: { ...process.env, PYTHONUNBUFFERED: "1" } });
      const pending = ["", ""];
      [child.stdout, child.stderr].forEach((stream, i) => {
        stream.setEncoding("utf8");
        stream.on("data", (chunk: string) => {
          const parts = (pending[i] + chunk).split(/\r|\n/);   // progress lines end in \r
          pending[i] = parts.pop() ?? "";
          for (const part of parts) this.line(part, from, to);
          this.draw();
        });
      });
      child.on("error", reject);
      child.on("close", (code) => {
        for (const rest of pending) if (rest) this.line(rest, from, to);
        if (code === 0) {
          this.fraction = Math.max(this.fraction, to);
          return resolve();
        }
        if (!this.errors.length) this.errors.push(this.lastLine || `exit code ${code}`);
        reject(new Error(`${label} failed`));
      });
    });
  }

  private line(raw: string, from = 0, to = 0) {
    const text = raw.trim();
    if (!text) return;
    const m = text.match(FRAMES);
    if (m) {
      const done = Number(m[1] ?? m[3]);
      const total = Number(m[2] ?? m[4]);
      this.fraction = Math.max(this.fraction, from + (done / total) * (to - from));
      this.shotsDone = this.shotEnds.filter((end) => end <= done).length;
      return;
    }
    fs.appendFileSync(this.logPath, text + "\n");
    this.lastLine = text;
    if (SUMMARY.test(text)) return;
    if (ERROR.test(text)) this.errors.push(text);
    else if (WARN.test(text)) this.warnings.push(text);
  }

  finish(ok: boolean, error?: unknown) {
    if (this.timer) clearInterval(this.timer);
    if (!ok && !this.errors.length) this.errors.push(String(error));
    if (ok) this.fraction = 1;
    this.label = ok ? "done" : "failed";
    this.draw(true);
  }

  private bar(): string {
    const secs = Math.floor((Date.now() - this.t0) / 1000);
    const full = Math.floor(this.fraction * 30);
    const shots = this.shotEnds.length ? `[${this.shotsDone}/${this.shotEnds.length} shots] ` : "";
    return `${this.title} ${"█".repeat(full)}${"░".repeat(30 - full)} ${String(Math.floor(this.fraction * 100)).padStart(3)}% ` +
      `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}  ${shots}${this.label}`;
  }

  private status(final: boolean): string {
    const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
    const head = `${count(this.errors.length, "error")}, ${count(this.warnings.length, "warning")}`;
    const latest = this.errors.at(-1) ?? this.warnings.at(-1) ?? "";
    const tail = final ? ` | log: ${this.logPath}` : "";
    const room = this.tty ? (process.stdout.columns || 80) - 1 - head.length - tail.length - 2 : 300;
    const short = latest.length <= room ? latest : room > 3 ? `${latest.slice(0, room - 3)}...` : "";
    return `${head}${short ? `: ${short}` : ""}${tail}`;
  }

  private draw(final = false) {
    if (!this.tty) {   // piped (an agent or a file): only the finished two lines
      if (final) process.stdout.write(`${this.bar()}\n${this.status(true)}\n`);
      return;
    }
    const cols = (process.stdout.columns || 80) - 1;
    const status = final ? this.status(true) : this.status(false).slice(0, cols);
    const back = this.drawn ? "\r\x1b[1A" : "\r";
    process.stdout.write(`${back}\x1b[K${this.bar().slice(0, cols)}\n\x1b[K${status}${final ? "\n" : ""}`);
    this.drawn = true;
  }
}
