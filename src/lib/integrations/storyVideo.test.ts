import test from "node:test";
import assert from "node:assert/strict";
import { storyCaptions, storyGraph } from "./storyVideo";

const cue=(index:number,start:number,end:number,text:string)=>({index,speaker:"Narrator",text,start,end});
test("captions: one clean word at a time, in order, never past the next line",()=>{
 const c=storyCaptions([cue(1,0,2,'"Please, come back," I said - softly.'),cue(2,2.35,3,"He's 9!"),cue(3,6,7,"End")]);
 assert.deepEqual(c.map(x=>x.text),["Please","come","back","I","said","softly","He's","9","End"]);
 c.forEach((x,i)=>{assert.ok(x.end>x.start);if(i)assert.ok(x.start>=c[i-1].end-1e-6);});
 assert.equal(c[5].end,2.35);assert.ok(c[7].end<=3.001);
 assert.ok(c[0].end-c[0].start>c[1].end-c[1].start,"the word before a comma holds through the pause");
});
test("graph: ducked music with a voice, music alone without one, memories lose colour",()=>{
 const r={duration:20,memories:[[2,4],[8,9.5]] as [number,number][],wide:false,voiced:true};
 const g=storyGraph(r,"captions.ass");
 assert.ok(g.includes("scale=1080:1920")&&g.includes("subtitles=captions.ass")&&g.includes("sidechaincompress")&&g.includes("between(t,2.000,4.000)+between(t,8.000,9.500)"));
 const silent=storyGraph({...r,voiced:false,memories:[],wide:true},null);
 assert.ok(!silent.includes("[2:a]")&&!silent.includes("subtitles")&&!silent.includes("saturation=0.3")&&silent.includes("scale=1920:1080"));
});
