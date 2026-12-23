// Fake ComfyUI for tests: enough of the HTTP API to upload, queue, poll and download.
// The "redraw" is the uploaded colour image returned unchanged.
import http from "node:http";
export function startFakeComfy({ checkpoints = ["animeModel_v1.safetensors"], controlnets = ["control_v11p_sd15_lineart.pth"], failPrompt = false, port = 0, api = true } = {}) {
 const uploads = new Map(); const prompts = new Map(); const seen = [];
 const server = http.createServer(async (req, res) => {
  const chunks = []; for await (const c of req) chunks.push(c); const body = Buffer.concat(chunks);
  const url = new URL(req.url, "http://x"); const json = (o, code = 200) => { res.writeHead(code, { "content-type": "application/json" }); res.end(JSON.stringify(o)); };
  seen.push(req.method + " " + url.pathname);
  if (api && url.pathname.startsWith("/api/")) url.pathname = url.pathname.slice(4); // newer servers: both forms
  if (url.pathname === "/system_stats") return json({ system: { os: "fake" } });
  if (url.pathname === "/object_info/CheckpointLoaderSimple") return json({ CheckpointLoaderSimple: { input: { required: { ckpt_name: [checkpoints] } } } });
  if (url.pathname === "/object_info/ControlNetLoader") return json({ ControlNetLoader: { input: { required: { control_net_name: ["COMBO", { options: controlnets }] } } } });
  if (url.pathname === "/upload/image") {
   const text = body.toString("latin1"); const name = /filename="([^"]+)"/.exec(text)[1];
   const start = text.indexOf("\r\n\r\n", text.indexOf('name="image"')) + 4; const end = text.indexOf("\r\n--", start);
   uploads.set(name, body.subarray(start, end)); return json({ name, subfolder: "", type: "input" });
  }
  if (url.pathname === "/prompt") {
   const { prompt } = JSON.parse(body.toString()); if (failPrompt) return json({ error: { message: "bad" }, node_errors: {} }, 400);
   const id = "p" + (prompts.size + 1); prompts.set(id, { prompt, polls: 0 }); return json({ prompt_id: id });
  }
  if (url.pathname.startsWith("/history/")) {
   const id = url.pathname.split("/")[2]; const p = prompts.get(id); if (!p) return json({});
   if (p.polls++ < 1) return json({ [id]: { status: { completed: false }, outputs: {} } });
   return json({ [id]: { status: { status_str: "success", completed: true }, outputs: { "16": { images: [{ filename: id + ".png", subfolder: "", type: "output" }] } } } });
  }
  if (url.pathname === "/view") {
   const id = url.searchParams.get("filename").replace(".png", ""); const p = prompts.get(id);
   const src = uploads.get(p.prompt["4"].inputs.image); res.writeHead(200, { "content-type": "image/png" }); return res.end(src);
  }
  if (url.pathname === "/interrupt") return json({});
  json({ error: "not found" }, 404);
 });
 return new Promise(resolve => server.listen(port, "127.0.0.1", () => resolve({ url: `http://127.0.0.1:${server.address().port}`, server, prompts, uploads, seen })));
}
