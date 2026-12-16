import { NextResponse } from "next/server";
import { randomUUID } from "node:crypto";
import { createJob } from "@/lib/jobs/store";
import { readIntegrationSettings } from "@/lib/integrations/settings";
import type { ProductionPlan } from "@/lib/types";
export const runtime="nodejs";

/**
 * Queues the MPFB2 installation probe as a fixed one-step plan, so it can run without Ollama.
 * The job still waits for approval on the Production Desk before Blender is launched.
 */
export async function POST(){
 const settings=await readIntegrationSettings();
 if(!settings.blender?.enabled)return NextResponse.json({error:"Enable Blender on the Production Desk integrations panel before probing MPFB2."},{status:409});
 const plan:ProductionPlan={id:randomUUID(),prompt:"Probe the local MPFB2 installation and list its assets.",mode:"custom",quality:"draft",
  summary:"Run Blender headlessly to detect MPFB2, list its operators and scan MakeHuman asset folders. Nothing is created or modified.",
  steps:[{id:randomUUID(),title:"Probe MPFB2 installation",studio:"blender",action:"mpfb.probe",params:{},description:"Probe MPFB2: run blender/character_engine.py in probe mode and save character-stage-report.json.",requiresApproval:false,destructive:false}],
  createdAt:new Date().toISOString()};
 return NextResponse.json({job:await createJob(plan)},{status:201});
}
