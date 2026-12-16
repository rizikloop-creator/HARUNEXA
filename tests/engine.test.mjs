import test from "node:test";
import assert from "node:assert/strict";
import {getEngineStatus,generateReply,ModelNotConfiguredError,isGenerationAllowed} from "../src/core/engine.js";
test("reports own model as not yet configured",()=>{const s=getEngineStatus();assert.equal(s.ready,false);assert.equal(s.provider,"own-model")});
test("does not fabricate replies without a model artifact",async()=>{await assert.rejects(()=>generateReply([{role:"user",content:"Olá"}]),ModelNotConfiguredError)});
test("generation is allowed only with every explicit validation gate satisfied",()=>{
  const approved={configured:true,ready:true,generation_enabled:true,quality_status:"conversation_validated",experimental:false};
  assert.equal(isGenerationAllowed(approved),true);
  for(const [key,value] of Object.entries({
    configured:false,
    ready:false,
    generation_enabled:false,
    quality_status:"not_independently_validated",
    experimental:true,
  })){
    assert.equal(isGenerationAllowed({...approved,[key]:value}),false,key+" must fail closed");
  }
  assert.equal(isGenerationAllowed(null),false);
  assert.equal(isGenerationAllowed({}),false);
});
