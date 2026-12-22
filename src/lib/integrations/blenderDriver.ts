import fs from "node:fs/promises";
import path from "node:path";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { runProcess, tail } from "./proc";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import type { DriverContext } from "../jobs/worker";
import { listSets, setSlug, setsDir } from "../sets/library";
import { fetchSource, parseSource } from "../sets/sources";
import { libraryFolders, listLibrary } from "../characters/library";
import { estimateTimeline, sliceTimeline, type ClipInfo, type Cue } from "./animationPlan";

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

/** The bases folder of the character library: ready-made characters used as they are (any
 * .blend/.glb/.gltf/.fbx/.obj/.usd/.dae, a .zip of one, or a folder), in <data>/characters/bases. */
export const basesDir=()=>path.join(charactersDir(),"bases");
const MODEL_EXT=/\.(blend|glb|gltf|fbx|obj|usd|usda|usdc|usdz|dae|zip)$/i;
export function baseKey(text:string){return text.toLowerCase().replace(/\.[a-z0-9]+$/,"").replace(/[^a-z0-9]+/g,"");}
async function resolveBase(raw:string,context:DriverContext):Promise<string>{
 if(/^https?:\/\//i.test(raw)){
  const settings=await readIntegrationSettings();
  const dir=await ensureDir(path.join(basesDir(),"downloads",baseKey(raw).slice(-40)||"model"));
  const got=await fetchSource(parseSource(raw),dir,{sketchfabToken:String(settings.blender.options?.sketchfabToken||""),log:m=>context.log(m)});
  return got.local;
 }
 if(path.isAbsolute(raw)){if(!await exists(raw))throw new Error("no file at "+raw+".");return raw;}
 const dir=await ensureDir(basesDir());
 const want=baseKey(raw);
 const entries=await fs.readdir(dir,{withFileTypes:true});
 const pick=entries.find(e=>baseKey(e.name)===want&&(e.isDirectory()||MODEL_EXT.test(e.name)))
  ||entries.find(e=>baseKey(e.name).includes(want)&&(e.isDirectory()||MODEL_EXT.test(e.name)));
 if(pick)return path.join(dir,pick.name);
 // the Blender asset library folders from the settings
 const settings=await readIntegrationSettings();
 const libs=libraryFolders(String(settings.blender.options?.assetLibraries||""));
 const all=await listLibrary(libs.map(d=>({dir:d,label:d})));
 const hit=all.find(c=>baseKey(c.name)===want)||all.find(c=>baseKey(c.name).includes(want));
 if(hit)return hit.file;
 throw new Error("no character named like that in "+dir+(libs.length?" or the character libraries":"")+" (put the file or folder there, or add its library folder in the Blender settings).");
}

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
 // a ready-made character from the library (character_import.py), used as it is: found in the bases folder,
 // a Blender asset library, on disk ("file.blend#Asset" picks one asset), or downloaded
 let baseFile:string|null=null;
 const baseRaw=String(p.base??spec.base??"").trim();
 if(baseRaw){
  const [file,asset]=baseRaw.split(/#(?=[^\\/#]*$)/);
  try{baseFile=await resolveBase(file,context);if(asset)baseFile+="#"+asset;await context.log("Library character: "+path.basename(baseFile)+", used as it is (only placed, sized and given a skeleton if it has none).");}
  catch(e){throw new Error("Library character '"+baseRaw+"' not found: "+(e instanceof Error?e.message:String(e)));}
 }
 await writeJson(path.join(out,"spec.json"),{...spec,sculpt:sculpt==="none"?null:sculpt,base:baseFile?{file:baseFile,...(typeof p.baseOptions==="object"&&p.baseOptions?p.baseOptions:{})}:null});
 await writeJson(optionsPath,options);
 await context.log(baseFile?"Importing the library character in Blender.":"Building the character with MPFB2 in Blender (quality "+options.quality+", pose "+options.pose+", rig "+options.rig+").");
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
 // extras: [{characterId, name}] -> builds copied into crowds where a shot asks for them
 const crowd:{blend:string;name?:string}[]=[];
 for(const c of (Array.isArray(p.crowd)?p.crowd:[]) as Record<string,unknown>[]){
  const blend=c.blendFile?String(c.blendFile):await latestCharacterBlend(String(c.characterId||""));
  if(!blend||!await exists(blend)){await context.log("scene.render: extra "+String(c.name||c.characterId)+" has no build; the crowd is left out.","warn");continue;}
  crowd.push({blend,name:c.name?String(c.name):undefined});
 }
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

export const LOCATIONS=["street","park","bedroom","living_room","kitchen","classroom","office","cafe","shop","hallway","prison_exterior","prison_block","prison_yard","prison_cell"] as const;

/** Scene shots join the job's panel list, so pages.assemble, krita.compose and handoff.prepare use them. */
export interface PanelHead{name:string;x:number;y:number;mouthX:number;mouthY:number;visible:boolean}
export interface PanelEntry{index:number;lines:string|null;tone:string;flat:string;shot?:string;scene?:number;heads?:PanelHead[];line?:{speaker:string;text:string;kind?:string};style?:string;render?:string;mood?:string;
 /** lettering beyond speech: a caption box, sound effects; a fast-motion panel (speed lines) */
 caption?:string;sfx?:string;motion?:boolean;
 /** Blender's character mask and one mask per character (manga/manhwa shots) */
 mask?:string;masks?:{name:string;file:string;skin?:string;hair?:string;coverage?:number}[];
 /** the flat-colour (albedo) render; the line art split into characters and set; the sketch layer (blue pencil and figure construction) */
 albedo?:string;linesCharacters?:string;linesBackground?:string;sketch?:string;shadowsCharacters?:string;drawing?:string;hairLines?:string;muscleLines?:string;strokes?:string;vanishing?:{axis:string;x:number;y:number}[];
 location?:string;timeOfDay?:string;interior?:boolean;
 }
type ShotOut={file:string;tone?:string;lines?:string|null;flat?:string;shot?:string;heads?:PanelHead[];line?:{speaker:string;text:string;kind?:string};caption?:string;sfx?:string;motion?:boolean;style?:string;render?:string;mood?:string;mask?:string;masks?:{name:string;file:string;skin?:string;hair?:string;coverage?:number}[];albedo?:string;linesCharacters?:string;linesBackground?:string;sketch?:string;shadowsCharacters?:string;drawing?:string;hairLines?:string;muscleLines?:string;strokes?:string;vanishing?:{axis:string;x:number;y:number}[]};
async function appendPanels(context:DriverContext,shots:ShotOut[],where:{location?:string;timeOfDay?:string;interior?:boolean}={}){
 const dir=await ensureDir(path.join(context.workspace,"panels"));
 const manifest=path.join(dir,"panels.json");
 const cur=await exists(manifest)?await readJson<{status?:string;panels:PanelEntry[];errors?:string[]}>(manifest):{status:"succeeded",panels:[],errors:[]};
 // a re-run step (resume, retry) replaces the panels it made before, in place, instead of adding copies
 const scene=context.stepIndex+1;
 const at=cur.panels.findIndex(p=>p.scene===scene);
 const kept=cur.panels.filter(p=>p.scene!==scene);
 const fresh:PanelEntry[]=[];
 for(const s of shots)fresh.push({index:0,lines:s.lines??null,tone:s.tone||s.file,flat:s.flat||s.file,scene,
  ...(s.shot?{shot:s.shot}:{}),...(s.heads?{heads:s.heads}:{}),...(s.line?{line:s.line}:{}),
  ...(s.style?{style:s.style}:{}),...(s.render?{render:s.render}:{}),...(s.mood?{mood:s.mood}:{}),...(s.mask?{mask:s.mask}:{}),...(s.masks?{masks:s.masks}:{}),...(s.albedo?{albedo:s.albedo}:{}),...(s.linesCharacters?{linesCharacters:s.linesCharacters}:{}),...(s.linesBackground?{linesBackground:s.linesBackground}:{}),...(s.sketch?{sketch:s.sketch}:{}),...(s.shadowsCharacters?{shadowsCharacters:s.shadowsCharacters}:{}),...(s.drawing?{drawing:s.drawing}:{}),...(s.hairLines?{hairLines:s.hairLines}:{}),...(s.muscleLines?{muscleLines:s.muscleLines}:{}),...(s.strokes?{strokes:s.strokes}:{}),...(s.vanishing?.length?{vanishing:s.vanishing}:{}),
  ...(s.caption?{caption:s.caption}:{}),...(s.sfx?{sfx:s.sfx}:{}),...(s.motion?{motion:true}:{}),...where});
 const insertAt=at<0?kept.length:at; // every panel before the first old one belongs to another step
 cur.panels=[...kept.slice(0,insertAt),...fresh,...kept.slice(insertAt)];
 cur.panels.forEach((p,i)=>{p.index=i+1;});
 cur.status="succeeded";
 await writeJson(manifest,cur);
}

async function renderScene(context:DriverContext){
 const p=context.step.params||{};
 const preset=String(p.preset||p.location||"street");
 // an imported background (set.import) is named by its id, as params.set or as the preset
 const sets=await listSets();
 const imported=sets.find(s=>s.id===String(p.set||""))||sets.find(s=>s.id===preset)||null;
 if(p.set&&!imported)throw new Error("scene.render: no installed set '"+String(p.set)+"'. Installed: "+(sets.map(s=>s.id).join(", ")||"none")+".");
 if(!imported&&!(LOCATIONS as readonly string[]).includes(preset))throw new Error("scene.render: unknown location '"+preset+"'. Use one of: "+LOCATIONS.join(", ")+(sets.length?", or an imported set: "+sets.map(s=>s.id).join(", "):"")+".");
 // characters: [{characterId, name?, spot?, facing?}] -> the newest built .blend of each
 const characters:{blend:string;name?:string;spot?:number;facing?:number}[]=[];
 for(const c of (Array.isArray(p.characters)?p.characters:[]) as Record<string,unknown>[]){
  const blend=c.blendFile?String(c.blendFile):await latestCharacterBlend(String(c.characterId||""));
  if(!blend||!await exists(blend))throw new Error("scene.render: character "+String(c.name||c.characterId)+" has no build yet; run character.build first.");
  characters.push({blend,name:c.name?String(c.name):undefined,...(c.spot!==undefined?{spot:Number(c.spot)}:{}),...(c.facing!==undefined?{facing:Number(c.facing)}:{})});
 }
 // extras: [{characterId, name}] -> builds copied into crowds where a shot asks for them
 const crowd:{blend:string;name?:string}[]=[];
 for(const c of (Array.isArray(p.crowd)?p.crowd:[]) as Record<string,unknown>[]){
  const blend=c.blendFile?String(c.blendFile):await latestCharacterBlend(String(c.characterId||""));
  if(!blend||!await exists(blend)){await context.log("scene.render: extra "+String(c.name||c.characterId)+" has no build; the crowd is left out.","warn");continue;}
  crowd.push({blend,name:c.name?String(c.name):undefined});
 }
 const vertical=context.job.plan.mode==="manhwa";
 const config={preset:imported?imported.id:preset,...(imported?{set:imported.setJson}:{}),timeOfDay:p.timeOfDay||"day",angles:Array.isArray(p.angles)?p.angles:(characters.length?[0]:[0,45,90]),
  characters,crowd,shots:Array.isArray(p.shots)?p.shots:[],staging:p.staging||"conversation",
  quality:context.job.plan.quality,width:Number(p.width)||(vertical?1080:1280),height:Number(p.height)||(vertical?1350:720),seed:Number(p.seed)||7,
  lineArt:context.job.plan.mode==="manga"||context.job.plan.mode==="manhwa",
  // comic look for the shots: webtoon cel shading (manhwa) or an ink plan for B/W pages (manga); "none" keeps the 3D render
  style:p.style==="none"?null:(context.job.plan.mode==="manga"||context.job.plan.mode==="manhwa"?context.job.plan.mode:null)};
 const out=await ensureDir(path.join(context.workspace,"backgrounds",String(context.stepIndex+1).padStart(2,"0")+"-"+preset.replace(/[^a-z_]/g,"")));
 const cfgPath=path.join(out,"scene-config.json");await writeJson(cfgPath,config);
 await context.log((imported?"Staging in the imported set '"+imported.name+"'":"Building location '"+preset+"'")+" ("+config.timeOfDay+") with "+characters.length+" character(s), "+config.angles.length+" establishing angle(s) and "+config.shots.length+" shot(s).");
 await runBlender(context,["--python",script("scene_builder.py"),"--",cfgPath,out],"environment render",60*60*1000);
 const report=await readJson<{status:string;errors:string[];warnings?:string[];renders:string[];shots?:ShotOut[];blend?:string;objects?:number}>(path.join(out,"scene-report.json"));
 if(report.status!=="succeeded")throw new Error("Environment render failed: "+report.errors.join("; "));
 for(const w of report.warnings||[])await context.log(w,"warn");
 await context.addOutputs("backgrounds",report.renders);
 if(report.shots?.length){
  await context.addOutputs("shots",report.shots.map(s=>s.file));
  await appendPanels(context,report.shots,{location:imported?imported.name:preset,timeOfDay:String(config.timeOfDay),...(imported?{interior:imported.interior}:{})});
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

/** set.import: download (Sketchfab, Poly Haven, a link) or take a local file/zip/folder, install it as a set:
 * Blender imports it, finds its units, floor, open floor, standing spots and a camera, and renders a preview. */
async function importSet(context:DriverContext){
 const p=context.step.params||{};
 const source=String(p.source||"").trim();
 if(!source)throw new Error("set.import needs a source: a file, zip or folder on this computer, or a Sketchfab / Poly Haven / download link.");
 const parsed=parseSource(source);
 const name=String(p.name||"").trim()||(parsed.kind==="path"?path.basename(source).replace(/\.[^.]+$/,""):parsed.kind==="polyhaven"?parsed.id:parsed.kind==="sketchfab"?"sketchfab_"+parsed.uid.slice(0,8):"imported set");
 const id=setSlug(String(p.id||name));
 const dir=await ensureDir(path.join(setsDir(),id));
 const settings=await readIntegrationSettings();
 const got=await fetchSource(parsed,path.join(context.workspace,"downloads",id),{sketchfabToken:String(p.sketchfabToken||settings.blender.options?.sketchfabToken||""),log:m=>context.log(m)});
 const opts={name,aliases:Array.isArray(p.aliases)?p.aliases.map(String):String(p.aliases||"").split(",").map(x=>x.trim()).filter(Boolean),
  ...(p.interior!==undefined&&p.interior!==""?{interior:p.interior===true||p.interior==="true"||p.interior==="yes"}:{}),
  ...(Number(p.scale)>0?{scale:Number(p.scale)}:{}),keepLights:p.keepLights!==false,sourceLabel:got.label};
 const optsPath=path.join(context.workspace,"downloads",id+"-options.json");await writeJson(optsPath,opts);
 await context.log("Installing '"+name+"' as set '"+id+"': importing into Blender, measuring floor, spots and camera.");
 await runBlender(context,["--python",script("set_import.py"),"--","install",got.local,dir,optsPath],"set import",60*60*1000);
 const res=await readJson<{ok:boolean;error?:string;set?:{name:string;scale:number;interior:boolean;walkable:number;triangles:number;size:number[];preview?:string;previewError?:string}}>(path.join(dir,"set-install-result.json"));
 if(!res.ok||!res.set)throw new Error("Set import failed: "+(res.error||"unknown error"));
 const s=res.set;
 await context.log("Installed set '"+id+"': "+s.triangles+" triangles, "+s.size.join(" × ")+" m after scaling ×"+s.scale+", "+(s.interior?"interior":"exterior")+", "+s.walkable+" open floor samples. Name it in a prompt (\""+name+"\""+(opts.aliases.length?" or "+opts.aliases.map(a=>"\""+a+"\"").join(", "):"")+") to shoot scenes there.");
 if(s.previewError)await context.log("No preview render: "+s.previewError,"warn");
 if(s.preview)await context.addOutputs("sets",[path.join(dir,s.preview)]);
}

registerIntegrationDriver("blender",{
 async execute(context){
  const action=context.step.action;
  if(action==="mpfb.probe")return probe(context);
  if(action==="character.build")return buildCharacter(context);
  if(action==="panels.render")return renderPanels(context);
  if(action==="scene.render")return renderScene(context);
  if(action==="animation.render")return renderAnimation(context);
  if(action==="pages.compose")return composePages(context);
  if(action==="set.import")return importSet(context);
  const text=(context.step.title+" "+context.step.description).toLowerCase();
  if(!action&&(text.includes("probe mpfb2")||text.includes("inspect mpfb2 installation")))return probe(context);
  throw new Error("Blender step has no supported action. Supported: mpfb.probe, character.build, panels.render, scene.render, animation.render, pages.compose, set.import.");
 }
});
