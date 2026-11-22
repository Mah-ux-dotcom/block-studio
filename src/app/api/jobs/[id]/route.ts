import { NextResponse } from "next/server";
import { createJob, getJob, updateJob } from "@/lib/jobs/store";
export const runtime="nodejs";
export async function GET(_req:Request,{params}:{params:{id:string}}){const job=await getJob(params.id);return job?NextResponse.json({job}):NextResponse.json({error:"Job not found."},{status:404});}
export async function POST(req:Request,{params}:{params:{id:string}}){const job=await getJob(params.id);if(!job)return NextResponse.json({error:"Job not found."},{status:404});const body=await req.json();
if(body.action==="cancel"){if(["succeeded","failed","cancelled"].includes(job.status))return NextResponse.json({error:"Job is already finished."},{status:409});const next=await updateJob(job.id,{status:"cancelled",logs:[...job.logs,{at:new Date().toISOString(),level:"warn",message:"Cancelled by user before execution."}]});return NextResponse.json({job:next});}
if(body.action==="retry"){if(!["failed","cancelled"].includes(job.status))return NextResponse.json({error:"Only failed or cancelled jobs can be retried."},{status:409});const retry=await createJob(job.plan);return NextResponse.json({job:retry},{status:201});}
if(body.action==="approve"){return NextResponse.json({error:"Execution is deliberately locked until real studio adapters and the single-worker runner are implemented and verified. No application was launched."},{status:501});}
return NextResponse.json({error:"Unknown action."},{status:400});}
