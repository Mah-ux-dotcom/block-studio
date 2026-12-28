import { test } from "node:test";
import assert from "node:assert/strict";
import { obsAuth, obsUrl } from "./obsClient";
import { planSlides, readingSeconds, slideList } from "./photoStagePlan";
import { direct } from "../orchestrator/director";

test("OBS WebSocket password answer follows the v5 protocol (SHA-256, base64)",()=>{
 assert.equal(obsAuth("supersecretpassword","lM1GncleQOaCu9lT1yeUZhFYnqhsLLP1G5lAGo3ixaI=","+IxH4CnCiqpX1rM9scsNynZzbOe4KhDeYcTNS3PDaeY="),"1Ct943GAT+6YQUUX47Ia/ncufilbe6+oD6lY+5kaCu4=");
});

test("OBS address: empty, host, host:port and ws:// forms",()=>{
 assert.equal(obsUrl(""),"ws://127.0.0.1:4455");
 assert.equal(obsUrl("192.168.1.5"),"ws://192.168.1.5:4455");
 assert.equal(obsUrl("localhost:4456"),"ws://localhost:4456");
 assert.equal(obsUrl("wss://obs.local:4455"),"wss://obs.local:4455");
});

const page={index:1,width:1000,height:1400,readingOrder:"rtl",panels:[{index:0,rect:[100,100,800,500]},{index:1,rect:[500,700,400,600]}],
 balloons:[{panel:1,speaker:"Mara",lines:["DID YOU SEE","THE NEW KID?"]}]};

test("slides: the page, then each panel in reading order, timed from the lettering",()=>{
 const s=planSlides([page]);
 assert.deepEqual(s.map(x=>x.panel),[null,0,1]);
 assert.deepEqual(s[1].crop,[88,88,824,524]);
 assert.equal(s[1].seconds,readingSeconds(0));
 assert.equal(s[2].seconds,readingSeconds(6));
 assert.ok(s[2].seconds>s[1].seconds);
 assert.equal(s[2].text,"Mara: DID YOU SEE THE NEW KID?");
 for(const x of s)if(x.crop){const [cx,cy,w,h]=x.crop;assert.ok(cx>=0&&cy>=0&&cx+w<=page.width&&cy+h<=page.height&&w%2===0&&h%2===0);}
 assert.deepEqual(planSlides([page],"page").map(x=>x.panel),[null]);
 assert.match(slideList(s,["a.png","b.png","c.png"]).split("\n")[2],/^003\tc\.png\t\d+\.\d s\tpage 1, panel 2\tMara: DID YOU SEE/);
});

const PROMPT="Mara is a girl with red hair. Kai is a boy with black hair. In the hallway they talk.\nMara: Did you see the new kid?\nKai: Yeah, he sits next to me.";
test("director: PhotoStage after the pages; OBS records the Roblox cutscene and shows the result",()=>{
 const m=direct({prompt:PROMPT,mode:"manga",allowed:["blender","krita","photoStage","obs"],saved:[],built:new Set(),mannequins:true,obs:{showcase:true}});
 const a=m.steps.map(s=>s.action);
 assert.ok(a.indexOf("photostage.prepare")>a.indexOf("pages.compose"));
 assert.equal(a[a.length-1],"obs.showcase");
 const r=direct({prompt:PROMPT,mode:"roblox",allowed:["robloxStudio","obs","ffmpeg"],saved:[],built:new Set(),obs:{scene:"Roblox"}});
 const rec=r.steps.find(s=>s.action==="obs.record");
 assert.ok(rec,"an obs.record step");
 assert.equal((rec!.params as {roblox:boolean}).roblox,true);
 assert.equal((rec!.params as {scene:string}).scene,"Roblox");
 assert.ok(r.steps.findIndex(s=>s.action==="obs.record")>r.steps.findIndex(s=>s.action==="roblox.buildCutscene"));
 assert.deepEqual(r.steps.find(s=>s.action==="video.assemble")?.params,{recording:"cutscene-1",burnSubtitles:true});
 assert.equal(direct({prompt:PROMPT,mode:"roblox",allowed:["robloxStudio","obs"],saved:[],built:new Set(),obs:{recordRoblox:false}}).steps.some(s=>s.action==="obs.record"),false);
 assert.equal(direct({prompt:PROMPT,mode:"manga",allowed:["blender"],saved:[],built:new Set()}).steps.some(s=>/^(obs|photostage)\./.test(s.action||"")),false);
});
