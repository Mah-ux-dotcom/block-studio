"use client";
import { useState } from "react";
import { PageShell, Notice, QualitySelect, card, input, label, primary, useJobLauncher } from "@/components/ui";
import { parseDialogue } from "@/lib/script";

export default function AudioPage(){
 const [script,setScript]=useState("Narrator: It had rained in this town for three days.\nRook: Where were you last night?\nMara: Out. Looking for the same thing you are.");
 const [gap,setGap]=useState(0.4),[speed,setSpeed]=useState(1),[video,setVideo]=useState(""),[quality,setQuality]=useState("standard");
 const job=useJobLauncher();const lines=parseDialogue(script);
 async function go(){
  const steps=[{action:"tts.lines",title:"Speak "+lines.length+" dialogue lines with Piper",params:{lines,lengthScale:speed}},
   {action:"audio.assemble",title:"Assemble dialogue track and subtitles",params:{gapSeconds:gap}}];
  if(video.trim())steps.push({action:"video.assemble",title:"Combine recording, dialogue and subtitles",params:{video:video.trim(),burnSubtitles:true} as never});
  await job.launch({mode:"custom",quality,summary:"Dialogue audio ("+lines.length+" lines)"+(video?" + video":""),prompt:script,steps});
 }
 return <PageShell kicker="Audio / Piper + FFmpeg" title="Dialogue audio" intro="Write one line per row as “Speaker: text”. Piper speaks each line locally; FFmpeg joins them with pauses into dialogue.wav and writes matching dialogue.srt subtitles. Add a recording to get a finished MP4. Needs Piper with a voice model and FFmpeg (Studios & integrations).">
  <section className={card+" mt-7"}>
   <label className={label}>Script<textarea rows={10} value={script} onChange={e=>setScript(e.target.value)} className={input+" font-mono leading-6"}/></label>
   <p className="mt-2 text-xs text-mist-500">{lines.length} lines · speakers: {Array.from(new Set(lines.map(l=>l.speaker))).join(", ")||"none"}</p>
   <div className="mt-4 grid gap-3 sm:grid-cols-3">
    <label className={label}>Pause between lines (s)<input type="number" step="0.1" min="0" max="5" value={gap} onChange={e=>setGap(Number(e.target.value))} className={input}/></label>
    <label className={label}>Speech length (1 = normal, 1.2 = slower)<input type="number" step="0.05" min="0.5" max="2" value={speed} onChange={e=>setSpeed(Number(e.target.value))} className={input}/></label>
    <QualitySelect value={quality} onChange={setQuality}/>
   </div>
   <label className={label+" mt-4"}>Optional: recording to combine (absolute path to .mp4/.mkv, e.g. your Roblox Studio capture)<input value={video} onChange={e=>setVideo(e.target.value)} placeholder="C:\Users\you\Videos\scene1.mp4" className={input}/></label>
   <button disabled={job.busy||!lines.length} onClick={go} className={primary+" mt-5"}>Queue audio job</button>
   <Notice text={job.message}/>
  </section>
 </PageShell>;
}
