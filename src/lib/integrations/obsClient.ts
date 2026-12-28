import { createHash, randomUUID } from "node:crypto";

/**
 * A minimal obs-websocket v5 client (built into OBS Studio 28 and later, default port 4455).
 * Uses Node's built-in WebSocket; no extra package.
 */
export function obsAuth(password: string, salt: string, challenge: string) {
 const secret = createHash("sha256").update(password + salt).digest("base64");
 return createHash("sha256").update(secret + challenge).digest("base64");
}

/** "ws://127.0.0.1:4455", "127.0.0.1:4455", "localhost" or "" → a websocket URL. */
export function obsUrl(setting: string) {
 const s = setting.trim() || "ws://127.0.0.1:4455";
 if (/^wss?:\/\//i.test(s)) return s;
 return "ws://" + (s.includes(":") ? s : s + ":4455");
}

type Pending = { resolve: (v: Record<string, unknown>) => void; reject: (e: Error) => void; timer: ReturnType<typeof setTimeout> };

export class ObsClient {
 private ws: WebSocket | null = null;
 private pending = new Map<string, Pending>();
 private listeners: ((type: string, data: Record<string, unknown>) => void)[] = [];
 info: { obsWebSocketVersion?: string; rpcVersion?: number } = {};

 constructor(private url: string, private password = "") {}

 connect(timeoutMs = 8000): Promise<void> {
  return new Promise((resolve, reject) => {
   let done = false;
   const fail = (e: Error) => { if (!done) { done = true; clearTimeout(timer); this.close(); reject(e); } };
   const timer = setTimeout(() => fail(new Error("OBS did not answer at " + this.url + " (is OBS running, and Tools → WebSocket Server Settings → Enable WebSocket server on?)")), timeoutMs);
   let ws: WebSocket;
   try { ws = new WebSocket(this.url); } catch (e) { fail(e instanceof Error ? e : new Error(String(e))); return; }
   this.ws = ws;
   ws.onerror = () => fail(new Error("Cannot connect to OBS at " + this.url + " (is OBS running with its WebSocket server enabled?)"));
   ws.onclose = (ev) => {
    const why = ev.code === 4009 ? "wrong OBS WebSocket password" : ev.code === 4008 ? "OBS asks for a password: set it in Studios & integrations → OBS Studio" : "connection closed (" + ev.code + (ev.reason ? ": " + ev.reason : "") + ")";
    fail(new Error("OBS: " + why));
    for (const p of this.pending.values()) { clearTimeout(p.timer); p.reject(new Error("OBS: " + why)); }
    this.pending.clear();
   };
   ws.onmessage = (ev) => {
    let m: { op: number; d: Record<string, any> };
    try { m = JSON.parse(String(ev.data)); } catch { return; }
    if (m.op === 0) { // Hello
     this.info = { obsWebSocketVersion: m.d.obsWebSocketVersion, rpcVersion: m.d.rpcVersion };
     const identify: Record<string, unknown> = { rpcVersion: 1, eventSubscriptions: 64 /* Outputs */ };
     if (m.d.authentication) {
      if (!this.password) { fail(new Error("OBS asks for a password: copy it from OBS (Tools → WebSocket Server Settings → Show Connect Info) into Studios & integrations → OBS Studio.")); return; }
      identify.authentication = obsAuth(this.password, m.d.authentication.salt, m.d.authentication.challenge);
     }
     ws.send(JSON.stringify({ op: 1, d: identify }));
    } else if (m.op === 2) { done = true; clearTimeout(timer); resolve(); }
    else if (m.op === 5) for (const l of this.listeners) l(m.d.eventType, m.d.eventData || {});
    else if (m.op === 7) {
     const p = this.pending.get(m.d.requestId); if (!p) return;
     this.pending.delete(m.d.requestId); clearTimeout(p.timer);
     if (m.d.requestStatus?.result) p.resolve(m.d.responseData || {});
     else p.reject(new Error("OBS " + m.d.requestType + ": " + (m.d.requestStatus?.comment || "code " + m.d.requestStatus?.code)));
    }
   };
  });
 }

 request<T = Record<string, unknown>>(requestType: string, requestData: Record<string, unknown> = {}, timeoutMs = 20000): Promise<T> {
  const ws = this.ws; if (!ws || ws.readyState !== 1) return Promise.reject(new Error("OBS is not connected."));
  const requestId = randomUUID();
  return new Promise((resolve, reject) => {
   const timer = setTimeout(() => { this.pending.delete(requestId); reject(new Error("OBS " + requestType + ": no answer in " + Math.round(timeoutMs / 1000) + " s")); }, timeoutMs);
   this.pending.set(requestId, { resolve: resolve as (v: Record<string, unknown>) => void, reject, timer });
   ws.send(JSON.stringify({ op: 6, d: { requestType, requestId, requestData } }));
  });
 }

 /** Wait for an event (e.g. RecordStateChanged with outputState OBS_WEBSOCKET_OUTPUT_STOPPED). */
 waitFor(type: string, match: (d: Record<string, unknown>) => boolean, timeoutMs = 60000): Promise<Record<string, unknown>> {
  return new Promise((resolve, reject) => {
   const l = (t: string, d: Record<string, unknown>) => { if (t === type && match(d)) { clearTimeout(timer); this.listeners = this.listeners.filter(x => x !== l); resolve(d); } };
   const timer = setTimeout(() => { this.listeners = this.listeners.filter(x => x !== l); reject(new Error("OBS: no " + type + " in " + Math.round(timeoutMs / 1000) + " s")); }, timeoutMs);
   this.listeners.push(l);
  });
 }

 close() { try { this.ws?.close(); } catch { /* already closed */ } this.ws = null; }
}

/** Live connection test for the settings page. */
export async function testObs(setting: string, password: string): Promise<{ ok: boolean; detail: string }> {
 const c = new ObsClient(obsUrl(setting), password);
 try {
  await c.connect();
  const v = await c.request<{ obsVersion?: string; obsWebSocketVersion?: string }>("GetVersion");
  const r = await c.request<{ recordDirectory?: string }>("GetRecordDirectory").catch(() => ({ recordDirectory: "" }));
  return { ok: true, detail: "OBS " + (v.obsVersion || "?") + " (WebSocket " + (v.obsWebSocketVersion || "?") + "); recordings go to " + (r.recordDirectory || "OBS's default folder") };
 } catch (e) { return { ok: false, detail: e instanceof Error ? e.message : String(e) }; }
 finally { c.close(); }
}
