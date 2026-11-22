import fs from "node:fs/promises";
import path from "node:path";
import { randomUUID } from "node:crypto";
import type { JobRecord, ProductionPlan } from "../types";
const ROOT=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"));
const JOBS=path.join(ROOT,"jobs");
let writeChain:Promise<unknown>=Promise.resolve();
async function ensure(){await fs.mkdir(JOBS,{recursive:true});}
function file(id:string){if(!/^[a-f0-9-]{36}$/i.test(id))throw new Error("Invalid job id.");return path.join(JOBS,id+".json");}
async function atomicWrite(job:JobRecord){await ensure();const target=file(job.id);const tmp=target+"."+randomUUID()+".tmp";await fs.writeFile(tmp,JSON.stringify(job,null,2),"utf8");await fs.rename(tmp,target);}
export async function listJobs():Promise<JobRecord[]>{await ensure();const names=await fs.readdir(JOBS);const out:JobRecord[]=[];for(const n of names.filter(x=>x.endsWith(".json"))){try{out.push(JSON.parse(await fs.readFile(path.join(JOBS,n),"utf8")) as JobRecord);}catch{/* isolate corrupt record */}}return out.sort((a,b)=>b.createdAt.localeCompare(a.createdAt));}
export async function getJob(id:string):Promise<JobRecord|null>{try{return JSON.parse(await fs.readFile(file(id),"utf8")) as JobRecord;}catch(e){if((e as NodeJS.ErrnoException).code==="ENOENT")return null;throw e;}}
export async function createJob(plan:ProductionPlan):Promise<JobRecord>{const now=new Date().toISOString();const job:JobRecord={id:randomUUID(),plan,status:"awaiting_approval",currentStep:0,approvedSteps:[],progress:0,logs:[{at:now,level:"info",message:"Plan created. No studio has been invoked. Awaiting approval."}],createdAt:now,updatedAt:now};await atomicWrite(job);return job;}
export async function updateJob(id:string,patch:Partial<JobRecord>):Promise<JobRecord>{const op=writeChain.then(async()=>{const current=await getJob(id);if(!current)throw new Error("Job not found.");const next={...current,...patch,updatedAt:new Date().toISOString()};await atomicWrite(next);return next;});writeChain=op.catch(()=>undefined);return op;}
