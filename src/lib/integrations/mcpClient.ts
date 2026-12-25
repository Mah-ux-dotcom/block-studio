import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";

/**
 * Minimal MCP client over stdio (newline-delimited JSON-RPC 2.0), enough to call
 * tools on Roblox Studio's built-in MCP server. Tested against a local fake server
 * (src/lib/integrations/mcpClient.test.ts), not against Roblox Studio itself.
 */
export interface McpTool { name:string; description?:string; inputSchema?:{properties?:Record<string,{type?:string;description?:string;enum?:unknown[]}>;required?:string[]}; }

export class McpStdioClient {
 private child:ChildProcessWithoutNullStreams;
 private buffer="";private nextId=1;private stderr="";
 private pending=new Map<number,{resolve:(v:unknown)=>void;reject:(e:Error)=>void;timer:NodeJS.Timeout}>();
 private exited:Error|null=null;

 constructor(command:string,args:string[]){
  this.child=spawn(command,args,{windowsHide:true,shell:false});
  this.child.stdout.on("data",(c:Buffer)=>this.onData(c.toString()));
  this.child.stderr.on("data",(c:Buffer)=>{this.stderr=(this.stderr+c.toString()).slice(-4000);});
  const fail=(e:Error)=>{this.exited=e;for(const [,p] of this.pending){clearTimeout(p.timer);p.reject(e);}this.pending.clear();};
  this.child.on("error",e=>fail(new Error("Could not start MCP server: "+e.message)));
  this.child.on("close",code=>fail(new Error("MCP server exited (code "+code+"). "+this.stderr.slice(-500))));
 }

 private onData(chunk:string){
  this.buffer+=chunk;let nl:number;
  while((nl=this.buffer.indexOf("\n"))>=0){
   const line=this.buffer.slice(0,nl).trim();this.buffer=this.buffer.slice(nl+1);if(!line)continue;
   let msg:{id?:number;result?:unknown;error?:{message?:string}};try{msg=JSON.parse(line);}catch{continue;}
   if(typeof msg.id!=="number")continue;const p=this.pending.get(msg.id);if(!p)continue;
   this.pending.delete(msg.id);clearTimeout(p.timer);
   if(msg.error)p.reject(new Error("MCP error: "+(msg.error.message||JSON.stringify(msg.error))));else p.resolve(msg.result);
  }
 }

 request<T=unknown>(method:string,params:unknown,timeoutMs=30000):Promise<T>{
  if(this.exited)return Promise.reject(this.exited);
  const id=this.nextId++;
  return new Promise<T>((resolve,reject)=>{
   const timer=setTimeout(()=>{this.pending.delete(id);reject(new Error("MCP request "+method+" timed out after "+timeoutMs/1000+" s."));},timeoutMs);
   this.pending.set(id,{resolve:resolve as (v:unknown)=>void,reject,timer});
   this.child.stdin.write(JSON.stringify({jsonrpc:"2.0",id,method,params})+"\n");
  });
 }
 notify(method:string,params?:unknown){this.child.stdin.write(JSON.stringify({jsonrpc:"2.0",method,...(params?{params}:{})})+"\n");}

 async initialize(){
  const r=await this.request<{serverInfo?:{name?:string;version?:string}}>("initialize",{protocolVersion:"2024-11-05",capabilities:{},clientInfo:{name:"blocktales-studio",version:"0.2.0"}},20000);
  this.notify("notifications/initialized");return r;
 }
 async listTools(){return (await this.request<{tools?:McpTool[]}>("tools/list",{})).tools||[];}
 async callTool(name:string,args:Record<string,unknown>,timeoutMs=120000){
  const r=await this.request<{content?:{type:string;text?:string}[];isError?:boolean}>("tools/call",{name,arguments:args},timeoutMs);
  const text=(r.content||[]).filter(c=>c.type==="text").map(c=>c.text||"").join("\n");
  if(r.isError)throw new Error("Tool "+name+" reported an error: "+text.slice(0,1000));
  return text;
 }
 close(){try{this.child.stdin.end();}catch{}try{this.child.kill();}catch{}}
}

/** Pick the argument that carries Luau source from a tool's input schema. */
export function codeArgumentName(tool:McpTool):string{
 const props=Object.keys(tool.inputSchema?.properties||{});
 for(const k of ["code","source","script","luau","command"])if(props.includes(k))return k;
 const firstString=props.find(k=>tool.inputSchema?.properties?.[k]?.type==="string");
 if(firstString)return firstString;
 throw new Error("Could not find a code argument in "+tool.name+"'s input schema: "+JSON.stringify(tool.inputSchema).slice(0,300));
}

/** Arguments to run Luau in Studio's edit mode. Servers that ask which data model to use (datamodel_type:
 * Edit, Client or Server) get the edit one, spelled the way their schema lists it. */
export function luauArguments(tool:McpTool,code:string):Record<string,unknown>{
 const args:Record<string,unknown>={[codeArgumentName(tool)]:code};
 for(const [k,p] of Object.entries(tool.inputSchema?.properties||{})){
  if(/^data_?model(_?type)?$/i.test(k))args[k]=(p.enum||[]).find(v=>/^edit$/i.test(String(v)))??"Edit";
 }
 return args;
}

/** Split a Windows launcher setting ("cmd.exe /c %LOCALAPPDATA%\\Roblox\\mcp.bat" or a bare .bat path) into command + args. */
export function launcherCommand(setting:string,platform=process.platform,env:Record<string,string|undefined>=process.env):{command:string;args:string[]}{
 const expanded=setting.trim().replace(/%([^%]+)%/g,(_,k:string)=>env[k]??"");
 if(!expanded)throw new Error("Roblox Studio MCP launcher is not configured.");
 if(/^cmd(\.exe)?\s+\/c\s+/i.test(expanded))return {command:"cmd.exe",args:["/c",expanded.replace(/^cmd(\.exe)?\s+\/c\s+/i,"")]};
 if(platform==="win32"&&/\.(bat|cmd)$/i.test(expanded))return {command:"cmd.exe",args:["/c",expanded]};
 const parts=splitCommandLine(expanded);
 return {command:parts[0],args:parts.slice(1)};
}

/** Split a command line on spaces, honouring double quotes ("C:\Program Files\x.exe" --flag). */
export function splitCommandLine(line:string):string[]{
 const out:string[]=[];let cur="",quoted=false,has=false;
 for(const ch of line){if(ch==='"'){quoted=!quoted;has=true;continue;}if(/\s/.test(ch)&&!quoted){if(has||cur){out.push(cur);cur="";has=false;}continue;}cur+=ch;}
 if(has||cur)out.push(cur);
 return out;
}

/** Live check: start the MCP server, initialize, list tools. Proves a working MCP session, not a Studio place. */
export async function testMcpLauncher(setting:string):Promise<{ok:boolean;detail:string}>{
 let client:McpStdioClient|undefined;
 try{
  const {command,args}=launcherCommand(setting);
  client=new McpStdioClient(command,args);
  const info=await client.initialize();
  const tools=await client.listTools();
  const hasLuau=tools.some(t=>t.name==="execute_luau");
  return {ok:hasLuau,detail:"MCP server "+(info.serverInfo?.name||"(unnamed)")+" answered with tools: "+(tools.map(t=>t.name).join(", ")||"none")+(hasLuau?"":" — execute_luau is missing.")};
 }catch(e){return {ok:false,detail:e instanceof Error?e.message:String(e)};}
 finally{client?.close();}
}
