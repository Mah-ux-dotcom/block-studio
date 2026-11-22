import { NextResponse } from "next/server";
import { createProductionPlan } from "@/lib/orchestrator/planner";
import { createJob, listJobs } from "@/lib/jobs/store";
import { readIntegrationSettings } from "@/lib/integrations/settings";
import type { IntegrationId, QualityLevel, WorkspaceMode } from "@/lib/types";
export const runtime="nodejs";
export async function GET(){return NextResponse.json({jobs:await listJobs()});}
export async function POST(req:Request){try{const body=await req.json();const prompt=String(body.prompt??"").trim();if(!prompt)return NextResponse.json({error:"Describe the work you want BlockTales to plan."},{status:400});if(prompt.length>12000)return NextResponse.json({error:"Prompt is too long (12,000 character limit)."},{status:400});
const mode=(["roblox","manga","manhwa","custom"].includes(body.mode)?body.mode:"roblox") as WorkspaceMode;
const quality=(["draft","standard","high","maximum"].includes(body.quality)?body.quality:"standard") as QualityLevel;
const settings=await readIntegrationSettings();const enabled=Object.values(settings).filter(x=>x.enabled).map(x=>x.id) as IntegrationId[];
const plan=await createProductionPlan({prompt,mode,quality,model:String(body.model||"llama3.2"),enabled});const job=await createJob(plan);return NextResponse.json({job}, {status:201});
}catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Planning failed."},{status:500});}}
