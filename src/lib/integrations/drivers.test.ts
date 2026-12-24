import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { McpStdioClient, codeArgumentName, launcherCommand } from "./mcpClient";
import { luauString, stageSceneLuau } from "./robloxDriver";
import { buildTimeline, layoutPages, parseScript, sanitizeLines, srtTime, toSrt } from "./mediaDrivers";
import { ACTIONS } from "./actions";
import { INTEGRATIONS } from "./catalog";

const fake=path.join(__dirname,"testdata","fake-mcp-server.mjs");

test("MCP client initializes, lists tools and calls execute_luau (fake server)",async()=>{
 const c=new McpStdioClient(process.execPath,[fake]);
 try{
  const info=await c.initialize();assert.equal(info.serverInfo?.name,"fake-studio");
  const tools=await c.listTools();const exec=tools.find(t=>t.name==="execute_luau")!;
  assert.equal(codeArgumentName(exec),"code");
  assert.equal(await c.callTool("execute_luau",{code:"print(1)"}),"ran 8 chars");
  await assert.rejects(c.callTool("execute_luau",{code:"error('x')"}),/reported an error/);
  await assert.rejects(c.request("nope",{}),/unknown method/);
 }finally{c.close();}
});
test("MCP client fails clearly when the server cannot start",async()=>{
 const c=new McpStdioClient("/definitely/not/a/server",[]);
 await assert.rejects(c.initialize(),/Could not start MCP server|exited/);
});
test("Roblox launcher setting is parsed for Windows",()=>{
 assert.deepEqual(launcherCommand("cmd.exe /c %LOCALAPPDATA%\\Roblox\\mcp.bat","win32",{LOCALAPPDATA:"C:\\U\\AppData\\Local"}),{command:"cmd.exe",args:["/c","C:\\U\\AppData\\Local\\Roblox\\mcp.bat"]});
 assert.deepEqual(launcherCommand("C:\\R\\mcp.bat","win32",{}),{command:"cmd.exe",args:["/c","C:\\R\\mcp.bat"]});
 assert.throws(()=>launcherCommand("  ","win32",{}),/not configured/);
});
test("Luau strings cannot be broken out of",()=>{
 assert.equal(luauString("hi"),"[[hi]]");
 assert.equal(luauString("a]]b"),"[=[a]]b]=]");
 const code=stageSceneLuau({sceneName:"Town; os.exit()",characters:[{name:"Rook",position:[1,2,3]}],dialogue:[{speaker:"Rook",text:"Then ]] I said \"hi\""}]});
 assert.ok(code.includes('place([[Rook]], Vector3.new(1, 2, 3))'));
 assert.ok(code.includes("BlockTales_Town osexit"));
 assert.ok(code.includes('[=[Then ]] I said "hi"]=]'));
 assert.ok(code.trim().endsWith('return table.concat(report, "; ")'));
});
test("dialogue script parsing and validation",()=>{
 assert.deepEqual(parseScript("Rook: Where were you?\n\nThe rain kept falling.\nMara:  Out."),[{speaker:"Rook",text:"Where were you?"},{speaker:"Narrator",text:"The rain kept falling."},{speaker:"Mara",text:"Out."}]);
 assert.throws(()=>sanitizeLines([{speaker:"A",text:"  "}]),/empty/);
 assert.throws(()=>sanitizeLines("x"),/params.lines/);
});
test("subtitle timeline and SRT formatting",()=>{
 assert.equal(srtTime(3723.0456),"01:02:03,046");
 const cues=buildTimeline([{speaker:"Rook",text:"Hi",duration:1.5},{speaker:"Narrator",text:"Rain.",duration:2}],0.5);
 assert.deepEqual(cues.map(c=>[c.start,c.end]),[[0,1.5],[2,4]]);
 assert.equal(toSrt(cues),"1\n00:00:00,000 --> 00:00:01,500\nRook: Hi\n\n2\n00:00:02,000 --> 00:00:04,000\nRain.\n");
});
test("manga pages are grids and manhwa strips are vertical",()=>{
 const manga=layoutPages(7,"manga",{columns:2});
 assert.equal(manga.pages.length,2);assert.equal(manga.pages[0].panels.length,6);
 const [a,b,c]=manga.pages[0].positions;assert.ok(b.x>a.x&&b.y===a.y&&c.y>a.y);
 for(const p of manga.pages[0].positions)assert.ok(p.x+p.w<=1654&&p.y+p.h<=2339);
 const strip=layoutPages(3,"manhwa");
 assert.equal(strip.pages.length,1);assert.ok(strip.pages[0].positions.every(p=>p.x===0&&p.w===1080));
 assert.equal(strip.pages[0].height,strip.pages[0].positions[2].y+strip.pages[0].positions[2].h);
});
test("every action belongs to a catalogued studio and ids are unique",()=>{
 const ids=new Set<string>();for(const a of ACTIONS){assert.ok(INTEGRATIONS.some(i=>i.id===a.studio),a.id);assert.ok(!ids.has(a.id));ids.add(a.id);}
});
test("command lines with quotes are split correctly",async()=>{
 const { splitCommandLine, testMcpLauncher }=await import("./mcpClient");
 assert.deepEqual(splitCommandLine('"C:\\Program Files\\node.exe" server.mjs --x'),["C:\\Program Files\\node.exe","server.mjs","--x"]);
 const ok=await testMcpLauncher('"'+process.execPath+'" "'+fake+'"');
 assert.equal(ok.ok,true);assert.match(ok.detail,/execute_luau/);
 assert.equal((await testMcpLauncher("/no/such/launcher")).ok,false);
});
test("staging never re-parents existing Roblox models",()=>{
 const code=stageSceneLuau({characters:[{name:"Rook"}]});
 const lines=code.split("\n");
 const parentIdx=lines.findIndex(l=>l.includes("model.Parent = root"));
 const elseIdx=lines.findIndex(l=>l.includes('else table.insert(report, "moved "'));
 assert.ok(parentIdx>0&&parentIdx<elseIdx,"model.Parent = root must be inside the create branch");
});
test("a page with fewer panels uses the full page height",()=>{
 const p=layoutPages(4,"manga",{columns:2}).pages[0];
 const last=p.positions[3];assert.ok(last.y+last.h>2339-90-2,"bottom row reaches the bottom margin");
});
test("plan validation rejects invented actions and disabled studios, forces approval on heavy steps",async()=>{
 const { validateSteps }=await import("../orchestrator/planner");
 assert.throws(()=>validateSteps([{action:"magic.generate"}],["blender"]),/unknown action/);
 assert.throws(()=>validateSteps([{action:"roblox.runLuau",params:{code:"x"}}],["blender","ffmpeg"]),/disabled or not available/);
 const [build,pages]=validateSteps([{action:"character.build",requiresApproval:false,params:{characterId:"x"}},{action:"pages.assemble"}],["blender","ffmpeg"]);
 assert.equal(build.requiresApproval,true);assert.equal(build.studio,"blender");
 assert.equal(pages.requiresApproval,false);
 assert.throws(()=>validateSteps([],["blender"]),/no steps/);
 assert.throws(()=>validateSteps([{action:"character.build"}],["blender"],"manga"),/you draw the characters/);
 assert.throws(()=>validateSteps([{action:"panels.render"}],["blender"],"manhwa"),/you draw the characters/);
 assert.equal(validateSteps([{action:"character.build"}],["blender"],"custom").length,1);
 assert.equal(validateSteps([{action:"character.figure",params:{characterId:"x"}}],["blender"],"custom")[0].requiresApproval,true);
});

test("Krita cover frame: middle of the first close-up, titled with the first line",async()=>{
 const { coverFrame } = await import("./handoffDrivers");
 assert.deepEqual(coverFrame([{from:1,to:72,shot:"establishing",text:""},{from:73,to:119,shot:"close",text:"Did you see the new kid?"}],229),{frame:96,title:"Did you see the new kid?"});
 assert.deepEqual(coverFrame([],100),{frame:50,title:""});
});

test("Clip Studio Auto Action shortcut becomes SendKeys",async()=>{
 const { sendKeysFor, clipAutoActionScript } = await import("./handoffDrivers");
 assert.equal(sendKeysFor("Ctrl+Shift+F9"),"^+{F9}");
 assert.equal(sendKeysFor("alt+k"),"%k");
 assert.equal(sendKeysFor("Ctrl+Shift"),null);
 assert.equal(sendKeysFor("Ctrl+Home"),null);
 const ps=clipAutoActionScript("^+{F9}",2);
 assert.match(ps,/AppActivate\('CLIP STUDIO PAINT'\)/);assert.match(ps,/-lt 2/);assert.match(ps,/SendKeys\('\^\+\{F9\}'\)/);
});
