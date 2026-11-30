"""Generate a look-unified illustration set through a logged-in Google Flow tab.

Zero credits, no API key. Drives the tab over CDP with the flow-shorts harness,
waits for each new image, and pulls it out through the tab's own session
(Flow assets are session-gated, so a plain HTTP download returns a login page).

    python run_stills.py --config stills.json --output <project>/assets/images

Resumable: an image whose PNG already exists is skipped, so re-run after a
timeout and it carries on from where it stopped.
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import time
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parents[2] / "flow-shorts" / "scripts"
sys.path.insert(0, str(HARNESS_DIR))
import browser_harness as bh  # noqa: E402

FLOW_URL = "https://flow.google.com"
# Flow has served generated images from both hosts; match either.
ASSET_URLS_JS = (
    "JSON.stringify(Array.from(document.querySelectorAll('img')).map(i => i.src)"
    ".filter(s => s.includes('flow.google.com/asb/') || s.includes('flow-content.google/image')))"
)
NEW_PROJECT_JS = """(() => {
  const e = Array.from(document.querySelectorAll('button,a,[role=button]'))
    .find(e => /New project|새 프로젝트/i.test(e.innerText || ''));
  if (!e) return 'not-found';
  e.scrollIntoView({block: 'center'});
  const r = e.getBoundingClientRect();
  return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2});
})()"""
FETCH_JS = """(async () => {
  const r = await fetch(%s, {credentials: 'include'});
  if (!r.ok) return 'ERR ' + r.status;
  const u = new Uint8Array(await r.arrayBuffer());
  let s = '';
  for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768));
  return btoa(s);
})()"""


def asset_key(url: str) -> str:
    """Same image is served under several size suffixes (=s1600-rw …)."""
    return url.split("=s")[0]


def connect(shots: Path) -> bh.FlowHarness:
    return bh.FlowHarness(bh.get_ws_url(9222, FLOW_URL), shots)


def ensure_project(h: bh.FlowHarness) -> None:
    """The prompt box only exists inside a project; the home page has none."""
    if h.eval_js("!!document.querySelector('.ProseMirror')"):
        return
    r = h._mouse_click_center(NEW_PROJECT_JS)
    if r != "clicked":
        raise RuntimeError(f"Flow is not inside a project and 'New project' was not clickable: {r}")
    for _ in range(15):
        time.sleep(2)
        if h.eval_js("!!document.querySelector('.ProseMirror')"):
            return
    raise RuntimeError("New project opened but the prompt box never appeared")


def ensure_image_mode(aspect: str) -> None:
    """Image mode + aspect ratio + x1, via the tool-side client's settings panel code."""
    repo = Path(__file__).resolve().parents[4]
    sys.path.insert(0, str(repo))
    from tools.graphics._flow_client import FlowClient  # noqa: E402

    FlowClient(port=9222).ensure_image_mode(aspect_ratio=aspect)


def generate(h: bh.FlowHarness, prompt: str, timeout: float) -> str | None:
    before = {asset_key(u) for u in json.loads(h.eval_js(ASSET_URLS_JS))}
    h._type_prompt(prompt)
    h.wait(0.8)
    h._click_create()  # real mouse click — JS .click() misses Angular bindings
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(4)
        in_progress = h.eval_js("(document.body.innerText.match(/\\d+%/g) || []).length")
        fresh = [u for u in json.loads(h.eval_js(ASSET_URLS_JS)) if asset_key(u) not in before]
        if fresh and not in_progress:
            return fresh[0]
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True, help='JSON: {"aspect_ratio", "look_prompt", "images": {id: prompt}}')
    ap.add_argument("--output", required=True, help="directory for <id>.png")
    ap.add_argument("--only", nargs="*", help="only these image ids")
    ap.add_argument("--timeout", type=float, default=170.0, help="seconds to wait per image")
    ap.add_argument("--retries", type=int, default=2)
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    shots = out / "_flow_screenshots"
    look = cfg.get("look_prompt", "").strip()

    h = connect(shots)
    ensure_project(h)
    h.close()
    try:
        ensure_image_mode(cfg.get("aspect_ratio", "16:9"))
    except Exception as e:  # noqa: BLE001 — settings may already be right; say so and go on
        print(f"warning: could not confirm image mode / aspect ratio ({e!r}); check the settings chip", flush=True)

    failed = []
    for image_id, prompt in cfg["images"].items():
        if args.only and image_id not in args.only:
            continue
        png = out / f"{image_id}.png"
        if png.exists():
            print(f"{image_id}: exists, skipped", flush=True)
            continue
        ok = False
        for attempt in range(1, args.retries + 1):
            try:
                # one connection per image: a long-lived socket times out mid-batch
                h = connect(shots)
                t0 = time.time()
                url = generate(h, f"{look} {prompt}".strip(), args.timeout)
                if not url:
                    print(f"{image_id}: timeout (attempt {attempt}) → {h.screenshot('timeout_' + image_id)}", flush=True)
                    h.close()
                    continue
                b64 = h.eval_js(FETCH_JS % json.dumps(url))
                h.close()
                if not isinstance(b64, str) or b64.startswith("ERR"):
                    print(f"{image_id}: download failed ({b64})", flush=True)
                    continue
                webp = out / f"{image_id}.webp"
                webp.write_bytes(base64.b64decode(b64))  # Flow serves WebP whatever the extension
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(webp), str(png)], check=True)
                print(f"{image_id}: ok ({round(time.time() - t0)}s)", flush=True)
                ok = True
                break
            except Exception as e:  # noqa: BLE001
                print(f"{image_id}: error on attempt {attempt}: {e!r}", flush=True)
                time.sleep(5)
        if not ok:
            failed.append(image_id)
    if failed:
        print("FAILED:", ", ".join(failed), "— re-run the same command to resume", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
