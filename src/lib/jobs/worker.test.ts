import test from "node:test";
import assert from "node:assert/strict";
import { formatDuration, timingSummary } from "./worker";

test("durations read like a person would say them", () => {
 assert.equal(formatDuration(45), "45 s");
 assert.equal(formatDuration(192), "3 min 12 s");
 assert.equal(formatDuration(3840), "1 h 04 min");
});

test("a finished job reports its working time per step, without approval waits", () => {
 const plan = { steps: [{}, {}, {}] } as never;
 const s = timingSummary({ plan, stepSeconds: { 0: 200, 1: 400, 2: 20 } });
 assert.match(s, /^Working time 10 min 20 s \(step 1 3 min 20 s, step 2 6 min 40 s, step 3 20 s\)/);
 assert.equal(timingSummary({ plan, stepSeconds: undefined }), "");
});

test("approve all covers every remaining step except destructive ones", async () => {
 const { unattendedSteps } = await import("./worker");
 const plan = { steps: [{ destructive: false }, { destructive: false }, { destructive: true }, { destructive: false }] } as never;
 assert.deepEqual(unattendedSteps({ plan, currentStep: 1, approvedSteps: [0] }), [0, 1, 3]);
});
