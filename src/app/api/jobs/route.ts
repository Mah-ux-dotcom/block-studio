import { NextResponse } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";
import { createProductionPlan, validateSteps, buildPlan } from "@/lib/orchestrator/planner";
import { direct } from "@/lib/orchestrator/director";
import { createJob, listJobs } from "@/lib/jobs/store";
import { readIntegrationSettings } from "@/lib/integrations/settings";
import { allowedIntegrations } from "@/lib/integrations/catalog";
import { latestCharacterBlend } from "@/lib/integrations/blenderDriver";
import type { CharacterSpec } from "@/lib/characters/characterSpec";
import type { IntegrationId, QualityLevel, WorkspaceMode } from "@/lib/types";
export const runtime="nodejs";
const CHAR_DIR=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"),"characters");

async function savedCharacters():Promise<CharacterSpec[]>{
 let names:string[]=[];try{names=await fs.readdir(CHAR_DIR);}catch{return [];}
 const out:CharacterSpec[]=[];
 for(const n of names.filter(x=>x.endsWith(".json"))){try{out.push(JSON.parse(await fs.readFile(path.join(CHAR_DIR,n),"utf8")));}catch{/* skip invalid */}}
 return out;
}
async function saveCharacter(spec:CharacterSpec){
 await fs.mkdir(CHAR_DIR,{recursive:true});
 const target=path.join(CHAR_DIR,spec.id+".json");const temp=target+".tmp";
 await fs.writeFile(temp,JSON.stringify({...spec,updatedAt:new Date().toISOString()},null,2),"utf8");await fs.rename(temp,target);
}

export async function GET(){return NextResponse.json({jobs:await listJobs()});}
export async function POST(req:Request){try{const body=await req.json();const prompt=String(body.prompt??"").trim();if(!prompt)return NextResponse.json({error:"Describe the work you want BlockTales to plan."},{status:400});if(prompt.length>12000)return NextResponse.json({error:"Prompt is too long (12,000 character limit)."},{status:400});
const mode=(["roblox","manga","manhwa","custom"].includes(body.mode)?body.mode:"roblox") as WorkspaceMode;
const quality=(["draft","standard","high","maximum"].includes(body.quality)?body.quality:"standard") as QualityLevel;
const settings=await readIntegrationSettings();const enabled=Object.values(settings).filter(x=>x.enabled).map(x=>x.id) as IntegrationId[];
if(body.planner==="ollama"){const plan=await createProductionPlan({prompt,mode,quality,model:String(body.model||"llama3.2"),enabled});const job=await createJob(plan);return NextResponse.json({job},{status:201});}
// default: the built-in one-prompt director (no language model needed)
const allowed=allowedIntegrations(enabled,mode);if(!allowed.length)return NextResponse.json({error:"Enable at least one studio allowed in this workspace mode (Integrations tab)."},{status:400});
const saved=await savedCharacters();const built=new Set<string>();
for(const c of saved)if(await latestCharacterBlend(c.id))built.add(c.id);
const redraw=settings.krita?.enabled===true&&settings.krita.options?.redraw==="on";
// mannequins by default; with AI redraw on, Krita's AI engine draws the characters in their place.
// figures = character: finished 3D characters (and the AI redraw repaints the whole panel)
const mannequins=settings.blender?.options?.figures?.trim().toLowerCase()!=="character";
const o=settings.obs?.options||{};const obs={recordRoblox:o.recordRoblox?.trim().toLowerCase()!=="no",scene:o.recordScene?.trim()||undefined,showcase:o.showcase?.trim().toLowerCase()==="yes"};
const slides=settings.photoStage?.options?.by?.trim().toLowerCase()==="page"?"page" as const:"panel" as const;
const result=direct({prompt,mode,allowed,saved,built,redraw,mannequins,obs,slides});
if(!result.steps.length)return NextResponse.json({error:"The director found nothing to make. "+result.notes.join(" ")},{status:400});
const steps=validateSteps(result.steps,allowed);
for(const spec of result.newCharacters)await saveCharacter(spec);
const plan=buildPlan({prompt,mode,quality,summary:"Director: "+result.summary+". "+result.notes.join(" "),steps});
const job=await createJob(plan);return NextResponse.json({job,director:{summary:result.summary,notes:result.notes,characters:result.characters,scenes:result.scenes}},{status:201});
}catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Planning failed."},{status:500});}}
