import fs from "node:fs/promises";
import path from "node:path";
import { listJobs, getJob, updateJob } from "./store";
import { readIntegrationSettings } from "../integrations/settings";
import { enabledForMode } from "../integrations/catalog";
import type { IntegrationId, PlanStep, JobRecord } from "../types";

export interface DriverContext { job: JobRecord; step: PlanStep; log(message: string, level?: "info" | "warn" | "error"): Promise<void>; isCancelled(): Promise<boolean>; }
export interface IntegrationDriver { execute(context: DriverContext): Promise<void>; }
const drivers: Partial<Record<IntegrationId, IntegrationDriver>> = {};
const ROOT=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"));
const LOCK=path.join(ROOT,"jobs",".heavy-worker.lock");

export function registerIntegrationDriver(id:IntegrationId,driver:IntegrationDriver){drivers[id]=driver;}
export function registeredDrivers(){return Object.keys(drivers) as IntegrationId[];}

async function appendLog(id:string,message:string,level:"info"|"warn"|"error"="info"){
 const current=await getJob(id);if(!current)return;
 await updateJob(id,{logs:[...current.logs,{at:new Date().toISOString(),level,message}]});
}

/** Persistent lock file prevents two local app processes from driving heavy studios simultaneously. */
export async function runApprovedJob(id:string):Promise<JobRecord>{
 await fs.mkdir(path.dirname(LOCK),{recursive:true});
 let handle: Awaited<ReturnType<typeof fs.open>> | undefined;
 try{handle=await fs.open(LOCK,"wx");await handle.writeFile(JSON.stringify({jobId:id,pid:process.pid,startedAt:new Date().toISOString()}));}
 catch(e){if((e as NodeJS.ErrnoException).code==="EEXIST")throw new Error("Another heavy production job is already running. Wait for it to finish or inspect data/jobs/.heavy-worker.lock after a crash.");throw e;}
 try{
  let job=await getJob(id);if(!job)throw new Error("Job not found.");
  if(job.status!=="awaiting_approval")throw new Error("Only jobs awaiting approval can be started.");
  job=await updateJob(id,{status:"running",progress:0,logs:[...job.logs,{at:new Date().toISOString(),level:"info",message:"User approved the plan. Starting the single-worker queue."}]});
  for(let i=0;i<job.plan.steps.length;i++){
   job=await getJob(id) as JobRecord;
   if(job.status==="cancelled")return job;
   const step=job.plan.steps[i];
   const settings=await readIntegrationSettings();
   if(!settings[step.studio]?.enabled||!enabledForMode(step.studio,job.plan.mode))throw new Error("Studio "+step.studio+" is disabled or incompatible with this workspace mode.");
   const driver=drivers[step.studio];
   if(!driver)throw new Error("No verified execution adapter is registered for "+step.studio+". The job was not passed to an external application.");
   await updateJob(id,{currentStep:i,progress:Math.round((i/job.plan.steps.length)*100)});
   const context:DriverContext={job,step,log:(message,level="info")=>appendLog(id,message,level),isCancelled:async()=>((await getJob(id))?.status==="cancelled")};
   await driver.execute(context);
   await updateJob(id,{currentStep:i+1,progress:Math.round(((i+1)/job.plan.steps.length)*100)});
  }
  const final=await getJob(id) as JobRecord;
  if(final.status==="cancelled")return final;
  return updateJob(id,{status:"succeeded",progress:100,logs:[...final.logs,{at:new Date().toISOString(),level:"info",message:"All production steps completed."}]});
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
export async function pendingJobs(){return (await listJobs()).filter(x=>x.status==="awaiting_approval").sort((a,b)=>a.createdAt.localeCompare(b.createdAt));}
