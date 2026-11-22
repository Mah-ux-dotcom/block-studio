import { spawn } from "node:child_process";
import fs from "node:fs/promises";
import path from "node:path";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import type { DriverContext } from "../jobs/worker";

function runProbe(context:DriverContext,executable:string,script:string,outDir:string):Promise<void>{
 return new Promise((resolve,reject)=>{
  const child=spawn(executable,["--background","--python",script,"--","probe","",outDir],{cwd:process.cwd(),windowsHide:true});
  let tail="";let cancelled=false;let elapsed=0;
  const collect=(chunk:Buffer)=>{tail=(tail+chunk.toString()).slice(-5000);};
  child.stdout.on("data",collect);child.stderr.on("data",collect);
  const poll=setInterval(async()=>{elapsed+=1000;if(await context.isCancelled()){cancelled=true;child.kill();}if(elapsed>600000){child.kill();}},1000);
  child.on("error",error=>{clearInterval(poll);reject(new Error("Could not launch Blender: "+error.message));});
  child.on("close",async code=>{
   clearInterval(poll);
   if(cancelled){reject(new Error("Blender probe cancelled."));return;}
   if(elapsed>600000){reject(new Error("Blender probe exceeded the 10 minute limit."));return;}
   if(code!==0){reject(new Error("Blender exited with code "+code+". Output tail: "+tail));return;}
   try{
    const report=JSON.parse(await fs.readFile(path.join(outDir,"character-stage-report.json"),"utf8"));
    if(report.stages?.[0]?.status!=="succeeded")throw new Error("Blender ran, but MPFB2 was not positively detected. Inspect "+path.join(outDir,"character-stage-report.json"));
    await context.log("MPFB2 probe report saved to "+path.join(outDir,"character-stage-report.json"));
    resolve();
   }catch(error){reject(error);}
  });
 });
}

registerIntegrationDriver("blender",{
 async execute(context){
  const request=(context.step.title+" "+context.step.description).toLowerCase();
  if(!request.includes("probe mpfb2")&&!request.includes("inspect mpfb2 installation"))
   throw new Error("The Blender adapter currently supports only an explicit MPFB2 installation probe. No general scene/character build driver is registered.");
  const settings=await readIntegrationSettings();
  const executable=settings.blender.executablePath||process.env.BLENDER_PATH||"blender";
  const script=path.resolve(process.cwd(),"blender","character_engine.py");
  await fs.access(script);
  const output=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"),"characters","probes",context.job.id);
  await fs.mkdir(output,{recursive:true});
  await context.log("Launching Blender in background for MPFB2 discovery only.");
  await runProbe(context,executable,script,output);
 }
});
