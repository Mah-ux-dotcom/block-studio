import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { castCrop, castRedrawWorkflow, characterPrompt, characterTags, comboOptions, expressionFor, wrongEyes, panelPrompt, pickFastLora, pickModel, redrawQuality, redrawWorkflow, workingSize } from "./comfyPlan";
import { ComfyClient, pngSize } from "./comfyClient";
import { compatibleControlNets } from "./handoffDrivers";
// @ts-expect-error plain JS test helper
import { startFakeComfy } from "./testdata/fake-comfy-server.mjs";

const hana={gender:"female" as const,age:18,hair:{length:"long" as const,style:"straight",color:"brown"},clothing:["white blouse","blue skirt"],skinTone:"light",facialHair:"none"};

test("character tags read like an anime model expects",()=>{
 assert.equal(characterTags(hana),"1girl, (brown hair:1.25), long hair, (dark brown eyes:1.3), light skin, (white blouse:1.15), (blue skirt:1.15)");
 assert.equal(characterTags({...hana,gender:"male",age:30,hair:{length:"bald",style:"straight",color:"black"},clothing:[],skinTone:"medium",facialHair:"beard"}),"1boy, mature male, bald, (dark brown eyes:1.3), beard");
 assert.match(characterTags({...hana,description:"a girl with green eyes"}),/\(green eyes:1\.2\)/);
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
 assert.match(jin.positive,/^1boy, black hair, solo, close-up/);assert.doesNotMatch(jin.positive,/red jacket/);
 assert.match(jin.positive,/intense/);assert.match(h.positive,/calm/);
 assert.match(expressionFor("You came?"),/questioning/);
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
