import fs from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import { runProcess, tail } from "./proc";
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
 // composed pages (pages.compose): one layered PSD per page opens directly in Clip Studio Paint
 const comic=path.join(context.workspace,"comic");const psds:string[]=[];
 if(await exists(comic))for(const f of (await fs.readdir(comic)).sort())if(f.endsWith(".psd")){
  const dst=path.join(await ensureDir(path.join(target,"pages-psd")),f);await fs.copyFile(path.join(comic,f),dst);files.push(dst);psds.push(dst);}
 if(psds.length){const fin=await ensureDir(path.join(context.workspace,"final","clip-studio"));for(const f of psds)await fs.copyFile(f,path.join(fin,path.basename(f)));}
 const pagesDir=path.join(context.workspace,"pages");
 if(await exists(pagesDir)){const pd=await ensureDir(path.join(target,"pages"));for(const f of await fs.readdir(pagesDir)){if(f.endsWith(".png")){await fs.copyFile(path.join(pagesDir,f),path.join(pd,f));files.push(path.join(pd,f));}}}
 const canvas=vertical?{kind:"Webtoon / vertical scroll",width:1080,height:"per strip file",dpi:350,colour:"Monochrome or Color"}:{kind:"Comic (B5 page)",width:1654,height:2339,dpi:200,colour:"Monochrome"};
 await writeJson(path.join(target,"canvas.json"),canvas);
 const guide=["# BlockTales → Clip Studio Paint import guide","",
  "Prepared by BlockTales Studio. Clip Studio Paint has no scripting API, so these steps are manual.","",
  "## Canvas",`- ${canvas.kind}: ${canvas.width} × ${canvas.height} px at ${canvas.dpi} dpi (${canvas.colour}).`,
  "- File → New → choose " + (vertical?"Webtoon":"Comic") + " and enter the size above.","",
  ...(psds.length?["## Finished pages (folder pages-psd) — start here","1. File → Open → `pages-psd/page-NN.psd`. Each page opens with its layers: Screentone/Colour, Lines (Multiply), Frames, Balloons, Lettering.",
   "2. Convert to a Clip Studio file (File → Save As → .clip). Re-letter with the Text tool on a new layer if you want editable text (the Lettering layer is raster; the Krita file has editable text).",
   "3. Ink and tone on NEW layers above the rendered ones.",""]:[]),
  "## Per panel (folder panel-NN)","1. File → Import → Image… → `1-tone.png`. Set the layer's Expression colour to Gray; use it as the tone base.",
  "2. File → Import → Image… → `2-lines.png` (transparent). Keep it above the tone layer; set blending to Multiply.",
  "3. Group the two layers, then position and scale the group inside your panel border (Frame Border tools).",
  "4. Ink over the line layer on a NEW layer; never paint on the imported layers so they can be re-rendered.","",
  "## Pages","`pages/` contains assembled layout previews. Use them as a reference layer only.",""].join("\n");
 await fs.writeFile(path.join(target,"IMPORT_GUIDE.md"),guide,"utf8");
 await context.addOutputs("handoff",[target]);
 await context.log("Clip Studio handoff prepared: "+target+" ("+files.length+" files"+(psds.length?", "+psds.length+" layered PSD page(s)":"")+").");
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
/** kritarunner next to the configured Krita, the setting, or on PATH (Linux/macOS). */
export function kritaRunnerCandidates(kritaExe:string,setting:string|undefined,platform=process.platform){
 if(setting)return [setting];
 const out:string[]=[];
 if(kritaExe&&path.isAbsolute(kritaExe))out.push(path.join(path.dirname(kritaExe),platform==="win32"?"kritarunner.exe":"kritarunner"));
 if(platform!=="win32")out.push("/usr/bin/kritarunner");
 return out;
}
async function waitForBridge(context:DriverContext,bridge:string,req:{id:string},timeoutMs:number){
 await writeJson(path.join(bridge,req.id+".request.json"),req);
 const reply=path.join(bridge,req.id+".done.json");const started=Date.now();
 while(!await exists(reply)){
  if(await context.isCancelled())throw new Error("Cancelled.");
  if(Date.now()-started>timeoutMs){await fs.rm(path.join(bridge,req.id+".request.json"),{force:true});
   throw new Error("Krita did not answer within "+Math.round(timeoutMs/60000)+" minutes. Is Krita open with the BlockTales Bridge plugin enabled (Settings → Configure Krita → Python Plugin Manager)? Bridge folder: "+bridge);}
  await new Promise(r=>setTimeout(r,1000));
 }
 const res=await readJson<{ok:boolean;error?:string;output?:string;pages?:{kra:string;png:string}[]}>(reply);await fs.rm(reply,{force:true});
 if(!res.ok)throw new Error("Krita plugin reported an error: "+res.error);
 return res;
}
/** Composed pages (pages.compose) -> one .kra per page with paint layers, editable vector balloons
 * and editable lettering, plus Krita's own PNG render of each page. */
async function kritaPages(context:DriverContext,layoutPath:string){
 const settings=await readIntegrationSettings();
 const out=await ensureDir(path.join(context.workspace,"final","krita"));
 const fontFamily=settings.krita.options?.fontFamily||undefined;
 let pages:{kra:string;png:string}[]|undefined;
 let runner:string|undefined;
 for(const c of kritaRunnerCandidates(settings.krita.executablePath,settings.krita.options?.runner))if(await exists(c)){runner=c;break;}
 if(runner){
  const req=path.join(out,"krita-request.json");
  await writeJson(req,{layout:layoutPath,output:out,fontFamily});
  const useXvfb=process.platform==="linux"&&!process.env.DISPLAY&&await exists("/usr/bin/xvfb-run");
  const cmd=useXvfb?"/usr/bin/xvfb-run":runner;
  const args=[...(useXvfb?["-a",runner]:[]),"-s","kritarunner_pages","-f","main",req];
  await context.log("Building Krita pages headless with "+runner+(useXvfb?" (virtual display)":"")+".");
  const r=await runProcess(context,cmd,args,{label:"kritarunner",timeoutMs:30*60*1000,env:{PYTHONPATH:path.resolve(process.cwd(),"krita")}});
  const resultPath=path.join(out,"krita-result.json");
  if(!await exists(resultPath))throw new Error("kritarunner exited ("+r.code+") without a result. Output: "+tail(r.stdout+r.stderr));
  const res=await readJson<{ok:boolean;error?:string;pages?:{kra:string;png:string}[]}>(resultPath);
  if(!res.ok)throw new Error("Krita reported an error: "+res.error);
  pages=res.pages;
 }else{
  const bridge=await ensureDir(kritaBridgeDir(settings.krita.options));
  await context.log("kritarunner not found; asking the BlockTales Bridge plugin in the running Krita.");
  pages=(await waitForBridge(context,bridge,{id:context.job.id.slice(0,8)+"-pages",action:"pages",layout:layoutPath,output:out,fontFamily} as {id:string},10*60*1000)).pages;
 }
 if(!pages?.length)throw new Error("Krita built no pages.");
 await context.addOutputs("krita",pages.flatMap(p=>[p.kra,p.png]));
 await context.log("Krita wrote "+pages.length+" layered page(s) with editable balloons and lettering to "+out+".");
}

async function kritaCompose(context:DriverContext){
 const layoutPath=path.join(context.workspace,"comic","layout.json");
 if(await exists(layoutPath))return kritaPages(context,layoutPath);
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
