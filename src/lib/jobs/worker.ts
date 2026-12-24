import fs from "node:fs/promises";
import path from "node:path";
import { listJobs, getJob, updateJob } from "./store";
import { readIntegrationSettings } from "../integrations/settings";
import { enabledForMode } from "../integrations/catalog";
import { getIntegrationDriver } from "./driverRegistry";
import "../integrations/drivers";
import { jobWorkspace, ensureDir } from "./workspace";
import { actionById } from "../integrations/actions";
import { WaitForUser } from "./waitForUser";
import type { PlanStep, JobRecord } from "../types";

export interface DriverContext {
 job: JobRecord; step: PlanStep; stepIndex: number;
 /** Folder shared by all steps of this job: data/workspace/<jobId>. */
 workspace: string;
 log(message: string, level?: "info" | "warn" | "error"): Promise<void>;
 isCancelled(): Promise<boolean>;
 /** Record files a step produced; shown in the queue and used by later steps. */
 addOutputs(kind: string, files: string[]): Promise<void>;
}
export interface IntegrationDriver { execute(context: DriverContext): Promise<void>; }
const ROOT=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"));
const LOCK=path.join(ROOT,"jobs",".heavy-worker.lock");

/** Autopilot covers the machine's own steps. Your drawings and anything destructive still wait for you. */
const runsOnAutopilot=(plan:JobRecord["plan"],step:JobRecord["plan"]["steps"][number])=>plan.autopilot===true&&!step.destructive&&step.action!=="krita.drawings";

async function appendLog(id:string,message:string,level:"info"|"warn"|"error"="info"){
 const current=await getJob(id);if(!current)return;
 await updateJob(id,{logs:[...current.logs,{at:new Date().toISOString(),level,message}]});
}

/** Persistent lock file prevents two local app processes from driving heavy studios simultaneously. */
export async function runApprovedJob(id:string,approveCurrentStep=false):Promise<JobRecord>{
 await fs.mkdir(path.dirname(LOCK),{recursive:true});
 let handle: Awaited<ReturnType<typeof fs.open>> | undefined;
 try{handle=await fs.open(LOCK,"wx");await handle.writeFile(JSON.stringify({jobId:id,pid:process.pid,startedAt:new Date().toISOString()}));}
 catch(e){if((e as NodeJS.ErrnoException).code==="EEXIST")throw new Error("Another heavy production job is already running. Wait for it to finish or inspect data/jobs/.heavy-worker.lock after a crash.");throw e;}
 try{
  let job=await getJob(id);if(!job)throw new Error("Job not found.");
  if(job.status==="awaiting_approval"){
   job=await updateJob(id,{status:"running",progress:0,logs:[...job.logs,{at:new Date().toISOString(),level:"info",message:"User approved the production plan. Entering the single-worker queue."}]});
  }else if(job.status==="awaiting_step_approval"&&approveCurrentStep){
   const approvedSteps=Array.from(new Set([...(job.approvedSteps||[]),job.currentStep]));
   job=await updateJob(id,{status:"running",approvedSteps,logs:[...job.logs,{at:new Date().toISOString(),level:"info",message:"User approved step "+(job.currentStep+1)+": "+job.plan.steps[job.currentStep]?.title}]});
  }else{
   throw new Error("Job is not waiting for the requested approval.");
  }
  for(let i=job.currentStep;i<job.plan.steps.length;i++){
   job=await getJob(id) as JobRecord;
   if(job.status==="cancelled")return job;
   const step=job.plan.steps[i];
   if(step.requiresApproval&&!job.approvedSteps.includes(i)&&!runsOnAutopilot(job.plan,step)){
    return updateJob(id,{status:"awaiting_step_approval",currentStep:i,progress:Math.round((i/job.plan.steps.length)*100),logs:[...job.logs,{at:new Date().toISOString(),level:"warn",message:"Approval required before step "+(i+1)+": "+step.title}]});
   }
   const settings=await readIntegrationSettings();
   if(!settings[step.studio]?.enabled||!enabledForMode(step.studio,job.plan.mode))throw new Error("Studio "+step.studio+" is disabled or incompatible with this workspace mode.");
   const driver=getIntegrationDriver(step.studio);
   if(!driver)throw new Error("No execution adapter is registered for "+step.studio+". The job was not passed to an external application.");
   if(step.action){const def=actionById(step.action);if(!def||def.studio!==step.studio)throw new Error("Step "+(i+1)+" uses unknown action '"+step.action+"' for "+step.studio+".");}
   await updateJob(id,{currentStep:i,progress:Math.round((i/job.plan.steps.length)*100)});
   await appendLog(id,"Step "+(i+1)+" started: "+step.title+(step.action?" ["+step.action+"]":""));
   const context:DriverContext={job,step,stepIndex:i,workspace:await ensureDir(jobWorkspace(id)),
    log:(message,level="info")=>appendLog(id,message,level),
    isCancelled:async()=>((await getJob(id))?.status==="cancelled"),
    addOutputs:async(kind,files)=>{const cur=await getJob(id);const outputs={...(cur?.outputs||{})};outputs[kind]=[...(outputs[kind]||[]),...files];await updateJob(id,{outputs});}};
   await driver.execute(context);
   await appendLog(id,"Step "+(i+1)+" finished.");
   await updateJob(id,{currentStep:i+1,progress:Math.round(((i+1)/job.plan.steps.length)*100)});
  }
  const final=await getJob(id) as JobRecord;
  if(final.status==="cancelled")return final;
  return updateJob(id,{status:"succeeded",progress:100,logs:[...final.logs,{at:new Date().toISOString(),level:"info",message:"All production steps completed."}]});
 }catch(e){
  const current=await getJob(id);
  if(current&&current.status!=="cancelled"&&e instanceof WaitForUser)return updateJob(id,{status:"awaiting_step_approval",approvedSteps:(current.approvedSteps||[]).filter(i=>i!==current.currentStep),
   logs:[...current.logs,{at:new Date().toISOString(),level:"warn",message:e.message}]});
  if(current&&current.status!=="cancelled")return updateJob(id,{status:"failed",error:e instanceof Error?e.message:"Production job failed.",logs:[...current.logs,{at:new Date().toISOString(),level:"error",message:e instanceof Error?e.message:"Production job failed."}]});
  throw e;
 }finally{
  try{await handle?.close();}catch{}
  try{await fs.unlink(LOCK);}catch{}
 }
}

/** Oldest-first queue inspection; only one job may enter runApprovedJob at a time. */
export async function pendingJobs(){return (await listJobs()).filter(x=>x.status==="awaiting_approval"||x.status==="awaiting_step_approval").sort((a,b)=>a.createdAt.localeCompare(b.createdAt));}
