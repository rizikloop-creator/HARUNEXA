import test from "node:test";
import assert from "node:assert/strict";
import {getEngineStatus,generateReply,ModelNotConfiguredError} from "../src/core/engine.js";
test("reports own model as not yet configured",()=>{const s=getEngineStatus();assert.equal(s.ready,false);assert.equal(s.provider,"own-model")});
test("does not fabricate replies without a model artifact",async()=>{await assert.rejects(()=>generateReply([{role:"user",content:"Olá"}]),ModelNotConfiguredError)});