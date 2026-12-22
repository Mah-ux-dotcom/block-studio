import fs from "node:fs/promises";
import path from "node:path";
import { spawn } from "node:child_process";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import { runProcess, tail } from "./proc";
import type { DriverContext } from "../jobs/worker";
import { runBlender, script as blenderScript, type PanelEntry as JobPanel } from "./blenderDriver";

interface PanelEntry{index:number;lines:string|null;tone:string;flat:string;sketch?:string;shadowsCharacters?:string;linesCharacters?:string;linesBackground?:string;albedo?:string;mask?:string}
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
  // bottom to top, as an artist stacks them: the shading, the flat colours, the set's lines, the sketch
  // to draw the characters over, then the characters' 3D lines (hide them once drawn) and all lines
  const layers:[string,string|null|undefined][]=[["1-tone",p.tone],["2-flats",p.albedo],["3-lines-background",p.linesBackground],
   ["4-sketch",p.sketch],["5-shadows-characters",p.shadowsCharacters],["6-lines-characters",p.linesCharacters],["7-lines-all",p.lines],["8-mask-characters",p.mask]];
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
  "## Per panel (folder panel-NN)",
  "Each panel is a stack of layers made from the Blender scene, to draw on in Clip Studio:",
  "- `1-tone.png`: the shading (manhwa colour or manga tones). `2-flats.png`: one flat colour per material, a fill reference.",
  "- `3-lines-background.png`: the set's line art, ready to keep. `4-sketch.png`: blue pencil and each figure's construction (head circle, line of action, shoulders, hips, limbs) to draw the characters over.",
  "- `5-shadows-characters.png`: the characters' form as shadow shapes from the 3D body (chest, shoulders, ribcage, back, arms): the shadow side in mid grey, the turning form in light grey. Keep, recolour or redraw them as your shadows.",
  "- `6-lines-characters.png`: the characters' 3D lines, a guide to hide once you have inked. `7-lines-all.png`: every line together. `8-mask-characters.png`: the characters' area for selections.",
  "1. File → Import → Image… for each layer, in order (1 at the bottom). Set the sketch layer to a low opacity and the line layers to Multiply.",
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
registerIntegrationDriver("krita",{async execute(context){
 if(context.step.action==="krita.compose")return kritaCompose(context);
 if(context.step.action==="krita.cover")return kritaCover(context);
 throw new Error("Krita step has no supported action. Supported: krita.compose, krita.cover.");
}});
