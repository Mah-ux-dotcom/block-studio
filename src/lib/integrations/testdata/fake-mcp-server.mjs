// Fake MCP stdio server for tests: mimics the shape of Roblox Studio's tools. NOT Roblox.
import readline from "node:readline";
const rl = readline.createInterface({ input: process.stdin });
const send = (m) => process.stdout.write(JSON.stringify(m) + "\n");
rl.on("line", (line) => {
  const msg = JSON.parse(line);
  if (msg.id === undefined) return; // notification
  if (msg.method === "initialize") return send({ jsonrpc: "2.0", id: msg.id, result: { protocolVersion: "2024-11-05", capabilities: { tools: {} }, serverInfo: { name: "fake-studio", version: "0.0.1" } } });
  if (msg.method === "tools/list") return send({ jsonrpc: "2.0", id: msg.id, result: { tools: [
    { name: "list_roblox_studios", inputSchema: { type: "object", properties: {} } },
    { name: "execute_luau", inputSchema: { type: "object", properties: { code: { type: "string" } }, required: ["code"] } } ] } });
  if (msg.method === "tools/call") {
    const { name, arguments: args } = msg.params;
    if (name === "execute_luau") {
      if (String(args.code).includes("error(")) return send({ jsonrpc: "2.0", id: msg.id, result: { isError: true, content: [{ type: "text", text: "runtime error" }] } });
      return send({ jsonrpc: "2.0", id: msg.id, result: { content: [{ type: "text", text: "ran " + String(args.code).length + " chars" }] } });
    }
    if (name === "list_roblox_studios") return send({ jsonrpc: "2.0", id: msg.id, result: { content: [{ type: "text", text: "[\"Place1\"]" }] } });
  }
  send({ jsonrpc: "2.0", id: msg.id, error: { code: -32601, message: "unknown method " + msg.method } });
});
