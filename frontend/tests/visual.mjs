// Run from frontend. This bundle and its isolated Python transport never enter Next.js.
import { chromium } from "playwright-core";
import { build } from "esbuild";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { readFileSync, mkdirSync } from "node:fs";
import { resolve } from "node:path";
import assert from "node:assert/strict";

const dir = "../docs/screenshots";
mkdirSync(dir, { recursive: true });
const bundle = await build({
  stdin: {
    resolveDir: process.cwd(),
    loader: "tsx",
    contents:
      'import {createRoot} from "react-dom/client";import Page from "./app/page";createRoot(document.getElementById("app")).render(<Page/>)',
  },
  bundle: true,
  write: false,
  jsx: "automatic",
  define: {
    "process.env.NEXT_PUBLIC_API_URL": '"http://localhost:3000/api"',
    "process.env.NEXT_PUBLIC_WS_URL": '"ws://localhost:3000/ws"',
    "process.env.NODE_ENV": '"production"',
  },
  plugins: [
    {
      name: "test-shell",
      setup(b) {
        b.onResolve({ filter: /^(@clerk\/nextjs|next\/dynamic)$/ }, (a) => ({
          path: a.path,
          namespace: "fixture",
        }));
        b.onLoad({ filter: /.*/, namespace: "fixture" }, (a) => ({
          loader: "tsx",
          resolveDir: process.cwd(),
          contents:
            a.path === "next/dynamic"
              ? 'import {lazy} from "react";export default (load)=>lazy(load)'
              : 'const getToken=async()=>"fixture";export const useAuth=()=>({isSignedIn:location.pathname!=="/welcome",isLoaded:true,userId:"fixture",sessionId:"test",getToken});export const UserButton=()=><span style={{fontSize:12}}>Demo</span>;export const SignInButton=({children})=>children;export const SignUpButton=SignInButton;',
        }));
      },
    },
  ],
});
const css = ["app/globals.css", "src/styles/voice.css", "app/desk/desk.css"]
  .map((f) => readFileSync(f, "utf8").trim())
  .join("\n");
const browser = await chromium.launch({
  channel: "chrome",
  headless: true,
  args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
});
const service = spawn(resolve("../.venv/Scripts/python.exe"), ["-B", "-m", "checks.ui_fixture"], {
  cwd: resolve("../backend"),
  stdio: ["pipe", "pipe", "inherit"],
  env: { ...process.env, PYTHONUTF8: "1" },
});
const queue = [];
createInterface({ input: service.stdout }).on("line", (s) => queue.shift()(JSON.parse(s)));
const page = await browser.newPage({ reducedMotion: "reduce", colorScheme: "light" });
page.setDefaultTimeout(7500);
page.on("console", (m) => {
  if (m.type() === "error" || m.type() === "warning") console.log(m.text().slice(0, 360));
});
const errors = [];
page.on("pageerror", (e) => {
  console.log(e);
  errors.push(e.message);
});
let user = "owner";
let voiceSocket;
await page.routeWebSocket("**/ws?*", (ws) => {
  voiceSocket = ws;
  ws.onMessage((msg) => {
    if (typeof msg === "string" && msg.includes('"auth"')) {
      ws.send(
        JSON.stringify({
          type: "authenticated",
          user_id: "fixture",
          expires_at: Date.now() / 1000 + 1800,
        }),
      );
      ws.send(JSON.stringify({ type: "status", status: "ready" }));
    }
  });
});
await page.route("**/*", async (r) => {
  const url = new URL(r.request().url()),
    p = url.pathname;
  if (url.origin !== "http://localhost:3000") return r.abort();
  if (p.startsWith("/api/")) {
    const response = await new Promise((done) => {
      queue.push(done);
      service.stdin.write(
        JSON.stringify({
          user,
          method: r.request().method(),
          path: p.slice(4),
          body: r.request().postDataJSON(),
        }) + "\n",
      );
    });
    return r.fulfill({ status: response.status, json: response.body });
  }
  if (p === "/bundle.js")
    return r.fulfill({ contentType: "application/javascript", body: bundle.outputFiles[0].text });
  if (p.startsWith("/vad/")) return r.continue();
  if (p === "/sans" || p === "/mono")
    return r.fulfill({
      path:
        "node_modules/geist/dist/fonts/" +
        (p === "/sans" ? "geist-sans/Geist-Variable.woff2" : "geist-mono/GeistMono-Variable.woff2"),
    });
  return r.fulfill({
    contentType: "text/html",
    body:
      '<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><style>' +
      css +
      '\n@font-face{font-family:Geist;src:url(/sans)}@font-face{font-family:Mono;src:url(/mono)}:root{--font-geist-sans:Geist;--font-geist-mono:Mono}</style><div id="app"></div><script>document.documentElement.dataset.theme=localStorage.getItem("mvb-theme")||"system"</script><script src="/bundle.js"></script>',
  });
});
const btn = (name) => page.getByRole("button", { name, exact: true }).first();
const click = (name) => btn(name).click();
const goto = (path) => page.goto("http://localhost:3000/" + path);
const width = (w) => page.setViewportSize({ width: w, height: w > 1000 ? 900 : 820 });
const theme = (t) => page.getByLabel("Theme", { exact: true }).first().selectOption(t);
const screens = [1920, 1440, 1366, 1280, 1024, 768, 430, 390, 360];
async function check(name) {
  await page.evaluate(() => document.fonts.ready);
  const previous = await page.evaluate(() => document.documentElement.dataset.theme);
  for (const mode of ["light", "dark"]) {
    await page.evaluate((t) => {
      document.documentElement.dataset.theme = t;
    }, mode);
    for (const w of screens) {
      await width(w);
      await page.waitForTimeout(45);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      if (overflow > 1) errors.push(name + " " + w + " overflow " + overflow);
    }
  }
  await page.evaluate((t) => {
    document.documentElement.dataset.theme = t;
  }, previous);
  await width(1440);
  console.log("Checked", name);
}
async function shot(name, w = 1440) {
  await width(w);
  await page.waitForTimeout(260);
  await page.screenshot({ path: dir + "/" + name + ".png" });
}
try {
  await goto("welcome");
  await clickReady("Sign in");
  await check("welcome");
  await shot("welcome");
  user = "fresh-owner";
  await goto("signup");
  await page.getByRole("button", {name:/Company account/}).waitFor();
  await check("account choice");
  await shot("signup");
  await page.getByRole("button", {name:/Company account/}).click();
  await page.getByLabel("Company name").fill("Demo Shop");
  await click("Create workspace");
  await click("Add company");
  await page.getByLabel("Company name").fill("Second Shop");
  await click("Create company");
  await page
    .getByLabel("Manage company")
    .locator("option:checked")
    .filter({hasText:"Second Shop"})
    .waitFor({ state: "attached" });
  user = "fresh-customer";
  await goto("signup");
  await page.getByRole("button", {name:/Customer account/}).click();
  await page.locator(".accountChoices button").first().click();
  await clickReady("Switch to voice");
  user = "owner";
  await goto("owner");
  await page.locator(".metrics").waitFor();
  await check("overview");
  await shot("overview");
  await theme("dark");
  await page.reload();
  await page.locator(".metrics").waitFor();
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await shot("overview-mobile", 390);
  await click("Open navigation");
  await shot("navigation", 390);
  await page.keyboard.press("Escape");
  await width(1440);
  await click("Toggle sidebar");
  await click("Toggle sidebar");
  await page.keyboard.press("Control+k");
  await page.getByRole("dialog").waitFor();
  await page.keyboard.press("Escape");
  await click("Quality assurance");
  await check("QA");
  await shot("quality");
  await click("Conversations");
  await page.locator(".turn").first().waitFor();
  await page.locator(".history button").nth(1).click();
  await page.locator(".turn").nth(2).waitFor();
  await check("review");
  await shot("review");
  await click("Tickets");
  await page.locator(".records").waitFor();
  await check("tickets");
  await click("Open");
  await shot("ticket");
  await page.getByLabel("Status", { exact: true }).fill("Resolved");
  await click("Save ticket");
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  await click("Orders");
  await page.locator(".records").waitFor();
  await check("orders");
  await shot("orders");
  await click("New order");
  await page.getByLabel("Reference", { exact: true }).fill("8888");
  await page
    .getByLabel("Customer code")
    .fill(await page.locator("tbody tr td:nth-child(2)").first().innerText());
  await click("Save order");
  await page.getByText("8888", { exact: true }).waitFor();
  await click("Knowledge");
  await page.locator(".library .listItem").first().click();
  await click("Save and publish");
  await page.getByText("Indexed", { exact: false }).first().waitFor();
  await check("knowledge");
  await shot("knowledge");
  await click("Test knowledge");
  await page.getByLabel("Customer question").fill("Returns?");
  await click("Test search");
  await page.getByText(/No passages/).waitFor();
  await page.keyboard.press("Escape");
  await click("New policy");
  await page.getByLabel("Document title").fill("Delivery");
  await page.getByLabel("Policy text").fill("Deliveries take two days.");
  await click("Save and publish");
  await page.getByText("Delivery", { exact: true }).first().waitFor();
  await click("Delete");
  await click("Delete policy");
  await page.getByText("Policy deleted").waitFor();
  await click("Company settings");
  await check("settings");
  await shot("settings");
  await page.getByLabel("Manage company").selectOption({ index: 1 });
  await page.locator(".setup").waitFor();
  await shot("empty");
  user = "test0";
  await goto("customer");
  await clickReady("Switch to voice");
  await theme("light");
  await check("customer");
  await shot("customer");
  await click("Create a ticket");
  await page.getByText(/Please describe/).waitFor();
  await page.getByLabel("Message", { exact: true }).fill("My parcel was damaged.");
  await page.keyboard.press("Enter");
  await clickReady("Submit ticket");
  await shot("confirmation", 390);
  await width(1440);
  await click("Edit");
  await page.getByLabel("Message", { exact: true }).fill("The box arrived open.");
  await click("Review correction");
  await click("Submit ticket");
  await page.getByText(/ticket TKT-/).waitFor();
  await click("Conversation history");
  await page.getByRole("dialog").waitFor();
  await page.keyboard.press("Escape");
  await shot("chat");
  await click("Switch to voice");
  await clickReady("Start call");
  await check("voice");
  await theme("dark");
  await shot("voice");
  await width(390);
  await btn("Start call").waitFor();
  await shot("voice-mobile", 390);
  await width(1440);
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await click("Start call");
  await page.waitForTimeout(4200);
  console.log("Audio", await page.locator(".stage").innerText());
  await clickReady("Mute");
  await shot("listening");
  await click("Mute");
  await click("Unmute");
  voiceSocket.send(JSON.stringify({ type: "no_speech" }));
  await page
    .locator(".stage h2")
    .getByText(/understand that/)
    .waitFor();
  voiceSocket.send(JSON.stringify({ type: "done" }));
  await page.locator(".stage h2").getByText("Listening").waitFor();
  // Deterministic PCM for the playback meter and interruption control.
  const pcm = Buffer.alloc(44 + 96000);
  pcm.write("RIFF");
  pcm.writeUInt32LE(pcm.length - 8, 4);
  pcm.write("WAVEfmt ", 8);
  pcm.writeUInt32LE(16, 16);
  pcm.writeUInt16LE(1, 20);
  pcm.writeUInt16LE(1, 22);
  pcm.writeUInt32LE(16000, 24);
  pcm.writeUInt32LE(32000, 28);
  pcm.writeUInt16LE(2, 32);
  pcm.writeUInt16LE(16, 34);
  pcm.write("data", 36);
  pcm.writeUInt32LE(96000, 40);
  for (let i = 0; i < 48000; i++)
    pcm.writeInt16LE(Math.round(6000 * Math.sin(i / 9) * Math.sin(i / 260)), 44 + i * 2);
  voiceSocket.send(JSON.stringify({ type: "audio", audio: pcm.toString("base64") }));
  await clickReady("Interrupt");
  await shot("playback");
  await click("Interrupt");
  await click("End call");
  await clickReady("Switch to voice");
  console.log("Issues", errors);
  assert.equal(errors.length, 0);
} catch (e) {
  console.log((await page.locator("body").innerText()).slice(-700));
  await shot("failure");
  throw e;
} finally {
  service.stdin.end();
  await browser.close();
}
async function clickReady(label) {
  await btn(label).waitFor();
}
