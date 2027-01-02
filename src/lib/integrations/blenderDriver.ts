import fs from "node:fs/promises";
import path from "node:path";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { runProcess, tail } from "./proc";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import type { DriverContext } from "../jobs/worker";
import { animationModelXml, validateClips } from "./robloxAnimations";
import { estimateTimeline, sliceTimeline, type ClipInfo, type Cue } from "./animationPlan";
import { renderStory } from "./storyVideo";

export const script=(name:string)=>path.resolve(process.cwd(),"blender",name);
const uuid=/^[a-f0-9-]{36}$/i;
const charactersDir=()=>path.join(dataRoot(),"characters");
export const buildsDir=(characterId:string)=>{if(!uuid.test(characterId))throw new Error("Invalid character id.");return path.join(charactersDir(),"builds",characterId);};

async function blenderExecutable(){
 const settings=await readIntegrationSettings();
 return settings.blender.executablePath||process.env.BLENDER_PATH||"blender";
}

/** Run a BlockTales Blender script headless. Never uses --factory-startup: that would disable MPFB2. */
export async function runBlender(context:DriverContext,args:string[],label:string,timeoutMs:number){
 const exe=await blenderExecutable();
 const r=await runProcess(context,exe,["--background",...args],{timeoutMs,label:"Blender ("+label+")"});
 if(r.code!==0)throw new Error("Blender exited with code "+r.code+" during "+label+". Output: "+tail(r.stdout+r.stderr));
 return r;
}

async function probe(context:DriverContext){
 const out=await ensureDir(path.join(charactersDir(),"probes",context.job.id));
 await context.log("Launching Blender in background for MPFB2 discovery only.");
 await runBlender(context,["--python",script("character_engine.py"),"--","probe","",out],"MPFB2 probe",10*60*1000);
 const reportPath=path.join(out,"character-stage-report.json");
 const report=await readJson<{stages?:{status?:string}[]}>(reportPath);
 if(report.stages?.[0]?.status!=="succeeded")throw new Error("Blender ran, but MPFB2 was not positively detected. Inspect "+reportPath);
 await context.addOutputs("reports",[reportPath]);
 await context.log("MPFB2 probe report saved to "+reportPath);
}

interface StageReport{status?:string;stages?:{name:string;status:string;missing?:string[];error?:string}[];outputs?:{renders?:Record<string,string>;exports?:Record<string,string>};error?:string}

async function buildCharacter(context:DriverContext){
 const p=context.step.params||{};
 const characterId=String(p.characterId||"");
 if(!uuid.test(characterId))throw new Error("character.build needs params.characterId (a saved character's id).");
 const specPath=path.join(charactersDir(),characterId+".json");
 if(!await exists(specPath))throw new Error("Character "+characterId+" has no saved specification.");
 // a second build of the same character in one job (e.g. another sculpt) gets a folder of its own
 const first=context.job.plan.steps.findIndex(s=>s.action==="character.build"&&String(s.params?.characterId||"")===characterId);
 const out=await ensureDir(path.join(buildsDir(characterId),context.job.id+(first>=0&&first!==context.stepIndex?"-step"+(context.stepIndex+1):"")));
 const options={quality:context.job.plan.quality,pose:p.pose||"relaxed",rig:p.rig||"default",skin:p.skin||"procedural",
  renders:Array.isArray(p.renders)?p.renders:undefined,exports:Array.isArray(p.exports)?p.exports:undefined};
 const optionsPath=path.join(out,"options.json");
 // comic modes mould the body and face toward manhwa/manga drawing (MPFB targets, see build_logic.COMIC_SCULPT);
 // params.sculpt ("manhwa"|"manga"|"none") or the saved spec's own sculpt overrides the mode
 const spec=await readJson<Record<string,unknown>>(specPath);
 const mode=context.job.plan.mode;
 const sculpt=p.sculpt!==undefined?String(p.sculpt):(spec.sculpt!==undefined?String(spec.sculpt):(mode==="manga"||mode==="manhwa"?mode:"none"));
 await writeJson(path.join(out,"spec.json"),{...spec,sculpt:sculpt==="none"?null:sculpt});
 await writeJson(optionsPath,options);
 await context.log("Building character in Blender (quality "+options.quality+", pose "+options.pose+", rig "+options.rig+(sculpt!=="none"?", "+sculpt+" sculpt":"")+").");
 await runBlender(context,["--python",script("character_engine.py"),"--","build",path.join(out,"spec.json"),out,optionsPath],"character build",90*60*1000);
 const reportPath=path.join(out,"character-stage-report.json");
 const report=await readJson<StageReport>(reportPath);
 await context.addOutputs("reports",[reportPath]);
 for(const s of report.stages||[]){
  if(s.status==="failed")await context.log("Stage "+s.name+" failed: "+s.error,"error");
  for(const m of s.missing||[])await context.log("Stage "+s.name+": "+m,"warn");
 }
 const renders=Object.values(report.outputs?.renders||{});const exportsList=Object.values(report.outputs?.exports||{});
 if(renders.length)await context.addOutputs("renders",renders);
 if(exportsList.length)await context.addOutputs("exports",exportsList);
 if(report.status==="failed"||!report.stages){
  const failed=(report.stages||[]).filter(s=>s.status==="failed").map(s=>s.name).join(", ");
  throw new Error("Character build failed"+(failed?" at: "+failed:"")+(report.error?" — "+report.error:"")+". See "+reportPath);
 }
 await context.log("Character build "+report.status+": "+renders.length+" renders, "+exportsList.length+" exports.");
}

/** Newest built .blend for a character, if any. */
export async function latestCharacterBlend(characterId:string):Promise<string|null>{
 let runs:string[];try{runs=await fs.readdir(buildsDir(characterId));}catch{return null;}
 const found:{file:string;mtime:number}[]=[];
 for(const run of runs){const dir=path.join(buildsDir(characterId),run,"exports");let files:string[]=[];try{files=await fs.readdir(dir);}catch{continue;}
  for(const f of files.filter(x=>x.endsWith(".blend")))found.push({file:path.join(dir,f),mtime:(await fs.stat(path.join(dir,f))).mtimeMs});}
 found.sort((a,b)=>b.mtime-a.mtime);return found[0]?.file??null;
}

async function renderPanels(context:DriverContext){
 const p=context.step.params||{};
 const blend=p.blendFile?String(p.blendFile):await latestCharacterBlend(String(p.characterId||""));
 if(!blend||!await exists(blend))throw new Error("panels.render needs a built character: run character.build for params.characterId first.");
 const panels=Array.isArray(p.panels)&&p.panels.length?p.panels:[{shot:"wide",yaw:0},{shot:"medium",yaw:-25},{shot:"close",yaw:15}];
 const vertical=context.job.plan.mode==="manhwa";
 const config={quality:context.job.plan.quality,width:Number(p.width)||(vertical?1080:1200),height:Number(p.height)||(vertical?1350:900),panels};
 const out=await ensureDir(path.join(context.workspace,"panels","step-"+String(context.stepIndex+1).padStart(2,"0")));
 const cfgPath=path.join(out,"panel-config.json");await writeJson(cfgPath,config);
 await context.log("Rendering "+panels.length+" panel(s) from "+blend);
 await runBlender(context,[blend,"--python",script("panel_renderer.py"),"--",cfgPath,out],"panel render",60*60*1000);
 const report=await readJson<{status:string;errors:string[];panels:{lines:string;tone:string;flat:string}[]}>(path.join(out,"panels.json"));
 if(report.status!=="succeeded")throw new Error("Panel render failed: "+report.errors.join("; "));
 await context.addOutputs("panels",report.panels.flatMap(x=>[x.lines,x.tone,x.flat]));
 await appendPanels(context,report.panels.map(x=>({file:x.flat,flat:x.flat,tone:x.tone,lines:x.lines})));
 await context.log("Rendered "+report.panels.length+" panel(s) as line, tone and preview layers.");
}

export const LOCATIONS=["street","park","bedroom","living_room","kitchen","classroom","office","cafe","shop","hallway"] as const;

/** Scene shots join the job's panel list, so pages.assemble, krita.compose and handoff.prepare use them. */
export interface PanelHead{name:string;x:number;y:number;mouthX:number;mouthY:number;visible:boolean}
/** One mannequin in a shot, for the AI character pass: where it shows (white on black) and its OpenPose skeleton. */
export interface PanelFigure{name:string;mask:string;pose:string;coverage:number;/** x0, y0, x1, y1 in pixels */box:[number,number,number,number]|null;joints?:Record<string,[number,number]>}
export interface PanelEntry{index:number;/** stand-in figures alone (transparent), for the artist to draw over */mannequin?:string;lines:string|null;/** line art of the whole panel (black on transparent), no colour */inks?:string;/** the panel softly shaded, no cel bands: what the line art is inked from */shade?:string;tone:string;flat:string;shot?:string;scene?:number;heads?:PanelHead[];line?:{speaker:string;text:string};style?:string;render?:string;
 location?:string;timeOfDay?:string;figures?:PanelFigure[];
 /** krita.redraw: with mannequins, the characters the AI drew (transparent, the panel's size) */
 characters?:string;
 /** krita.redraw: the redrawn art (used by pages.compose instead of tone) and the Blender originals. */
 redraw?:string;redrawKeepLines?:boolean;blender?:{tone:string;lines:string|null}}
type ShotOut={file:string;mannequin?:string;inks?:string;shade?:string;tone?:string;lines?:string|null;flat?:string;shot?:string;heads?:PanelHead[];line?:{speaker:string;text:string};style?:string;render?:string;figures?:PanelFigure[]};
async function appendPanels(context:DriverContext,shots:ShotOut[],where:{location?:string;timeOfDay?:string}={}){
 const dir=await ensureDir(path.join(context.workspace,"panels"));
 const manifest=path.join(dir,"panels.json");
 const cur=await exists(manifest)?await readJson<{status?:string;panels:PanelEntry[];errors?:string[]}>(manifest):{status:"succeeded",panels:[],errors:[]};
 let index=cur.panels.reduce((m,p)=>Math.max(m,p.index),0);
 for(const s of shots)cur.panels.push({index:++index,lines:s.lines??null,tone:s.tone||s.file,flat:s.flat||s.file,scene:context.stepIndex+1,
  ...(s.shot?{shot:s.shot}:{}),...(s.mannequin?{mannequin:s.mannequin}:{}),...(s.inks?{inks:s.inks}:{}),...(s.shade?{shade:s.shade}:{}),...(s.heads?{heads:s.heads}:{}),...(s.line?{line:s.line}:{}),
  ...(s.style?{style:s.style}:{}),...(s.render?{render:s.render}:{}),...(s.figures?.length?{figures:s.figures}:{}),...where});
 cur.status="succeeded";
 await writeJson(manifest,cur);
}

async function renderScene(context:DriverContext){
 const p=context.step.params||{};
 const preset=String(p.preset||p.location||"street");
 // characters: [{characterId, name?, spot?, facing?}] -> the newest built .blend of each
 const mannequins=p.figures==="mannequin";
 const characters:{blend?:string;name?:string;spot?:number;facing?:number;pose?:string;height?:number;gender?:string;age?:number;build?:string;jaw?:string;view?:string;faceTo?:number;at?:number[];mirror?:boolean}[]=[];
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as Record<string,unknown>[]){
  // staging: a spot or an exact floor point, and a facing, a view of the camera (front, back, profile...) or another figure to face
  const place={...(c.spot!==undefined?{spot:Number(c.spot)}:{}),...(c.facing!==undefined?{facing:Number(c.facing)}:{}),
   ...(typeof c.view==="string"?{view:c.view}:{}),...(c.faceTo!==undefined?{faceTo:Number(c.faceTo)}:{}),
   ...(Array.isArray(c.at)&&c.at.length===2?{at:(c.at as unknown[]).map(Number)}:{}),
   ...(typeof c.mirror==="boolean"?{mirror:c.mirror}:{})}; // which hand gestures: false = the pose as written, true = swapped
  if(mannequins){ // stand-ins need no build, only the character's size
   const id=String(c.characterId||"");const specPath=path.join(charactersDir(),id+".json");
   const spec=uuid.test(id)&&await exists(specPath)?await readJson<{name?:string;height?:number;gender?:string;age?:number;build?:string}>(specPath):{};
   characters.push({name:String(c.name||spec.name||"Character "+(characters.length+1)),height:Number(c.height)||spec.height||1.7,gender:String(c.gender||spec.gender||"unspecified"),age:Number(c.age)||spec.age||25,...(c.pose?{pose:String(c.pose)}:{}),
    ...(c.build||spec.build?{build:String(c.build||spec.build)}:{}),...(c.jaw?{jaw:String(c.jaw)}:{}),...place});
   continue;
  }
  const blend=c.blendFile?String(c.blendFile):await latestCharacterBlend(String(c.characterId||""));
  if(!blend||!await exists(blend))throw new Error("scene.render: character "+String(c.name||c.characterId)+" has no build yet; run character.build first.");
  characters.push({blend,name:c.name?String(c.name):undefined,...place});
 }
 const vertical=context.job.plan.mode==="manhwa";
 const config={preset,timeOfDay:p.timeOfDay||"day",...(typeof p.mood==="string"?{mood:p.mood}:{}),angles:Array.isArray(p.angles)?p.angles:(characters.length?[0]:[0,45,90]),
  characters,figures:mannequins?"mannequin":"character",shots:Array.isArray(p.shots)?p.shots:[],staging:p.staging||"conversation",
  quality:context.job.plan.quality,width:Number(p.width)||(vertical?1080:1280),height:Number(p.height)||(vertical?1350:720),seed:Number(p.seed)||7,
  lineArt:context.job.plan.mode==="manga"||context.job.plan.mode==="manhwa",
  // comic look for the shots: webtoon cel shading (manhwa) or an ink plan for B/W pages (manga); "none" keeps the 3D render
  style:p.style==="none"?null:(context.job.plan.mode==="manga"||context.job.plan.mode==="manhwa"?context.job.plan.mode:null)};
 const out=await ensureDir(path.join(context.workspace,"backgrounds",String(context.stepIndex+1).padStart(2,"0")+"-"+preset.replace(/[^a-z_]/g,"")));
 const cfgPath=path.join(out,"scene-config.json");await writeJson(cfgPath,config);
 await context.log("Building location '"+preset+"' ("+config.timeOfDay+") with "+characters.length+" character(s), "+config.angles.length+" establishing angle(s) and "+config.shots.length+" shot(s).");
 await runBlender(context,["--python",script("scene_builder.py"),"--",cfgPath,out],"environment render",60*60*1000);
 const report=await readJson<{status:string;errors:string[];warnings?:string[];renders:string[];shots?:ShotOut[];blend?:string;objects?:number}>(path.join(out,"scene-report.json"));
 if(report.status!=="succeeded")throw new Error("Environment render failed: "+report.errors.join("; "));
 for(const w of report.warnings||[])await context.log(w,"warn");
 await context.addOutputs("backgrounds",report.renders);
 if(report.shots?.length){
  await context.addOutputs("shots",report.shots.map(s=>s.file));
  await appendPanels(context,report.shots,{location:preset,timeOfDay:String(config.timeOfDay)});
 }
 if(report.blend)await context.addOutputs("exports",[report.blend]);
 await context.log("Location built from "+(report.objects??"?")+" objects; "+report.renders.length+" background(s), "+(report.shots?.length||0)+" shot(s).");
}

/** One scene of a Roblox-style animation: blocky avatars dressed from the saved specs, acting the
 * scene's slice of the dialogue timeline, rendered to PNG frames. video.assemble cuts the clips together. */
async function renderAnimation(context:DriverContext){
 const p=context.step.params||{};
 const location=String(p.location||p.preset||"street");
 if(!(LOCATIONS as readonly string[]).includes(location))throw new Error("animation.render: unknown location '"+location+"'. Use one of: "+LOCATIONS.join(", ")+".");
 const characters:{name:string;spec:unknown}[]=[];
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as Record<string,unknown>[]){
  const id=String(c.characterId||"");
  if(!uuid.test(id))throw new Error("animation.render: each character needs a characterId.");
  const specPath=path.join(charactersDir(),id+".json");
  if(!await exists(specPath))throw new Error("animation.render: character "+String(c.name||id)+" has no saved specification.");
  const spec=await readJson<Record<string,unknown>>(specPath);
  characters.push({name:String(c.name||spec.name||"Character "+(characters.length+1)),spec});
 }
 if(!characters.length)throw new Error("animation.render needs at least one character.");
 // the scene's dialogue: its cues from the voiced timeline, or estimated timing when nothing was voiced
 const timelinePath=path.join(context.workspace,"audio","timeline.json");
 const voiced=await exists(timelinePath);
 const all:Cue[]=voiced?await readJson<Cue[]>(timelinePath):estimateTimeline(Array.isArray(p.lines)?(p.lines as {speaker:string;text:string}[]):[]);
 const indices=Array.isArray(p.cues)?(p.cues as unknown[]).map(Number).filter(Number.isFinite):undefined;
 const slice=sliceTimeline(all,indices);
 if(!voiced&&slice)await context.log("No voiced dialogue in this job yet; timing the lines by their length. Run tts.lines and audio.assemble before this step to act to the real voices.","warn");
 // short-video format by default (9:16, like TikTok / Shorts Roblox stories); params.aspect "wide" for 16:9
 const vertical=p.aspect!=="wide";
 const draft=context.job.plan.quality==="draft";
 const fps=Math.min(60,Math.max(12,Number(p.fps)||(draft?24:30)));
 const config={location,timeOfDay:p.timeOfDay||"day",quality:context.job.plan.quality,fps,vertical,
  width:Number(p.width)||(vertical?(draft?432:1080):(draft?640:1920)),height:Number(p.height)||(vertical?(draft?768:1920):(draft?360:1080)),
  engine:p.engine||"auto",seed:Number(p.seed)||7,characters,lines:slice?.cues||[],intro:Number(p.intro??3),outro:Number(p.outro??2)};
 const out=await ensureDir(path.join(context.workspace,"animation",String(context.stepIndex+1).padStart(2,"0")+"-"+location));
 const cfgPath=path.join(out,"anim.json");await writeJson(cfgPath,config);
 await context.log("Animating "+characters.map(c=>c.name).join(" & ")+" in the "+location.replace("_"," ")+" ("+config.lines.length+" line(s), "+fps+" fps, "+config.width+"x"+config.height+").");
 const render=()=>runBlender(context,["--python",script("roblox_animation.py"),"--",cfgPath,out],"animation render",6*60*60*1000);
 try{await render();}
 catch(e){
  // Without a working GPU driver EEVEE takes the whole Blender process down, so the script's own
  // fallback never runs: start Blender again with Cycles, which needs no GPU.
  const crashed=e instanceof Error&&e.message.startsWith("Blender exited with code");
  if(!crashed||config.engine==="cycles"||await context.isCancelled())throw e;
  await context.log("Blender stopped while rendering with EEVEE (usually a missing or old GPU driver). Trying again with Cycles, which is slower.","warn");
  config.engine="cycles";await writeJson(cfgPath,config);
  await render();
 }
 const report=await readJson<{status:string;errors:string[];warnings?:string[];engine?:string;fps:number;frames:number;duration:number;audioOffset:number;framesDir:string;blend?:string}>(path.join(out,"anim-report.json"));
 if(report.status!=="succeeded")throw new Error("Animation render failed: "+report.errors.join("; "));
 for(const w of report.warnings||[])await context.log(w,"warn");
 const framesDir=path.isAbsolute(report.framesDir)?report.framesDir:path.join(out,"frames");
 const clip:ClipInfo={framesDir,fps:report.fps,frames:report.frames,audioOffset:report.audioOffset,
  audio:voiced&&slice?{from:slice.from,to:slice.to}:null,cues:slice?slice.cues.map(c=>c.index):[]};
 const clipsPath=path.join(context.workspace,"animation","clips.json");
 const clips=await exists(clipsPath)?await readJson<ClipInfo[]>(clipsPath):[];
 clips.push(clip);await writeJson(clipsPath,clips);
 await context.addOutputs("animation",[path.join(framesDir,"frame_0001.png"),path.join(out,"anim-report.json")]);
 if(report.blend)await context.addOutputs("exports",[report.blend]);
 await context.log("Rendered "+report.frames+" frames ("+report.duration.toFixed(1)+" s) with "+(report.engine||"Blender")+".");
}

/** Blender actions on an R15 rig -> Roblox animations: clips.json for roblox.importAnimations and a model
 * file to insert by hand. Without params.source the starter pack (idle, walk, run, jump...) is made. */
async function exportAnimations(context:DriverContext){
 const p=context.step.params||{};
 const source=String(p.source||"").trim();
 if(source&&(!source.toLowerCase().endsWith(".blend")||!await exists(source)))throw new Error("animation.export: Blender file not found: "+source);
 const out=await ensureDir(path.join(context.workspace,"game-animations"));
 const cfgPath=path.join(out,"export.json");
 await writeJson(cfgPath,{source,clips:Array.isArray(p.clips)?p.clips.map(String):[],preview:p.preview!==false});
 await context.log(source?"Exporting the actions in "+source+" for Roblox.":"Making the starter animation pack for Roblox.");
 await runBlender(context,["--python",script("roblox_export.py"),"--",cfgPath,out],"animation export",60*60*1000);
 const report=await readJson<{status:string;errors:string[];warnings:string[];blend?:string;preview?:string;clips:{name:string;keys:number;length:number}[]}>(path.join(out,"export-report.json"));
 if(report.status!=="succeeded")throw new Error("Animation export failed: "+report.errors.join("; "));
 for(const w of report.warnings)await context.log(w,"warn");
 const clips=validateClips(await readJson(path.join(out,"clips.json")));
 const model=path.join(await ensureDir(path.join(context.workspace,"final","roblox")),"BlockTalesAnimations.rbxmx");
 await fs.writeFile(model,animationModelXml(clips),"utf8");
 await context.addOutputs("roblox",[model]);
 if(report.preview)await context.addOutputs("renders",[report.preview]);
 if(report.blend)await context.addOutputs("exports",[report.blend]);
 await context.log("Exported "+report.clips.map(c=>c.name+" ("+c.length+" s, "+c.keys+" keys)").join(", ")+". Model file: "+model+". To add it by hand, right-click ReplicatedStorage in Studio > Insert from File.");
}

/** Finished manga pages / manhwa strips from the job's panels: art, lines, frames, balloons and
 * lettering as separate layers, a finished PNG and a layered PSD per page, and layout.json for Krita. */
async function composePages(context:DriverContext){
 const p=context.step.params||{};
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("pages.compose needs rendered panels: run scene.render (manga/manhwa mode) first.");
 const panels=(await readJson<{panels:PanelEntry[]}>(manifest)).panels;
 if(!panels.length)throw new Error("pages.compose: the job has no panels.");
 const mode=p.layout==="manhwa"||(!p.layout&&context.job.plan.mode==="manhwa")?"manhwa":"manga";
 const settings=await readIntegrationSettings();
 const fontPath=String(p.fontPath||settings.blender.options?.letteringFont||"");
 const out=await ensureDir(path.join(context.workspace,"comic"));
 const cfgPath=path.join(out,"pages.json");
 await writeJson(cfgPath,{mode,panels,fontPath:fontPath||undefined,samples:context.job.plan.quality==="draft"?4:8});
 await context.log("Composing "+panels.length+" panel(s) into "+(mode==="manhwa"?"a vertical manhwa strip":"right-to-left manga pages")+" with balloons and lettering.");
 await runBlender(context,["--python",script("page_composer.py"),"--",cfgPath,out],"page composition",60*60*1000);
 const layoutPath=path.join(out,"layout.json");
 const report=await readJson<{status:string;errors:string[];warnings?:string[];pages:{files:Record<string,string>;psdError?:string}[]}>(layoutPath);
 if(report.status!=="succeeded")throw new Error("Page composition failed: "+report.errors.join("; "));
 for(const w of report.warnings||[])await context.log(w,"warn");
 const finalDir=await ensureDir(path.join(context.workspace,"final","blender"));
 const pngs:string[]=[],psds:string[]=[];
 for(const pg of report.pages){
  if(pg.psdError)await context.log("PSD not written: "+pg.psdError,"warn");
  const png=pg.files.page;const dst=path.join(finalDir,path.basename(png));await fs.copyFile(png,dst);pngs.push(dst);
  if(pg.files.psd)psds.push(pg.files.psd);
 }
 await context.addOutputs("pages",pngs);
 if(psds.length)await context.addOutputs("psd",psds);
 await context.addOutputs("reports",[layoutPath]);
 await context.log("Composed "+report.pages.length+" page(s): finished PNGs in "+finalDir+(psds.length?", layered PSDs alongside the layers in "+out:"")+".");
}

registerIntegrationDriver("blender",{
 async execute(context){
  const action=context.step.action;
  if(action==="mpfb.probe")return probe(context);
  if(action==="character.build")return buildCharacter(context);
  if(action==="panels.render")return renderPanels(context);
  if(action==="scene.render")return renderScene(context);
  if(action==="animation.render")return renderAnimation(context);
  if(action==="animation.export")return exportAnimations(context);
  if(action==="pages.compose")return composePages(context);
  if(action==="story.render")return renderStory(context,(cfg,out)=>runBlender(context,["--python",script("story_video.py"),"--",cfg,out],"story render",24*60*60*1000));
  const text=(context.step.title+" "+context.step.description).toLowerCase();
  if(!action&&(text.includes("probe mpfb2")||text.includes("inspect mpfb2 installation")))return probe(context);
  throw new Error("Blender step has no supported action. Supported: mpfb.probe, character.build, panels.render, scene.render, animation.render, animation.export, pages.compose, story.render.");
 }
});
