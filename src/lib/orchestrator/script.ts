/**
 * Episode scripts: a whole manhwa episode (or a Roblox short) written as a script, one panel or line
 * per line, read into scenes and beats for the director (no language model, predictable).
 *
 *   EPISODE 3: The Release
 *   CAST: Jake - a tall man with short black hair, black suit
 *
 *   SCENE: prison gate, dawn              (or: INT. PRISON CORRIDOR - NIGHT / EXT. STREET - DAY)
 *   PANEL: Wide shot. The gate opens.     (PANEL 2:, P2:, or "2." also work)
 *   PANEL: Close-up of Jake from below, smirking.
 *   JAKE: Took you long enough.
 *   JAY (coldly): "Get in the car."
 *   CAPTION: Tokyo. Three years later.
 *   SFX: CLANG
 *
 * A dialogue line belongs to the panel above it; a line with no panel of its own (or a second line in
 * the same panel) gets a panel of its own, framed on the speaker. Shot, angle, mood and who the panel is
 * on are read from the panel's description with the same cue words as prose prompts.
 */
import { readCues, moodCue, type Angle, type Mood, type ShotKind } from "./cues";

export interface ScriptPanel {
 /** the panel's written description (empty for a line-only panel) */
 text: string;
 shot?: ShotKind; angle?: Angle; mood?: Mood; target?: string; together?: boolean;
 line?: { speaker: string; text: string };
 caption?: string; sfx?: string;
 /** source line number (1-based), for notes */
 lineNo: number;
}
export interface ScriptScene { heading: string; panels: ScriptPanel[] }
export interface EpisodeScript { title: string | null; cast: { name: string; description: string }[]; scenes: ScriptScene[]; speakers: string[] }

const SCENE_RE = /^\s*(?:scene\s*\d*\s*[:.\-–—]\s*(.+)|((?:int|ext|int\.?\/ext)\.\s*.+))$/i;
const PANEL_RE = /^\s*(?:panel\s*\d*|p\d+|\d+)\s*[:.)\-–—]\s*(.*)$/i;
const CAST_RE = /^\s*(?:cast|character)\s*:\s*([A-Za-z][A-Za-z' .-]{0,40}?)\s*(?:[-–—:,]\s*(.+))?$/i;
const TITLE_RE = /^\s*(?:episode|chapter|ep\.?)\s*\d*\s*[:.\-–—]?\s*(.*)$/i;
const CAPTION_RE = /^\s*(?:caption|narration|narrator|box)\s*:\s*(.+)$/i;
const SFX_RE = /^\s*(?:sfx|sound|fx)\s*:\s*(.+)$/i;
// NAME: text, NAME (mood): text, NAME (V.O.): text. A name is 1–3 words, mostly capitalised
const LINE_RE = /^\s*([A-Z][A-Za-z'.-]*(?:\s+[A-Z][A-Za-z'.-]*){0,2})\s*(?:\(([^)]{1,40})\))?\s*:\s*(.+)$/;
const NOT_SPEAKERS = /^(scene|panel|cast|character|caption|narration|narrator|box|sfx|sound|fx|episode|chapter|note|notes|title|int|ext)$/i;
/** A speaker is written in capitals (JAKE, PARK MIN JAY) or is a known character; "Wide shot:" is not. */
const isSpeaker = (raw: string, known: string[]) =>
 !NOT_SPEAKERS.test(raw) && (raw === raw.toUpperCase() && /[A-Z]{2}/.test(raw) || known.some(n => n.toLowerCase() === raw.toLowerCase()));

/** True when the text is written as a script (scene/panel headings or several NAME: lines). */
export function isEpisodeScript(text: string): boolean {
 const rows = text.split(/\r?\n/);
 const heads = rows.filter(r => SCENE_RE.test(r) || PANEL_RE.test(r) && /^\s*(panel|p\d)/i.test(r)).length;
 const lines = rows.filter(r => { const m = LINE_RE.exec(r); return !!m && isSpeaker(m[1], []); }).length;
 return heads >= 2 || (heads >= 1 && lines >= 1) || lines >= 3;
}

const unquote = (s: string) => s.trim().replace(/^["“”']+|["“”']+$/g, "").trim();

/** Normalise a script name ("JAKE", "jake") to a known character's spelling when there is one. */
function nameOf(raw: string, known: string[]): string {
 const k = known.find(n => n.toLowerCase() === raw.toLowerCase());
 if (k) return k;
 return raw.split(/\s+/).map(w => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase()).join(" ");
}

export function parseEpisodeScript(text: string, known: string[] = []): EpisodeScript {
 const out: EpisodeScript = { title: null, cast: [], scenes: [], speakers: [] };
 const names = [...known];
 const rows = text.split(/\r?\n/);
 let scene: ScriptScene | null = null;
 let panel: ScriptPanel | null = null;
 const sceneNow = (lineNo: number) => {
  if (!scene) { scene = { heading: "", panels: [] }; out.scenes.push(scene); }
  return scene;
 };
 const newPanel = (lineNo: number, desc: string) => {
  const p: ScriptPanel = { text: desc, lineNo };
  sceneNow(lineNo).panels.push(p);
  panel = p;
  return p;
 };
 // cast first, so panel descriptions can name them
 for (const r of rows) {
  const c = CAST_RE.exec(r);
  if (c) { const n = nameOf(c[1].trim(), names); out.cast.push({ name: n, description: (c[2] || "").trim() }); if (!names.includes(n)) names.push(n); }
 }
 for (const r of rows) { const m = LINE_RE.exec(r); if (m && isSpeaker(m[1], names) && !CAST_RE.test(r)) { const n = nameOf(m[1], names); if (!names.includes(n)) names.push(n); } }
 const cue = (p: ScriptPanel) => {
  const c = readCues(p.text, names);
  if (c.shot) p.shot = c.shot; if (c.angle) p.angle = c.angle; if (c.mood) p.mood = c.mood;
  if (c.target) p.target = c.target; if (c.together) p.together = true;
  // a wide panel naming two or more characters is on all of them
  const named = names.filter(n => new RegExp("\\b" + n.replace(/[^A-Za-z0-9 ]/g, "") + "\\b", "i").test(p.text));
  if (p.shot === "wide" && named.length >= 2) p.together = true;
 };
 rows.forEach((row, i) => {
  const lineNo = i + 1;
  if (!row.trim()) return;
  if (CAST_RE.test(row)) return;
  const t = TITLE_RE.exec(row);
  if (t && !out.scenes.length && !out.title) { out.title = t[1].trim() || null; return; }
  const s = SCENE_RE.exec(row);
  if (s) { scene = { heading: (s[1] || s[2]).trim(), panels: [] }; out.scenes.push(scene); panel = null; return; }
  const cap = CAPTION_RE.exec(row);
  if (cap) { const p = panel && !(panel as ScriptPanel).caption ? panel as ScriptPanel : newPanel(lineNo, ""); p.caption = unquote(cap[1]); return; }
  const fx = SFX_RE.exec(row);
  if (fx) { const p = panel && !(panel as ScriptPanel).sfx ? panel as ScriptPanel : newPanel(lineNo, ""); p.sfx = unquote(fx[1]); return; }
  const pm = PANEL_RE.exec(row);
  if (pm && (/^\s*(panel|p\d)/i.test(row) || /^\s*\d+\s*[.)]/.test(row))) { const p = newPanel(lineNo, pm[1].trim()); cue(p); return; }
  const lm = LINE_RE.exec(row);
  if (lm && isSpeaker(lm[1], names)) {
   const speaker = nameOf(lm[1], names);
   if (!out.speakers.includes(speaker)) out.speakers.push(speaker);
   let p = panel as ScriptPanel | null;
   if (!p || p.line) {
    // a line with no panel of its own: a panel on the speaker; a second line keeps the panel's framing
    const prev = p;
    p = newPanel(lineNo, "");
    if (prev && prev.line) { if (prev.shot) p.shot = prev.shot; if (prev.angle) p.angle = prev.angle; }
    p.target = speaker;
   }
   p.line = { speaker, text: unquote(lm[3]) };
   const mood = lm[2] ? moodCue(lm[2]) : null;
   if (mood) p.mood = mood;
   if (!p.target && !p.together) p.target = speaker;
   return;
  }
  // free text inside a panel adds to its description; outside one it starts a panel
  const p = panel as ScriptPanel | null;
  if (p && !p.line) { p.text = (p.text + " " + row.trim()).trim(); cue(p); }
  else { const q = newPanel(lineNo, row.trim()); cue(q); }
 });
 out.scenes = out.scenes.filter(sc => sc.panels.length || sc.heading);
 return out;
}
