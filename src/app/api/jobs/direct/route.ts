import { NextResponse } from "next/server";
import { createJob } from "@/lib/jobs/store";
import { readIntegrationSettings } from "@/lib/integrations/settings";
import { allowedIntegrations } from "@/lib/integrations/catalog";
import { buildPlan, validateSteps } from "@/lib/orchestrator/planner";
import type { IntegrationId, QualityLevel, WorkspaceMode } from "@/lib/types";
export const runtime="nodejs";

/**
 * Create a job from explicit action steps (no Ollama). Used by the Characters, Audio,
 * Manga and Backgrounds pages. Steps are validated against enabled, mode-compatible studios.
 * The job still waits for approval before anything runs.
 */
export async function POST(req:Request){
 try{
  const body=await req.json();
  const mode=(["roblox","manga","manhwa","animation","custom"].includes(body.mode)?body.mode:"custom") as WorkspaceMode;
  const quality=(["draft","standard","high","maximum"].includes(body.quality)?body.quality:"standard") as QualityLevel;
  const settings=await readIntegrationSettings();
  const enabled=Object.values(settings).filter(x=>x.enabled).map(x=>x.id) as IntegrationId[];
  const steps=validateSteps(body.steps,allowedIntegrations(enabled,mode));
  const summary=String(body.summary||steps.map(s=>s.title).join(" → ")).slice(0,300);
  const job=await createJob(buildPlan({prompt:String(body.prompt||summary).slice(0,12000),mode,quality,summary,steps}));
  return NextResponse.json({job},{status:201});
 }catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Could not create the job."},{status:400});}
}
