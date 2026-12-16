import fs from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import type { DriverContext } from "../jobs/worker";

interface PanelEntry{index:number;lines:string|null;tone:string;flat:string}
async function panelLayers(context:DriverContext){
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("This step needs rendered panels: run a Blender panels.render step first.");
 return (await readJson<{panels:PanelEntry[]}>(manifest)).panels;
}

// ---------------------------------------------------------------- Clip Studio Paint
/**
 * Clip Studio Paint has no public scripting API. This step only prepares files:
 * a NEW folder per job (existing artwork is never touched), layered PNGs, a canvas
 * spec and an import guide. Launching the app is optional and opens it empty.
 */
async function clipHandoff(context:DriverContext){
 const settings=await readIntegrationSettings();
 const root=settings.clipStudioPaint.options?.handoffDir||path.join(dataRoot(),"handoff","clip-studio");
 const target=path.join(root,"blocktales-"+context.job.id.slice(0,8));
 if(await exists(target))throw new Error("Handoff folder already exists and will not be overwritten: "+target);
 await ensureDir(target);
 const panels=await panelLayers(context);
 const vertical=context.job.plan.mode==="manhwa";
 const files:string[]=[];
 for(const p of panels){
  const dir=await ensureDir(path.join(target,"panel-"+String(p.index).padStart(2,"0")));
  for(const [layer,src] of [["1-tone",p.tone],["2-lines",p.lines]] as const){if(!src)continue;const dst=path.join(dir,layer+".png");await fs.copyFile(src,dst);files.push(dst);}
 }
 const pagesDir=path.join(context.workspace,"pages");
 if(await exists(pagesDir)){const pd=await ensureDir(path.join(target,"pages"));for(const f of await fs.readdir(pagesDir)){if(f.endsWith(".png")){await fs.copyFile(path.join(pagesDir,f),path.join(pd,f));files.push(path.join(pd,f));}}}
 const canvas=vertical?{kind:"Webtoon / vertical scroll",width:1080,height:"per strip file",dpi:350,colour:"Monochrome or Color"}:{kind:"Comic (B5 page)",width:1654,height:2339,dpi:200,colour:"Monochrome"};
 await writeJson(path.join(target,"canvas.json"),canvas);
 const guide=["# BlockTales → Clip Studio Paint import guide","",
  "Prepared by BlockTales Studio. Clip Studio Paint has no scripting API, so these steps are manual.","",
  "## Canvas",`- ${canvas.kind}: ${canvas.width} × ${canvas.height} px at ${canvas.dpi} dpi (${canvas.colour}).`,
  "- File → New → choose " + (vertical?"Webtoon":"Comic") + " and enter the size above.","",
  "## Per panel (folder panel-NN)","1. File → Import → Image… → `1-tone.png`. Set the layer's Expression colour to Gray; use it as the tone base.",
  "2. File → Import → Image… → `2-lines.png` (transparent). Keep it above the tone layer; set blending to Multiply.",
  "3. Group the two layers, then position and scale the group inside your panel border (Frame Border tools).",
  "4. Ink over the line layer on a NEW layer; never paint on the imported layers so they can be re-rendered.","",
  "## Pages","`pages/` contains assembled layout previews. Use them as a reference layer only.",""].join("\n");
 await fs.writeFile(path.join(target,"IMPORT_GUIDE.md"),guide,"utf8");
 await context.addOutputs("handoff",[target]);
 await context.log("Clip Studio handoff prepared: "+target+" ("+files.length+" layer files).");
 if(context.step.params?.launch===true){
  const exe=settings.clipStudioPaint.executablePath;
  if(!exe||!await exists(exe)){await context.log("Clip Studio Paint launch skipped: executable path not configured or not found.","warn");return;}
  const child=spawn(exe,[],{detached:true,stdio:"ignore",windowsHide:false});child.unref();
  await context.log("Launched Clip Studio Paint (empty). Follow IMPORT_GUIDE.md in the handoff folder.");
 }
}
registerIntegrationDriver("clipStudioPaint",{async execute(context){
 if(context.step.action==="handoff.prepare")return clipHandoff(context);
 throw new Error("Clip Studio Paint step has no supported action. Supported: handoff.prepare.");
}});

// ---------------------------------------------------------------- Krita
/**
 * Krita automation goes through the BlockTales companion plugin (krita/blocktales_bridge),
 * which must be installed and enabled inside a RUNNING Krita. The driver drops a request
 * file in the bridge folder and waits for the plugin's reply. UNTESTED against real Krita.
 */
export function kritaBridgeDir(options?:Record<string,string>){return options?.bridgeDir||path.join(dataRoot(),"krita-bridge");}
async function kritaCompose(context:DriverContext){
 const settings=await readIntegrationSettings();
 const bridge=await ensureDir(kritaBridgeDir(settings.krita.options));
 const panels=await panelLayers(context);
 const outDir=await ensureDir(path.join(context.workspace,"krita"));
 const requests=panels.map(p=>({id:context.job.id.slice(0,8)+"-panel-"+String(p.index).padStart(2,"0"),action:"compose",
  output:path.join(outDir,"panel-"+String(p.index).padStart(2,"0")+".kra"),
  layers:[{name:"Tone",path:p.tone},{name:"Lines",path:p.lines}].filter(l=>!!l.path)}));
 for(const req of requests){
  await writeJson(path.join(bridge,req.id+".request.json"),req);
  const reply=path.join(bridge,req.id+".done.json");const started=Date.now();
  while(!await exists(reply)){
   if(await context.isCancelled())throw new Error("Cancelled.");
   if(Date.now()-started>120000){await fs.rm(path.join(bridge,req.id+".request.json"),{force:true});
    throw new Error("Krita did not answer within 2 minutes. Is Krita open with the BlockTales Bridge plugin enabled (Settings → Configure Krita → Python Plugin Manager)? Bridge folder: "+bridge);}
   await new Promise(r=>setTimeout(r,1000));
  }
  const res=await readJson<{ok:boolean;error?:string;output?:string}>(reply);await fs.rm(reply,{force:true});
  if(!res.ok)throw new Error("Krita plugin reported an error: "+res.error);
  await context.addOutputs("krita",[res.output||req.output]);
  await context.log("Krita wrote "+(res.output||req.output));
 }
}
registerIntegrationDriver("krita",{async execute(context){
 if(context.step.action==="krita.compose")return kritaCompose(context);
 throw new Error("Krita step has no supported action. Supported: krita.compose.");
}});
