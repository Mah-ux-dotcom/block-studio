import test from "node:test";
import assert from "node:assert/strict";
import { baseModelIn, faceDesignIn, parseCharacterSpec, reviseCharacterSpec } from "./characterSpec";

test("recognises long red hair (reported regression)",()=>{
 const spec=parseCharacterSpec("A tall athletic male character with long red hair and a black jacket");
 assert.equal(spec.hair.length,"long");
 assert.equal(spec.hair.color,"red");
 assert.equal(spec.clothing.includes("black jacket"),true);
});
test("revision preserves existing spec and changes hair length",()=>{
 const base=parseCharacterSpec("A female character with long black hair");
 const revised=reviseCharacterSpec(base,"short hair and a blue jacket");
 assert.equal(revised.hair.length,"short");
 assert.equal(revised.hair.color,"black");
 assert.equal(revised.revision,base.revision+1);
 assert.equal(revised.clothing.includes("blue jacket"),true);
});

test("parses macro descriptors for race, height, weight and proportions",()=>{
 const spec=parseCharacterSpec("A 24 years old East Asian woman, 1.72m tall, 62kg, broad shoulders and long legs");
 assert.equal(spec.race,"East Asian");
 assert.equal(spec.height,1.72);
 assert.ok(spec.weight>0.2&&spec.weight<0.3);
 assert.equal(spec.proportions.shoulderWidth,0.8);
 assert.equal(spec.proportions.legLength,0.8);
});

test("hair, leg and sleeve length words do not change body height",()=>{
 assert.equal(parseCharacterSpec("A woman with short hair").height,1.7);
 assert.equal(parseCharacterSpec("A man with short red hair").height,1.7);
 assert.equal(parseCharacterSpec("A boy with short legs").height,1.7);
 assert.equal(parseCharacterSpec("A short man").height,1.58);
 assert.equal(parseCharacterSpec("A short woman with long hair").height,1.58);
 const base=parseCharacterSpec("A very tall man with long black hair");
 assert.equal(reviseCharacterSpec(base,"short hair").height,1.95);
});
test("relative revisions adjust the existing spec instead of resetting it",()=>{
 const base=parseCharacterSpec("A very tall man, athletic, 30 years old");
 assert.equal(base.height,1.95);
 const taller=reviseCharacterSpec(base,"make him taller");
 assert.ok(Math.abs(taller.height-2.02)<1e-9);
 const shorter=reviseCharacterSpec(base,"a bit shorter");
 assert.ok(Math.abs(shorter.height-1.92)<1e-9);
 const older=reviseCharacterSpec(base,"older and more muscular");
 assert.equal(older.age,40);
 assert.ok(older.muscle>base.muscle);
 // Without a base spec "taller" is an absolute descriptor.
 assert.equal(parseCharacterSpec("a taller woman").height,1.85);
});
test("revising a garment colour replaces the garment instead of duplicating it",()=>{
 const base=parseCharacterSpec("A man in a black jacket and blue jeans, with glasses and a beard");
 const revised=reviseCharacterSpec(base,"red jacket");
 assert.deepEqual(revised.clothing.filter(x=>x.endsWith("jacket")),["red jacket"]);
 const stripped=reviseCharacterSpec(revised,"no glasses, remove the beard, without jacket");
 assert.equal(stripped.details.includes("glasses"),false);
 assert.equal(stripped.facialHair,"none");
 assert.equal(stripped.clothing.some(x=>x.endsWith("jacket")),false);
});

test("hair length is read when colour or style words sit between length and 'hair'",()=>{
 assert.equal(parseCharacterSpec("a man with short black hair").hair.length,"short");
 assert.equal(parseCharacterSpec("a woman with medium brown wavy hair").hair.length,"medium");
 assert.equal(parseCharacterSpec("long silver hair").hair.length,"long");
 const bald=parseCharacterSpec("a bald man");
 assert.equal(bald.hair.length,"bald");
 assert.equal(reviseCharacterSpec(bald,"short black hair, black jacket").hair.length,"short");
});

test("more garments are recognised, with or without a colour",()=>{
 assert.deepEqual(parseCharacterSpec("a girl with a white t-shirt and blue jeans").clothing.sort(),["blue jeans","white t-shirt"]);
 assert.deepEqual(parseCharacterSpec("a man wearing a grey sweater and shorts").clothing.sort(),["grey sweater","shorts"]);
});

test("an imported base body is named in the description and kept through revisions",()=>{
 const s=parseCharacterSpec("7 ft 6 in hulking man, dark skin, bald, base model: brute-bodybuilder, grey pants");
 assert.equal(s.base,"brute-bodybuilder");
 assert.equal(s.height>2.2,true);
 assert.equal(reviseCharacterSpec(s,"add a scar").base,"brute-bodybuilder");
 assert.equal(reviseCharacterSpec(s,"no base model").base,null);
 assert.equal(baseModelIn('base body: "C:\\Models\\Big, Guy.fbx", tall'),"C:\\Models\\Big, Guy.fbx");
 assert.equal(baseModelIn("lean man, body from https://sketchfab.com/3d-models/lean-man-0123456789abcdef0123456789abcdef, black hair"),"https://sketchfab.com/3d-models/lean-man-0123456789abcdef0123456789abcdef");
 assert.equal(baseModelIn("a man standing at the base of the stairs"),undefined);
});

test("hair look picks the cut: falling fringe, slicked, messy, or none", () => {
 assert.equal(parseCharacterSpec("lean man, short black hair falling over his forehead").hair.look,"fringe");
 assert.equal(parseCharacterSpec("a man with slicked short black hair").hair.look,"slicked");
 assert.equal(parseCharacterSpec("messy short brown hair").hair.look,"messy");
 assert.equal(parseCharacterSpec("short black hair swept up, a few loose strands falling on his forehead").hair.look,"strands");
 assert.equal(parseCharacterSpec("short black hair").hair.look,undefined);
});

test("face words become face design traits, and a revision keeps the others", () => {
 assert.deepEqual(faceDesignIn("a man with a square jaw, narrow eyes, thick straight brows and a hooked nose"),
  {jaw:"square",eyes:"narrow",browWeight:"thick",brows:"straight",nose:"hooked"});
 assert.deepEqual(faceDesignIn("sharp jawline, heavy-lidded eyes, high cheekbones, long neck"),
  {jaw:"sharp",eyes:"hooded",cheekbones:"high",neck:"long"});
 assert.deepEqual(faceDesignIn("a tall man in a suit"),{});
 const a=parseCharacterSpec("tall man, square jaw, narrow eyes");
 const b=reviseCharacterSpec(a,"droopy eyes");
 assert.equal(b.face?.jaw,"square");
 assert.equal(b.face?.eyes,"droopy");
});
