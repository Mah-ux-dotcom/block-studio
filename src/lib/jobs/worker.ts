import fs from "node:fs/promises";
import path from "node:path";
import { listJobs, getJob, updateJob } from "./store";
import { readIntegrationSettings } from "../integrations/settings";
import { enabledForMode } from "../integrations/catalog";
import { getIntegrationDriver } from "./driverRegistry";
import "../integrations/drivers";
import { jobWorkspace, ensureDir } from "./workspace";
import { actionById } from "../integrations/actions";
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

async function appendLog(id:string,message:string,level:"info"|"warn"|"error"="info"){
 const current=await getJob(id);if(!current)return;
 await updateJob(id,{logs:[...current.logs,{at:new Date().toISOString(),level,message}]});
}

function alive(pid:number){try{process.kill(pid,0);return true;}catch(e){return (e as NodeJS.ErrnoException).code==="EPERM";}}

/** If the lock's process is gone, mark its job as interrupted (resumable) and remove the lock. True when
 * the lock was stale. Also called at startup through recoverInterruptedJobs. */
export async function recoverStaleLock():Promise<boolean>{
 let held:{jobId?:string;pid?:number}={};
 try{held=JSON.parse(await fs.readFile(LOCK,"utf8"));}catch(e){if((e as NodeJS.ErrnoException).code==="ENOENT")return true;}
 if(held.pid&&held.pid!==process.pid&&alive(held.pid))return false;
 if(held.pid===process.pid)return false;
 if(held.jobId)await markInterrupted(held.jobId);
 try{await fs.unlink(LOCK);}catch{}
 return true;
}

async function markInterrupted(id:string){
 const job=await getJob(id);
 if(!job||job.status!=="running")return;
 const message="Interrupted: the app stopped during step "+(job.currentStep+1)+" ("+(job.plan.steps[job.currentStep]?.title||"")+"). Resume runs it again from that step; the finished steps are kept.";
 await updateJob(id,{status:"failed",error:message,logs:[...job.logs,{at:new Date().toISOString(),level:"error",message}]});
}

/** Jobs left "running" by an app that is no longer running them (no live lock) become resumable. */
export async function recoverInterruptedJobs(){
 if(!await recoverStaleLock())return;
 for(const j of await listJobs())if(j.status==="running")await markInterrupted(j.id);
}

/** A failed or cancelled job continues from the step that stopped, in the same workspace. */
export async function resumeJob(id:string,fromStep?:number):Promise<JobRecord>{
 const job=await getJob(id);if(!job)throw new Error("Job not found.");
 const ok=["failed","cancelled"].includes(job.status)||(job.status==="succeeded"&&fromStep!==undefined);
 if(!ok)throw new Error("Only failed or cancelled jobs can be resumed (a finished job: give the step to run again).");
 // a finished job can run again from any step; a stopped one from where it stopped or earlier
 const limit=job.status==="succeeded"?job.plan.steps.length-1:job.currentStep;
 const step=fromStep===undefined?job.currentStep:Math.max(0,Math.min(Math.floor(fromStep),limit));
 const approvedSteps=(job.approvedSteps||[]).filter(i=>i<step);
 return updateJob(id,{status:"awaiting_step_approval",currentStep:step,approvedSteps,error:undefined,logs:[...job.logs,{at:new Date().toISOString(),level:"warn",message:"Resuming from step "+(step+1)+": "+(job.plan.steps[step]?.title||"")+". Approve it to run it again."}]});
}

/** Steps an "approve all" covers: every remaining step except destructive ones, which still pause. */
export function unattendedSteps(job:Pick<JobRecord,"plan"|"currentStep"|"approvedSteps">){
 const all=job.plan.steps.map((s,i)=>({s,i})).filter(({s,i})=>i>=job.currentStep&&!s.destructive).map(({i})=>i);
 return Array.from(new Set([...(job.approvedSteps||[]),...all])).sort((a,b)=>a-b);
}

/** Approve the plan and every remaining non-destructive step at once, so the job runs to the end unattended (overnight). */
export async function approveAll(id:string){
 const job=await getJob(id);if(!job)throw new Error("Job not found.");
 if(job.status!=="awaiting_approval"&&job.status!=="awaiting_step_approval")throw new Error("Job is not waiting for approval.");
 const approvedSteps=unattendedSteps(job);
 const held=job.plan.steps.filter((s,i)=>i>=job.currentStep&&s.destructive).length;
 await updateJob(id,{approvedSteps,logs:[...job.logs,{at:new Date().toISOString(),level:"info",message:"Approved all remaining steps: the job runs to the end without stopping"+(held?" (except "+held+" destructive step(s), which still ask first)":"")+"."}]});
 return runApprovedJob(id,job.status==="awaiting_step_approval");
}

/** "45 s", "3 min 12 s", "1 h 04 min". */
export function formatDuration(secs:number){
 const s=Math.max(0,Math.round(secs));
 if(s<60)return s+" s";
 if(s<3600)return Math.floor(s/60)+" min "+String(s%60).padStart(2,"0")+" s";
 return Math.floor(s/3600)+" h "+String(Math.floor((s%3600)/60)).padStart(2,"0")+" min";
}

/** Working time of a finished job: each step's last run, summed (time spent waiting for approval is not counted). */
export function timingSummary(job:Pick<JobRecord,"stepSeconds"|"plan">){
 const t=job.stepSeconds||{};
 const parts=job.plan.steps.map((_,i)=>t[i]===undefined?null:"step "+(i+1)+" "+formatDuration(t[i])).filter(Boolean);
 if(!parts.length)return "";
 const total=Object.values(t).reduce((a,b)=>a+b,0);
 return "Working time "+formatDuration(total)+" ("+parts.join(", ")+"), not counting waits for approval.";
}

/** Persistent lock file prevents two local app processes from driving heavy studios simultaneously. */
export async function runApprovedJob(id:string,approveCurrentStep=false):Promise<JobRecord>{
 await fs.mkdir(path.dirname(LOCK),{recursive:true});
 let handle: Awaited<ReturnType<typeof fs.open>> | undefined;
 const claim=async()=>{handle=await fs.open(LOCK,"wx");await handle.writeFile(JSON.stringify({jobId:id,pid:process.pid,startedAt:new Date().toISOString()}));};
 try{await claim();}
 catch(e){
  if((e as NodeJS.ErrnoException).code!=="EEXIST")throw e;
  // a lock left by an app that stopped mid-job (closed, crashed, restarted): its job is interrupted
  if(!await recoverStaleLock())throw new Error("Another heavy production job is already running. Wait for it to finish or inspect data/jobs/.heavy-worker.lock after a crash.");
  await claim();
 }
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
   if(step.requiresApproval&&!job.approvedSteps.includes(i)){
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
   const t0=Date.now();
   await driver.execute(context);
   const secs=Math.round((Date.now()-t0)/1000);
   await appendLog(id,"Step "+(i+1)+" finished in "+formatDuration(secs)+".");
   const cur=await getJob(id);
   await updateJob(id,{currentStep:i+1,progress:Math.round(((i+1)/job.plan.steps.length)*100),stepSeconds:{...(cur?.stepSeconds||{}),[i]:secs}});
  }
  const final=await getJob(id) as JobRecord;
  if(final.status==="cancelled")return final;
  return updateJob(id,{status:"succeeded",progress:100,logs:[...final.logs,{at:new Date().toISOString(),level:"info",message:"All production steps completed. "+timingSummary(final)}]});
 }catch(e){
  const current=await getJob(id);
  if(current&&current.status!=="cancelled")return updateJob(id,{status:"failed",error:e instanceof Error?e.message:"Production job failed.",logs:[...current.logs,{at:new Date().toISOString(),level:"error",message:e instanceof Error?e.message:"Production job failed."}]});
  throw e;
 }finally{
  try{await handle?.close();}catch{}
  try{await fs.unlink(LOCK);}catch{}
 }
}

/** Oldest-first queue inspection; only one job may enter runApprovedJob at a time. */
export async function pendingJobs(){return (await listJobs()).filter(x=>x.status==="awaiting_approval"||x.status==="awaiting_step_approval").sort((a,b)=>a.createdAt.localeCompare(b.createdAt));}
