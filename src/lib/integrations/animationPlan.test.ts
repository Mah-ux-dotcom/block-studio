import test from "node:test";
import assert from "node:assert/strict";
import { editDecision, estimateTimeline, muxGraph, sliceTimeline, toAss, wordCaptions } from "./animationPlan";

const cues=[
 {index:1,speaker:"Mara",text:"Did you see the new kid?",start:0,end:1.3},
 {index:2,speaker:"Kai",text:"Yeah, he sits next to me.",start:1.7,end:3.03},
 {index:3,speaker:"Kai",text:"Want to get coffee tomorrow?",start:3.43,end:4.87},
];

test("estimated timing grows with the line and keeps gaps",()=>{
 const t=estimateTimeline([{speaker:"A",text:"Hi"},{speaker:"B",text:"x".repeat(70)}],0.4);
 assert.equal(t[0].start,0);assert.equal(t[0].end,1.2);
 assert.equal(t[1].start,1.6);assert.equal(t[1].end,6.6);
});

test("a scene's slice is rebased to zero",()=>{
 const s=sliceTimeline(cues,[2,3])!;
 assert.equal(s.from,1.7);assert.equal(s.to,4.87);
 assert.deepEqual(s.cues.map(c=>[c.start,c.end]),[[0,1.33],[1.73,3.17]]);
 assert.equal(sliceTimeline(cues,[9]),null);
 assert.equal(sliceTimeline(cues,undefined)!.cues.length,3);
});

test("subtitles land after each clip's intro on the finished video's clock",()=>{
 const clips=[
  {framesDir:"/a",fps:24,frames:24*6,audioOffset:3,audio:{from:0,to:1.3},cues:[1]},
  {framesDir:"/b",fps:24,frames:24*8,audioOffset:3,audio:{from:1.7,to:4.87},cues:[2,3]},
 ];
 const e=editDecision(clips,cues);
 assert.equal(e.duration,14);
 assert.deepEqual(e.clips.map(c=>c.at),[0,6]);
 assert.deepEqual(e.subtitles.map(s=>[s.index,s.start,s.end]),[[1,3,4.3],[2,9,10.33],[3,10.73,12.17]]);
});

test("mux graph delays and trims each clip's dialogue, or uses silence",()=>{
 const g=muxGraph([{length:6,audioOffset:3,audio:{from:0,to:1.3}},{length:4,audioOffset:3,audio:null}],2,"video.srt");
 assert.ok(g.includes("[2:a]atrim=start=0.000:end=1.300"));
 assert.ok(g.includes("adelay=3000|3000,apad,atrim=end=6.000[a0]"));
 assert.ok(g.includes("anullsrc=r=44100:cl=stereo,atrim=end=4.000[a1]"));
 assert.ok(g.includes("[v0][a0][v1][a1]concat=n=2:v=1:a=1[vc][ac]"));
 assert.ok(g.endsWith("[vc]subtitles=video.srt:force_style='Fontsize=22,Outline=2,MarginV=28'[vout]"));
 assert.ok(muxGraph([{length:2,audioOffset:0,audio:null}],null,null).endsWith("[vc]null[vout]"));
});

test("word captions split each cue's time across its words",()=>{
 const w=wordCaptions([cues[0]]);
 assert.deepEqual(w.map(x=>x.text),["Did","you","see","the","new","kid?"]);
 assert.equal(w[0].start,0);
 assert.ok(Math.abs(w[w.length-1].end-1.3)<0.01);
 for(let i=1;i<w.length;i++) assert.ok(Math.abs(w[i].start-w[i-1].end)<0.002);
 assert.ok((w[5].end-w[5].start)>(w[1].end-w[1].start)); // longer word, longer on screen
});

test("ASS captions: one big outlined line per word, sized to the frame",()=>{
 const ass=toAss([{start:0,end:0.5,text:"Hi{x}"},{start:61.25,end:62,text:"there"}],1080,1920);
 assert.match(ass,/PlayResX: 1080/);
 assert.match(ass,/Style: Word,Segoe UI Black,113,/);
 assert.match(ass,/Dialogue: 0,0:00:00\.00,0:00:00\.50,Word,,0,0,0,,\{\\fad\(40,0\)\}Hix/);
 assert.match(ass,/0:01:01\.25,0:01:02\.00/);
});

test("music is ducked under the voices and mixed after the cut",()=>{
 const g=muxGraph([{length:2,audioOffset:0,audio:{from:0,to:1}}],1,null,{music:2});
 assert.match(g,/\[2:a\].*\[bed\]/);assert.match(g,/\[bed\]\[key\]sidechaincompress/);assert.match(g,/\[mix\]/);
 assert.doesNotMatch(muxGraph([{length:2,audioOffset:0,audio:null}],null,null),/amix/);
});

test("glow grade sits between concat and the captions",()=>{
 const g=muxGraph([{length:2,audioOffset:0,audio:null}],null,"video.ass",{glow:true,height:1920});
 assert.match(g,/concat=n=1.*\[vc\]\[ac\];\[vc\]format=gbrp,split/);
 assert.match(g,/gblur=sigma=23/);
 assert.match(g,/\[vl\]subtitles=video\.ass\[vout\]/);
 assert.doesNotMatch(muxGraph([{length:2,audioOffset:0,audio:null}],null,null),/gblur/);
});
