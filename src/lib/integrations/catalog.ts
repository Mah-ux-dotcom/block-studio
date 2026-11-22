import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import type { IntegrationId, WorkspaceMode } from "../types";
export interface IntegrationDefinition { id: IntegrationId; name: string; purpose: string; modes: WorkspaceMode[]; setup: string[]; testKind: "executable" | "file"; defaultCommand?: string; }
export const INTEGRATIONS: IntegrationDefinition[] = [
{ id:"blender",name:"Blender",purpose:"3D scenes, cameras, lighting, character builds and renders.",modes:["roblox","manga","manhwa","custom"],setup:["Install Blender locally.","Set executable path to blender.exe or add Blender to PATH.","Install and enable MPFB2 and its MakeHuman system assets for character generation."],testKind:"executable",defaultCommand:"blender"},
{ id:"robloxStudio",name:"Roblox Studio MCP",purpose:"Drive an open Roblox Studio session through its built-in MCP server and Luau tools.",modes:["roblox","custom"],setup:["Install Roblox Studio.","Enable its built-in MCP server.","Verify the MCP stdio launch command. Default Windows launcher: %LOCALAPPDATA%\\Roblox\\mcp.bat."],testKind:"file"},
{ id:"clipStudioPaint",name:"Clip Studio Paint",purpose:"Finishing application; prepare import-ready assets and guides.",modes:["manga","manhwa","custom"],setup:["Install Clip Studio Paint.","Set application executable path if you want it launched.","No public scripting API: BlockTales prepares files and import guides, not scripted editing."],testKind:"file"},
{ id:"krita",name:"Krita",purpose:"Automate supported canvas/document operations through its Python plugin interface.",modes:["manga","manhwa","custom"],setup:["Install Krita.","Enable Python Plugin Extension in Settings → Configure Krita → Python Plugin Manager.","Install the BlockTales companion plugin before expecting document automation."],testKind:"executable",defaultCommand:"krita"},
{ id:"piper",name:"Piper TTS",purpose:"Local text-to-speech for dialogue and narration.",modes:["roblox","custom"],setup:["Install local Piper and a voice model.","Configure executable and voice model when Audio settings are implemented."],testKind:"executable",defaultCommand:"piper"},
{ id:"ffmpeg",name:"FFmpeg",purpose:"Video/audio assembly, subtitles, mixing and page/strip output.",modes:["roblox","manga","manhwa","custom"],setup:["Install a full FFmpeg build.","Set ffmpeg.exe path or add it to PATH."],testKind:"executable",defaultCommand:"ffmpeg"}
];
const ENV_PATHS:Partial<Record<IntegrationId,string>>={blender:"BLENDER_PATH",robloxStudio:"ROBLOX_MCP_PATH",clipStudioPaint:"CLIP_STUDIO_PATH",krita:"KRITA_PATH",piper:"PIPER_PATH",ffmpeg:"FFMPEG_PATH"};
export const DEFAULT_INTEGRATIONS = Object.fromEntries(INTEGRATIONS.map(x=>[x.id,{id:x.id,enabled:x.id==="blender"||x.id==="ffmpeg",executablePath:(ENV_PATHS[x.id]?process.env[ENV_PATHS[x.id]!]:"")||x.defaultCommand||""}])) as Record<IntegrationId,{id:IntegrationId;enabled:boolean;executablePath:string}>;
export function enabledForMode(id:IntegrationId,mode:WorkspaceMode):boolean { return mode==="custom" || !!INTEGRATIONS.find(x=>x.id===id)?.modes.includes(mode); }
export function allowedIntegrations(enabled:IntegrationId[],mode:WorkspaceMode):IntegrationId[]{return enabled.filter(id=>enabledForMode(id,mode));}
export function testIntegration(id:IntegrationId,configuredPath:string):{ok:boolean;detail:string} {
 const def=INTEGRATIONS.find(x=>x.id===id); if(!def)return {ok:false,detail:"Unknown integration."};
 const candidate=configuredPath.trim()||def.defaultCommand||""; if(!candidate)return {ok:false,detail:"No executable or launcher path configured."};
 if(def.testKind==="file"){const expanded=candidate.replace(/%([^%]+)%/g,(_,k:string)=>process.env[k]??"");const resolved=path.resolve(expanded);return fs.existsSync(resolved)?{ok:true,detail:"Launcher file exists; live MCP/application connection is not verified."}:{ok:false,detail:"Launcher not found: "+resolved};}
 const r=spawnSync(candidate,id==="piper"?["--help"]:["--version"],{encoding:"utf8",windowsHide:true,timeout:5000});
 if(r.error)return {ok:false,detail:r.error.message}; if(r.status===0)return {ok:true,detail:(r.stdout||r.stderr||"Executable responded.").split(/\\r?\\n/)[0]};
 return {ok:false,detail:"Process exited with "+(r.status??"unknown")+": "+(r.stderr||"").slice(0,200)};
}
