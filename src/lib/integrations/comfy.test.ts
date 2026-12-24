import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { castCrop, castRedrawWorkflow, characterPrompt, characterTags, comboOptions, expressionNameFor, headCrop, artDirection, ART_DIRECTIONS, wrongEyes, panelPrompt, pickFastLora, pickModel, redrawQuality, redrawWorkflow, workingSize } from "./comfyPlan";
import { ComfyClient, pngSize } from "./comfyClient";
import { compatibleControlNets } from "./handoffDrivers";
// @ts-expect-error plain JS test helper
import { startFakeComfy } from "./testdata/fake-comfy-server.mjs";

const hana={gender:"female" as const,age:18,hair:{length:"long" as const,style:"straight",color:"brown"},clothing:["white blouse","blue skirt"],skinTone:"light",facialHair:"none"};

test("character tags read like an anime model expects",()=>{
 assert.equal(characterTags(hana),"1girl, (brown hair:1.25), long hair, (dark brown eyes:1.3), light skin, (white blouse:1.15), (blue skirt:1.15)");
 assert.equal(characterTags({...hana,gender:"male",age:30,hair:{length:"bald",style:"straight",color:"black"},clothing:[],skinTone:"medium",facialHair:"beard"}),"1boy, young adult man, bald, (dark brown eyes:1.3), beard");
 assert.match(characterTags({...hana,description:"a girl with green eyes"}),/\(green eyes:1\.2\)/);
});

test("a garment keeps one cut from panel to panel",()=>{
 const wear=(...clothing:string[])=>characterTags({...hana,clothing});
 assert.match(wear("white shirt"),/white shirt:1\.15\), \(collared dress shirt:1\.15\), \(long sleeves/);
 assert.match(wear("white t-shirt"),/crew neck.*short sleeves/);assert.doesNotMatch(wear("white t-shirt"),/collared/);
 assert.match(wear("white tank top"),/shoulder straps/);
});

test("panel prompt: style, shot, the visible characters and the place",()=>{
 const p=panelPrompt("manhwa",{shot:"close",heads:[{name:"Hana",visible:true},{name:"Jin",visible:false}],location:"street",timeOfDay:"night"},{Hana:"1girl, brown long hair",Jin:"1boy"});
 assert.match(p.positive,/manhwa/);assert.match(p.positive,/close-up/);assert.match(p.positive,/\(1girl, brown long hair\)/);
 assert.doesNotMatch(p.positive,/1boy/);assert.match(p.positive,/night/);assert.match(p.negative,/3d render/);
 assert.match(panelPrompt("manga",{shot:"wide"},{}).positive,/manga/);
 for(const mode of ["manga","manhwa"] as const){
  const q=panelPrompt(mode,{shot:"close"},{});
  assert.match(q.negative,/nsfw/);                              // comics for any reader
  assert.doesNotMatch(q.positive+q.negative,/(pale|dark|light) skin/); // skin tone comes from the character only
 }
});

test("a character is prompted alone: only their looks, and the acting of their own line",()=>{
 const panel={shot:"close",heads:[{name:"Hana"},{name:"Jin"}],line:{speaker:"Jin",text:"Stop!"}};
 const jin=characterPrompt("manhwa",panel,"Jin","1boy, black hair"),h=characterPrompt("manhwa",panel,"Hana","1girl, red jacket");
 assert.match(jin.positive,/1boy, black hair, solo/);assert.match(jin.positive,/close-up/);assert.doesNotMatch(jin.positive,/red jacket/);
 assert.match(jin.positive,/angry/);assert.match(h.positive,/calm/);
 assert.equal(expressionNameFor("You came?"),"questioning");
 assert.match(wrongEyes("1girl, (dark brown eyes:1.3)"),/red eyes/);assert.doesNotMatch(wrongEyes("(green eyes:1.2)"),/green/);
});

test("model choice and sizes",()=>{
 assert.deepEqual(comboOptions([["a","b"]]),["a","b"]);
 assert.deepEqual(comboOptions(["COMBO",{options:["c"]}]),["c"]);
 assert.equal(pickModel(["real.safetensors","animeX.safetensors"],undefined,["anime"]),"animeX.safetensors");
 assert.equal(pickModel(["real.safetensors","animeX.safetensors"],"real",["anime"]),"real.safetensors");
 assert.equal(pickModel([],undefined,["anime"]),null);
 assert.deepEqual(compatibleControlNets(["control_v11p_sd15_lineart.pth","xinsir_union_sdxl.safetensors"],"anime_sd15.safetensors"),["control_v11p_sd15_lineart.pth"]);
 assert.deepEqual(compatibleControlNets(["control_v11p_sd15_lineart.pth","xinsir_union_sdxl.safetensors"],"illustriousXL.safetensors"),["xinsir_union_sdxl.safetensors"]);
 assert.deepEqual(workingSize(1080,1350,640),{width:512,height:640});
});

test("workflow: img2img from the render, line art through the ControlNet, back to full size",()=>{
 const w=redrawWorkflow({checkpoint:"m",controlnet:"cn",colourImage:"c.png",linesImage:"l.png",positive:"p",negative:"n",width:512,height:640,outWidth:1080,outHeight:1350,
  seed:1,steps:14,cfg:6.5,denoise:0.6,lineStrength:0.85,prefix:"bt"});
 assert.equal(w["13"].inputs.denoise,0.6);
 assert.deepEqual(w["13"].inputs.positive,["12",0]);
 assert.deepEqual(w["8"].inputs.mask,["7",1]);assert.equal(w["9"].class_type,"ImageInvert");
 assert.equal(w["15"].inputs.width,1080);assert.equal(w["16"].class_type,"SaveImage");
 const plain=redrawWorkflow({checkpoint:"m",controlnet:null,colourImage:"c.png",linesImage:null,positive:"p",negative:"n",width:512,height:640,outWidth:1080,outHeight:1350,
  seed:1,steps:14,cfg:6.5,denoise:0.6,lineStrength:0.85,prefix:"bt"});
 assert.equal(plain["12"],undefined);assert.deepEqual(plain["13"].inputs.positive,["2",0]);
});

test("each character gets a crop and a masked pass; the room is never redrawn",()=>{
 const small=castCrop([0.36,0.38,0.45,0.58],1080,1350);
 assert.ok(small.width>=small.height*0.5&&small.x>=0&&small.x+small.width<=1080&&small.y+small.height<=1350);
 assert.ok(small.x<=0.36*1080&&small.x+small.width>=0.45*1080);
 assert.deepEqual(castCrop([0,0,1,1],1080,1350),{x:0,y:0,width:1080,height:1350});
 const pass=(mask:string,seed:number)=>({mask,crop:small,width:384,height:640,positive:mask,negative:"n",seed});
 const o={checkpoint:"m",controlnet:"cn",lora:"hyper",colourImage:"c.png",linesImage:"l.png",outWidth:1080,outHeight:1350,steps:8,cfg:5,denoise:0.72,lineStrength:0.55,prefix:"bt",passes:[pass("a.png",1),pass("b.png",2)]};
 const w=castRedrawWorkflow(o);
 assert.deepEqual(w.c1_sample.inputs.latent_image,["c1_masked",0]);
 assert.deepEqual(w.c1_paste.inputs.destination,["4",0]);
 assert.deepEqual(w.c2_paste.inputs.destination,["c1_paste",0]);          // the second is laid over the first
 assert.deepEqual(w["16"].inputs.images,["c2_paste",0]);
 assert.equal(w.c1_pos.inputs.text,"a.png");assert.equal(w.c2_pos.inputs.text,"b.png");
 for(const n of Object.values(w))for(const v of Object.values(n.inputs))if(Array.isArray(v))assert.ok(w[v[0] as string],"dangling "+v[0]);
 // a whole figure keeps to Blender's lines harder and longer than a close-up does
 const strict=castRedrawWorkflow({...o,passes:o.passes.map((p,n)=>n?p:{...p,tight:true})});
 const [full,close]=[strict.c1_control.inputs,strict.c2_control.inputs] as Record<string,number>[];
 assert.ok(full.strength>close.strength);assert.ok(full.end_percent>close.end_percent);
 const paper=castRedrawWorkflow({...o,blank:true}); // no scraps of the room left beside a redrawn face
 assert.deepEqual(paper.p1_put.inputs.destination,["paper",0]);assert.deepEqual(paper.c1_paste.inputs.destination,["p2_put",0]);
 for(const n of Object.values(paper))for(const v of Object.values(n.inputs))if(Array.isArray(v))assert.ok(paper[v[0] as string],"dangling "+v[0]);
 const headed=castRedrawWorkflow({...o,passes:[{...o.passes[0],tight:true,head:{crop:small,size:640,positive:"h",denoise:0.5}}]});
 assert.ok((headed.c1_h_feather.inputs.left as number)>140,"the face pass stays off a raised fist");
 const plain=castRedrawWorkflow({...o,lora:null,controlnet:null});
 assert.deepEqual(plain.c1_sample.inputs.model,["1",0]);assert.equal(plain["8"],undefined);assert.equal(plain.c1_sample.inputs.scheduler,"karras");
});

test("the 8-step LoRA is used only with SD 1.5 models",()=>{
 const loras=["style.safetensors","Hyper-SD15-8steps-CFG-lora.safetensors"];
 assert.equal(pickFastLora(loras,"meinamix_v10.safetensors"),loras[1]);
 assert.equal(pickFastLora(loras,"illustriousXL.safetensors"),null);assert.equal(pickFastLora([],"m"),null);
 assert.equal(redrawQuality("high",true).steps,8);assert.equal(redrawQuality("high").steps,28);
});

test("ComfyUI client: uses /api when the server has it, the bare routes when it does not",async()=>{
 for(const api of [true,false]){
  const fake=await startFakeComfy({api});
  try{const c=new ComfyClient(fake.url);await c.ping();await c.options("CheckpointLoaderSimple","ckpt_name");
   assert.equal(fake.seen.at(-1),"GET "+(api?"/api":"")+"/object_info/CheckpointLoaderSimple");}finally{fake.server.close();}
 }
});

test("ComfyUI client: models, upload, queue, wait, download (fake server)",async()=>{
 const fake=await startFakeComfy();
 try{
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),"comfy-"));
  // a 2x3 PNG header is enough for pngSize; the fake returns the uploaded bytes as the "redraw"
  const png=Buffer.alloc(33);png.write("\x89PNG\r\n\x1a\n",0,"latin1");png.writeUInt32BE(2,16);png.writeUInt32BE(3,20);
  const src=path.join(dir,"c.png");await fs.writeFile(src,png);
  assert.deepEqual(await pngSize(src),{width:2,height:3});
  const c=new ComfyClient(fake.url);
  await c.ping();
  assert.deepEqual(await c.options("CheckpointLoaderSimple","ckpt_name"),["animeModel_v1.safetensors"]);
  assert.deepEqual(await c.options("ControlNetLoader","control_net_name"),["control_v11p_sd15_lineart.pth"]);
  const name=await c.upload(src,"c.png");assert.equal(name,"c.png");
  const id=await c.queue({"4":{class_type:"LoadImage",inputs:{image:name}}});
  const imgs=await c.wait(id,{timeoutMs:5000,pollMs:10});
  const out=await c.download(imgs[0],path.join(dir,"out.png"));
  assert.deepEqual(await fs.readFile(out),png);
 }finally{fake.server.close();}
});

test("ComfyUI client: clear errors when the server is missing or refuses",async()=>{
 await assert.rejects(new ComfyClient("http://127.0.0.1:9",2000).ping(),/Cannot reach ComfyUI/);
 const fake=await startFakeComfy({failPrompt:true});
 try{await assert.rejects(new ComfyClient(fake.url).queue({}),/answered 400/);}finally{fake.server.close();}
});

test("staged acting reaches the prompt; a turned back has no face words and a face pass has no clothes",()=>{
 const panel={shot:"close",heads:[{name:"Jin",view:"profile"},{name:"Rok",view:"back"}],acting:{Jin:{expression:"smirk"},Rok:{expression:"anger",pose:"back_tense"}}};
 const tags="1boy, (black hair:1.25), short hair, (dark brown eyes:1.3), (white shirt:1.15)";
 const jin=characterPrompt("manhwa",panel,"Jin",tags,"",undefined,"body","aquiline nose");
 assert.match(jin.positive,/smirk/);assert.match(jin.positive,/profile/);assert.match(jin.positive,/aquiline nose/);
 const rok=characterPrompt("manhwa",panel,"Rok",tags,"",undefined,"body","aquiline nose");
 assert.match(rok.positive,/from behind/);assert.match(rok.positive,/tensed back/);assert.doesNotMatch(rok.positive,/aquiline|angry/);
 assert.doesNotMatch(characterPrompt("manhwa",panel,"Jin",tags,"",undefined,"head").positive,/white shirt/);
});

test("lines choose expressions from their words, and every chosen one exists in the catalogue",()=>{
 const cases:[string,string][]=[["",'calm'],["Hahaha!","laugh"],["She is gone.","sadness"],["Last chance.","intimidating"],["What?!","shock"],["Get out!","anger"],["I... know.","holding_back"],["Fine.","speaking"]];
 for(const [t,e] of cases){assert.equal(expressionNameFor(t),e,t);assert.match(characterPrompt("manga",{line:{speaker:"A",text:t}},"A","1boy").positive,/, .+/);}
});

test("art directions only apply to their own mode, and heads too small to draw are skipped",()=>{
 assert.equal(artDirection("manhwa","soft_drama"),"soft_drama");assert.equal(artDirection("manga","soft_drama"),"seinen_ink");assert.equal(artDirection("manhwa","nope"),"action_ink");
 for(const [k,d] of Object.entries(ART_DIRECTIONS))assert.ok(d.positive&&d.negative&&d.ink&&d.light,k);
 assert.equal(headCrop({x:0.5,y:0.5,size:0.02},1080,1350),null);
 const c=headCrop({x:0.9,y:0.1,size:0.3},1080,1350)!;assert.ok(c.x+c.width<=1080&&c.y>=0&&c.width===c.height);
});
