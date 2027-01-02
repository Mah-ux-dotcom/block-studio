import fs from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import { runProcess, tail } from "./proc";
import type { DriverContext } from "../jobs/worker";
import { ComfyClient, pngSize } from "./comfyClient";
import { characterWorkflow, figureCrop, figurePrompt, lineartPrompt, panelPrompt, pickModel, redrawQuality, redrawWorkflow, workingSize, type ComicMode, type FigurePass } from "./comfyPlan";
import { runBlender, script, type PanelEntry as JobPanel } from "./blenderDriver";

interface PanelEntry{index:number;mannequin?:string;lines:string|null;tone:string;flat:string;redraw?:string;characters?:string;blender?:{tone:string;lines:string|null}}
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
 const target=path.join(root,"blocktales-"+context.job.id.slice(0,8));
 if(await exists(target))throw new Error("Handoff folder already exists and will not be overwritten: "+target);
 await ensureDir(target);
 const panels=await panelLayers(context);
 const vertical=context.job.plan.mode==="manhwa";
 const files:string[]=[];
 for(const p of panels){
  const dir=await ensureDir(path.join(target,"panel-"+String(p.index).padStart(2,"0")));
  const tone=p.blender?.tone||p.tone,lines=p.blender?.lines??p.lines;
  for(const [layer,src] of [["1-tone",tone],["2-lines",lines],["3-redraw",p.redraw],["3-characters",p.characters],["4-mannequin",p.mannequin]] as const){if(!src||!await exists(src))continue;const dst=path.join(dir,layer+".png");await fs.copyFile(src,dst);files.push(dst);}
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
   ...(panels.some(p=>p.mannequin)?["   **Drawing your characters:** the figures are on the layer `Mannequins (hide when done)`. Lower its opacity, draw on `Draw characters here` just above it, then hide the mannequins. The background and its lines are finished behind them. The blue lines on each head mark the middle of the face and the eyes. To change a pose, open `scene.blend` of the job in Blender and turn the bones in Pose Mode."]:[]),
   "2. Convert to a Clip Studio file (File → Save As → .clip). Re-letter with the Text tool on a new layer if you want editable text (the Lettering layer is raster; the Krita file has editable text).",
   "3. Ink and tone on NEW layers above the rendered ones.",""]:[]),
  "## Automatic finishing with an Auto Action (set up once)",
  "Clip Studio has no scripting API, but it can replay an Auto Action. Record one once and BlockTales will fire it on every page it opens:",
  "1. Open one page PSD. Auto Actions palette → new set `BlockTales`, new action `Finish`, press Record.",
  "2. Do your finishing steps on the page (for example: select the Lines layer, Edit → Convert brightness to opacity, set the layer colour; add a Correction layer → Tone curve; any filters you like). Stop recording.",
  "3. File → Shortcut settings → Auto actions → give `Finish` a shortcut, e.g. Ctrl+Shift+F9.",
  "4. In BlockTales, Studios & integrations → Clip Studio Paint: set Open pages = yes and Auto Action shortcut = Ctrl+Shift+F9.",
  "Next jobs open the pages in Clip Studio and press the shortcut once per page. Save each page yourself (.clip) after checking it.","",
  "## Per panel (folder panel-NN)","With AI redraw on and mannequins, `3-characters.png` holds the characters Krita's AI engine drew (transparent around them; the pages already use it), and `4-mannequin.png` the posed stand-ins they were drawn from. With finished 3D characters, `3-redraw.png` is the redrawn panel (the pages already use it); `1-tone.png` and `2-lines.png` are Blender's originals for reference or to paint details back.","1. File → Import → Image… → `1-tone.png`. Set the layer's Expression colour to Gray; use it as the tone base.",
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
/**
 * Manga/manhwa with mannequins: Krita's AI engine draws each character where its mannequin stands.
 * Per figure: the panel around it is enlarged to the model's size, the mannequin's area (grown for hair
 * and clothes) is painted anew from the character's looks, following the mannequin's pose (OpenPose
 * ControlNet), and blended back with a soft edge. The set from Blender stays as it is; the characters
 * come out on a transparent layer of their own ("Characters (AI)" in the pages, Krita and Clip Studio).
 */
async function drawCharacters(context:DriverContext,doc:{panels:JobPanel[]},manifest:string,client:ComfyClient,checkpoint:string,mode:ComicMode){
 const settings=await readIntegrationSettings();const o=settings.krita.options||{};
 const p=context.step.params||{};
 const all=await client.options("ControlNetLoader","control_net_name");
 const poses=compatibleControlNets(all,checkpoint).filter(c=>/openpose|pose/i.test(c));
 const pose=poses.length?pickModel(poses,undefined,["openpose"]):null;
 if(!pose)await context.log("No OpenPose ControlNet installed for "+checkpoint+": the characters are drawn in the mannequins' outline only, without their pose. In Krita AI Diffusion's installer, tick the Pose control model.","warn");
 const q=redrawQuality(context.job.plan.quality);
 const denoise=Math.min(1,Math.max(0.6,Number(p.figureStrength)||1));
 const tags:Record<string,string>={};
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as {name?:string;tags?:string;figureTags?:string}[])if(c.name)tags[c.name]=c.figureTags||c.tags||"";
 const extra=String(o.redrawPrompt||"");
 const figuresAll=doc.panels.reduce((n,x)=>n+(x.figures||[]).filter(f=>f.box&&f.coverage>=0.002).length,0);
 await context.log("Drawing "+figuresAll+" character figure(s) in "+doc.panels.length+" panel(s) with Krita's AI engine ("+client.base+"): "+checkpoint+(pose?" + "+pose:"")+", "+q.steps+" steps at "+q.longSide+" px per figure.");
 const dir=await ensureDir(path.join(context.workspace,"panels","characters"));
 const kraDir=await ensureDir(path.join(context.workspace,"final","krita","panels"));
 const stacks:{index:number;render:string;lines:string|null;mannequin?:string;characters:string;kra:string}[]=[];
 for(const [k,panel] of doc.panels.entries()){
  if(await context.isCancelled())throw new Error("Cancelled.");
  const figs=(panel.figures||[]).filter(f=>f.box&&f.coverage>=0.002);
  if(!figs.length){await context.log("Panel "+(k+1)+": no figure in view; kept as it is.");continue;}
  // the set the characters are drawn into: manhwa its colour art, manga Blender's render (the model inks it)
  const bgFile=mode==="manga"?(panel.render||panel.tone):panel.tone;
  const size=await pngSize(bgFile);
  const tag="bt-"+context.job.id.slice(0,8)+"-"+String(panel.index).padStart(2,"0");
  const background=await client.upload(bgFile,tag+"-set.png");
  const grow=Math.round(size.height*({close:0.06,medium:0.045} as Record<string,number>)[panel.shot||""]||size.height*0.03);
  const passes:FigurePass[]=[];
  for(const [j,f] of figs.entries()){
   const crop=figureCrop(f.box as [number,number,number,number],size.width,size.height,grow);
   const work=workingSize(crop.width,crop.height,q.longSide);
   const pr=figurePrompt(mode,panel.shot,tags[f.name]||"",extra);
   passes.push({maskImage:await client.upload(f.mask,tag+"-figure-"+(j+1)+"-mask.png"),poseImage:await client.upload(f.pose,tag+"-figure-"+(j+1)+"-pose.png"),
    positive:pr.positive,negative:pr.negative,crop,work,grow,feather:Math.max(2,grow*0.35),seed:figureSeed(f.name)});
  }
  const wf=characterWorkflow({checkpoint,pose,background,width:size.width,height:size.height,steps:q.steps,cfg:7,denoise,poseStrength:1,figures:passes,prefix:tag});
  const started=Date.now();
  const id=await client.queue(wf);
  const images=await client.wait(id,{timeoutMs:60*60*1000,isCancelled:()=>context.isCancelled()});
  const panelImg=images.find(x=>x.filename.startsWith(tag+"-panel"));const charsImg=images.find(x=>x.filename.startsWith(tag+"-characters"));
  if(!panelImg||!charsImg)throw new Error("ComfyUI returned no picture for panel "+panel.index+".");
  const num=String(panel.index).padStart(2,"0");
  const panelDest=path.join(dir,"panel-"+num+".png"),charsDest=path.join(dir,"panel-"+num+"-characters.png");
  await client.download(panelImg,panelDest);await client.download(charsImg,charsDest);
  await context.log("Panel "+(k+1)+"/"+doc.panels.length+": drew "+figs.map(f=>f.name).join(" & ")+" in "+Math.round((Date.now()-started)/1000)+" s.");
  doc.panels[k]={...panel,characters:charsDest};
  stacks.push({index:panel.index,render:panel.tone,lines:panel.lines,mannequin:panel.mannequin,characters:charsDest,kra:path.join(kraDir,"panel-"+num+".kra")});
 }
 await writeJson(manifest,doc);
 await context.addOutputs("characters",stacks.map(s=>s.characters));
 const req=path.join(kraDir,"krita-redraw-request.json");
 await writeJson(req,{panels:stacks});
 try{
  const r=await runKrita(context,"kritarunner_redraw",req,"Layering the drawn characters in Krita");
  const resPath=path.join(kraDir,"krita-redraw-result.json");
  const res=await exists(resPath)?await readJson<{ok:boolean;error?:string}>(resPath):{ok:false,error:"no result ("+r.code+"): "+tail(r.stdout+r.stderr)};
  if(res.ok)await context.addOutputs("krita",stacks.map(s=>s.kra));
  else await context.log("Krita panel files not written: "+res.error,"warn");
 }catch(e){await context.log("Krita panel files not written: "+(e instanceof Error?e.message:String(e)),"warn");}
 await context.log("Drew the characters in "+stacks.length+" panel(s); pages.compose puts them on the layer Characters (AI).");
}
/** The same character gets the same seed in every panel, which keeps their drawing closer from panel to panel. */
export function figureSeed(name:string){let h=2166136261;for(const ch of name.toLowerCase())h=Math.imul(h^ch.charCodeAt(0),16777619)>>>0;return h%1000000007;}

/**
 * The AI redraw that gives line art, not colour. Per panel: the model redraws the finished panel at a low strength,
 * held to BlockStudio's own inks by the line-art ControlNet at full strength and told only what this panel shows
 * (its shot, the characters in it, the place and time), so it sharpens and details the drawing instead of inventing
 * a new one. The result is then inked (ink_extract.py): black line art on transparent and on white, for the artist
 * to colour. The pages use the line art on white.
 */
async function redrawLineart(context:DriverContext,doc:{panels:JobPanel[]},manifest:string,client:ComfyClient,checkpoint:string,mode:ComicMode){
 const settings=await readIntegrationSettings();const o=settings.krita.options||{};
 const p=context.step.params||{};
 const controlnet=pickModel(compatibleControlNets(await client.options("ControlNetLoader","control_net_name"),checkpoint),
  String(o.redrawControlNet||"")||undefined,["lineart_anime","lineart","line_art","scribble","canny"]);
 if(!controlnet)await context.log("No line-art ControlNet installed for "+checkpoint+": the redraw cannot be held to BlockStudio's lines, so it may drift from the panel. In Krita AI Diffusion's installer, tick the Line art control model.","warn");
 const q=redrawQuality(context.job.plan.quality);
 const long=Math.max(q.longSide,896);  // line art needs the detail
 const denoise=Math.min(0.6,Math.max(0.2,Number(p.strength||o.redrawStrength)||0.42));
 const cast:Record<string,string>={};
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as {name?:string;tags?:string}[])if(c.name&&c.tags)cast[c.name]=c.tags;
 await context.log("Redrawing "+doc.panels.length+" panel(s) as line art in Krita's AI engine ("+client.base+"): "+checkpoint+(controlnet?" + "+controlnet:"")+", strength "+denoise+", "+q.steps+" steps at "+long+" px; then inked.");
 const dir=await ensureDir(path.join(context.workspace,"panels","lineart"));
 for(const [k,panel] of doc.panels.entries()){
  if(await context.isCancelled())throw new Error("Cancelled.");
  const source=panel.shade&&await exists(panel.shade)?panel.shade:panel.flat||panel.tone;  // the soft render: the model draws form, not cel shapes
  const guide=panel.inks&&await exists(panel.inks)?panel.inks:panel.lines&&await exists(panel.lines)?panel.lines:null;
  const size=await pngSize(source);const ws=workingSize(size.width,size.height,long);
  const tag="bt-"+context.job.id.slice(0,8)+"-"+String(panel.index).padStart(2,"0")+"-ink";
  const prompt=lineartPrompt(mode,panel,cast,String(o.redrawPrompt||""));
  const wf=redrawWorkflow({checkpoint,controlnet,colourImage:await client.upload(source,tag+"-panel.png"),linesImage:controlnet&&guide?await client.upload(guide,tag+"-guide.png"):null,
   positive:prompt.positive,negative:prompt.negative,width:ws.width,height:ws.height,outWidth:size.width,outHeight:size.height,seed:1000+panel.index,
   steps:q.steps,cfg:7,denoise,lineStrength:controlnet&&guide?1.0:0,prefix:tag});
  const started=Date.now();
  const images=await client.wait(await client.queue(wf),{timeoutMs:45*60*1000,isCancelled:()=>context.isCancelled()});
  const num=String(panel.index).padStart(2,"0");
  const drawn=path.join(dir,"panel-"+num+"-drawn.png"),inks=path.join(dir,"panel-"+num+"-inks.png"),paper=path.join(dir,"panel-"+num+".png");
  await client.download(images[images.length-1],drawn);
  await runBlender(context,["--python",script("ink_extract.py"),"--",drawn,inks,paper],"line art",10*60*1000);
  await context.log("Panel "+(k+1)+"/"+doc.panels.length+": line art in "+Math.round((Date.now()-started)/1000)+" s.");
  doc.panels[k]={...panel,blender:{tone:panel.tone,lines:panel.lines},redraw:paper,inks};
 }
 await writeJson(manifest,doc);
 await context.addOutputs("lineart",doc.panels.map(x=>x.inks).filter((x):x is string=>!!x));
 await context.log("Line art for "+doc.panels.length+" panel(s): panels/lineart (panel-NN-inks.png on transparent, panel-NN.png on white); the pages use it.");
}

async function kritaRedraw(context:DriverContext){
 const settings=await readIntegrationSettings();const o=settings.krita.options||{};
 const p=context.step.params||{};
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("krita.redraw needs rendered panels: run scene.render (manga/manhwa mode) first.");
 const doc=await readJson<{panels:JobPanel[]}>(manifest);
 if(!doc.panels.length)throw new Error("krita.redraw: the job has no panels.");
 const mode:ComicMode=p.layout==="manhwa"||(!p.layout&&context.job.plan.mode==="manhwa")?"manhwa":"manga";
 const client=new ComfyClient(String(p.comfyUrl||o.comfyUrl||"http://127.0.0.1:8188"));
 await client.ping();
 const checkpoint=pickModel(await client.options("CheckpointLoaderSimple","ckpt_name"),String(p.checkpoint||o.redrawCheckpoint||"")||undefined,
  ["anime","manhwa","manga","webtoon","anything","counterfeit","meina","illustrious","dreamshaper"]);
 if(!checkpoint)throw new Error("ComfyUI has no checkpoint installed. In Krita: AI Image Generation docker → Configure → Styles, or put a .safetensors model in ComfyUI/models/checkpoints.");
 const lineart=String(p.output||o.redrawOutput||"lineart").toLowerCase()!=="colour";
 if(lineart)return redrawLineart(context,doc,manifest,client,checkpoint,mode);
 if(p.draw==="characters"||doc.panels.some(x=>x.figures?.length))return drawCharacters(context,doc,manifest,client,checkpoint,mode);
 const controlnet=pickModel(compatibleControlNets(await client.options("ControlNetLoader","control_net_name"),checkpoint),
  String(o.redrawControlNet||"")||undefined,["lineart","line_art","scribble","canny"]);
 if(!controlnet)await context.log("No line-art ControlNet installed for "+checkpoint+": panels are redrawn from the render only, without following Blender's lines.","warn");
 const q=redrawQuality(context.job.plan.quality);
 const denoise=Math.min(0.9,Math.max(0.2,Number(p.strength||o.redrawStrength)||(mode==="manga"?0.62:0.58)));
 const cast:Record<string,string>={};
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as {name?:string;tags?:string}[])if(c.name&&c.tags)cast[c.name]=c.tags;
 const keepLines=o.redrawKeepLines==="yes";
 await context.log("Redrawing "+doc.panels.length+" panel(s) in Krita's AI engine ("+client.base+"): "+checkpoint+(controlnet?" + "+controlnet:"")+", strength "+denoise+", "+q.steps+" steps at "+q.longSide+" px.");
 const dir=await ensureDir(path.join(context.workspace,"panels","redraw"));
 const stacks:{index:number;render:string;lines:string|null;redraw:string;kra:string}[]=[];
 const kraDir=await ensureDir(path.join(context.workspace,"final","krita","panels"));
 for(const [k,panel] of doc.panels.entries()){
  if(await context.isCancelled())throw new Error("Cancelled.");
  const base=panel.blender||{tone:panel.tone,lines:panel.lines};
  const colour=mode==="manga"?(panel.render||panel.flat||base.tone):base.tone;
  const size=await pngSize(colour);const ws=workingSize(size.width,size.height,q.longSide);
  const tag="bt-"+context.job.id.slice(0,8)+"-"+String(panel.index).padStart(2,"0");
  const colourName=await client.upload(colour,tag+"-colour.png");
  const linesName=controlnet&&base.lines&&await exists(base.lines)?await client.upload(base.lines,tag+"-lines.png"):null;
  const prompt=panelPrompt(mode,panel,cast,String(o.redrawPrompt||""));
  const wf=redrawWorkflow({checkpoint,controlnet,colourImage:colourName,linesImage:linesName,positive:prompt.positive,negative:prompt.negative,
   width:ws.width,height:ws.height,outWidth:size.width,outHeight:size.height,seed:1000+panel.index,steps:q.steps,cfg:6.5,denoise,
   lineStrength:0.85,prefix:tag});
  const started=Date.now();
  const id=await client.queue(wf);
  const images=await client.wait(id,{timeoutMs:45*60*1000,isCancelled:()=>context.isCancelled()});
  const dest=path.join(dir,"panel-"+String(panel.index).padStart(2,"0")+".png");
  await client.download(images[images.length-1],dest);
  await context.log("Panel "+(k+1)+"/"+doc.panels.length+" redrawn in "+Math.round((Date.now()-started)/1000)+" s.");
  doc.panels[k]={...panel,blender:base,redraw:dest,redrawKeepLines:keepLines};
  stacks.push({index:panel.index,render:base.tone,lines:base.lines,redraw:dest,kra:path.join(kraDir,"panel-"+String(panel.index).padStart(2,"0")+".kra")});
 }
 await writeJson(manifest,doc);
 await context.addOutputs("redraw",stacks.map(s=>s.redraw));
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
registerIntegrationDriver("krita",{async execute(context){
 if(context.step.action==="krita.redraw")return kritaRedraw(context);
 if(context.step.action==="krita.compose")return kritaCompose(context);
 if(context.step.action==="krita.cover")return kritaCover(context);
 throw new Error("Krita step has no supported action. Supported: krita.redraw, krita.compose, krita.cover.");
}});
