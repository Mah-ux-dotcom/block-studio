import { randomUUID } from "node:crypto";
import { generate } from "../ollama";
import { allowedIntegrations, INTEGRATIONS } from "../integrations/catalog";
import { ACTIONS, actionById, actionInMode, actionsForStudios } from "../integrations/actions";
import type { IntegrationId, ProductionPlan, WorkspaceMode, QualityLevel, PlanStep } from "../types";

const SYSTEM=`You are BlockTales Studio's local production planner, not a content generator. Return ONLY JSON:
{"summary":"...","steps":[{"title":"...","action":"<action id>","params":{...},"description":"...","requiresApproval":true}]}
Rules: use ONLY the action ids listed in availableActions, with params shaped like each action's "params" example.
Order steps so later steps can use earlier outputs (e.g. tts.lines before audio.assemble; character.build before panels.render; panels.render before pages.assemble, handoff.prepare or krita.compose).
Manga and manhwa: scene.render makes backgrounds and posed mannequin guides; the user draws the characters and krita.drawings brings the drawings in; then pages.compose, krita.compose, handoff.prepare.
Never invent actions, files, characters or installed tools. If the instruction needs something no action can do, say so in "summary" and leave it out.
Clip Studio Paint has no scripting API: only handoff.prepare. Roblox recording is manual: video.assemble needs a recording path from the user.`;

export interface StepInput{title?:string;action?:string;params?:unknown;description?:string;requiresApproval?:boolean}

/** Turn requested steps into validated PlanSteps; throws on any action outside the allowed studios. */
export function validateSteps(input:StepInput[],allowed:IntegrationId[],mode?:WorkspaceMode):PlanStep[]{
 if(!Array.isArray(input)||!input.length)throw new Error("The plan has no steps.");
 if(input.length>40)throw new Error("A plan may have at most 40 steps.");
 return input.map((s,i)=>{
  const def=actionById(s.action);
  if(!def)throw new Error("Step "+(i+1)+" uses unknown action: "+String(s.action));
  if(!allowed.includes(def.studio))throw new Error("Step "+(i+1)+" needs "+def.studio+", which is disabled or not available in this workspace mode.");
  if(!actionInMode(def.id,mode))throw new Error("Step "+(i+1)+" ("+def.title+") makes characters in Blender. In manga and manhwa, Blender makes the backgrounds and mannequins, and you draw the characters.");
  const params=(s.params&&typeof s.params==="object"&&!Array.isArray(s.params)?s.params:{}) as Record<string,unknown>;
  return {id:randomUUID(),title:String(s.title||def.title).slice(0,200),studio:def.studio,action:def.id,params,
   description:String(s.description||def.summary).slice(0,2000),
   // heavy or destructive work always pauses for approval, whatever the model said
   requiresApproval:def.heavy||def.destructive||s.requiresApproval===true,destructive:def.destructive};
 });
}

export function buildPlan(input:{prompt:string;mode:WorkspaceMode;quality:QualityLevel;summary:string;steps:PlanStep[]}):ProductionPlan{
 return {id:randomUUID(),prompt:input.prompt,mode:input.mode,quality:input.quality,summary:input.summary,steps:input.steps,createdAt:new Date().toISOString()};
}

export async function createProductionPlan(input:{prompt:string;mode:WorkspaceMode;quality:QualityLevel;model:string;enabled:IntegrationId[];context?:Record<string,unknown>}):Promise<ProductionPlan>{
 const allowed=allowedIntegrations(input.enabled,input.mode);if(!allowed.length)throw new Error("Enable at least one studio allowed in this workspace mode.");
 const studios=INTEGRATIONS.filter(x=>allowed.includes(x.id)).map(x=>({id:x.id,name:x.name}));
 const availableActions=actionsForStudios(allowed).filter(a=>actionInMode(a.id,input.mode)).map(a=>({id:a.id,studio:a.studio,does:a.summary,params:a.params}));
 const raw=await generate(input.model,JSON.stringify({instruction:input.prompt,workspaceMode:input.mode,quality:input.quality,enabledStudios:studios,availableActions,context:input.context||{}}),SYSTEM);
 let parsed:{summary?:string;steps?:StepInput[]};
 try{parsed=JSON.parse(raw);}catch{throw new Error("Local model did not return valid JSON.");}
 if(!Array.isArray(parsed.steps)||!parsed.steps.length)throw new Error("Local model returned an empty plan."+(parsed.summary?" It said: "+parsed.summary:""));
 const steps=validateSteps(parsed.steps,allowed,input.mode);
 return buildPlan({prompt:input.prompt,mode:input.mode,quality:input.quality,summary:parsed.summary||"Local production plan",steps});
}
export { ACTIONS };
