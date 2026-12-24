import { poseFor } from "../comicPoses";
import fs from "node:fs/promises";
import path from "node:path";
import { faceFile } from "../characters/faceFile";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { runProcess, tail } from "./proc";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import type { DriverContext } from "../jobs/worker";
import { isNarrator } from "../script";
import { estimateTimeline, sliceTimeline, type ClipInfo, type Cue } from "./animationPlan";

const script=(name:string)=>path.resolve(process.cwd(),"blender",name);
const uuid=/^[a-f0-9-]{36}$/i;
const charactersDir=()=>path.join(dataRoot(),"characters");
export const buildsDir=(characterId:string)=>{if(!uuid.test(characterId))throw new Error("Invalid character id.");return path.join(charactersDir(),"builds",characterId);};

async function blenderExecutable(){
 const settings=await readIntegrationSettings();
 return settings.blender.executablePath||process.env.BLENDER_PATH||"blender";
}

/** Run a BlockTales Blender script headless. Never uses --factory-startup: that would disable MPFB2. */
async function runBlender(context:DriverContext,args:string[],label:string,timeoutMs:number){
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
 const out=await ensureDir(path.join(buildsDir(characterId),context.job.id));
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

const EYES:Record<string,number[]>={green:[46,190,92],blue:[58,140,232],brown:[150,92,48],amber:[236,160,40],red:[214,44,52],violet:[150,92,224],grey:[150,164,178]};
export const figuresDir=(characterId:string)=>path.join(path.dirname(path.dirname(buildsDir(characterId))),"figures",characterId);
/** The full comic figure, inked and coloured, with a head shaped by the artist's own face sketch. */
async function drawFigure(context:DriverContext){
 const p=context.step.params||{};const characterId=String(p.characterId||"");
 if(!uuid.test(characterId))throw new Error("character.figure needs params.characterId (a saved character's id).");
 const specPath=path.join(charactersDir(),characterId+".json");
 if(!await exists(specPath))throw new Error("Character "+characterId+" has no saved specification.");
 const spec=await readJson<{name?:string}>(specPath);
 const face=await faceFile(characterId);
 const out=await ensureDir(path.join(figuresDir(characterId),context.job.id));
 const cfgPath=path.join(out,"figure-config.json");
 await writeJson(cfgPath,{name:spec.name,face,pose:p.pose||"guard",expression:p.expression||"grit",eyes:EYES[String(p.eyes||"green")]||EYES.green,
  views:Array.isArray(p.views)?p.views:undefined,scale:context.job.plan.quality==="draft"?0.6:1});
 await context.log(face?"Measuring your face sketch and shaping "+spec.name+"'s head to it.":spec.name+" has no face sketch yet; using plain proportions. Upload one on the Characters page to shape the head.",face?"info":"warn");
 await runBlender(context,["--python",script("figure_builder.py"),"--",cfgPath,out],"figure drawing",30*60*1000);
 const reportPath=path.join(out,"figure-report.json");
 const report=await readJson<{status:string;errors:string[];warnings:string[];seconds?:number;views:Record<string,{colour:string;lines:string;layers:string}>}>(reportPath);
 if(report.status!=="succeeded")throw new Error("The figure could not be drawn: "+report.errors.join("; "));
 for(const w of report.warnings)await context.log(w,"warn");
 const views=Object.values(report.views);
 await context.addOutputs("renders",views.flatMap(v=>[v.colour,v.lines]));
 await context.addOutputs("psd",views.map(v=>v.layers));
 await context.addOutputs("reports",[reportPath]);
 await context.log("Drew "+Object.keys(report.views).join(", ")+" in "+(report.seconds??"?")+" s: coloured, line art, and a layered PSD of each.");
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

export const LOCATIONS=["street","park","bedroom","living_room","kitchen","classroom","office","cafe","shop","hallway","alley"] as const;

/** Scene shots join the job's panel list, so pages.assemble, krita.compose and handoff.prepare use them. */
export interface PanelHead{name:string;x:number;y:number;mouthX:number;mouthY:number;visible:boolean}
export interface PanelEntry{index:number;lines:string|null;tone:string;flat:string;shot?:string;scene?:number;heads?:PanelHead[];line?:{speaker:string;text:string};style?:string;render?:string;
 location?:string;timeOfDay?:string;
 /** Comics: who stands in the panel, the layered file the artist draws in, and krita.drawings' export of that drawing. */
 cast?:CastMember[];drawing?:string;figures?:string;characters?:string}
interface CastMember{name:string;pose:string}
type ShotOut={file:string;tone?:string;lines?:string|null;flat?:string;shot?:string;heads?:PanelHead[];line?:{speaker:string;text:string};style?:string;render?:string;cast?:CastMember[];drawing?:string;figures?:string;preview?:string};
async function appendPanels(context:DriverContext,shots:ShotOut[],where:{location?:string;timeOfDay?:string}={}){
 const dir=await ensureDir(path.join(context.workspace,"panels"));
 const manifest=path.join(dir,"panels.json");
 const cur=await exists(manifest)?await readJson<{status?:string;panels:PanelEntry[];errors?:string[]}>(manifest):{status:"succeeded",panels:[],errors:[]};
 let index=cur.panels.reduce((m,p)=>Math.max(m,p.index),0);
 for(const s of shots)cur.panels.push({index:++index,lines:s.lines??null,tone:s.tone||s.file,flat:s.flat||s.file,scene:context.stepIndex+1,
  ...(s.shot?{shot:s.shot}:{}),...(s.heads?{heads:s.heads}:{}),...(s.line?{line:s.line}:{}),
  ...(s.style?{style:s.style}:{}),...(s.render?{render:s.render}:{}),...(s.cast?{cast:s.cast}:{}),...(s.drawing?{drawing:s.drawing}:{}),...(s.figures?{figures:s.figures}:{}),...where});
 cur.status="succeeded";
 await writeJson(manifest,cur);
}

/** One layered drawing file per panel in <job>/drawings. A file that is already there is never replaced. */
async function handOutDrawings(context:DriverContext){
 const doc=await readJson<{panels:PanelEntry[]}>(path.join(context.workspace,"panels","panels.json"));
 const dir=await ensureDir(path.join(context.workspace,"drawings"));const files:string[]=[];
 for(const p of doc.panels){
  if(!p.drawing)continue;
  const dst=path.join(dir,"panel-"+String(p.index).padStart(2,"0")+".psd");
  if(!await exists(dst)){await fs.copyFile(p.drawing,dst);files.push(dst);}
 }
 if(!files.length)return;
 await context.addOutputs("drawings",files);
 await context.log(files.length+" drawing file(s) are ready in "+dir+". Open them in Clip Studio Paint or Krita and draw on the Line art and Colour layers; the GUIDE layers never reach the page.");
}

async function renderScene(context:DriverContext){
 const p=context.step.params||{};
 const preset=String(p.preset||p.location||"street");
 // manga / manhwa: Blender makes the place only. The artist draws the characters: a posed mannequin per character is their guide.
 const comic=context.job.plan.mode==="manga"||context.job.plan.mode==="manhwa";
 // elsewhere: [{characterId, name?, spot?, facing?}] -> the newest built .blend of each
 const characters:{blend?:string;height?:number;gender?:string;name?:string;spot?:number;facing?:number;face?:string}[]=[];
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as Record<string,unknown>[]){
  const place={name:c.name?String(c.name):undefined,...(c.spot!==undefined?{spot:Number(c.spot)}:{}),...(c.facing!==undefined?{facing:Number(c.facing)}:{})};
  if(comic){
   const file=path.join(charactersDir(),String(c.characterId)+".json");
   const spec=uuid.test(String(c.characterId))&&await exists(file)?await readJson<{name?:string;height?:number;gender?:string}>(file):null;
   if(!spec)throw new Error("scene.render: character "+String(c.name||c.characterId)+" has no saved description.");
   const face=await faceFile(String(c.characterId));
   characters.push({height:Number(spec.height)||1.7,gender:spec.gender,...place,name:place.name||spec.name,...(face?{face}:{})});
   if(face)await context.log("Using your face drawing on "+(place.name||spec.name)+"'s mannequin.");
   continue;
  }
  const blend=c.blendFile?String(c.blendFile):await latestCharacterBlend(String(c.characterId||""));
  if(!blend||!await exists(blend))throw new Error("scene.render: character "+String(c.name||c.characterId)+" has no build yet; run character.build first.");
  characters.push({blend,...place});
 }
 const vertical=context.job.plan.mode==="manhwa";
 const config={preset,timeOfDay:p.timeOfDay||"day",angles:Array.isArray(p.angles)?p.angles:(characters.length?[0]:[0,45,90]),
  characters,drawnCast:comic,staging:p.staging||"conversation",
  shots:((Array.isArray(p.shots)?p.shots:[]) as {line?:{speaker:string;text:string};poses?:Record<string,string>}[]).map(s=>comic?{...s,poses:{...Object.fromEntries(characters.map(c=>[c.name||"",poseFor(s.line,c.name||"")])),...s.poses}}:s),
  quality:context.job.plan.quality,width:Number(p.width)||(vertical?1080:1280),height:Number(p.height)||(vertical?1350:720),seed:Number(p.seed)||7,
  lineArt:comic,
  // comic look for the shots: webtoon cel shading (manhwa) or an ink plan for B/W pages (manga); "none" keeps the 3D render
  style:p.style==="none"||!comic?null:context.job.plan.mode};
 const out=await ensureDir(path.join(context.workspace,"backgrounds",String(context.stepIndex+1).padStart(2,"0")+"-"+preset.replace(/[^a-z_]/g,"")));
 const cfgPath=path.join(out,"scene-config.json");await writeJson(cfgPath,config);
 await context.log("Building location '"+preset+"' ("+config.timeOfDay+") with "+characters.length+(comic?" posed mannequin(s), ":" character(s), ")+config.angles.length+" establishing angle(s) and "+config.shots.length+" shot(s).");
 await runBlender(context,["--python",script("scene_builder.py"),"--",cfgPath,out],"environment render",60*60*1000);
 const report=await readJson<{status:string;errors:string[];warnings?:string[];renders:string[];shots?:ShotOut[];blend?:string;objects?:number;framing?:{shot:number;fixed:string[];left:string[]}[];examined?:{shot:number;looks:number;fixed:string[];left:string[];added?:string}[]}>(path.join(out,"scene-report.json"));
 if(report.status!=="succeeded")throw new Error("Environment render failed: "+report.errors.join("; "));
 for(const w of report.warnings||[])await context.log(w,"warn");
 // the engine's own review: what it saw in each panel and corrected before handing it over
 for(const e of report.examined||[]){
  const f=report.framing?.find(x=>x.shot===e.shot);const fixed=[...(f?.fixed||[]),...e.fixed],left=[...(f?.left||[]),...e.left];
  await context.log("Checked panel "+e.shot+": "+(fixed.length?"fixed "+fixed.join("; ")+".":"nothing to fix.")+(e.added?" Added "+e.added+".":"")+(left.length?" Please look at: "+left.join("; ")+".":""),left.length?"warn":"info");
 }
 await context.addOutputs("backgrounds",report.renders);
 if(report.shots?.length){
  await context.addOutputs("shots",report.shots.map(s=>s.file));
  const previews=report.shots.flatMap(s=>s.preview?[s.preview]:[]);if(previews.length)await context.addOutputs("previews",previews);
  await appendPanels(context,report.shots,{location:preset,timeOfDay:String(config.timeOfDay)});
  if(comic)await handOutDrawings(context);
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
 // a voice-over opening starts at once, over the walk-in, like short-form story videos
 const opensNarrated=!!slice&&isNarrator(slice.cues[0].speaker);
 const config={location,timeOfDay:p.timeOfDay||"day",quality:context.job.plan.quality,fps,vertical,
  width:Number(p.width)||(vertical?(draft?432:1080):(draft?640:1920)),height:Number(p.height)||(vertical?(draft?768:1920):(draft?360:1080)),
  engine:p.engine||"auto",seed:Number(p.seed)||7,characters,lines:slice?.cues||[],intro:Number(p.intro??(opensNarrated?0.3:3)),outro:Number(p.outro??2)};
 const out=await ensureDir(path.join(context.workspace,"animation",String(context.stepIndex+1).padStart(2,"0")+"-"+location));
 const cfgPath=path.join(out,"anim.json");await writeJson(cfgPath,config);
 await context.log("Animating "+characters.map(c=>c.name).join(" & ")+" in the "+location.replace("_"," ")+" ("+config.lines.length+" line(s), "+fps+" fps, "+config.width+"x"+config.height+").");
 await runBlender(context,["--python",script("roblox_animation.py"),"--",cfgPath,out],"animation render",6*60*60*1000);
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

/** Finished manga pages / manhwa strips from the job's panels: art, lines, frames, balloons and
 * lettering as separate layers, a finished PNG and a layered PSD per page, and layout.json for Krita. */
async function composePages(context:DriverContext){
 const p=context.step.params||{};
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("pages.compose needs rendered panels: run scene.render (manga/manhwa mode) first.");
 const panels=(await readJson<{panels:PanelEntry[]}>(manifest)).panels;
 if(!panels.length)throw new Error("pages.compose: the job has no panels.");
 const mode=p.layout==="manhwa"||(!p.layout&&context.job.plan.mode==="manhwa")?"manhwa":"manga";
 if(panels.some(x=>x.drawing)&&!panels.some(x=>x.characters))await context.log("These pages have no characters yet: draw them, then run krita.drawings before pages.compose.","warn");
 const settings=await readIntegrationSettings();
 const fontPath=String(p.fontPath||settings.blender.options?.letteringFont||"");
 const out=await ensureDir(path.join(context.workspace,"comic"));
 const cfgPath=path.join(out,"pages.json");
 await writeJson(cfgPath,{mode,panels,fontPath:fontPath||undefined,samples:16});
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
  if(action==="character.figure")return drawFigure(context);
  if(action==="panels.render")return renderPanels(context);
  if(action==="scene.render")return renderScene(context);
  if(action==="animation.render")return renderAnimation(context);
  if(action==="pages.compose")return composePages(context);
  const text=(context.step.title+" "+context.step.description).toLowerCase();
  if(!action&&(text.includes("probe mpfb2")||text.includes("inspect mpfb2 installation")))return probe(context);
  throw new Error("Blender step has no supported action. Supported: mpfb.probe, character.build, character.figure, panels.render, scene.render, animation.render, pages.compose.");
 }
});
