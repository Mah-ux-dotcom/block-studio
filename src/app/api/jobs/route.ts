import { NextResponse } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";
import { createProductionPlan, validateSteps, buildPlan } from "@/lib/orchestrator/planner";
import { reviewWithModel } from "@/lib/orchestrator/storyReader";
import { generate } from "@/lib/ollama";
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
const genre=typeof body.genre==="string"?body.genre:undefined;
let result=direct({prompt,mode,allowed,saved,built,genre});
// optional second opinion from a local language model: it judges the story, it never makes a picture
if(body.review===true&&result.readings.length){
 const model=String(body.model||"llama3.2");const readings=[];const told:string[]=[];
 for(let i=0;i<result.readings.length;i++){const r=await reviewWithModel(result.readings[i],{prompt,lines:result.scenes[i].lines},(p,s)=>generate(model,p,s));readings.push(r.reading);if(!told.includes(r.note))told.push(r.note);}
 const before=result;result=direct({prompt,mode,allowed,saved:[...saved,...before.newCharacters.filter(c=>!saved.some(s=>s.id===c.id))],built,genre,readings});
 // keep the characters of the first pass: the second one sees them as saved
 result={...result,newCharacters:before.newCharacters};result.notes.push(...told);
}
if(!result.steps.length)return NextResponse.json({error:"The director found nothing to make. "+result.notes.join(" ")},{status:400});
const steps=validateSteps(result.steps,allowed,mode);
for(const spec of result.newCharacters)await saveCharacter(spec);
const plan=buildPlan({prompt,mode,quality,summary:"Director: "+result.summary+". "+result.notes.join(" "),steps});if(body.autopilot===true)plan.autopilot=true;
const job=await createJob(plan);return NextResponse.json({job,director:{summary:result.summary,notes:result.notes,characters:result.characters,scenes:result.scenes,readings:result.readings}},{status:201});
}catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Planning failed."},{status:500});}}
