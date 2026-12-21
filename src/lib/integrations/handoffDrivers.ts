import fs from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import { runProcess, tail } from "./proc";
import type { DriverContext } from "../jobs/worker";
import { ComfyClient, pngSize } from "./comfyClient";
import { panelDenoise, panelPrompt, regionalPrompts, pickModel, skinColour, faceBoxes, faceWorkflow, facePrompt, redrawQuality, redrawWorkflow, workingSize, type ComicMode } from "./comfyPlan";
import { RedrawCache, cacheKey, fileHash } from "./redrawCache";
import { runBlender, script as blenderScript, type PanelEntry as JobPanel } from "./blenderDriver";

interface PanelEntry{index:number;lines:string|null;tone:string;flat:string;redraw?:string;blender?:{tone:string;lines:string|null};
 finish?:{ink:string;colour:string;flats:string;shadow:string;highlight:string;finished:string;raw:string;score?:number;notes?:string[];flatSeeds?:string;flatColours?:number[][]}}
async function panelLayers(context:DriverContext){
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("This step needs rendered panels: run a Blender panels.render step first.");
 return (await readJson<{panels:PanelEntry[]}>(manifest)).panels;
}

// ---------------------------------------------------------------- Clip Studio Paint
/** "Ctrl+Shift+F9" -> SendKeys "^+{F9}" (WScript.Shell). Returns null for an unusable shortcut. */
export function sendKeysFor(shortcut:string):string|null{
 const parts=shortcut.split("+").map(x=>x.trim()).filter(Boolean);
 if(!parts.length)return null;
 let mods="";let key="";
 for(const p of parts){
  const l=p.toLowerCase();
  if(l==="ctrl"||l==="control")mods+="^";else if(l==="shift")mods+="+";else if(l==="alt")mods+="%";
  else if(/^f([1-9]|1[0-9]|2[0-4])$/.test(l))key="{"+p.toUpperCase()+"}";
  else if(/^[a-z0-9]$/.test(l))key=l;
  else return null;
 }
 return key?mods+key:null;
}
/** PowerShell that waits for Clip Studio, then fires the Auto Action shortcut once per open page. */
export function clipAutoActionScript(keys:string,pages:number,waitSeconds=25){
 return ["$ws = New-Object -ComObject WScript.Shell",`Start-Sleep -Seconds ${waitSeconds}`,
  `for ($i = 0; $i -lt ${pages}; $i++) {`,
  "  if (-not $ws.AppActivate('CLIP STUDIO PAINT')) { Write-Output 'CLIP_NOT_FOUND'; exit 2 }",
  "  Start-Sleep -Milliseconds 800",`  $ws.SendKeys('${keys.replace(/'/g,"''")}')`,"  Start-Sleep -Seconds 6",
  "  $ws.SendKeys('^{TAB}')","  Start-Sleep -Milliseconds 800","}","Write-Output 'CLIP_ACTIONS_SENT'"].join("\r\n");
}
/**
 * Clip Studio Paint has no public scripting API. This step only prepares files:
 * a NEW folder per job (existing artwork is never touched), layered PNGs, a canvas
 * spec and an import guide. Launching the app is optional and opens it empty.
 */
async function clipHandoff(context:DriverContext){
 const settings=await readIntegrationSettings();
 const root=settings.clipStudioPaint.options?.handoffDir||path.join(dataRoot(),"handoff","clip-studio");
 // a rerun gets its own folder (-2, -3 …): earlier handoffs, maybe already edited in Clip Studio, stay as they are
 let target=path.join(root,"blocktales-"+context.job.id.slice(0,8));
 for(let n=2;await exists(target);n++)target=path.join(root,"blocktales-"+context.job.id.slice(0,8)+"-"+n);
 await ensureDir(target);
 const panels=await panelLayers(context);
 const vertical=context.job.plan.mode==="manhwa";
 const files:string[]=[];
 for(const p of panels){
  const dir=await ensureDir(path.join(target,"panel-"+String(p.index).padStart(2,"0")));
  const tone=p.blender?.tone||p.tone,lines=p.blender?.lines??p.lines;
  const f=p.finish;
  const layers:[string,string|null|undefined][]=f?[["1-tone",tone],["2-lines",lines],["3-redraw",f.raw],["4-flats",f.flats],["5-shadow-multiply",f.shadow],["6-highlight-screen",f.highlight],["7-colour",f.colour],["8-ink",f.ink]]
   :[["1-tone",tone],["2-lines",lines],["3-redraw",p.redraw]];
  for(const [layer,src] of layers){if(!src||!await exists(src))continue;const dst=path.join(dir,layer+".png");await fs.copyFile(src,dst);files.push(dst);}
 }
 // composed pages (pages.compose): one layered PSD per page opens directly in Clip Studio Paint
 const comic=path.join(context.workspace,"comic");const psds:string[]=[];
 if(await exists(comic))for(const f of (await fs.readdir(comic)).sort())if(f.endsWith(".psd")){
  const dst=path.join(await ensureDir(path.join(target,"pages-psd")),f);await fs.copyFile(path.join(comic,f),dst);files.push(dst);psds.push(dst);}
 // each page's line art as vectors (SVG): the same strokes as the Lines layer, editable as paths
 if(await exists(comic))for(const d of (await fs.readdir(comic)).sort()){const svg=path.join(comic,d,"lines.svg");
  if(/^page-\d+$/.test(d)&&await exists(svg)){const dst=path.join(await ensureDir(path.join(target,"pages-psd")),d+"-lines.svg");await fs.copyFile(svg,dst);files.push(dst);}}
 // each page's perspective guides from the Blender cameras (Clip Studio's perspective ruler is not scriptable)
 if(await exists(comic))for(const d of (await fs.readdir(comic)).sort()){const svg=path.join(comic,d,"perspective.svg");
  if(/^page-\d+$/.test(d)&&await exists(svg)){const dst=path.join(await ensureDir(path.join(target,"pages-psd")),d+"-perspective.svg");await fs.copyFile(svg,dst);files.push(dst);}}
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
   "3. Perspective: `pages-psd/page-NN-perspective.svg` has each panel's perspective lines from its Blender camera (x red, y green, verticals blue). Import it as a guide layer, or use its lines to place Clip Studio's Perspective Ruler (Layer → Ruler/Frame → Create Perspective Ruler) on the same vanishing points.",
   "4. Ink and tone on NEW layers above the rendered ones.",""]:[]),
  "## Automatic finishing with an Auto Action (set up once)",
  "Clip Studio has no scripting API, but it can replay an Auto Action. Record one once and BlockTales will fire it on every page it opens:",
  "1. Open one page PSD. Auto Actions palette → new set `BlockTales`, new action `Finish`, press Record.",
  "2. Do your finishing steps on the page (for example: select the Lines layer, Edit → Convert brightness to opacity, set the layer colour; add a Correction layer → Tone curve; any filters you like). Stop recording.",
  "3. File → Shortcut settings → Auto actions → give `Finish` a shortcut, e.g. Ctrl+Shift+F9.",
  "4. In BlockTales, Studios & integrations → Clip Studio Paint: set Open pages = yes and Auto Action shortcut = Ctrl+Shift+F9.",
  "Next jobs open the pages in Clip Studio and press the shortcut once per page. Save each page yourself (.clip) after checking it.","",
  "## Per panel (folder panel-NN)","With AI redraw on, `3-redraw.png` is the redrawn panel; `1-tone.png` and `2-lines.png` are Blender's originals for reference or to paint details back.",
  "With finishing on, the redraw is also split as an artist colours: `4-flats.png` (one colour per area; use it as the fill reference layer), `5-shadow-multiply.png` (set the layer to Multiply), `6-highlight-screen.png` (Screen), `7-colour.png` (the cleaned colour the pages use) and `8-ink.png` (the line art: black on transparent; set its Expression colour to Gray or turn it into a vector layer with Layer → Convert layer). Stack them in that order with 8-ink on top.","1. File → Import → Image… → `1-tone.png`. Set the layer's Expression colour to Gray; use it as the tone base.",
  "2. File → Import → Image… → `2-lines.png` (transparent). Keep it above the tone layer; set blending to Multiply.",
  "3. Group the two layers, then position and scale the group inside your panel border (Frame Border tools).",
  "4. Ink over the line layer on a NEW layer; never paint on the imported layers so they can be re-rendered.","",
  "## Pages","`pages/` contains assembled layout previews. Use them as a reference layer only.",""].join("\n");
 await fs.writeFile(path.join(target,"IMPORT_GUIDE.md"),guide,"utf8");
 await context.addOutputs("handoff",[target]);
 await context.log("Clip Studio handoff prepared: "+target+" ("+files.length+" files"+(psds.length?", "+psds.length+" layered PSD page(s)":"")+").");
 const opts=settings.clipStudioPaint.options||{};
 if(context.step.params?.launch===true||opts.openPages==="yes"){
  const exe=settings.clipStudioPaint.executablePath;
  if(!exe||!await exists(exe)){await context.log("Clip Studio Paint launch skipped: executable path not configured or not found.","warn");return;}
  // UNTESTED on a real Clip Studio Paint: it is Windows/macOS only. Paths given on the command
  // line are opened as documents, the same way a double-click on a .psd does.
  const child=spawn(exe,psds,{detached:true,stdio:"ignore",windowsHide:false});child.unref();
  await context.log(psds.length?"Opened "+psds.length+" finished page(s) in Clip Studio Paint.":"Launched Clip Studio Paint (no PSD pages in this job). Follow IMPORT_GUIDE.md.");
  const keys=opts.autoActionShortcut?sendKeysFor(opts.autoActionShortcut):null;
  if(opts.autoActionShortcut&&!keys)await context.log("Auto Action shortcut \""+opts.autoActionShortcut+"\" not understood (use e.g. Ctrl+Shift+F9).","warn");
  if(keys&&psds.length){
   if(process.platform!=="win32"){await context.log("Auto Action skipped: sending the shortcut needs Windows.","warn");return;}
   const ps1=path.join(target,"run-auto-action.ps1");
   await fs.writeFile(ps1,clipAutoActionScript(keys,psds.length),"utf8");
   const r=await runProcess(context,"powershell.exe",["-NoProfile","-ExecutionPolicy","Bypass","-File",ps1],{label:"clip-auto-action",timeoutMs:10*60*1000});
   if(/CLIP_ACTIONS_SENT/.test(r.stdout))await context.log("Ran your Clip Studio Auto Action ("+opts.autoActionShortcut+") on "+psds.length+" page(s). Check them in Clip Studio and save.");
   else await context.log("Clip Studio Auto Action not sent: "+tail(r.stdout+r.stderr),"warn");
  }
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
  const steps=(res.pages||[]).flatMap(p=>(p as {finish?:string[]}).finish||[]);
  if(steps.length)await context.log("Krita finishing pass: "+[...new Set(steps)].join("; ")+".");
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
/** Pick the cover frame: the middle of the first close-up of the first clip (else its middle frame). */
export function coverFrame(shots:{from:number;to:number;shot:string;text?:string}[],frames:number){
 const close=shots.find(s=>s.shot==="close");
 const frame=close?Math.round((close.from+close.to)/2):Math.max(1,Math.round(frames/2));
 return {frame,title:(shots.find(s=>s.text)?.text)||""};
}
async function runKrita(context:DriverContext,script:string,request:string,label:string){
 const settings=await readIntegrationSettings();
 let runner:string|undefined;
 for(const c of kritaRunnerCandidates(settings.krita.executablePath,settings.krita.options?.runner))if(await exists(c)){runner=c;break;}
 if(!runner)throw new Error("kritarunner was not found next to Krita (set Krita's runner path in Studios & integrations).");
 const useXvfb=process.platform==="linux"&&!process.env.DISPLAY&&await exists("/usr/bin/xvfb-run");
 const cmd=useXvfb?"/usr/bin/xvfb-run":runner;
 const args=[...(useXvfb?["-a",runner]:[]),"-s",script,"-f","main",request];
 await context.log(label+" with "+runner+(useXvfb?" (virtual display)":"")+".");
 return runProcess(context,cmd,args,{label:"kritarunner",timeoutMs:15*60*1000,env:{PYTHONPATH:path.resolve(process.cwd(),"krita")}});
}
/** Roblox: a finished cover / thumbnail made in Krita from a frame of the animation. */
async function kritaCover(context:DriverContext){
 const clipsPath=path.join(context.workspace,"animation","clips.json");
 if(!await exists(clipsPath))throw new Error("This step needs a rendered animation: run animation.render first.");
 const clips=await readJson<{framesDir:string;frames:number}[]>(clipsPath);
 if(!clips.length)throw new Error("No animation clips were rendered in this job.");
 const reportPath=path.join(path.dirname(clips[0].framesDir),"anim-report.json");
 const shots=await exists(reportPath)?(await readJson<{shots?:{from:number;to:number;shot:string;text?:string}[]}>(reportPath)).shots||[]:[];
 const pick=coverFrame(shots,clips[0].frames);
 const frame=path.join(clips[0].framesDir,"frame_"+String(pick.frame).padStart(4,"0")+".png");
 if(!await exists(frame))throw new Error("Cover frame not found: "+frame);
 const p=context.step.params||{};
 const title=typeof p.title==="string"&&p.title.trim()?p.title.trim():pick.title;
 const out=await ensureDir(path.join(context.workspace,"final","krita"));
 const req=path.join(out,"krita-cover-request.json");
 const vertical=p.aspect!=="wide";
 await writeJson(req,{frame,title,output:out,width:vertical?1080:1920,height:vertical?1920:1080});
 const r=await runKrita(context,"kritarunner_cover",req,"Making the cover in Krita");
 const resultPath=path.join(out,"krita-cover-result.json");
 if(!await exists(resultPath))throw new Error("kritarunner exited ("+r.code+") without a result. Output: "+tail(r.stdout+r.stderr));
 const res=await readJson<{ok:boolean;error?:string;cover?:{kra:string;png:string;layers:string[]}}>(resultPath);
 if(!res.ok||!res.cover)throw new Error("Krita reported an error: "+res.error);
 await context.addOutputs("krita",[res.cover.png,res.cover.kra]);
 await context.log("Krita cover: frame "+pick.frame+", title \""+title+"\", layers "+res.cover.layers.join(", ")+".");
}
/** Line-art ControlNets that fit the checkpoint family (SDXL vs SD 1.5), best first. */
export function compatibleControlNets(controlnets:string[],checkpoint:string){
 const xl=/xl|illustrious|pony/i.test(checkpoint);
 return controlnets.filter(c=>xl?/xl|union/i.test(c):!/xl|union_sdxl|flux/i.test(c));
}
/**
 * Manga/manhwa: redraw every panel with the AI engine of Krita (the local ComfyUI server of the
 * Krita AI Diffusion plugin): img2img from Blender's render, guided by Blender's Line Art through a
 * line-art ControlNet. Each panel also gets a layered .kra (Blender render, Blender lines, Redraw).
 * pages.compose then lays out the redrawn art, so Krita's pages and the Clip Studio PSD carry it.
 * UNTESTED against a real ComfyUI with models (tested with a fake server).
 */
async function kritaRedraw(context:DriverContext){
 const settings=await readIntegrationSettings();const o=settings.krita.options||{};
 const p=context.step.params||{};
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("krita.redraw needs rendered panels: run scene.render (manga/manhwa mode) first.");
 const doc=await readJson<{panels:JobPanel[]}>(manifest);
 if(!doc.panels.length)throw new Error("krita.redraw: the job has no panels.");
 const mode:ComicMode=p.layout==="manhwa"||(!p.layout&&context.job.plan.mode==="manhwa")?"manhwa":"manga";
 const client=new ComfyClient(String(p.comfyUrl||o.comfyUrl||"http://127.0.0.1:8188"));
 // an unattended (overnight) run should survive the AI server starting late or restarting: wait for it
 for(let attempt=1;;attempt++){
  try{await client.ping();break;}
  catch(e){
   if(attempt>=7||await context.isCancelled())throw e;
   await context.log("Krita's AI server is not answering yet (attempt "+attempt+" of 7); trying again in 30 s.","warn");
   await new Promise(r=>setTimeout(r,30000));
  }
 }
 const checkpoint=pickModel(await client.options("CheckpointLoaderSimple","ckpt_name"),String(p.checkpoint||o.redrawCheckpoint||"")||undefined,
  ["anime","manhwa","manga","webtoon","anything","counterfeit","meina","illustrious","dreamshaper"]);
 if(!checkpoint)throw new Error("ComfyUI has no checkpoint installed. In Krita: AI Image Generation docker → Configure → Styles, or put a .safetensors model in ComfyUI/models/checkpoints.");
 const controlnet=pickModel(compatibleControlNets(await client.options("ControlNetLoader","control_net_name"),checkpoint),
  String(o.redrawControlNet||"")||undefined,["lineart","line_art","scribble","canny"]);
 if(!controlnet)await context.log("No line-art ControlNet installed for "+checkpoint+": panels are redrawn from the render only, without following Blender's lines.","warn");
 // a separate SD 1.5 VAE (ComfyUI models/vae) decodes cleaner than many checkpoints' own: without it,
 // white shirts and hands come back with lime-green blotches
 const vae=o.redrawVae==="none"?null:pickModel(await client.options("VAELoader","vae_name").catch(()=>[] as string[]),String(o.redrawVae||"")||undefined,["ft-mse","ft_mse","vae-ft","mse","anime","kl-f8"]);
 if(!vae)await context.log("No separate VAE in ComfyUI's models/vae: using the checkpoint's own. For cleaner colour put vae-ft-mse-840000-ema-pruned.safetensors there.","warn");
 const q=redrawQuality(context.job.plan.quality);
 const denoise=Math.min(0.9,Math.max(0.2,Number(p.strength||o.redrawStrength)||(mode==="manga"?0.62:0.58)));
 const cast:Record<string,string>={};const skinTone:Record<string,string>={};const hairLook:Record<string,string>={};
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as {name?:string;tags?:string;skin?:string;hairLook?:string|null}[]){
  if(c.name&&c.hairLook)hairLook[c.name]=c.hairLook;
  if(c.name&&c.tags)cast[c.name]=c.tags;
  if(c.name)skinTone[c.name]=c.skin||"medium";
 }
 const keepLines=o.redrawKeepLines==="yes";
 await context.log("Redrawing "+doc.panels.length+" panel(s) in Krita's AI engine ("+client.base+"): "+checkpoint+(controlnet?" + "+controlnet:"")+(vae?" + "+vae:"")+", strength "+denoise+" (wide shots "+panelDenoise(denoise,"wide")+"), "+q.steps+" steps at "+q.longSide+" px.");
 const dir=await ensureDir(path.join(context.workspace,"panels","redraw"));
 const stacks:{index:number;render:string;lines:string|null;linesFull?:string|null;redraw:string;kra:string;finish?:NonNullable<PanelEntry["finish"]>}[]=[];
 const kraDir=await ensureDir(path.join(context.workspace,"final","krita","panels"));
 // how closely the redraw follows the 3D line art: high, so walls, arches and furniture stay where the set
 // has them and the finishing pass can ink the set's clean lines on top
 const LINE_STRENGTH=0.95;
 const cache=o.redrawCache==="off"?null:new RedrawCache(path.join(dataRoot(),"cache","redraw"));
 let reused=0;
 for(const [k,panel] of doc.panels.entries()){
  if(await context.isCancelled())throw new Error("Cancelled.");
  const base=panel.blender||{tone:panel.tone,lines:panel.lines};
  const colour=mode==="manga"?(panel.render||panel.flat||base.tone):base.tone;
  const size=await pngSize(colour);const ws=workingSize(size.width,size.height,q.longSide);
  const tag="bt-"+context.job.id.slice(0,8)+"-"+String(panel.index).padStart(2,"0");
  const dest=path.join(dir,"panel-"+String(panel.index).padStart(2,"0")+".png");
  // the AI follows the full line art (set included), so backgrounds are drawn on the 3D set's clean
  // structure instead of invented freely (and the finishing pass can ink them with the same lines)
  const guidePath=panel.linesFull&&await exists(panel.linesFull)?panel.linesFull:base.lines;
  const guide=controlnet&&guidePath&&await exists(guidePath)?guidePath:null;
  // two or more characters: each one's tags only inside their own mask (no hair colour swaps)
  const regional=o.redrawRegional==="off"?null:regionalPrompts(mode,panel,cast,String(o.redrawPrompt||""));
  let regionPlan=regional?regional.regions:[];
  for(const reg of regionPlan)if(!await exists(reg.mask)){regionPlan=[];break;}
  const prompt=regionPlan.length?regional!.base:panelPrompt(mode,panel,cast,String(o.redrawPrompt||""));
  const denoiseHere=panelDenoise(denoise,panel.shot);
  // small faces (wide and medium shots) are redrawn close up and pasted back
  const faces=o.redrawFaces==="off"?[]:faceBoxes(panel,size.width,size.height);
  const facePlan=[];
  for(const f of faces){
   const m=(panel.masks||[]).find(x=>x.name===f.name);
   facePlan.push({...f,positive:facePrompt(mode,cast[f.name]||"",panel.mood,panel.shot),maskFile:m&&await exists(m.file)?m.file:null});
  }
  // everything the redraw depends on: same inputs, same picture
  const key=cacheKey({mode,checkpoint,controlnet,vae,colour:await fileHash(colour),guide:await fileHash(guide),
   regions:await Promise.all(regionPlan.map(async r=>({mask:await fileHash(r.mask),positive:r.positive}))),prompt,ws,size,
   seed:1000+panel.index,steps:q.steps,cfg:6.5,denoise:denoiseHere,lineStrength:LINE_STRENGTH,
   faces:await Promise.all(facePlan.map(async f=>({...f,maskFile:await fileHash(f.maskFile)}))),faceDenoise:0.5,faceSeed:2000+panel.index});
  const started=Date.now();
  if(cache&&await cache.get(key,dest)){
   reused++;
   await context.log("Panel "+(k+1)+"/"+doc.panels.length+": unchanged since an earlier redraw, reused at once.");
  }else{
   const colourName=await client.upload(colour,tag+"-colour.png");
   const linesName=guide?await client.upload(guide,tag+"-lines.png"):null;
   const regions:{mask:string;positive:string}[]=[];
   for(const [r,reg] of regionPlan.entries())regions.push({mask:await client.upload(reg.mask,tag+"-mask-"+(r+1)+".png"),positive:reg.positive});
   if(regions.length)await context.log("Panel "+(k+1)+": regional prompts for "+regionPlan.map(r=>r.name).join(" and ")+".");
   const wf=redrawWorkflow({checkpoint,controlnet,colourImage:colourName,linesImage:linesName,positive:prompt.positive,negative:prompt.negative,regions,
    width:ws.width,height:ws.height,outWidth:size.width,outHeight:size.height,seed:1000+panel.index,steps:q.steps,cfg:6.5,denoise:denoiseHere,
    lineStrength:LINE_STRENGTH,prefix:tag,vae});
   const id=await client.queue(wf);
   const images=await client.wait(id,{timeoutMs:45*60*1000,isCancelled:()=>context.isCancelled()});
   await client.download(images[images.length-1],dest);
   if(facePlan.length){
    const fStart=Date.now();
    const img=await client.upload(dest,tag+"-first.png");
    const list=[];
    for(const f of facePlan){
     const {maskFile,...box}=f;
     list.push({...box,mask:maskFile?await client.upload(maskFile,tag+"-fmask-"+f.name.replace(/\W/g,"")+".png"):null});
    }
    const fw=faceWorkflow({checkpoint,controlnet,image:img,linesImage:linesName,faces:list,negative:prompt.negative,seed:2000+panel.index,
     steps:q.steps,cfg:6.5,denoise:0.5,prefix:tag+"-face",vae});
    const fid=await client.queue(fw);
    const fimgs=await client.wait(fid,{timeoutMs:45*60*1000,isCancelled:()=>context.isCancelled()});
    await client.download(fimgs[fimgs.length-1],dest);
    await context.log("Panel "+(k+1)+": "+facePlan.length+" small face(s) ("+facePlan.map(f=>f.name).join(", ")+") redrawn close up in "+Math.round((Date.now()-fStart)/1000)+" s.");
   }
   if(cache)await cache.put(key,dest);
   await context.log("Panel "+(k+1)+"/"+doc.panels.length+" redrawn in "+Math.round((Date.now()-started)/1000)+" s.");
  }
  doc.panels[k]={...panel,blender:base,redraw:dest,redrawKeepLines:keepLines};
  stacks.push({index:panel.index,render:base.tone,lines:base.lines,linesFull:panel.linesFull??null,redraw:dest,kra:path.join(kraDir,"panel-"+String(panel.index).padStart(2,"0")+".kra")});
 }
 if(reused)await context.log(reused+" of "+doc.panels.length+" panel(s) were unchanged and reused from earlier redraws.");
 // finishing: split each redraw as an artist colours it (ink, clean colour, flats, shadow, highlight);
 // the pages then use the clean colour with the ink on its own Lines layer
 const finishOn=String(o.redrawFinish||"on")!=="off";
 const finished=new Map<number,NonNullable<PanelEntry["finish"]>>();
 if(finishOn){
  const finDir=await ensureDir(path.join(context.workspace,"panels","finish"));
  const freq=path.join(finDir,"finish-request.json");
  await writeJson(freq,{lineWeight:Number(o.redrawLineWeight)||0.85,saturation:1.12,panels:doc.panels.filter(x=>x.redraw).map(x=>({index:x.index,redraw:x.redraw,
   lines:x.blender?.lines??null,out:path.join(finDir,"panel-"+String(x.index).padStart(2,"0")),
   // the characters' mask (cleaner background ink, bold outline) and each one's skin in their tone
   cast:x.mask??null,tone:x.blender?.tone??null,albedo:x.albedo??null,linesFull:x.linesFull??null,hairLines:x.hairLines??null,muscleLines:x.muscleLines??null,shot:x.shot??null,skins:(x.masks||[]).filter(m=>m.skin).map(m=>{const hd=(x.heads||[]).find(h=>h.name===m.name&&h.visible!==false);
    return {file:m.skin,mask:m.file,hair:m.hair??null,tone:skinColour(skinTone[m.name]),name:m.name,look:hairLook[m.name]??null,
     // the head's centre and mouth (panel shares, x right and y down) place the crown and size for drawn hair
     ...(hd&&typeof hd.mouthX==="number"&&typeof hd.mouthY==="number"?{head:[hd.x,hd.y],mouth:[hd.mouthX,hd.mouthY]}:{})};})}))});
  try{
   await runBlender(context,["--python",blenderScript("finish_panels.py"),"--",freq],"line and colour finishing",30*60*1000);
   const fr=await readJson<{ok:boolean;error?:string;panels?:{index:number;ink:string;colour:string;flats:string;shadow:string;highlight:string;finished:string;inkCoverage:number;flatSeeds?:string;flatColours?:number[][];skinCoverage?:number;score?:number;notes?:string[];tone?:{applied:boolean}}[]}>(path.join(finDir,"finish-result.json"));
   if(!fr.ok)throw new Error(fr.error||"no result");
   for(const f of fr.panels||[]){
    const k=doc.panels.findIndex(x=>x.index===f.index);if(k<0)continue;
    const raw=String(doc.panels[k].redraw);
    finished.set(f.index,{ink:f.ink,colour:f.colour,flats:f.flats,shadow:f.shadow,highlight:f.highlight,finished:f.finished,raw,
     ...(f.flatSeeds&&f.flatColours?.length?{flatSeeds:f.flatSeeds,flatColours:f.flatColours}:{}),
     ...(typeof f.score==="number"?{score:f.score,notes:f.notes||[]}:{})});
    doc.panels[k]={...doc.panels[k],redraw:f.colour,lines:f.ink,redrawKeepLines:true,finish:finished.get(f.index)} as typeof doc.panels[number];
   }
   await context.log("Finishing: clean ink and colour for "+finished.size+" panel(s) (ink coverage "+(fr.panels||[]).map(f=>Math.round(f.inkCoverage*1000)/10+"%").join(", ")+")"+((fr.panels||[]).some(f=>f.skinCoverage)?", skin cel-shaded in each character's tone":"")+"; flats, shadow and highlight kept as separate layers.");
   // the critic: every panel scored against the target references (0-100), with what an editor would flag
   const scored=(fr.panels||[]).filter(f=>typeof f.score==="number");
   if(scored.length){
    const toned=scored.filter(f=>f.tone?.applied).length;
    await context.log("Critic: panel scores "+scored.map(f=>f.index+": "+f.score).join(", ")+(toned?" ("+toned+" washed-out panel(s) brought to the references' value range)":"")+".");
    for(const f of scored)if((f.score??100)<CRITIC_FLAG&&f.notes?.length)await context.log("Critic, panel "+f.index+" ("+f.score+"): "+f.notes.join("; ")+".","warn");
   }
  }catch(e){await context.log("Finishing skipped, pages use the raw redraw: "+(e instanceof Error?e.message:String(e)),"warn");}
 }
 await writeJson(manifest,doc);
 await context.addOutputs("redraw",stacks.map(s=>finished.get(s.index)?.finished||s.redraw));
 for(const s of stacks){const f=finished.get(s.index);if(f)Object.assign(s,{finish:f});}
 // one layered .kra per panel (Blender render, Blender lines, Redraw) for touch-ups in Krita
 const req=path.join(kraDir,"krita-redraw-request.json");
 await writeJson(req,{panels:stacks});
 try{
  const r=await runKrita(context,"kritarunner_redraw",req,"Layering the redrawn panels in Krita");
  const resPath=path.join(kraDir,"krita-redraw-result.json");
  const res=await exists(resPath)?await readJson<{ok:boolean;error?:string}>(resPath):{ok:false,error:"no result ("+r.code+"): "+tail(r.stdout+r.stderr)};
  if(res.ok)await context.addOutputs("krita",stacks.map(s=>s.kra));
  else await context.log("Krita panel files not written: "+res.error,"warn");
 }catch(e){await context.log("Krita panel files not written: "+(e instanceof Error?e.message:String(e)),"warn");}
 await context.log("Redrew "+stacks.length+" panel(s); pages.compose will use them"+(keepLines?" with Blender's lines on top":"")+".");
}
// below this the critic flags a panel for the artist (the target references score 78-100 against each other)
const CRITIC_FLAG=75;
registerIntegrationDriver("krita",{async execute(context){
 if(context.step.action==="krita.redraw")return kritaRedraw(context);
 if(context.step.action==="krita.compose")return kritaCompose(context);
 if(context.step.action==="krita.cover")return kritaCover(context);
 throw new Error("Krita step has no supported action. Supported: krita.redraw, krita.compose, krita.cover.");
}});
