import {
  checkEngine, generateReply, isGenerationAllowed,
  Qwen3NotConfiguredError, Qwen3UnavailableError,
} from "./core/qwen3-engine.js?v=20261218-resilience1";
import { MemoryStore } from "./core/memory.js";
import { TaskPlanner } from "./core/planner.js";
import { KnowledgeStore } from "./core/knowledge.js";
import { respondWithCognition } from "./core/orchestrator.js";
import { isIllegible, createAssistantHistoryEntry, ILLEGIBLE_NOTICE } from "./core/legibility.js";


const $ = selector => document.querySelector(selector);
const form = $("#chat"), input = $("#prompt"), messages = $("#messages");
const welcome = $("#welcome"), send = $("#send");
const memory = new MemoryStore();
const planner = new TaskPlanner();
const knowledge = new KnowledgeStore();
const sessionsKey = "harunexa.sessions.v1";
const legacyKey = "harunexa.chat.v1";
let pendingAttachment = "";
// Enable sending only after the live HARUNEXU gateway confirms that the model is loaded.
let engineCanGenerate = false;
let sending = false;
let retryRequestId = null;
let sessions = loadSessions();
let activeId = sessions.activeId;
let history = activeSession()?.messages || [];

function makeId(){return globalThis.crypto?.randomUUID?.() || "chat-"+Date.now()+"-"+Math.random().toString(16).slice(2,8)}
function makeRequestId(){return globalThis.crypto?.randomUUID?.() || "hrx-"+Date.now()+"-"+Math.random().toString(16).slice(2,12)}
function loadSessions(){
 try{
  const saved=JSON.parse(localStorage.getItem(sessionsKey)||"null");
  if(saved&&Array.isArray(saved.items)){
   const items=saved.items.filter(x=>x&&typeof x.id==="string"&&Array.isArray(x.messages)).slice(-60);
   return {items,activeId:items.some(x=>x.id===saved.activeId)?saved.activeId:(items[0]?.id||null)};
  }
  const legacy=JSON.parse(localStorage.getItem(legacyKey)||"[]");
  const messages=Array.isArray(legacy)?legacy.filter(x=>x&&["user","assistant"].includes(x.role)&&typeof x.content==="string").slice(-100):[];
  const items=messages.length?[{id:makeId(),title:"Conversa anterior",createdAt:new Date().toISOString(),updatedAt:new Date().toISOString(),messages}]:[];
  return {items,activeId:items[0]?.id||null};
 }catch{return {items:[],activeId:null}}
}
function activeSession(){return sessions.items.find(x=>x.id===activeId)||null}
function persist(){
 try{localStorage.setItem(sessionsKey,JSON.stringify(sessions));localStorage.removeItem(legacyKey)}
 catch{$("#hint").textContent="Armazenamento local cheio ou indisponível."}
}
function ensureSession(){
 if(activeSession())return activeSession();
 const item={id:makeId(),title:"Nova conversa",createdAt:new Date().toISOString(),updatedAt:new Date().toISOString(),messages:[]};
 sessions.items.unshift(item);activeId=item.id;history=item.messages;persist();renderSessions();return item;
}
function titleFrom(text){return String(text||"Nova conversa").replace(/\s+/g," ").trim().slice(0,48)||"Nova conversa"}
function renderSessions(){
 const list=$("#conversation-list");if(!list)return;list.replaceChildren();
 for(const item of sessions.items){
  const row=document.createElement("div");row.className="conversation-item";row.setAttribute("aria-current",item.id===activeId?"page":"false");
  const open=document.createElement("button");open.type="button";open.className="conversation-item";open.style.flex="1";open.innerHTML="";
  const label=document.createElement("span");label.textContent=item.title||"Nova conversa";
  open.append(label);open.addEventListener("click",()=>switchSession(item.id));
  const del=document.createElement("button");del.type="button";del.className="conversation-delete";del.setAttribute("aria-label","Excluir conversa");del.textContent="×";
  del.addEventListener("click",()=>deleteSession(item.id));
  row.append(open,del);list.append(row);
 }
}
function closeSidebar(){document.querySelector(".app").classList.remove("sidebar-open");$("#sidebar-toggle")?.setAttribute("aria-expanded","false");$("#sidebar-backdrop").hidden=true}
function openSidebar(){document.querySelector(".app").classList.add("sidebar-open");$("#sidebar-toggle")?.setAttribute("aria-expanded","true");$("#sidebar-backdrop").hidden=false}
function switchSession(id){if(sending){$("#hint").textContent="Aguarde a resposta terminar antes de trocar de conversa.";return;}if(!sessions.items.some(x=>x.id===id))return;activeId=id;history=activeSession().messages;persist();render();renderSessions();closeSidebar()}
function createSession(){if(sending){$("#hint").textContent="Aguarde a resposta terminar antes de iniciar outra conversa.";return;}const item={id:makeId(),title:"Nova conversa",createdAt:new Date().toISOString(),updatedAt:new Date().toISOString(),messages:[]};sessions.items.unshift(item);sessions.items=sessions.items.slice(0,60);activeId=item.id;history=item.messages;persist();render();renderSessions();closeSidebar();input.focus()}
function deleteSession(id){if(sending){$("#hint").textContent="Aguarde a resposta terminar antes de excluir uma conversa.";return;}sessions.items=sessions.items.filter(x=>x.id!==id);if(activeId===id){activeId=sessions.items[0]?.id||null;history=activeSession()?.messages||[]}persist();render();renderSessions()}
function saveHistory(){
 const item=ensureSession();item.messages=history.slice(-100);item.updatedAt=new Date().toISOString();
 const first=item.messages.find(x=>x.role==="user");if(first&&item.title==="Nova conversa")item.title=titleFrom(first.content);
 persist();renderSessions();
}

function renderMemories(){
 const list=$("#memory-list"), count=$("#memory-count");
 if(!list)return;
 const items=memory.list().slice().reverse();
 if(count)count.textContent=String(items.length);
 list.replaceChildren();
 if(!items.length){
  const empty=document.createElement("p");empty.textContent="Nenhuma memória salva.";list.append(empty);return;
 }
 for(const item of items){
  const row=document.createElement("div");row.className="memory-item";
  const body=document.createElement("div");body.className="memory-item-content";
  body.textContent(item.content);
  const date=document.createElement("small");date.textContent=new Date(item.createdAt).toLocaleString("pt-BR");
  body.append(date);
  const remove=document.createElement("button");remove.type="button";remove.className="memory-delete";
  remove.setAttribute("aria-label","Excluir memória");remove.textContent="×";
  remove.addEventListener("click",()=>{memory.forget(item.id);renderMemories();});
  row.append(body,remove);list.append(row);
 }
}
function setMemoryPanel(open){
 const panel=$("#memory-panel"),toggle=$("#memory-toggle");
 if(!panel||!toggle)return;
 panel.hidden=!open;toggle.setAttribute("aria-expanded",String(open));
 if(open){renderMemories();$("#memory-input")?.focus();}
}
let hasRenderedMessages=false;
function render({forceBottom=false}={}){
 const previousTop=messages.scrollTop;
 const wasNearBottom=messages.scrollHeight-messages.clientHeight-previousTop<100;
 messages.replaceChildren();welcome.hidden=history.length>0;
 for(let index=0;index<history.length;index++){
  const item=history[index];
  const legacyJunk=item.role==="assistant"&&isIllegible(item.content);
  const diagnostic=item.role==="assistant"&&(item.diagnostic===true||legacyJunk);
  const rawOutput=item.diagnostic===true?String(item.rawOutput??""):item.content;
  const article=document.createElement("article");article.className="message "+item.role+(diagnostic?" illegible":"");
  const role=document.createElement("div");role.className="role";role.textContent=item.role==="user"?"VOCÊ":(item.tool==="calculator"?"CALCULADORA":"HARUNEXU");
  const body=document.createElement("div");body.textContent=diagnostic?ILLEGIBLE_NOTICE:item.content;article.append(role,body);
  if(diagnostic){
   const details=document.createElement("details");
   const summary=document.createElement("summary");summary.textContent="Ver a saída bruta (diagnóstico)";
   const pre=document.createElement("pre");pre.textContent=rawOutput;
   details.append(summary,pre);article.append(details);
  }
  if(item.retryable===true&&index===history.length-1){
   const retry=document.createElement("button");
   retry.type="button";retry.className="secondary";
   retry.textContent="↻ Tentar novamente";
   retry.addEventListener("click",()=>retryFailedTurn(index));
   article.append(retry);
  }
  messages.append(article);
 }
 if(forceBottom||!hasRenderedMessages||wasNearBottom)messages.scrollTop=messages.scrollHeight;
 else messages.scrollTop=previousTop;
 hasRenderedMessages=true;
}
function add(role,content,metadata={}){history.push({role,content,at:new Date().toISOString(),...metadata});history=history.slice(-100);saveHistory();render({forceBottom:true})}

function retryFailedTurn(index){
 if(sending||index!==history.length-1)return;
 if(input.value.trim()){ $("#hint").textContent="Limpe a mensagem escrita antes de repetir a resposta anterior.";return; }
 const failure=history[index], original=history[index-1];
 if(!failure?.retryable||original?.role!=="user")return;
 retryRequestId=original.requestId||makeRequestId();
 const content=original.content;
 history.splice(index-1,2);
 saveHistory();render();
 input.value=content;
 form.requestSubmit();
}
function addAssistantResult(content,metadata={}){
  const entry=metadata.tool==="calculator"
    ? {role:"assistant",content:String(content??"").trim(),at:new Date().toISOString(),tool:"calculator"}
    : createAssistantHistoryEntry(content);
  if(metadata.tool&&metadata.tool!=="calculator")entry.tool=metadata.tool;
  history.push(entry);history=history.slice(-100);saveHistory();render({forceBottom:true});
}
function showPending(text){
  let article=document.getElementById("pending-reply");
  if(!article){
    article=document.createElement("article");article.className="message assistant";article.id="pending-reply";
    const role=document.createElement("div");role.className="role";role.textContent="HARUNEXU";
    const body=document.createElement("div");
    article.append(role,body);messages.append(article);
  }
  article.lastElementChild.textContent=text;
  messages.scrollTop=messages.scrollHeight;
}
function pinComposer(){
  const vv=window.visualViewport; if(!vv)return;
  const overlap=Math.max(0, window.innerHeight - vv.height - vv.offsetTop);
  document.querySelector(".main").style.paddingBottom=overlap>8?Math.round(overlap)+"px":"";
}
function showStatus(status){
 engineCanGenerate = isGenerationAllowed(status);
 send.disabled = sending || !status.configured;
 const welcomeNote=$("#welcome-note");
 if(engineCanGenerate){
  const quant=status.quantization||"quantização experimental";
  const ctx=status.context_tokens??"—";
  $("#status").textContent="● Servidor conectado · "+(status.model_id||"HARUNEXU");
  if(!sending) $("#hint").textContent="HARUNEXU no servidor · "+quant+" · contexto "+ctx+" tokens · CPU";
  if(welcomeNote)welcomeNote.textContent="HARUNEXU está conectado ao servidor. Esta primeira versão usa uma quantização compacta e será avaliada antes de ampliar qualidade e contexto.";
 } else if(status.configured){
  $("#status").textContent=status.loading?"● Carregando HARUNEXU…":"● Servidor HARUNEXU indisponível";
  if(!sending) $("#hint").textContent=status.loading
    ?"O servidor está acordando ou carregando o modelo. A conexão será verificada novamente automaticamente."
    :"Não consegui confirmar o estado da HARUNEXU. A página tentará novamente.";
  if(welcomeNote)welcomeNote.textContent=status.loading
    ?"Aguardando o servidor carregar a HARUNEXU. Em hospedagem gratuita, o primeiro acesso pode demorar."
    :"O servidor HARUNEXU ainda não respondeu. O histórico local continua preservado.";
 } else {
  $("#status").textContent="● Servidor HARUNEXU não configurado";
  $("#hint").textContent="Configure qwen3-config.js para conectar a HARUNEXU.";
  if(welcomeNote)welcomeNote.textContent="O endereço do servidor HARUNEXU ainda não está configurado.";
 }
}
let statusPollTimer = null;
async function refreshStatus(){
 const status=await checkEngine();
 showStatus(status);
 if(status.configured&&!status.ready){
  if(statusPollTimer===null) statusPollTimer=setTimeout(()=>{
   statusPollTimer=null;
   refreshStatus();
  },8000);
 } else if(statusPollTimer!==null){
  clearTimeout(statusPollTimer);
  statusPollTimer=null;
 }
 return status;
}
async function waitForQwenReady(maxWaitMs=120000){
 const started=Date.now();
 let status=await checkEngine();
 showStatus(status);
 while(!engineCanGenerate&&status.configured&&Date.now()-started<maxWaitMs){
  const elapsed=Math.max(0,Math.round((Date.now()-started)/1000));
  showPending("Acordando o servidor HARUNEXU… "+elapsed+" s. Sua mensagem está preservada.");
  await new Promise(resolve=>setTimeout(resolve,7000));
  status=await checkEngine();
  showStatus(status);
 }
 return status;
}


$("#memory-toggle").addEventListener("click",()=>setMemoryPanel($("#memory-panel").hidden));
$("#memory-close").addEventListener("click",()=>setMemoryPanel(false));
$("#memory-save").addEventListener("click",()=>{
 const value=$("#memory-input").value.trim();
 if(!value){$("#hint").textContent="Escreva uma informação antes de salvar.";return;}
 try{
  memory.remember(value,{source:"user-explicit"});
  $("#memory-input").value="";renderMemories();
  $("#hint").textContent="Memória salva localmente.";
 }catch(error){$("#hint").textContent="Não foi possível salvar a memória: "+error.message;}
});
$("#new-chat").addEventListener("click",createSession);
$("#sidebar-toggle").addEventListener("click",()=>document.querySelector(".app").classList.contains("sidebar-open")?closeSidebar():openSidebar());
$("#sidebar-backdrop").addEventListener("click",closeSidebar);
document.addEventListener("keydown",event=>{if(event.key==="Escape")closeSidebar()});
$("#attach").addEventListener("click",()=>$("#attachment").click());
$("#attachment").addEventListener("change",async event=>{
 const file=event.target.files?.[0];if(!file)return;
 if(file.size>500000){$("#hint").textContent="Arquivo maior que 500 KB.";event.target.value="";return}
 try{const text=await file.text();pendingAttachment="\n\n[Arquivo: "+file.name+"]\n"+text.slice(0,6000);$("#hint").textContent="Arquivo anexado: "+file.name}
 catch{$("#hint").textContent="Não foi possível ler o arquivo."}event.target.value="";
});
form.addEventListener("submit",async event=>{
 event.preventDefault();
 const typed=input.value.trim();
 if(!typed||sending)return;
 if(!globalThis.QWEN3_CONFIG?.apiBaseUrl){
  $("#hint").textContent="O servidor HARUNEXU ainda não está configurado.";
  return;
 }
 sending=true; send.disabled=true;
 ensureSession();
 const content=typed+pendingAttachment;
 pendingAttachment="";
 const requestId=retryRequestId||makeRequestId();
 retryRequestId=null;
 add("user",content,{requestId});
 input.value="";
 showPending("Conectando à HARUNEXU no servidor…");
 $("#hint").textContent="Verificando se o modelo está pronto…";
 const slow=setTimeout(()=>showPending("A HARUNEXA está processando sua mensagem. Não envie outra ainda; aguarde a resposta…"),4000);
 try{
  const engineStatus=await waitForQwenReady(120000);
  if(!isGenerationAllowed(engineStatus)){
   add("assistant","O servidor HARUNEXU não ficou pronto dentro do limite de espera. Sua pergunta continua no histórico; tente novamente quando o serviço estiver disponível.",{retryable:true});
   $("#hint").textContent="HARUNEXU indisponível no momento.";
   return;
  }
  const result=await respondWithCognition(
   history,memory,planner,
   {
    max_new_tokens:96,
    temperature:0.7,
    top_k:20,
    top_p:0.8,
    repetition_penalty:1.05,
    maxHistoryChars:1050,
    maxHistoryMessages:6,
    maxMemories:1,
    maxSources:1,
    memoryItemChars:320,
    memoryContextChars:320,
    sourceExcerptChars:260,
    sourceContextChars:300,
    maxSystemChars:1350,
    requestId,
    skipHealthCheck:true,
   },
   knowledge,
   generateReply
  );
  addAssistantResult(result.answer,{tool:result.toolUsed});
  $("#hint").textContent=result.toolUsed==="calculator"
    ?"Conta resolvida pela calculadora local da HARUNEXU."
    :"Resposta gerada pela HARUNEXU no servidor.";
 }catch(error){
  if(error instanceof Qwen3NotConfiguredError){
   add("assistant","O servidor HARUNEXU ainda não foi configurado. Confira qwen3-config.js.");
  }else if(error instanceof Qwen3UnavailableError){
   add(
    "assistant",
    "Não consegui concluir a conexão com a HARUNEXU. "+error.message+" Sua pergunta continua salva. Use “Tentar novamente” para repetir a mesma solicitação sem duplicar a conversa.",
    {retryable:true, requestId}
   );
  }else{
   add("assistant","Falha na resposta da HARUNEXU. "+error.message);
   console.error(error);
  }
  await refreshStatus();
 }finally{
  clearTimeout(slow);
  sending=false;
  send.disabled = !globalThis.QWEN3_CONFIG?.apiBaseUrl;
  if(window.matchMedia("(pointer: fine)").matches)input.focus();
 }
});

input.addEventListener("keydown",event=>{if(event.key==="Enter"&&!event.shiftKey){event.preventDefault();form.requestSubmit()}});
input.addEventListener("focus",()=>setTimeout(pinComposer, 60));
window.visualViewport?.addEventListener("resize", pinComposer);
window.visualViewport?.addEventListener("scroll", pinComposer);
// The send button remains disabled until refreshStatus confirms live generation permission.
renderSessions();renderMemories();render();refreshStatus();
