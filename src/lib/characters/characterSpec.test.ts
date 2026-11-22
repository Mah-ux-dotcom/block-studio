import test from "node:test";
import assert from "node:assert/strict";
import { parseCharacterSpec, reviseCharacterSpec } from "./characterSpec";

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
