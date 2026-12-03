import React from "react";
import {
  AbsoluteFill,
  Audio,
  CalculateMetadataFunction,
  Easing,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
} from "remotion";

// -------------------------------------------------------------------
// REVIEW CURATOR — 60s two-product comparison short, 1080x1920
// -------------------------------------------------------------------

type Caption = { text: string; s: number; e: number };
type Beat = {
  id: "hook" | "spec" | "cons" | "check" | "verdict";
  start: number;
  end: number;
  audio: string;
  audioStart: number;
  audioDur: number;
  screen: any;
  cues: Record<string, number>;
  captions: Caption[];
};
type Product = { key: string; short: string; name: string; model: string };
export type SceneProps = {
  fps: number;
  totalSeconds: number;
  products: Product[];
  colors: Record<string, string>;
  disclosure: string;
  sourceNote: string;
  beats: Beat[];
};

const BG = "#0f1115";
const INK = "#f4f5f7";
const DIM = "#9aa1ad";
const HI = "#ffd84d";
const BAD = "#ff5d6c";
const SANS = "'Noto Sans KR', 'Apple SD Gothic Neo', sans-serif";
const TITLES: Record<string, string> = { spec: "① 체감 스펙", cons: "② 실구매자 불만", check: "③ 편의성 체크", verdict: "결론" };

// --- timing helpers ------------------------------------------------

const ease = Easing.out(Easing.cubic);
/** 0 -> 1 over `len` seconds from `from`. */
const rise = (t: number, from: number, len = 0.45) =>
  interpolate(t, [from, from + len], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
const cue = (b: Beat, name: string, fallback: number) => b.cues[name] ?? b.audioStart + fallback;

// --- shared pieces -------------------------------------------------

/** A plain dryer glyph so no product photo is needed. */
const Dryer: React.FC<{ color: string; size: number }> = ({ color, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100">
    <circle cx="38" cy="36" r="26" fill={color} />
    <circle cx="38" cy="36" r="13" fill={BG} opacity={0.55} />
    <rect x="58" y="26" width="34" height="20" rx="6" fill={color} />
    <rect x="28" y="56" width="18" height="38" rx="8" fill={color} opacity={0.85} />
  </svg>
);

const Title: React.FC<{ text: string; t: number; from: number }> = ({ text, t, from }) => (
  <div style={{ position: "absolute", left: 80, top: 330, fontFamily: SANS, fontWeight: 900, fontSize: 72, color: INK,
                opacity: rise(t, from), transform: `translateY(${(1 - rise(t, from)) * 30}px)` }}>{text}</div>
);

const Tag: React.FC<{ p: Product; color: string; size?: number }> = ({ p, color, size = 46 }) => (
  <span style={{ fontFamily: SANS, fontWeight: 900, fontSize: size, color }}>{p.short}</span>
);

const Progress: React.FC<{ beats: Beat[]; t: number }> = ({ beats, t }) => (
  <div style={{ position: "absolute", left: 80, right: 80, top: 230, display: "flex", gap: 10 }}>
    {beats.map((b) => (
      <div key={b.id} style={{ flex: b.end - b.start, height: 8, borderRadius: 4, background: "rgba(255,255,255,0.16)", overflow: "hidden" }}>
        <div style={{ height: "100%", background: HI, width: `${100 * Math.min(1, Math.max(0, (t - b.start) / (b.end - b.start)))}%` }} />
      </div>
    ))}
  </div>
);

// --- beats ---------------------------------------------------------

const Hook: React.FC<{ b: Beat; t: number; P: Product[]; C: Record<string, string> }> = ({ b, t, P, C }) => {
  const [l1, l2] = String(b.screen.headline).split("\n");
  const side = (i: number, at: number) => {
    const k = rise(t, at, 0.5);
    return (
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 18, opacity: k,
                    transform: `translateX(${(1 - k) * (i ? 120 : -120)}px)` }}>
        <Dryer color={C[P[i].key]} size={250} />
        <Tag p={P[i]} color={C[P[i].key]} size={64} />
      </div>
    );
  };
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: 80, right: 80, top: 350, fontFamily: SANS, fontWeight: 900, lineHeight: 1.18 }}>
        <div style={{ fontSize: 96, color: HI, opacity: rise(t, b.start + 0.1) }}>{l1}</div>
        <div style={{ fontSize: 84, color: INK, opacity: rise(t, b.start + 0.4) }}>{l2}</div>
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, top: 720, display: "flex", justifyContent: "center", alignItems: "center", gap: 70 }}>
        {side(0, cue(b, "a", 0.6))}
        <div style={{ fontFamily: SANS, fontWeight: 900, fontSize: 90, color: DIM, opacity: rise(t, cue(b, "b", 1.2) - 0.2) }}>VS</div>
        {side(1, cue(b, "b", 1.2))}
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, top: 1170, display: "flex", justifyContent: "center",
                    opacity: rise(t, cue(b, "badge", 2.4) - 0.3), transform: `scale(${0.8 + 0.2 * rise(t, cue(b, "badge", 2.4) - 0.3)})` }}>
        <div style={{ padding: "18px 40px", borderRadius: 60, border: `4px solid ${HI}`, fontFamily: SANS, fontWeight: 800, fontSize: 48, color: HI }}>
          🔍 {b.screen.badge}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Spec: React.FC<{ b: Beat; t: number; P: Product[]; C: Record<string, string> }> = ({ b, t, P, C }) => {
  const s = b.screen;
  const max = Math.max(s.a, s.b);
  const bar = (i: number) => {
    const v = i ? s.b : s.a;
    const k = rise(t, cue(b, i ? "b" : "a", i ? 2 : 1), 0.9);
    const win = s.winner === P[i].key;
    const shown = v * k;
    return (
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 340 }}>
        <div style={{ height: 120, display: "flex", alignItems: "flex-end", fontFamily: SANS, fontWeight: 900, fontSize: 76, color: INK }}>
          {Number.isInteger(v) ? Math.round(shown).toLocaleString() : shown.toFixed(1)}
          <span style={{ fontSize: 40, marginLeft: 6, color: DIM }}>{s.unit}</span>
        </div>
        <div style={{ height: 520, width: 200, display: "flex", alignItems: "flex-end", marginTop: 16 }}>
          <div style={{ width: "100%", height: `${(100 * v * k) / max}%`, borderRadius: "18px 18px 0 0", background: C[P[i].key] }} />
        </div>
        <div style={{ marginTop: 20 }}><Tag p={P[i]} color={C[P[i].key]} size={56} /></div>
        <div style={{ marginTop: 14, height: 60, padding: "6px 26px", borderRadius: 40, background: HI, color: BG, fontFamily: SANS,
                      fontWeight: 900, fontSize: 38, opacity: win ? rise(t, cue(b, "winner", 3.5) - 0.2) : 0 }}>
          {s.badge}
        </div>
      </div>
    );
  };
  return (
    <AbsoluteFill>
      <Title text={`${TITLES.spec} · ${s.label}`} t={t} from={b.start} />
      <div style={{ position: "absolute", left: 0, right: 0, top: 460, display: "flex", justifyContent: "center", gap: 60 }}>
        {bar(0)}
        {bar(1)}
      </div>
      {s.note && <div style={{ position: "absolute", left: 80, right: 80, top: 1340, fontFamily: SANS, fontSize: 30, color: DIM, textAlign: "center" }}>{s.note}</div>}
    </AbsoluteFill>
  );
};

const Cons: React.FC<{ b: Beat; t: number; P: Product[]; C: Record<string, string> }> = ({ b, t, P, C }) => {
  const col = (i: number) => {
    const at = cue(b, i ? "b" : "a", i ? 4 : 1.5);
    const items: { chip: string; count: string }[] = i ? b.screen.b : b.screen.a;
    return (
      <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 30, opacity: rise(t, at - 0.3) }}>
        <Dryer color={C[P[i].key]} size={150} />
        <Tag p={P[i]} color={C[P[i].key]} size={58} />
        {items.map((it, j) => {
          const k = rise(t, at + 0.5 + j * 0.9, 0.35);
          return (
            <div key={j} style={{ width: 400, padding: "26px 10px", borderRadius: 26, background: "rgba(255,93,108,0.12)", border: `3px solid ${BAD}`,
                                  textAlign: "center", opacity: k, transform: `scale(${0.85 + 0.15 * k})` }}>
              <div style={{ fontFamily: SANS, fontWeight: 900, fontSize: 50, color: INK, wordBreak: "keep-all" }}>“{it.chip}”</div>
              <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: 30, color: BAD, marginTop: 8 }}>{it.count}</div>
            </div>
          );
        })}
      </div>
    );
  };
  return (
    <AbsoluteFill>
      <Title text={TITLES.cons} t={t} from={b.start} />
      <div style={{ position: "absolute", left: 60, right: 60, top: 470, display: "flex", gap: 30 }}>
        {col(0)}
        {col(1)}
      </div>
    </AbsoluteFill>
  );
};

const Check: React.FC<{ b: Beat; t: number; P: Product[]; C: Record<string, string> }> = ({ b, t, P, C }) => {
  const rows: { label: string; winner: string; basis: string }[] = b.screen.rows;
  return (
    <AbsoluteFill>
      <Title text={TITLES.check} t={t} from={b.start} />
      <div style={{ position: "absolute", left: 80, right: 80, top: 490 }}>
        <div style={{ display: "flex", paddingBottom: 24, borderBottom: "3px solid rgba(255,255,255,0.15)" }}>
          <div style={{ flex: 1.6 }} />
          {P.map((p) => <div key={p.key} style={{ flex: 1, textAlign: "center" }}><Tag p={p} color={C[p.key]} size={48} /></div>)}
        </div>
        {rows.map((r, i) => {
          const k = rise(t, cue(b, `row${i}`, 1.5 + i * 2.5) - 0.2);
          const on = (p: Product) => r.winner === p.key || r.winner === "tie";
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", padding: "40px 0", borderBottom: "2px solid rgba(255,255,255,0.08)", opacity: k }}>
              <div style={{ flex: 1.6, fontFamily: SANS, fontWeight: 800, fontSize: 46, color: INK }}>
                {r.label}
                {r.basis && <div style={{ fontSize: 26, fontWeight: 500, color: DIM, marginTop: 6 }}>{r.basis}</div>}
              </div>
              {P.map((p) => (
                <div key={p.key} style={{ flex: 1, textAlign: "center", fontFamily: SANS, fontWeight: 900, fontSize: 70,
                                          color: on(p) ? C[p.key] : "rgba(255,255,255,0.18)" }}>
                  {on(p) ? "✓" : "–"}
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const Verdict: React.FC<{ b: Beat; t: number; P: Product[]; C: Record<string, string>; disclosure: string }> = ({ b, t, P, C, disclosure }) => {
  const card = (i: number) => {
    const k = rise(t, cue(b, i ? "b" : "a", i ? 2.5 : 0.8) - 0.2, 0.5);
    return (
      <div style={{ display: "flex", alignItems: "center", gap: 34, padding: "40px 44px", borderRadius: 34, background: "rgba(255,255,255,0.06)",
                    borderLeft: `14px solid ${C[P[i].key]}`, opacity: k, transform: `translateY(${(1 - k) * 40}px)` }}>
        <Dryer color={C[P[i].key]} size={140} />
        <div>
          <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: 40, color: INK, lineHeight: 1.3, wordBreak: "keep-all" }}>{i ? b.screen.b : b.screen.a}</div>
          <div style={{ fontFamily: SANS, fontWeight: 900, fontSize: 70, color: C[P[i].key], marginTop: 10 }}>→ {P[i].short}</div>
        </div>
      </div>
    );
  };
  const k = rise(t, cue(b, "cta", 5) - 0.3);
  return (
    <AbsoluteFill>
      <Title text={TITLES.verdict} t={t} from={b.start} />
      <div style={{ position: "absolute", left: 80, right: 80, top: 460, display: "flex", flexDirection: "column", gap: 40 }}>
        {card(0)}
        {card(1)}
      </div>
      <div style={{ position: "absolute", left: 80, right: 80, top: 1140, padding: "30px 0", borderRadius: 30, background: HI, color: BG, textAlign: "center",
                    fontFamily: SANS, fontWeight: 900, fontSize: 54, opacity: k, transform: `scale(${0.9 + 0.1 * k})` }}>
        📌 {b.screen.cta}
      </div>
      <div style={{ position: "absolute", left: 80, right: 80, top: 1280, textAlign: "center", fontFamily: SANS, fontSize: 30, color: DIM, opacity: k }}>{disclosure}</div>
    </AbsoluteFill>
  );
};

// --- captions ------------------------------------------------------

const Captions: React.FC<{ beats: Beat[]; t: number }> = ({ beats, t }) => {
  const c = beats.flatMap((b) => b.captions).find((x) => t >= x.s && t < x.e);
  if (!c) return null;
  const k = rise(t, c.s, 0.15);
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: 1440, display: "flex", justifyContent: "center" }}>
      <div style={{ padding: "16px 30px", borderRadius: 18, background: "rgba(0,0,0,0.72)", fontFamily: SANS, fontWeight: 800, fontSize: 56,
                    color: INK, textAlign: "center", wordBreak: "keep-all", opacity: k, transform: `translateY(${(1 - k) * 12}px)` }}>{c.text}</div>
    </div>
  );
};

// --- root ----------------------------------------------------------

const BEAT: Record<string, React.FC<any>> = { hook: Hook, spec: Spec, cons: Cons, check: Check, verdict: Verdict };

export const Scene: React.FC<SceneProps> = (props) => {
  const frame = useCurrentFrame();
  const t = frame / props.fps;
  const { beats, products: P, colors: C } = props;
  const last = beats[beats.length - 1];
  return (
    <AbsoluteFill style={{ background: BG }}>
      {beats.map((b) => {
        const View = BEAT[b.id];
        const op = b === last ? rise(t, b.start, 0.3) : Math.min(rise(t, b.start, 0.3), 1 - rise(t, b.end - 0.25, 0.25));
        return t >= b.start && t < b.end + 0.01 ? (
          <AbsoluteFill key={b.id} style={{ opacity: b.start === 0 ? 1 : op }}>
            <View b={b} t={t} P={P} C={C} disclosure={props.disclosure} />
          </AbsoluteFill>
        ) : null;
      })}
      {beats.map((b) => (
        <Sequence key={b.id} from={Math.round(b.audioStart * props.fps)} durationInFrames={Math.ceil((b.audioDur + 0.1) * props.fps)}>
          <Audio src={staticFile(b.audio)} />
        </Sequence>
      ))}
      <Progress beats={beats} t={t} />
      <div style={{ position: "absolute", left: 80, top: 262, padding: "6px 18px", borderRadius: 10, background: "rgba(255,255,255,0.14)",
                    fontFamily: SANS, fontWeight: 700, fontSize: 26, color: INK }}>
        {t < 5 ? props.disclosure : "광고 · 파트너스 활동"}
      </div>
      <Captions beats={beats} t={t} />
    </AbsoluteFill>
  );
};

export const calculateMetadata: CalculateMetadataFunction<SceneProps> = async ({ props }) => ({
  durationInFrames: Math.max(1, Math.round((props.totalSeconds || 60) * (props.fps || 30))),
  fps: props.fps || 30,
  width: 1080,
  height: 1920,
});
