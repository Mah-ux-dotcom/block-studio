import fs from "node:fs/promises";
import path from "node:path";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { runProcess, tail } from "./proc";
import { ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import type { DriverContext } from "../jobs/worker";
import { editDecision, muxGraph, toAss, wordCaptions, type ClipInfo, type Cue } from "./animationPlan";
import { assembleStory } from "./storyVideo";

/** Width and height of a PNG from its header (no decoding). */
async function pngSize(file:string):Promise<{w:number;h:number}|null>{
 try{const fh=await fs.open(file,"r");try{const b=Buffer.alloc(24);await fh.read(b,0,24,0);
  if(b.toString("ascii",1,4)!=="PNG")return null;return {w:b.readUInt32BE(16),h:b.readUInt32BE(20)};}finally{await fh.close();}}
 catch{return null;}
}

export interface DialogueLine { speaker: string; text: string; voice?: string; }
interface LineFile { index:number; speaker:string; text:string; file:string; duration?:number; }

// ---------------------------------------------------------------- Piper
export function sanitizeLines(raw:unknown):DialogueLine[]{
 if(!Array.isArray(raw))throw new Error("tts.lines needs params.lines: [{speaker, text}].");
 const lines=raw.map((l,i)=>{const o=(l||{}) as Record<string,unknown>;const text=String(o.text??"").replace(/\s+/g," ").trim();
  if(!text)throw new Error("Dialogue line "+(i+1)+" is empty.");if(text.length>2000)throw new Error("Dialogue line "+(i+1)+" is longer than 2000 characters.");
  return {speaker:String(o.speaker??"Narrator").slice(0,60)||"Narrator",text,voice:o.voice?String(o.voice):undefined};});
 if(!lines.length)throw new Error("No dialogue lines were given.");if(lines.length>500)throw new Error("At most 500 lines per step.");
 return lines;
}

/** Parse "Speaker: text" script lines; lines without a speaker go to the Narrator. */
export function parseScript(script:string):DialogueLine[]{
 return script.split(/\r?\n/).map(l=>l.trim()).filter(Boolean).map(l=>{const m=l.match(/^([^:]{1,40}):\s*(.+)$/);return m?{speaker:m[1].trim(),text:m[2].trim()}:{speaker:"Narrator",text:l};});
}

async function synthesise(context:DriverContext){
 const p=context.step.params||{};
 const lines=sanitizeLines(p.lines);
 const settings=await readIntegrationSettings();
 const exe=settings.piper.executablePath||"piper";
 const defaultVoice=settings.piper.options?.voiceModel||"";
 const voices=(p.voices&&typeof p.voices==="object"?p.voices:{}) as Record<string,string>;
 const lengthScale=Math.min(2,Math.max(0.5,Number(p.lengthScale)||1));
 const out=await ensureDir(path.join(context.workspace,"audio"));
 const results:LineFile[]=[];
 if(typeof p.lively==="string"&&p.lively){
  // the lively narrator speaks all lines in one go, because loading it takes a few seconds
  if(!/^[a-z]{2}_[a-z]+$/.test(p.lively))throw new Error("Unknown lively voice: "+p.lively);
  const folder=settings.piper.options?.livelyFolder||"";
  if(!folder||!await exists(path.join(folder,"model.onnx")))throw new Error("The lively narrator is not set up yet: see STORY_VIDEOS.md, then set its folder under Studios & integrations → Piper.");
  const files=lines.map((_,i)=>path.join(out,"line-"+String(i+1).padStart(3,"0")+".wav"));
  const r=await runProcess(context,settings.piper.options?.livelyPython||"python",[path.join(process.cwd(),"tools","lively_voice.py"),"--folder",folder],{input:JSON.stringify({voice:p.lively,speed:1.16/lengthScale,lines:lines.map((l,i)=>({text:l.text,file:files[i]}))}),timeoutMs:30*60*1000,label:"Lively narrator"});
  for(const [i,l] of lines.entries()){if(r.code!==0||!await exists(files[i]))throw new Error("The lively narrator failed: "+tail(r.stderr||r.stdout));results.push({index:i+1,speaker:l.speaker,text:l.text,file:files[i]});}
  await writeJson(path.join(out,"lines.json"),results);
  await context.addOutputs("audio",files);
  await context.log("Recorded "+lines.length+" lines with the lively narrator ("+p.lively+").");
  return;
 }
 for(const [i,line] of lines.entries()){
  if(await context.isCancelled())throw new Error("Cancelled.");
  const model=line.voice||voices[line.speaker]||defaultVoice;
  if(!model)throw new Error("No Piper voice model configured. Set it under Studios & integrations → Piper → Voice model (.onnx).");
  if(!await exists(model))throw new Error("Piper voice model not found: "+model);
  const file=path.join(out,"line-"+String(i+1).padStart(3,"0")+".wav");
  const r=await runProcess(context,exe,["--model",model,"--output_file",file,"--length_scale",String(lengthScale)],{input:line.text+"\n",timeoutMs:5*60*1000,label:"Piper"});
  if(r.code!==0||!await exists(file))throw new Error("Piper failed on line "+(i+1)+": "+tail(r.stderr||r.stdout));
  results.push({index:i+1,speaker:line.speaker,text:line.text,file});
  await context.log("Synthesised line "+(i+1)+"/"+lines.length+" ("+line.speaker+").");
 }
 await writeJson(path.join(out,"lines.json"),results);
 await context.addOutputs("audio",results.map(r=>r.file));
}

registerIntegrationDriver("piper",{async execute(context){
 if(context.step.action==="tts.lines")return synthesise(context);
 throw new Error("Piper step has no supported action. Supported: tts.lines.");
}});

// ---------------------------------------------------------------- FFmpeg
async function ffmpegPaths(){
 const settings=await readIntegrationSettings();
 const ffmpeg=settings.ffmpeg.executablePath||"ffmpeg";
 // ffprobe ships next to ffmpeg in every full build; with a bare command, rely on PATH.
 const ffprobe=path.dirname(ffmpeg)==="."?"ffprobe":path.join(path.dirname(ffmpeg),path.basename(ffmpeg).replace(/^ffmpeg/i,"ffprobe"));
 return {ffmpeg,ffprobe};
}
export async function ffmpeg(context:DriverContext,args:string[],opts:{cwd?:string;label:string;timeoutMs?:number}){
 const {ffmpeg:exe}=await ffmpegPaths();
 const r=await runProcess(context,exe,["-hide_banner","-loglevel","error","-y",...args],{cwd:opts.cwd,label:"FFmpeg ("+opts.label+")",timeoutMs:opts.timeoutMs});
 if(r.code!==0)throw new Error("FFmpeg "+opts.label+" failed: "+tail(r.stderr||r.stdout));
}
async function duration(context:DriverContext,file:string){
 const {ffprobe}=await ffmpegPaths();
 const r=await runProcess(context,ffprobe,["-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",file],{label:"ffprobe",timeoutMs:60000});
 const d=Number(r.stdout.trim());if(r.code!==0||!Number.isFinite(d))throw new Error("ffprobe could not read the duration of "+file);
 return d;
}

export function srtTime(seconds:number){
 const ms=Math.max(0,Math.round(seconds*1000));const h=Math.floor(ms/3600000),m=Math.floor(ms/60000)%60,s=Math.floor(ms/1000)%60,r=ms%1000;
 const p=(n:number,w=2)=>String(n).padStart(w,"0");return p(h)+":"+p(m)+":"+p(s)+","+p(r,3);
}
/** Subtitle cues from line durations: each line starts after the previous one plus the gap. */
export function buildTimeline(lines:{speaker:string;text:string;duration:number}[],gap:number){
 let t=0;return lines.map((l,i)=>{const start=t;const end=t+l.duration;t=end+gap;return {index:i+1,speaker:l.speaker,text:l.text,start,end};});
}
export function toSrt(cues:{index:number;speaker:string;text:string;start:number;end:number}[]){
 return cues.map(c=>c.index+"\n"+srtTime(c.start)+" --> "+srtTime(c.end)+"\n"+(c.speaker&&c.speaker!=="Narrator"?c.speaker+": ":"")+c.text+"\n").join("\n");
}

async function assembleAudio(context:DriverContext){
 const p=context.step.params||{};const gap=Math.min(5,Math.max(0,Number(p.gapSeconds??0.4)));
 const dir=path.join(context.workspace,"audio");
 if(!await exists(path.join(dir,"lines.json")))throw new Error("audio.assemble needs synthesised lines: run a Piper tts.lines step first.");
 const lines=await readJson<LineFile[]>(path.join(dir,"lines.json"));
 for(const l of lines)l.duration=await duration(context,l.file);
 const cues=buildTimeline(lines.map(l=>({speaker:l.speaker,text:l.text,duration:l.duration!})),gap);
 const inputs=lines.flatMap(l=>["-i",l.file]);
 const chains=lines.map((_,i)=>"["+i+":a]aresample=44100,aformat=channel_layouts=mono,apad=pad_dur="+(i<lines.length-1?gap:0)+"[a"+i+"]").join(";");
 const graph=chains+";"+lines.map((_,i)=>"[a"+i+"]").join("")+"concat=n="+lines.length+":v=0:a=1[out]";
 const wav=path.join(dir,"dialogue.wav");
 await ffmpeg(context,[...inputs,"-filter_complex",graph,"-map","[out]",wav],{label:"dialogue assembly"});
 await fs.writeFile(path.join(dir,"dialogue.srt"),toSrt(cues),"utf8");
 await writeJson(path.join(dir,"timeline.json"),cues);
 await context.addOutputs("audio",[wav,path.join(dir,"dialogue.srt")]);
 await context.log("Dialogue track: "+lines.length+" lines, "+(cues.at(-1)?.end??0).toFixed(1)+" s.");
}

/** Rendered animation clips (animation.render) + the dialogue track -> one finished video. */
async function assembleAnimation(context:DriverContext,clipsPath:string){
 const p=context.step.params||{};
 const clips=await readJson<ClipInfo[]>(clipsPath);
 if(!clips.length)throw new Error("No animation clips were rendered in this job.");
 const dir=await ensureDir(path.join(context.workspace,"audio"));
 const wav=path.join(dir,"dialogue.wav");const hasDialogue=await exists(wav);
 const timelinePath=path.join(dir,"timeline.json");
 const cues=await exists(timelinePath)?await readJson<Cue[]>(timelinePath):[];
 const edl=editDecision(clips,cues);
 const burn=p.burnSubtitles!==false&&edl.subtitles.length>0;
 if(edl.subtitles.length)await fs.writeFile(path.join(dir,"video.srt"),toSrt(edl.subtitles),"utf8");
 // frame size from the first clip (vertical short or wide), for the caption and glow scale
 const size=await pngSize(path.join(edl.clips[0].framesDir,"frame_0001.png"));
 const captions=String(p.captions||(size&&size.h>size.w?"words":"lines"));
 let subFile:string|null=null;
 if(burn&&captions==="words"&&size){await fs.writeFile(path.join(dir,"video.ass"),toAss(wordCaptions(edl.subtitles),size.w,size.h),"utf8");subFile="video.ass";}
 else if(burn&&captions!=="none")subFile="video.srt";
 const inputs=edl.clips.flatMap(c=>["-framerate",String(c.fps),"-start_number","1","-i",path.join(c.framesDir,"frame_%04d.png")]);
 const graph=muxGraph(edl.clips,hasDialogue?edl.clips.length:null,subFile,{glow:p.glow!==false,height:size?.h});
 const outDir=await ensureDir(path.join(context.workspace,"video"));const out=path.join(outDir,"final.mp4");
 const fps=String(edl.clips[0].fps);
 await ffmpeg(context,[...inputs,...(hasDialogue?["-i",wav]:[]),"-filter_complex",graph,"-map","[vout]","-map","[ac]","-r",fps,
  "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",out],{cwd:dir,label:"animation assembly",timeoutMs:2*60*60*1000});
 const fin=path.join(await ensureDir(path.join(context.workspace,"final","blender")),"animation.mp4");await fs.copyFile(out,fin);
 await context.addOutputs("video",[fin,...(edl.subtitles.length?[path.join(dir,"video.srt")]:[])]);
 await context.log("Finished video: "+edl.clips.length+" clip(s), "+edl.duration.toFixed(1)+" s"+(hasDialogue?", with dialogue":", silent (no dialogue.wav)")+(subFile?(subFile.endsWith(".ass")?" and word-by-word captions":" and burned-in subtitles"):"")+(p.glow!==false?", warm glow grade":"")+".");
}

async function assembleVideo(context:DriverContext){
 const p=context.step.params||{};let video=String(p.video||"");
 const clipsPath=path.join(context.workspace,"animation","clips.json");
 if(p.recording){ // a recording obs.record made in this job (recordings/<label>.*)
  const dir=path.join(context.workspace,"recordings");const label=String(p.recording).replace(/[^\w-]/g,"");
  const hit=(await exists(dir))?(await fs.readdir(dir)).find(f=>path.parse(f).name===label&&!f.endsWith(".json")):undefined;
  if(!hit)throw new Error("No OBS recording \""+label+"\" in this job (the obs.record step before this one did not save one here).");
  video=path.join(dir,hit);
 }
 if(!video&&await exists(clipsPath))return assembleAnimation(context,clipsPath);
 if(!video||!path.isAbsolute(video))throw new Error("video.assemble needs rendered animation clips (an animation.render step) or params.video: the absolute path of a recorded clip (e.g. a Roblox Studio screen recording).");
 if(!await exists(video))throw new Error("Recording not found: "+video);
 const dir=path.join(context.workspace,"audio");const wav=path.join(dir,"dialogue.wav");const hasDialogue=await exists(wav);
 const outDir=await ensureDir(path.join(context.workspace,"video"));const out=path.join(outDir,"final.mp4");
 const burn=p.burnSubtitles!==false&&await exists(path.join(dir,"dialogue.srt"));
 const args=["-i",video,...(hasDialogue?["-i",wav]:[]),"-map","0:v:0",...(hasDialogue?["-map","1:a:0"]:["-map","0:a?"]),
  ...(burn?["-vf","subtitles=dialogue.srt"]:[]),"-c:v","libx264","-preset","medium","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k",out];
 // cwd = audio folder so the subtitles filter gets a plain relative name (Windows drive letters break its parser).
 await ffmpeg(context,args,{cwd:dir,label:"video assembly",timeoutMs:2*60*60*1000});
 await context.addOutputs("video",[out]);
 if(!hasDialogue)await context.log("No dialogue.wav in this job; kept the recording's own audio.","warn");
}

export interface PageLayout{pages:{panels:number[];positions:{x:number;y:number;w:number;h:number}[];width:number;height:number}[]}
/** Manga: grid pages. Manhwa: one tall strip per chunk of panels. Pure function, unit-tested. */
export function layoutPages(count:number,layout:"manga"|"manhwa",opts:{columns?:number;gutter?:number;pageWidth?:number;pageHeight?:number;panelAspect?:number;perStrip?:number}={}):PageLayout{
 const gutter=opts.gutter??24;
 if(layout==="manhwa"){
  const width=opts.pageWidth??1080;const h=Math.round(width*(opts.panelAspect??1.25));const per=opts.perStrip??8;const pages=[];
  for(let s=0;s<count;s+=per){const ids=Array.from({length:Math.min(per,count-s)},(_,k)=>s+k);
   pages.push({panels:ids,positions:ids.map((_,k)=>({x:0,y:k*(h+gutter*4),w:width,h})),width,height:ids.length*h+(ids.length-1)*gutter*4});}
  return {pages};
 }
 const cols=Math.max(1,Math.min(3,opts.columns??2));const W=opts.pageWidth??1654,H=opts.pageHeight??2339;const margin=90;const rows=3;
 const cw=Math.floor((W-2*margin-(cols-1)*gutter)/cols);const per=cols*rows;const pages=[];
 for(let s=0;s<count;s+=per){const ids=Array.from({length:Math.min(per,count-s)},(_,k)=>s+k);
  // rows fill the page height for however many panels this page holds
  const used=Math.max(1,Math.ceil(ids.length/cols));const ch=Math.floor((H-2*margin-(used-1)*gutter)/used);
  pages.push({panels:ids,positions:ids.map((_,k)=>({x:margin+(k%cols)*(cw+gutter),y:margin+Math.floor(k/cols)*(ch+gutter),w:cw,h:ch})),width:W,height:H});}
 return {pages};
}

async function assemblePages(context:DriverContext){
 const p=context.step.params||{};
 const layout:"manga"|"manhwa"=p.layout==="manhwa"||(!p.layout&&context.job.plan.mode==="manhwa")?"manhwa":"manga";
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("pages.assemble needs rendered panels: run a Blender panels.render step first.");
 const panels=(await readJson<{panels:{flat:string}[]}>(manifest)).panels.map(x=>x.flat);
 const plan=layoutPages(panels.length,layout,{columns:Number(p.columns)||undefined,gutter:Number(p.gutter)||undefined});
 const outDir=await ensureDir(path.join(context.workspace,"pages"));const written:string[]=[];
 for(const [n,page] of plan.pages.entries()){
  const inputs=page.panels.flatMap(i=>["-i",panels[i]]);
  const scaled=page.positions.map((pos,k)=>"["+k+":v]scale="+pos.w+":"+pos.h+":force_original_aspect_ratio=increase,crop="+pos.w+":"+pos.h+",drawbox=x=0:y=0:w=iw:h=ih:color=black:t=5[p"+k+"]").join(";");
  let graph=scaled+";color=c=white:s="+page.width+"x"+page.height+":d=1[bg0]";
  page.positions.forEach((pos,k)=>{graph+=";[bg"+k+"][p"+k+"]overlay=x="+pos.x+":y="+pos.y+"[bg"+(k+1)+"]";});
  const file=path.join(outDir,(layout==="manhwa"?"strip-":"page-")+String(n+1).padStart(2,"0")+".png");
  await ffmpeg(context,[...inputs,"-filter_complex",graph,"-map","[bg"+page.positions.length+"]","-frames:v","1",file],{label:"page layout"});
  written.push(file);
 }
 await context.addOutputs("pages",written);
 await context.log("Assembled "+written.length+" "+(layout==="manhwa"?"strip(s)":"page(s)")+" from "+panels.length+" panels.");
}

registerIntegrationDriver("ffmpeg",{async execute(context){
 const a=context.step.action;
 if(a==="audio.assemble")return assembleAudio(context);
 if(a==="video.assemble")return assembleVideo(context);
 if(a==="pages.assemble")return assemblePages(context);
 if(a==="story.assemble")return assembleStory(context,(args,cwd)=>ffmpeg(context,args,{cwd,label:"story assembly",timeoutMs:2*60*60*1000}));
 throw new Error("FFmpeg step has no supported action. Supported: audio.assemble, video.assemble, pages.assemble, story.assemble.");
}});
