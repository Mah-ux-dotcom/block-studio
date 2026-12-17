import { NextResponse } from "next/server";
import { createJob, getJob, updateJob } from "@/lib/jobs/store";
import { recoverInterruptedJobs, resumeJob, runApprovedJob } from "@/lib/jobs/worker";
export const runtime="nodejs";
type RouteContext={params:Promise<{id:string}>};
export async function GET(_req:Request,{params}:RouteContext){const {id}=await params;await recoverInterruptedJobs().catch(()=>undefined);const job=await getJob(id);return job?NextResponse.json({job}):NextResponse.json({error:"Job not found."},{status:404});}
export async function POST(req:Request,{params}:RouteContext){const {id}=await params;const job=await getJob(id);if(!job)return NextResponse.json({error:"Job not found."},{status:404});const body=await req.json();
if(body.action==="resume"){try{return NextResponse.json({job:await resumeJob(job.id,typeof body.step==="number"?body.step-1:undefined)});}catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Cannot resume."},{status:409});}}
if(body.action==="cancel"){if(["succeeded","failed","cancelled"].includes(job.status))return NextResponse.json({error:"Job is already finished."},{status:409});const next=await updateJob(job.id,{status:"cancelled",logs:[...job.logs,{at:new Date().toISOString(),level:"warn",message:"Cancelled by user."}]});return NextResponse.json({job:next});}
if(body.action==="retry"){if(!["failed","cancelled"].includes(job.status))return NextResponse.json({error:"Only failed or cancelled jobs can be retried."},{status:409});const retry=await createJob(job.plan);return NextResponse.json({job:retry},{status:201});}
if(body.action==="approve"){void runApprovedJob(job.id,job.status==="awaiting_step_approval").catch(async e=>{const latest=await getJob(job.id);if(latest&&latest.status==="awaiting_approval")await updateJob(job.id,{status:"failed",error:e instanceof Error?e.message:"Could not start production job.",logs:[...latest.logs,{at:new Date().toISOString(),level:"error",message:e instanceof Error?e.message:"Could not start production job."}]});});return NextResponse.json({accepted:true,job},{status:202});}
return NextResponse.json({error:"Unknown action."},{status:400});}
