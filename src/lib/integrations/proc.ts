import { spawn } from "node:child_process";
import type { DriverContext } from "../jobs/worker";

export interface RunResult { code:number|null; stdout:string; stderr:string; }
/**
 * Run an external program for a job step: polls for cancellation every second,
 * enforces a timeout, keeps the last 20 kB of output, never uses a shell.
 */
export function runProcess(context:DriverContext|null,command:string,args:string[],opts:{cwd?:string;timeoutMs?:number;input?:string;label?:string;env?:Record<string,string>}={}):Promise<RunResult>{
 const timeoutMs=opts.timeoutMs??30*60*1000;const label=opts.label||command;
 return new Promise((resolve,reject)=>{
  let child;
  try{child=spawn(command,args,{cwd:opts.cwd,windowsHide:true,shell:false,...(opts.env?{env:{...process.env,...opts.env}}:{})});}catch(e){reject(new Error("Could not launch "+label+": "+(e instanceof Error?e.message:String(e))));return;}
  let stdout="",stderr="",cancelled=false,timedOut=false;const started=Date.now();
  child.stdout?.on("data",(c:Buffer)=>{stdout=(stdout+c.toString()).slice(-20000);});
  child.stderr?.on("data",(c:Buffer)=>{stderr=(stderr+c.toString()).slice(-20000);});
  if(opts.input!==undefined){child.stdin?.write(opts.input);}child.stdin?.end();
  const poll=setInterval(async()=>{
   if(context&&await context.isCancelled().catch(()=>false)){cancelled=true;child.kill();}
   if(Date.now()-started>timeoutMs){timedOut=true;child.kill();}
  },1000);
  child.on("error",e=>{clearInterval(poll);reject(new Error("Could not launch "+label+": "+e.message));});
  child.on("close",code=>{
   clearInterval(poll);
   if(cancelled){reject(new Error(label+" was cancelled."));return;}
   if(timedOut){reject(new Error(label+" exceeded its "+Math.round(timeoutMs/60000)+" minute limit."));return;}
   resolve({code,stdout,stderr});
  });
 });
}
export function tail(text:string,n=600){return text.length>n?"…"+text.slice(-n):text;}
