"""Drive a logged-in Google Flow tab: images, reference-to-image, and video.

    python flow_studio.py status
    python flow_studio.py image --prompt "…" --out a.png [--ref ref.png ...]
    python flow_studio.py video --prompt "…" --out a.mp4 --max-credits 5 [--start first.png] [--ref ingredient.png ...]
    python flow_studio.py batch --config jobs.json --output dir --max-credits 30

Images cost 0 credits. Video costs credits; nothing that costs credits is
generated unless --max-credits covers the amount Flow displays, and the
displayed amount is checked immediately before the create button is pressed.

Uses the CDP harness from the flow-shorts skill (Chrome on port 9222, logged in).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

HARNESS_DIR = Path(__file__).resolve().parents[2] / "flow-shorts" / "scripts"
sys.path.insert(0, str(HARNESS_DIR))
import browser_harness as bh  # noqa: E402

FLOW_URL = "https://flow.google.com"
PORT = 9222

# --- JS snippets (all return a JSON string of {x, y} to click, or a reason) ----
_CENTER = "const r = e.getBoundingClientRect(); return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2});"
JS_NEW_PROJECT = f"""(() => {{
  const e = Array.from(document.querySelectorAll('button,a,[role=button]'))
    .find(e => /New project|새 프로젝트/i.test(e.innerText || ''));
  if (!e) return 'not-found';
  e.scrollIntoView({{block: 'center'}}); {_CENTER}
}})()"""
JS_MODEL_DROPDOWN = f"""(() => {{
  const sc = document.querySelector('.settings-content');
  const e = sc ? Array.from(sc.querySelectorAll('button')).find(x => /arrow_drop_down/.test(x.textContent)) : null;
  if (!e) return 'no-dropdown'; {_CENTER}
}})()"""
JS_MODEL_OPTIONS = (
    "Array.from(document.querySelectorAll('.cdk-overlay-container [role=option], "
    ".cdk-overlay-container [role=menuitem], .cdk-overlay-container mat-option, .model-select-option'))"
)
JS_ADD_BUTTON = f"""(() => {{
  // the + inside the prompt composer — the sidebar has its own "add" buttons (Library, Create tool)
  let n = document.querySelector('.ProseMirror');
  if (!n) return 'no-prompt-box';
  let e = null;
  for (let i = 0; i < 8 && n.parentElement && !e; i++) {{
    n = n.parentElement;
    e = Array.from(n.querySelectorAll('button')).find(b => b.textContent.trim() === 'add' && b.getBoundingClientRect().width > 0);
  }}
  if (!e) return 'no-add-button'; {_CENTER}
}})()"""
JS_UPLOAD_MEDIA = f"""(() => {{
  const e = Array.from(document.querySelectorAll('.cdk-overlay-container button, .cdk-overlay-container [role=button], .cdk-overlay-container div'))
    .filter(e => /^(upload\\s*)?Upload media$/.test((e.innerText || '').trim())).pop();
  if (!e) return 'no-upload-button'; {_CENTER}
}})()"""
JS_ADD_TO_PROMPT = f"""(() => {{
  const e = Array.from(document.querySelectorAll('button')).find(b => /Add to prompt/.test(b.innerText));
  if (!e) return 'no-add-to-prompt'; {_CENTER}
}})()"""
# an empty project's picker has no "Add to prompt" button until an asset is selected
JS_PICKER_OPEN = "/Upload media/.test(document.querySelector('.cdk-overlay-container')?.innerText || '')"
JS_HAS_ADD_TO_PROMPT = "!!Array.from(document.querySelectorAll('button')).find(b => /Add to prompt/.test(b.innerText))"
JS_PICKER_TEXT = "document.querySelector('.cdk-overlay-container')?.innerText || ''"
JS_SETTINGS = """(() => {
  const sc = document.querySelector('.settings-content');
  if (!sc) return null;
  const dd = Array.from(sc.querySelectorAll('button')).find(x => /arrow_drop_down/.test(x.textContent));
  const toggles = Array.from(sc.querySelectorAll('.mat-button-toggle-button')).map(b => ({
    label: b.innerText.trim().split('\\n').pop().trim(),
    on: b.closest('mat-button-toggle').classList.contains('mat-button-toggle-checked')}));
  const m = sc.innerText.match(/Generating will use (\\d+) credits?/);
  return JSON.stringify({model: dd ? dd.innerText.split('\\n')[0].trim() : null, toggles, credits: m ? Number(m[1]) : null});
})()"""
JS_TILES = """JSON.stringify(Array.from(document.querySelectorAll('flow-grid-tile-container')).map(t => {
  const v = t.querySelector('video'); const i = t.querySelector('img');
  return {title: t.getAttribute('aria-label'), kind: t.querySelector('flow-video-tile') ? 'video' : 'image',
          src: v ? (v.currentSrc || v.src || '') : (i ? i.src : '')};
}))"""
JS_PROGRESS = "(document.body.innerText.match(/\\d+%/g) || []).length"
JS_REF_CHIPS = """(() => {
  let n = document.querySelector('.ProseMirror'); if (!n) return 0;
  for (let i = 0; i < 6 && n.parentElement; i++) n = n.parentElement;
  return Array.from(n.querySelectorAll('img')).filter(i => i.width <= 120).length;
})()"""


def _key(url: str) -> str:
    """One asset is served under several suffixes (=s1600-rw, =mm,22,15 …)."""
    return url.rsplit("=", 1)[0] if "/asb/" in url else url


class CreditsError(RuntimeError):
    pass


def _ensure_tab() -> None:
    """Open a Flow tab if the window was closed. Chrome only accepts PUT on /json/new,
    and the harness's own fallback uses GET (HTTP 405)."""
    tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=5).read())
    if any(t.get("type") == "page" and "flow" in (t.get("url") or "") for t in tabs):
        return
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}/json/new?{FLOW_URL}", method="PUT"), timeout=10)
    time.sleep(6)


class Flow:
    def __init__(self, shots: Path):
        self.shots = shots
        _ensure_tab()
        self.h = bh.FlowHarness(bh.get_ws_url(PORT, FLOW_URL), shots)

    def close(self) -> None:
        self.h.close()

    # -- plumbing -------------------------------------------------------------
    def click(self, js: str, what: str) -> None:
        r = self.h._mouse_click_center(js)  # real mouse click; JS .click() misses Angular bindings
        if r != "clicked":
            raise LookupError(f"{what}: {r} (screenshot: {self.h.screenshot('fail_' + re.sub(r'\\W+', '_', what))})")

    def escape(self) -> None:
        for ty in ("keyDown", "keyUp"):
            self.h.ws.send("Input.dispatchKeyEvent", {"type": ty, "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
        time.sleep(0.8)

    def ensure_project(self) -> None:
        """The prompt box exists only inside a project; Flow opens on the project list."""
        if self.h.eval_js("!!document.querySelector('.ProseMirror')"):
            return
        self.click(JS_NEW_PROJECT, "New project button")
        for _ in range(15):
            time.sleep(2)
            if self.h.eval_js("!!document.querySelector('.ProseMirror')"):
                return
        raise RuntimeError("opened a new project but the prompt box never appeared")

    # -- settings -------------------------------------------------------------
    def settings(self) -> dict[str, Any]:
        self.h._open_settings_panel()
        return json.loads(self.h.eval_js(JS_SETTINGS))

    def _toggle(self, label: str, required: bool = True) -> None:
        labels = [t["label"] for t in self.settings()["toggles"]]
        if label not in labels:
            if required:
                raise LookupError(f"setting '{label}' is not offered here (available: {labels})")
            return
        self.h._click_settings_toggle(label)

    @staticmethod
    def _plain(name: str | None) -> str:
        """Model names carry emoji and notes ('🍌 Nano Banana 2.1', '… | Leaving Dec 5')."""
        return re.sub(r"^[^A-Za-z0-9]+", "", (name or "").split("|")[0]).strip()

    def _model(self, name: str) -> None:
        name = self._plain(name)
        if self._plain(self.settings()["model"]) == name:
            return
        self.click(JS_MODEL_DROPDOWN, "model dropdown")
        time.sleep(1.2)
        names = self.h.eval_js(f"JSON.stringify({JS_MODEL_OPTIONS}.map(e => e.innerText.trim().split('\\n')[0].trim()))")
        self.click(f"""(() => {{
          const e = {JS_MODEL_OPTIONS}.filter(e => e.innerText.trim().split('\\n')[0].replace(/^[^A-Za-z0-9]+/, '').trim() === {json.dumps(name)}).pop();
          if (!e) return 'model-not-listed (have: ' + {json.dumps(names)} + ')'; {_CENTER}
        }})()""", f"model '{name}'")
        time.sleep(1.2)
        if self._plain(self.settings()["model"]) != name:
            raise RuntimeError(f"model did not switch to '{name}'")

    def configure(self, kind: str, aspect: str, model: str | None, count: int, duration: str | None = None,
                  submode: str | None = None, thinking: str | None = None) -> dict[str, Any]:
        """Set the generation settings and return what the panel now shows (incl. credits)."""
        self._toggle("Image" if kind == "image" else "Video")
        if kind == "video":
            self._toggle(submode or "Ingredients")
        if model:
            self._model(model)
        self._toggle(aspect)
        if duration:
            self._toggle(duration, required=False)  # Omni 1.2 Flash offers no duration choice
        if thinking:
            self._toggle(thinking)
        self._toggle(f"x{count}")
        s = self.settings()
        self.h._close_settings_panel()
        return s

    # -- references -----------------------------------------------------------
    def _pick(self, opener_js: str, opener_name: str, ref: str) -> None:
        """Open the asset picker, upload `ref` if it is a local file, select it, add it to the prompt."""
        if not self.h.eval_js(JS_PICKER_OPEN):
            self.click(opener_js, opener_name)
        for _ in range(10):
            if self.h.eval_js(JS_PICKER_OPEN):
                break
            time.sleep(0.5)
        else:
            raise LookupError(f"asset picker did not open from {opener_name}")
        title = ref
        path = Path(ref).expanduser()
        if path.is_file():
            title = path.name
            if f"\n{title}\n" not in "\n" + self.h.eval_js(JS_PICKER_TEXT) + "\n":
                self._upload(path)
        row = f"""(() => {{
          const e = Array.from(document.querySelectorAll('.cdk-overlay-container *'))
            .filter(e => {{
              if (e.children.length) return false;
              const t = (e.innerText || '').trim();  // long titles are shown truncated with an ellipsis
              return t === {json.dumps(title)} || (t.endsWith('…') && t.length > 8 && {json.dumps(title)}.startsWith(t.slice(0, -1)));
            }})[0];
          if (!e) return 'asset-not-in-picker'; e.scrollIntoView({{block: 'center'}}); {_CENTER}
        }})()"""
        self.click(row, f"asset '{title}'")
        time.sleep(1.0)
        # Ingredients need "Add to prompt"; a Start/End frame slot takes the row click itself
        if self.h.eval_js(JS_HAS_ADD_TO_PROMPT):
            self.click(JS_ADD_TO_PROMPT, "Add to prompt")
            time.sleep(1.5)
        if self.h.eval_js(JS_PICKER_OPEN):
            self.escape()

    def clear_attachments(self) -> None:
        """Drop references left in the prompt box by an earlier (failed) attempt."""
        for _ in range(4):
            if not self.h.eval_js(JS_REF_CHIPS):
                return
            r = self.h._mouse_click_center(f"""(() => {{
              let n = document.querySelector('.ProseMirror');
              for (let i = 0; i < 6 && n.parentElement; i++) n = n.parentElement;
              const e = Array.from(n.querySelectorAll('button')).filter(b => b.textContent.trim() === 'close').pop();
              if (!e) return 'no-close'; {_CENTER}
            }})()""")
            time.sleep(1.0)
            if r != "clicked":
                break
        if self.h.eval_js(JS_REF_CHIPS):
            raise RuntimeError("could not clear references already attached to the prompt")

    def _upload(self, path: Path) -> None:
        ws = self.h.ws
        ws.send("Page.setInterceptFileChooserDialog", {"enabled": True})
        try:
            self.click(JS_UPLOAD_MEDIA, "Upload media")
            ws.sock.settimeout(10)
            node = None
            try:
                while node is None:
                    msg = json.loads(ws._read_frame().decode())
                    if msg.get("method") == "Page.fileChooserOpened":
                        node = msg["params"]["backendNodeId"]
            finally:
                ws.sock.settimeout(90)
            ws.send("DOM.setFileInputFiles", {"files": [str(path.resolve())], "backendNodeId": node})
        finally:
            ws.send("Page.setInterceptFileChooserDialog", {"enabled": False})
        for _ in range(60):
            time.sleep(1.5)
            text = self.h.eval_js(JS_PICKER_TEXT)
            if path.name in text and "Uploading" not in text:
                return
        raise TimeoutError(f"upload of {path.name} did not finish")

    def attach_ingredients(self, refs: list[str]) -> None:
        for ref in refs:
            before = self.h.eval_js(JS_REF_CHIPS)
            self._pick(JS_ADD_BUTTON, "add (+) button", ref)
            if self.h.eval_js(JS_REF_CHIPS) <= before:
                raise RuntimeError(f"reference '{ref}' was not added to the prompt")

    def attach_frame(self, slot: str, ref: str) -> None:
        """slot is 'Start' or 'End' (video, Frames sub-mode)."""
        opener = f"""(() => {{
          const pm = document.querySelector('.ProseMirror'); let n = pm;
          for (let i = 0; i < 6 && n.parentElement; i++) n = n.parentElement;
          const e = Array.from(n.querySelectorAll('button,[role=button],div'))
            .filter(e => (e.innerText || '').trim() === {json.dumps(slot)}).pop();
          if (!e) return 'no-{slot}-slot'; {_CENTER}
        }})()"""
        before = self.h.eval_js(JS_REF_CHIPS)
        self._pick(opener, f"{slot} frame slot", ref)
        if self.h.eval_js(JS_REF_CHIPS) <= before:
            raise RuntimeError(f"{slot} frame '{ref}' was not set")

    # -- generate -------------------------------------------------------------
    def tiles(self) -> list[dict[str, str]]:
        return json.loads(self.h.eval_js(JS_TILES))

    def generate(self, prompt: str, kind: str, count: int, max_credits: int, timeout: float) -> list[dict[str, str]]:
        self.h._type_prompt(prompt)
        self.h.wait(0.8)
        # credits gate: read what Flow is about to charge, right before pressing create
        credits = self.settings()["credits"]
        self.h._close_settings_panel()
        if credits is None:
            raise CreditsError("could not read the credits line; not generating")
        if credits > max_credits:
            raise CreditsError(f"Flow will charge {credits} credits but --max-credits is {max_credits}; not generating")
        before = {_key(t["src"]) for t in self.tiles() if t["src"]}
        self.h._click_create()
        t0 = time.time()
        while time.time() - t0 < timeout:
            time.sleep(5)
            fresh = [t for t in self.tiles() if t["kind"] == kind and t["src"] and _key(t["src"]) not in before]
            if len(fresh) >= count and not self.h.eval_js(JS_PROGRESS):
                for t in fresh:
                    t["credits"] = credits
                return fresh[:count]
        raise TimeoutError(f"no finished {kind} after {int(timeout)}s (screenshot: {self.h.screenshot('timeout_' + kind)})")

    # -- download -------------------------------------------------------------
    def download(self, url: str, dest: Path) -> Path:
        """Flow assets are session-gated and videos redirect to another host, so
        download with the tab's cookies rather than a bare request or in-page fetch."""
        cookies = self.h.ws.send("Network.getCookies", {"urls": [FLOW_URL + "/"]})["cookies"]
        headers = {"Cookie": "; ".join(f"{c['name']}={c['value']}" for c in cookies),
                   "User-Agent": self.h.eval_js("navigator.userAgent"), "Referer": FLOW_URL + "/"}
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=300) as r:
            ctype = r.headers.get("content-type") or ""
            data = r.read()
        if "text/html" in ctype:
            raise RuntimeError("got an HTML page instead of media — the Flow session is not logged in")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if ctype.startswith("image/") and not ctype.endswith(dest.suffix.lstrip(".").replace("jpg", "jpeg")):
            raw = dest.with_suffix("." + ctype.split("/")[1].split(";")[0])
            raw.write_bytes(data)  # images arrive as WebP whatever was asked for
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), str(dest)], check=True)
        else:
            dest.write_bytes(data)
        return dest


# --- jobs ----------------------------------------------------------------------

DEFAULTS = {"image": {"aspect": "16:9", "model": None, "count": 1, "timeout": 180},
            "video": {"aspect": "16:9", "model": "Veo 3.1 - Lite", "count": 1, "duration": "4s", "timeout": 900}}


def run_job(job: dict[str, Any], out: Path, shots: Path, max_credits: int) -> dict[str, Any]:
    kind = job["kind"]
    cfg = {**DEFAULTS[kind], **{k: v for k, v in job.items() if v is not None}}
    refs, start, end = cfg.get("refs") or [], cfg.get("start"), cfg.get("end")
    flow = Flow(shots)
    try:
        flow.ensure_project()
        submode = None
        if kind == "video":
            submode = "Frames" if (start or end) else "Ingredients"
        shown = flow.configure(kind, cfg["aspect"], cfg.get("model"), cfg["count"], cfg.get("duration") if kind == "video" else None,
                               submode, cfg.get("thinking"))
        flow.clear_attachments()
        if start:
            flow.attach_frame("Start", start)
        if end:
            flow.attach_frame("End", end)
        if refs:
            flow.attach_ingredients(refs)
        made = flow.generate(cfg["prompt"], kind, cfg["count"], max_credits, cfg["timeout"])
        files = []
        for i, t in enumerate(made):
            dest = out if i == 0 else out.with_name(f"{out.stem}-v{i + 1}{out.suffix}")
            src = t["src"]
            if kind == "video" and "/asb/" in src:
                # a bare asset URL (or one with another suffix) serves a tiny preview; this suffix is the 720p stream
                src = _key(src) + "=mm,22,15" if "=" in src.rsplit("/", 1)[-1] else src + "=mm,22,15"
            files.append(str(flow.download(src, dest)))
        return {"id": job.get("id"), "kind": kind, "files": files, "titles": [t["title"] for t in made],
                "model": shown["model"], "credits": made[0]["credits"] if made else 0}
    finally:
        flow.close()


def cmd_status(shots: Path) -> int:
    flow = Flow(shots)
    try:
        in_project = bool(flow.h.eval_js("!!document.querySelector('.ProseMirror')"))
        info: dict[str, Any] = {"url": flow.h.eval_js("location.href"), "in_project": in_project}
        if in_project:
            info["settings"] = flow.settings()
            flow.h._close_settings_panel()
            info["assets"] = [{"title": t["title"], "kind": t["kind"]} for t in flow.tiles()]
        print(json.dumps(info, ensure_ascii=False, indent=2))
    finally:
        flow.close()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="show the tab's mode, model, credits line and project assets")
    for kind in ("image", "video"):
        p = sub.add_parser(kind)
        p.add_argument("--prompt", required=True)
        p.add_argument("--out", required=True)
        p.add_argument("--ref", action="append", dest="refs", help="local file or the title of an asset already in the project; repeatable")
        p.add_argument("--aspect")
        p.add_argument("--model")
        p.add_argument("--count", type=int)
        p.add_argument("--timeout", type=float)
        p.add_argument("--max-credits", type=int, default=0)
        if kind == "image":
            p.add_argument("--thinking", choices=["Low", "Medium", "High"])
        else:
            p.add_argument("--duration", help="4s / 6s / 8s / 10s, as the model offers")
            p.add_argument("--start", help="first frame (local file or asset title)")
            p.add_argument("--end", help="last frame (local file or asset title)")
    b = sub.add_parser("batch")
    b.add_argument("--config", required=True)
    b.add_argument("--output", required=True)
    b.add_argument("--only", nargs="*")
    b.add_argument("--max-credits", type=int, default=0, help="total credits this run may spend")
    args = ap.parse_args()

    if args.cmd == "status":
        return cmd_status(Path.cwd() / "_flow_screenshots")
    if args.cmd in ("image", "video"):
        out = Path(args.out)
        job = {"kind": args.cmd, **{k: v for k, v in vars(args).items() if k not in ("cmd", "out", "max_credits")}}
        try:
            print(json.dumps(run_job(job, out, out.parent / "_flow_screenshots", args.max_credits), ensure_ascii=False))
        except CreditsError as e:
            print(f"refused: {e}", file=sys.stderr)
            return 2
        return 0

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    outdir = Path(args.output)
    look = (cfg.get("look_prompt") or "").strip()
    budget, failed, log = args.max_credits, [], []
    for job in cfg["jobs"]:
        if args.only and job["id"] not in args.only:
            continue
        job = {**cfg.get("defaults", {}).get(job["kind"], {}), **job}
        dest = outdir / f"{job['id']}.{'png' if job['kind'] == 'image' else 'mp4'}"
        if dest.exists():
            print(f"{job['id']}: exists, skipped", flush=True)
            continue
        # a ref may name an earlier job's output by id
        for k in ("start", "end"):
            if job.get(k) and (outdir / f"{job[k]}.png").exists():
                job[k] = str(outdir / f"{job[k]}.png")
        job["refs"] = [str(outdir / f"{r}.png") if (outdir / f"{r}.png").exists() else r for r in job.get("refs") or []]
        job["prompt"] = f"{look} {job['prompt']}".strip()
        for attempt in (1, 2):
            try:
                res = run_job(job, dest, outdir / "_flow_screenshots", budget)
                budget -= res["credits"]
                log.append(res)
                print(f"{job['id']}: ok — {res['model']}, {res['credits']} credits, '{res['titles'][0]}'", flush=True)
                break
            except CreditsError as e:
                print(f"{job['id']}: refused — {e}", flush=True)
                failed.append(job["id"])
                break
            except Exception as e:  # noqa: BLE001
                print(f"{job['id']}: error on attempt {attempt}: {e!r}", flush=True)
                time.sleep(5)
        else:
            failed.append(job["id"])
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "flow_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    if failed:
        print("NOT DONE:", ", ".join(failed), "— re-run the same command to resume", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
