import { randomUUID } from "node:crypto";
import { generate } from "../ollama";
import { enabledForMode, INTEGRATIONS } from "../integrations/catalog";
import type { IntegrationId, ProductionPlan, WorkspaceMode, QualityLevel, PlanStep } from "../types";
const SYSTEM=`You are BlockTales Studio's local production planner, not a content generator. Return ONLY JSON: {"summary":"...","steps":[{"title":"...","studio":"blender|robloxStudio|clipStudioPaint|krita|piper|ffmpeg","description":"...","requiresApproval":true,"destructive":false}]}. Use only enabled studios supplied by the user. Never claim execution or invent installed tools/assets. Clip Studio Paint has no public scripting API: only prepare handoff files and import guides. Krita automation needs its Python companion plugin. Roblox work requires a live configured MCP server. MPFB2 requires Blender, enabled MPFB2 and MakeHuman system assets. For a request solely to inspect the local MPFB2 installation, create one Blender step with the exact phrase 'Probe MPFB2' in its title. Require approval before long or destructive work. Be concrete and ordered.`;
export async function createProductionPlan(input:{prompt:string;mode:WorkspaceMode;quality:QualityLevel;model:string;enabled:IntegrationId[]}):Promise<ProductionPlan>{
 const allowed=input.enabled.filter(id=>enabledForMode(id,input.mode));if(!allowed.length)throw new Error("Enable at least one studio allowed in this workspace mode.");
 const studios=INTEGRATIONS.filter(x=>allowed.includes(x.id)).map(x=>({id:x.id,name:x.name,purpose:x.purpose}));
 const raw=await generate(input.model,JSON.stringify({instruction:input.prompt,workspaceMode:input.mode,quality:input.quality,enabledStudios:studios}),SYSTEM);
 let parsed:{summary?:string;steps?:Array<{title?:string;studio?:string;description?:string;requiresApproval?:boolean;destructive?:boolean}>};
 try{parsed=JSON.parse(raw);}catch{throw new Error("Local model did not return valid JSON.");}
 if(!Array.isArray(parsed.steps)||!parsed.steps.length)throw new Error("Local model returned an empty plan.");
 const steps:PlanStep[]=parsed.steps.map((s,i)=>{const studio=s.studio as IntegrationId;if(!allowed.includes(studio))throw new Error("Plan selected disabled/unavailable studio: "+String(s.studio));if(!s.title||!s.description)throw new Error("Plan step "+(i+1)+" is incomplete.");return {id:randomUUID(),title:s.title,studio,description:s.description,requiresApproval:s.requiresApproval!==false,destructive:s.destructive===true};});
 return {id:randomUUID(),prompt:input.prompt,mode:input.mode,quality:input.quality,summary:parsed.summary||"Local production plan",steps,createdAt:new Date().toISOString()};
}
