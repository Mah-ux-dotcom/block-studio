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
async function ffmpeg(context:DriverContext,args:string[],opts:{cwd?:string;label:string;timeoutMs?:number}){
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
 const effects=edl.clips.flatMap(c=>c.sfx?["-i",c.sfx]:[]);
 let next=edl.clips.length+(hasDialogue?1:0);
 const graph=muxGraph(edl.clips.map(c=>c.sfx?{...c,sfxInput:next++}:c),hasDialogue?edl.clips.length:null,subFile,{glow:p.glow!==false,height:size?.h});
 const outDir=await ensureDir(path.join(context.workspace,"video"));const out=path.join(outDir,"final.mp4");
 const fps=String(edl.clips[0].fps);
 await ffmpeg(context,[...inputs,...(hasDialogue?["-i",wav]:[]),...effects,"-filter_complex",graph,"-map","[vout]","-map","[ac]","-r",fps,
  "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",out],{cwd:dir,label:"animation assembly",timeoutMs:2*60*60*1000});
 const fin=path.join(await ensureDir(path.join(context.workspace,"final","blender")),"animation.mp4");await fs.copyFile(out,fin);
 await context.addOutputs("video",[fin,...(edl.subtitles.length?[path.join(dir,"video.srt")]:[])]);
 await context.log("Finished video: "+edl.clips.length+" clip(s), "+edl.duration.toFixed(1)+" s"+(hasDialogue?", with dialogue":effects.length?", no dialogue":", silent (no dialogue.wav)")+(effects.length?" and sound effects":"")+(subFile?(subFile.endsWith(".ass")?" and word-by-word captions":" and burned-in subtitles"):"")+(p.glow!==false?", warm glow grade":"")+".");
}

async function assembleVideo(context:DriverContext){
 const p=context.step.params||{};const video=String(p.video||"");
 const clipsPath=path.join(context.workspace,"animation","clips.json");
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

/** Where to cut a strip into slices no taller than max: in the blank gaps between panels when there is one in
 * reach, else through the art. blank[y]: row y has a single colour. */
export function planSlices(blank:boolean[],max=1280):{y:number;h:number;clean:boolean}[]{
 const out:{y:number;h:number;clean:boolean}[]=[];let y=0;
 while(blank.length-y>max){
  let cut=-1;
  for(let e=y+max;e>y+max*0.35;e--)if(blank[e-1]){let s=e;while(s-1>y&&blank[s-2])s--;cut=Math.floor((s+e)/2);break;}
  const clean=cut>y;if(!clean)cut=y+max;
  out.push({y,h:cut-y,clean});y=cut;
 }
 out.push({y,h:blank.length-y,clean:true});return out;
}
const SLICE={width:800,height:1280,bytes:2*1024*1024,total:20*1024*1024,images:100}; // WEBTOON CANVAS limits
/** The newest version of every page: the artist's, then Krita's, then Blender's. */
export async function newestPages(workspace:string):Promise<{n:number;file:string;from:string}[]>{
 const pages=new Map<number,{n:number;file:string;from:string}>();
 const take=async(dir:string,from:string,re:RegExp)=>{
  if(!await exists(dir))return;
  const found:{n:number;file:string;at:number}[]=[];
  for(const f of await fs.readdir(dir)){const m=f.match(re);if(m)found.push({n:Number(m[1]),file:path.join(dir,f),at:(await fs.stat(path.join(dir,f))).mtimeMs});}
  for(const f of found.sort((a,b)=>a.at-b.at))pages.set(f.n,{n:f.n,file:f.file,from});
 };
 await take(path.join(workspace,"pages"),"FFmpeg",/^(?:page|strip)-(\d+)\.png$/);
 await take(path.join(workspace,"comic"),"Blender",/^page-(\d+)\.png$/);
 await take(path.join(workspace,"final","krita"),"Krita",/^page-(\d+)\.png$/);
 const known=new Set(pages.keys());
 const folders=path.join(workspace,"finished-folders.json");
 const artist:{n:number;file:string;from:string;at:number}[]=[];
 if(await exists(folders))for(const d of await readJson<{app:string;dir:string}[]>(folders)){
  if(!await exists(d.dir))continue;
  for(const f of await fs.readdir(d.dir)){const m=f.match(/page-(\d+)[^\d]*\.(?:png|jpe?g|psd)$/i);
   if(m&&known.has(Number(m[1])))artist.push({n:Number(m[1]),file:path.join(d.dir,f),from:d.app,at:(await fs.stat(path.join(d.dir,f))).mtimeMs});}
 }
 for(const a of artist.sort((x,y)=>x.at-y.at))pages.set(a.n,{n:a.n,file:a.file,from:a.from});
 return [...pages.values()].sort((a,b)=>a.n-b.n);
}
async function publish(context:DriverContext){
 const pages=await newestPages(context.workspace);
 if(!pages.length)throw new Error("publish.export needs finished pages: run pages.compose first.");
 const layoutPath=path.join(context.workspace,"comic","layout.json");
 const manhwa=await exists(layoutPath)?(await readJson<{pages:{mode:string}[]}>(layoutPath)).pages[0]?.mode==="manhwa":context.job.plan.mode==="manhwa";
 const out=path.join(context.workspace,"final","publish");
 await fs.rm(out,{recursive:true,force:true});await ensureDir(out); // this step's own folder
 const files:string[]=[];let number=0,through=0,total=0;
 for(const p of pages){
  await context.log("Page "+p.n+": using "+(p.from==="Clip Studio Paint"||p.from==="Procreate"?"your finished drawing from "+p.from:p.from+"'s version")+".");
  // see-through areas become white paper
  const flat=path.join(out,"_page.png");
  const paper=(scale:string)=>"[0:v]"+scale+"format=rgba,split[a][b];[b]drawbox=c=white:t=fill:replace=1[w];[w][a]overlay=format=rgb,format=rgb24[out]";
  await ffmpeg(context,["-i",p.file,"-filter_complex",paper(manhwa?"scale="+SLICE.width+":-1:flags=lanczos,":""),"-map","[out]","-frames:v","1",flat],{label:"page "+p.n});
  const size=await pngSize(flat);if(!size)throw new Error("Could not read page "+p.n+": "+p.file);
  if(!manhwa){const dst=path.join(out,"page-"+String(p.n).padStart(3,"0")+".png");await fs.rename(flat,dst);files.push(dst);total+=(await fs.stat(dst)).size;continue;}
  const raw=path.join(out,"_page.gray");
  await ffmpeg(context,["-i",flat,"-pix_fmt","gray","-f","rawvideo",raw],{label:"page rows"});
  const px=await fs.readFile(raw);const blank:boolean[]=[];
  for(let y=0;y<size.h;y++){let lo=255,hi=0;for(let i=y*size.w;i<(y+1)*size.w;i++){const v=px[i];if(v<lo)lo=v;if(v>hi)hi=v;}blank.push(hi-lo<6);}
  for(const s of planSlices(blank,SLICE.height)){
   const dst=path.join(out,String(++number).padStart(3,"0")+".jpg");if(!s.clean)through++;
   for(const q of ["2","4","7","11"]){
    await ffmpeg(context,["-i",flat,"-vf","crop="+size.w+":"+s.h+":0:"+s.y,"-frames:v","1","-q:v",q,dst],{label:"slice "+number});
    if((await fs.stat(dst)).size<=SLICE.bytes)break;
   }
   files.push(dst);total+=(await fs.stat(dst)).size;
  }
  await fs.rm(flat);await fs.rm(raw);
 }
 if(manhwa&&through)await context.log(through+" slice(s) cut through a panel, because it is taller than "+SLICE.height+" px. Readers will not see a gap, but check them.","warn");
 if(manhwa&&(files.length>SLICE.images||total>SLICE.total))await context.log("This is "+files.length+" images, "+(total/1048576).toFixed(1)+" MB. WEBTOON takes 100 images and 20 MB per episode: split it into two.","warn");
 await context.addOutputs("publish",files);
 await context.log("Publish-ready: "+files.length+(manhwa?" slice(s) of at most 800 x 1280 px":" page(s)")+", "+(total/1048576).toFixed(1)+" MB, in "+out+". Read them through once before you upload.");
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
 if(a==="publish.export")return publish(context);
 if(a==="story.assemble")return assembleStory(context,(args,cwd)=>ffmpeg(context,args,{cwd,label:"story assembly",timeoutMs:2*60*60*1000}));
 throw new Error("FFmpeg step has no supported action. Supported: audio.assemble, video.assemble, pages.assemble, publish.export, story.assemble.");
}});
