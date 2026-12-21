import { cacheKey } from "./redrawCache";
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { characterTags, isIndoor, panelDenoise, wideShotTags, comboOptions, panelPrompt, pickModel, redrawWorkflow, workingSize, regionalPrompts, skinColour, faceBoxes, faceWorkflow, facePrompt, expressionTags } from "./comfyPlan";
import { ComfyClient, pngSize } from "./comfyClient";
import { compatibleControlNets } from "./handoffDrivers";
// @ts-expect-error plain JS test helper
import { startFakeComfy } from "./testdata/fake-comfy-server.mjs";

const hana={gender:"female" as const,age:18,hair:{length:"long" as const,style:"straight",color:"brown"},clothing:["white blouse","blue skirt"],skinTone:"light",facialHair:"none"};

test("character tags read like an anime model expects",()=>{
 assert.equal(characterTags(hana),"1girl, brown long hair, light skin, white blouse, blue skirt");
 assert.equal(characterTags({...hana,gender:"male",age:30,hair:{length:"bald",style:"straight",color:"black"},clothing:[],skinTone:"medium",facialHair:"beard"}),"1man, bald, beard, tan skin, broad shoulders");
 assert.match(characterTags({...hana,muscle:0.9,height:1.9} as never),/muscular.*very tall/);
});

test("panel prompt: style, shot, the visible characters and the place",()=>{
 const p=panelPrompt("manhwa",{shot:"close",heads:[{name:"Hana",visible:true},{name:"Jin",visible:false}],location:"street",timeOfDay:"night"},{Hana:"1girl, brown long hair",Jin:"1boy"});
 assert.match(p.positive,/manhwa/);assert.match(p.positive,/close-up/);assert.match(p.positive,/\(1girl, brown long hair\)/);
 assert.doesNotMatch(p.positive,/1boy/);assert.match(p.positive,/night/);assert.match(p.negative,/3d render/);
 assert.match(panelPrompt("manga",{shot:"wide"},{}).positive,/monochrome/);
 assert.match(panelPrompt("manga",{shot:"wide"},{}).negative,/colour/);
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

test("redraw fixes: indoor night, wide-shot hair, wide-shot strength",()=>{
 const cafe=panelPrompt("manhwa",{shot:"medium",location:"cafe",timeOfDay:"night"},{});
 assert.doesNotMatch(cafe.positive,/city lights/);assert.match(cafe.positive,/dark room/);
 assert.match(cafe.negative,/skyline/);assert.match(cafe.negative,/sunlight/);
 const street=panelPrompt("manhwa",{shot:"medium",location:"street",timeOfDay:"night"},{});
 assert.match(street.positive,/city lights/);assert.doesNotMatch(street.negative,/skyline/);
 assert.ok(isIndoor("living_room"));assert.ok(!isIndoor("park"));
 const wide=panelPrompt("manhwa",{shot:"wide",heads:[{name:"Mara"}]},{Mara:"1girl, red long hair, wavy hair"});
 assert.match(wide.positive,/\(1girl, red hair, wavy hair\)/);
 assert.equal(wideShotTags("1boy, black short hair"),"1boy, black hair");
 assert.equal(panelDenoise(0.58,"wide"),0.52);assert.equal(panelDenoise(0.58,"close"),0.48);assert.equal(panelDenoise(0.58,"medium"),0.58);assert.equal(panelDenoise(0.32,"close"),0.3);assert.equal(panelDenoise(0.25,"wide"),0.2);
});

test("hair swap fix: each character's tags only inside their own mask",()=>{
 const cast={Kai:"1man, black short hair, tan skin",Mara:"1woman, red long hair, tan skin"};
 const masks=[{name:"Kai",file:"/w/shot-01-mask-1.png",skin:"/w/shot-01-skin-1.png",coverage:0.08},{name:"Mara",file:"/w/shot-01-mask-2.png",coverage:0.06}];
 const panel={shot:"wide",heads:[{name:"Kai"},{name:"Mara"}],masks,mood:"nervous"};
 const r=regionalPrompts("manhwa",panel,cast)!;
 assert.doesNotMatch(r.base.positive,/red|black/);assert.match(r.base.positive,/2people/);
 assert.deepEqual(r.regions.map(x=>x.name),["Kai","Mara"]);
 assert.match(r.regions[0].positive,/black hair/);assert.doesNotMatch(r.regions[0].positive,/red/);
 assert.match(r.regions[1].positive,/red hair/);assert.match(r.regions[1].positive,/nervous/);
 // one character, or no masks: a single prompt as before
 assert.equal(regionalPrompts("manhwa",{...panel,heads:[{name:"Kai"}]},cast),null);
 assert.equal(regionalPrompts("manhwa",{...panel,masks:undefined},cast),null);
 const wf=redrawWorkflow({checkpoint:"m",controlnet:"cn",colourImage:"c.png",linesImage:"l.png",positive:r.base.positive,negative:r.base.negative,
  width:512,height:640,outWidth:1080,outHeight:1350,seed:1,steps:10,cfg:6,denoise:0.5,lineStrength:0.85,prefix:"t",
  regions:r.regions.map((x,i)=>({mask:"m"+i+".png",positive:x.positive}))});
 const masked=Object.values(wf).filter(n=>n.class_type==="ConditioningSetMask");
 assert.equal(masked.length,2);
 // no clipped whites go into img2img
 assert.deepEqual((wf["6"].inputs.pixels as string[])[0],"18");assert.equal(wf["18"].inputs.blend_mode,"multiply");
 // the ControlNet takes the combined (base + regions) conditioning
 const cn=wf["12"].inputs.positive as string[];assert.equal(wf[cn[0]].class_type,"ConditioningCombine");
 assert.deepEqual(skinColour(),[0.796,0.651,0.576]);assert.deepEqual(skinColour("medium"),skinColour());
 assert.match(characterTags({gender:"male",age:30,hair:{length:"short",style:"straight",color:"black"},clothing:[],skinTone:"medium"} as never),/tan skin/);
});

test("face detail: small faces boxed and redrawn close up, pasted inside the character",()=>{
 const wide={shot:"wide",heads:[{name:"Kai",x:0.59,y:0.37,mouthY:0.385,visible:true},{name:"Mara",x:-0.01,y:0.44,mouthY:0.48,visible:true},{name:"Ann",x:0.5,y:0.35,mouthY:0.49,visible:true}]};
 const f=faceBoxes(wide,1080,1350);
 assert.deepEqual(f.map(b=>b.name),["Kai"]); // Mara is off the edge, Ann's face is already big
 assert.ok(f[0].size>=96&&f[0].x>=0&&f[0].y>=0&&f[0].x+f[0].size<=1080);
 const wf=faceWorkflow({checkpoint:"m",controlnet:"cn",image:"p.png",linesImage:"l.png",faces:[{...f[0],positive:facePrompt("manhwa","1man, black hair","nervous"),mask:"k.png"}],
  negative:"bad",seed:1,steps:10,cfg:6,denoise:0.5,prefix:"f",vae:"vae.safetensors"});
 const types=Object.values(wf).map(n=>n.class_type);
 for(const t of ["ImageCrop","KSampler","CropMask","MaskComposite","ImageCompositeMasked","VAELoader","ControlNetApplyAdvanced"])assert.ok(types.includes(t),t);
 assert.match(facePrompt("manhwa","1man, black hair","nervous"),/face focus.*black hair.*sweatdrop/);
 const rw=redrawWorkflow({checkpoint:"m",controlnet:null,colourImage:"c.png",linesImage:null,positive:"p",negative:"n",width:64,height:64,outWidth:64,outHeight:64,seed:1,steps:1,cfg:1,denoise:0.5,lineStrength:1,prefix:"t",vae:"v.safetensors"});
 assert.deepEqual(rw["14"].inputs.vae,["19",0]);assert.deepEqual(rw["6"].inputs.vae,["19",0]);
});

test("no smiling at a distance unless the prompt asks for it",()=>{
 assert.match(expressionTags("wide",undefined).positive,/closed mouth/);assert.match(expressionTags("wide",undefined).negative,/smile/);
 assert.equal(expressionTags("wide","smiling").negative,"");assert.match(expressionTags("wide","smiling").positive,/smile/);
 assert.match(expressionTags("medium","angry").negative,/smile/);assert.equal(expressionTags("close",undefined).positive,"");
 const p=panelPrompt("manhwa",{shot:"wide",heads:[{name:"A"}]},{A:"1man"});assert.match(p.negative,/smile/);assert.match(p.positive,/calm expression/);
 assert.match(facePrompt("manhwa","1man",undefined,"wide"),/closed mouth/);
});

test("redraw cache key: same inputs same key, any change a new key", () => {
 const a = cacheKey({ prompt: { positive: "p", negative: "n" }, seed: 1, colour: "abc" });
 assert.equal(a, cacheKey({ seed: 1, colour: "abc", prompt: { negative: "n", positive: "p" } }));
 assert.notEqual(a, cacheKey({ prompt: { positive: "p", negative: "n" }, seed: 2, colour: "abc" }));
 assert.notEqual(a, cacheKey({ prompt: { positive: "p", negative: "n" }, seed: 1, colour: "abd" }));
});
