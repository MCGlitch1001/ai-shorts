// Direct headless WebGL renderer + ffmpeg pipe (bypasses Remotion per-frame overhead and 17-frame batching).
//   npx tsx scripts/render-headless.ts <props.json> <out.mp4 | out_dir> [--sequence] [--draft] [--crf=16] [--gl=angle|swiftshader] [--frames=a-b]
import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";

interface CdpPending {
  resolve: (v: any) => void;
  reject: (e: Error) => void;
}

class CdpClient {
  private ws: WebSocket;
  private nextId = 1;
  private pending = new Map<number, CdpPending>();

  private constructor(ws: WebSocket) {
    this.ws = ws;
    ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id && this.pending.has(msg.id)) {
        const p = this.pending.get(msg.id)!;
        this.pending.delete(msg.id);
        if (msg.error) p.reject(new Error(msg.error.message ?? JSON.stringify(msg.error)));
        else p.resolve(msg.result);
      }
    });
  }

  static async connect(wsUrl: string): Promise<CdpClient> {
    const ws = new WebSocket(wsUrl);
    await new Promise<void>((resolve, reject) => {
      ws.addEventListener("open", () => resolve());
      ws.addEventListener("error", (e) => reject(new Error(`CDP WebSocket error: ${String(e)}`)));
    });
    return new CdpClient(ws);
  }

  send(method: string, params: Record<string, unknown> = {}): Promise<any> {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async eval<T = any>(expression: string): Promise<T> {
    const res = await this.send("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (res.exceptionDetails) {
      throw new Error(res.exceptionDetails.exception?.description ?? res.exceptionDetails.text ?? "Browser eval error");
    }
    return res.result?.value as T;
  }

  close() {
    this.ws.close();
  }
}

function findBrowser(): string {
  const envPath = process.env.CHROME_PATH || process.env.PUPPETEER_EXECUTABLE_PATH;
  if (envPath && fs.existsSync(envPath)) return envPath;

  // Check Remotion's downloaded chrome-headless-shell first if present
  const remotionDir = path.resolve("node_modules/.remotion");
  if (fs.existsSync(remotionDir)) {
    const stack = [remotionDir];
    while (stack.length) {
      const cur = stack.pop()!;
      for (const entry of fs.readdirSync(cur, { withFileTypes: true })) {
        const full = path.join(cur, entry.name);
        if (entry.isDirectory()) stack.push(full);
        else if (entry.name === "chrome-headless-shell" || entry.name === "chrome-headless-shell.exe") return full;
      }
    }
  }

  const plat = process.platform;
  const candidates: string[] = [];
  if (plat === "win32") {
    const pf = process.env.ProgramFiles ?? "C:\\Program Files";
    const pf86 = process.env["ProgramFiles(x86)"] ?? "C:\\Program Files (x86)";
    const local = process.env.LocalAppData ?? "";
    candidates.push(
      path.join(pf, "Google\\Chrome\\Application\\chrome.exe"),
      path.join(pf86, "Google\\Chrome\\Application\\chrome.exe"),
      path.join(local, "Google\\Chrome\\Application\\chrome.exe"),
      path.join(pf86, "Microsoft\\Edge\\Application\\msedge.exe"),
      path.join(pf, "Microsoft\\Edge\\Application\\msedge.exe"),
    );
  } else if (plat === "darwin") {
    candidates.push(
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
      "/Applications/Chromium.app/Contents/MacOS/Chromium",
      "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    );
  } else {
    for (const cmd of ["google-chrome", "chromium", "chromium-browser", "microsoft-edge"]) {
      try {
        const found = execFileSync("which", [cmd], { encoding: "utf8" }).trim();
        if (found) candidates.push(found);
      } catch { /* not in PATH */ }
    }
    candidates.push("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium");
  }

  for (const c of candidates) {
    if (c && fs.existsSync(c)) return c;
  }
  throw new Error("No Chrome/Chromium/Edge binary found. Set CHROME_PATH or install Chrome/Chromium.");
}

async function bundleClient(): Promise<string> {
  // Dynamically import esbuild (installed as a transitive dependency of @remotion/cli / tsx)
  const esbuild = await import("esbuild");
  const res = await esbuild.build({
    entryPoints: [path.resolve("src/headless/client.ts")],
    bundle: true,
    write: false,
    format: "iife",
    platform: "browser",
    target: "es2022",
    sourcemap: false,
  });
  return res.outputFiles[0].text;
}

async function main() {
  const args = process.argv.slice(2);
  const positional = args.filter((a) => !a.startsWith("--"));
  const propsPath = positional[0];
  const outTarget = positional[1];
  if (!propsPath || !outTarget) {
    console.error("usage: npx tsx scripts/render-headless.ts <props.json> <out.mp4 | out_dir> [--sequence] [--draft] [--crf=16] [--gl=angle|swiftshader] [--frames=a-b]");
    process.exit(1);
  }

  const sequence = args.includes("--sequence");
  const draftFlag = args.includes("--draft");
  const crfArg = args.find((a) => a.startsWith("--crf="));
  const crf = crfArg ? crfArg.split("=")[1] : "16";
  const glArg = args.find((a) => a.startsWith("--gl="))?.split("=")[1] ?? "auto";
  const framesArg = args.find((a) => a.startsWith("--frames="))?.split("=")[1];

  const props = JSON.parse(fs.readFileSync(propsPath, "utf8"));
  const shots = props.shots;
  const totalFrames: number = shots.shots.reduce((n: number, s: { frames: number }) => n + s.frames, 0);
  const width: number = shots.width ?? 720;
  const height: number = shots.height ?? 960;
  const draft = draftFlag || shots.quality === "draft";
  const scale = draft ? 1 : (props.scale ?? 2);

  let startFrame = 0;
  let endFrame = totalFrames - 1;
  if (framesArg) {
    const [a, b] = framesArg.split("-").map(Number);
    if (!Number.isInteger(a) || !Number.isInteger(b) || a < 0 || b < a || b >= totalFrames) {
      throw new Error(`Invalid --frames=${framesArg} (total frames: ${totalFrames})`);
    }
    startFrame = a;
    endFrame = b;
  }

  const t0 = Date.now();
  const bundleJs = await bundleClient();
  const fontPath = path.resolve("public/fonts/Poppins-Bold.ttf");
  const fontBytes = fs.existsSync(fontPath) ? fs.readFileSync(fontPath) : null;

  const server = http.createServer((req, res) => {
    if (req.url === "/client.js") {
      res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
      res.end(bundleJs);
    } else if (req.url === "/Poppins-Bold.ttf" && fontBytes) {
      res.writeHead(200, { "Content-Type": "font/ttf" });
      res.end(fontBytes);
    } else {
      res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
      res.end("<!doctype html><html><body style='margin:0;background:#000'><script src='/client.js'></script></body></html>");
    }
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", () => resolve()));
  const port = (server.address() as { port: number }).port;
  const baseUrl = `http://127.0.0.1:${port}`;

  const browserBin = findBrowser();
  const glModes = glArg === "auto" ? ["angle", "swiftshader"] : [glArg];

  for (let modeIdx = 0; modeIdx < glModes.length; modeIdx++) {
    const glMode = glModes[modeIdx];
    const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "blocky-headless-"));
    const isShell = path.basename(browserBin).includes("chrome-headless-shell");
    const browserArgs = [
      ...(isShell ? [] : ["--headless=new"]),
      "--remote-debugging-port=0",
      `--user-data-dir=${userDataDir}`,
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-background-timer-throttling",
      "--disable-renderer-backgrounding",
      "--disable-dev-shm-usage",
      "--enable-webgl",
      "--ignore-gpu-blocklist",
      "--use-gl=angle",
      ...(glMode === "swiftshader" ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] : []),
      ...(process.platform === "linux" ? ["--no-sandbox"] : []),
      "about:blank",
    ];

    const chrome = spawn(browserBin, browserArgs, { stdio: ["ignore", "pipe", "pipe"] });
    let cdp: CdpClient | null = null;

    try {
      const wsEndpoint = await new Promise<string>((resolve, reject) => {
        const timeout = setTimeout(() => reject(new Error("Timed out waiting for headless browser DevTools URL")), 20000);
        const onData = (chunk: Buffer) => {
          const m = chunk.toString().match(/DevTools listening on (ws:\/\/\S+)/);
          if (m) {
            clearTimeout(timeout);
            resolve(m[1]);
          }
        };
        chrome.stderr.on("data", onData);
        chrome.stdout.on("data", onData);
        chrome.on("exit", (code) => {
          clearTimeout(timeout);
          reject(new Error(`Browser exited early with code ${code}`));
        });
      });

      const httpBase = wsEndpoint.replace(/^ws:/, "http:").replace(/\/devtools\/browser\/.*$/, "");
      const targets = (await (await fetch(`${httpBase}/json/list`)).json()) as { type: string; webSocketDebuggerUrl: string }[];
      const pageTarget = targets.find((t) => t.type === "page") ?? targets[0];
      if (!pageTarget?.webSocketDebuggerUrl) throw new Error("No page target in headless browser");

      cdp = await CdpClient.connect(pageTarget.webSocketDebuggerUrl);
      await cdp.send("Page.enable");
      await cdp.send("Runtime.enable");
      await cdp.send("Page.navigate", { url: baseUrl });
      await cdp.eval(`new Promise(r => { const check = () => window.__initReel ? r() : setTimeout(check, 20); check(); })`);

      let info: { renderer: string; webgl2: boolean };
      try {
        info = await cdp.eval<{ renderer: string; webgl2: boolean }>(
          `window.__initReel(${JSON.stringify({
            shots,
            captions: props.captions ?? [],
            overlays: props.overlays,
            width,
            height,
            scale,
            draft,
            fontUrl: `${baseUrl}/Poppins-Bold.ttf`,
          })})`
        );
      } catch (err) {
        if (modeIdx + 1 < glModes.length && String(err).includes("Error creating WebGL context")) {
          console.warn(`[headless] ${glMode} WebGL context failed, falling back to ${glModes[modeIdx + 1]}...`);
          continue;
        }
        throw err;
      }
      console.log(`[headless] ${path.basename(browserBin)} | GL: ${info.renderer} | webgl2: ${info.webgl2} | ${width}x${height} scale=${scale} draft=${draft}`);

      const count = endFrame - startFrame + 1;
      if (sequence) {
        fs.mkdirSync(outTarget, { recursive: true });
        for (let f = startFrame; f <= endFrame; f++) {
          const dataUrl = await cdp.eval<string>(`window.__renderFrame(${f}, "image/jpeg", 0.94)`);
          const b64 = dataUrl.slice(dataUrl.indexOf(",") + 1);
          const name = `${String(f).padStart(3, "0")}.jpeg`;
          fs.writeFileSync(path.join(outTarget, name), Buffer.from(b64, "base64"));
          if ((f - startFrame + 1) % 10 === 0 || f === endFrame) {
            process.stdout.write(`\r[headless] sequence ${f - startFrame + 1}/${count} frames`);
          }
        }
        console.log(`\n[headless] wrote ${count} frames to ${outTarget} in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
      } else {
        fs.mkdirSync(path.dirname(path.resolve(outTarget)), { recursive: true });
        const audioRel: string | undefined = props.audio;
        const audioPath = audioRel ? path.resolve("public", audioRel) : null;
        const hasAudio = audioPath && fs.existsSync(audioPath);

        const ffArgs = [
          "-y",
          "-f", "image2pipe",
          "-vcodec", "png",
          "-framerate", "30",
          "-i", "-",
          ...(hasAudio ? ["-i", audioPath!] : []),
          "-c:v", "libx264",
          "-crf", crf,
          "-pix_fmt", "yuv420p",
          ...(hasAudio ? ["-c:a", "aac", "-b:a", "192k"] : []),
          outTarget,
        ];
        const ff = spawn("ffmpeg", ffArgs, { stdio: ["pipe", "inherit", "pipe"] });
        let ffErr = "";
        ff.stderr.on("data", (d) => { ffErr += d.toString(); });
        ff.stdin.on("error", () => { /* handled by ffDone exit code */ });
        const ffDone = new Promise<void>((resolve, reject) => {
          ff.on("exit", (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg exited ${code}:\n${ffErr.slice(-800)}`))));
        });

        for (let f = startFrame; f <= endFrame; f++) {
          const dataUrl = await cdp.eval<string>(`window.__renderFrame(${f}, "image/png", 1)`);
          const b64 = dataUrl.slice(dataUrl.indexOf(",") + 1);
          const buf = Buffer.from(b64, "base64");
          if (!ff.stdin.write(buf)) {
            await new Promise<void>((r) => ff.stdin.once("drain", () => r()));
          }
          if ((f - startFrame + 1) % 30 === 0 || f === endFrame) {
            const elapsed = (Date.now() - t0) / 1000;
            const fps = (f - startFrame + 1) / elapsed;
            process.stdout.write(`\r[headless] ${f - startFrame + 1}/${count} frames (${fps.toFixed(1)} fps)`);
          }
        }
        ff.stdin.end();
        await ffDone;
        console.log(`\n[headless] rendered ${outTarget} in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
      }
      await cdp.eval("window.__disposeReel()").catch(() => {});
      break;
    } finally {
      cdp?.close();
      chrome.kill("SIGTERM");
      // Chrome can still be writing its profile as it exits: retry, and never fail a finished render over temp files
      try { fs.rmSync(userDataDir, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 }); } catch {}
    }
  }
  server.close();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
