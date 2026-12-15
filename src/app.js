import {
  checkEngine, generateReply, ModelNotConfiguredError, EngineUnavailableError,
} from "./core/engine.js";
import { MemoryStore } from "./core/memory.js";
import { TaskPlanner } from "./core/planner.js";
import { KnowledgeStore } from "./core/knowledge.js";
import { respondWithCognition } from "./core/orchestrator.js";
import { isIllegible } from "./core/legibility.js";

const ILLEGIBLE_NOTICE = "Saída barrada: o checkpoint experimental não formou uma frase. Isso não entra como resposta. O modelo próprio continua conectado; pode enviar outra mensagem.";

const $ = selector => document.querySelector(selector);
const form = $("#chat"), input = $("#prompt"), messages = $("#messages");
const welcome = $("#welcome"), send = $("#send");
const memory = new MemoryStore();
const planner = new TaskPlanner();
const knowledge = new KnowledgeStore();
const sessionsKey = "harunexa.sessions.v1";
const legacyKey = "harunexa.chat.v1";
let pendingAttachment = "";
let engineCanGenerate = Boolean(globalThis.HARUNEXA_CONFIG?.apiBaseUrl);
let sending = false;
let sessions = loadSessions();
let activeId = sessions.activeId;
let history = activeSession()?.messages || [];

function makeId(){return globalThis.crypto?.randomUUID?.() || "chat-"+Date.now()+"-"+Math.random().toString(16).slice(2,8)}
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
function switchSession(id){if(!sessions.items.some(x=>x.id===id))return;activeId=id;history=activeSession().messages;persist();render();renderSessions();closeSidebar()}
function createSession(){const item={id:makeId(),title:"Nova conversa",createdAt:new Date().toISOString(),updatedAt:new Date().toISOString(),messages:[]};sessions.items.unshift(item);sessions.items=sessions.items.slice(0,60);activeId=item.id;history=item.messages;persist();render();renderSessions();closeSidebar();input.focus()}
function deleteSession(id){sessions.items=sessions.items.filter(x=>x.id!==id);if(activeId===id){activeId=sessions.items[0]?.id||null;history=activeSession()?.messages||[]}persist();render();renderSessions()}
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
  body.textContent=item.content;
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
 for(const item of history){
  const junk=item.role==="assistant"&&isIllegible(item.content);
  const article=document.createElement("article");article.className="message "+item.role+(junk?" illegible":"");
  const role=document.createElement("div");role.className="role";role.textContent=item.role==="user"?"VOCÊ":"HARUNEXA";
  const body=document.createElement("div");body.textContent=junk?ILLEGIBLE_NOTICE:item.content;article.append(role,body);
  if(junk){
   const details=document.createElement("details");
   const summary=document.createElement("summary");summary.textContent="Ver a saída bruta";
   const pre=document.createElement("pre");pre.textContent=item.content;
   details.append(summary,pre);article.append(details);
  }
  messages.append(article);
 }
 if(forceBottom||!hasRenderedMessages||wasNearBottom)messages.scrollTop=messages.scrollHeight;
 else messages.scrollTop=previousTop;
 hasRenderedMessages=true;
}
function add(role,content){history.push({role,content,at:new Date().toISOString()});history=history.slice(-100);saveHistory();render({forceBottom:true})}
function showPending(text){
  let article=document.getElementById("pending-reply");
  if(!article){
    article=document.createElement("article");article.className="message assistant";article.id="pending-reply";
    const role=document.createElement("div");role.className="role";role.textContent="HARUNEXA";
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
 const serviceBlocked = status.ready === true && status.generation_enabled !== true;
 engineCanGenerate = status.configured === true && !serviceBlocked;
 send.disabled = sending || !engineCanGenerate;
 const experimental = status.experimental === true || (status.ready === true && status.quality_status !== "conversation_validated");
 const welcomeNote=$("#welcome-note");
 const step = status.checkpoint_step ?? "—";
 if(status.ready && engineCanGenerate && experimental){
  $("#status").textContent="● Cérebro conectado · EXPERIMENTAL";
  if(!sending) $("#hint").textContent="Modelo próprio · passo "+step+". Toque na seta para enviar.";
  if(welcomeNote)welcomeNote.textContent="Checkpoint experimental conectado. A mensagem vai para o modelo próprio. Texto ilegível é barrado, sem usar outra IA.";
 } else if(status.ready && engineCanGenerate){
  $("#status").textContent="● Conectada · "+(status.model_id||"HARUNEXA");
  if(!sending) $("#hint").textContent="Modelo próprio validado · checkpoint "+step+(status.sft_steps?" · SFT "+status.sft_steps:"");
  if(welcomeNote)welcomeNote.textContent="Modelo próprio conectado e validado para conversas.";
 } else if(status.ready){
  $("#status").textContent="● Cérebro conectado · EXPERIMENTAL";
  $("#hint").textContent="O serviço bloqueou a geração deste checkpoint. · passo "+step;
  if(welcomeNote)welcomeNote.textContent="A API está no ar, mas o serviço recusou gerar com este checkpoint.";
 } else if(status.configured){
  $("#status").textContent="● Núcleo próprio indisponível";
  if(!sending) $("#hint").textContent="Não consegui o teste de saúde. Toque na seta para tentar mesmo assim.";
  if(welcomeNote)welcomeNote.textContent="O endereço da API está configurado, mas o modelo não respondeu ao teste de saúde. O envio continua liberado para uma nova tentativa.";
 } else {
  $("#status").textContent="● Núcleo próprio ainda não conectado";
  $("#hint").textContent="Configure o endpoint em harunexa-config.js";
  if(welcomeNote)welcomeNote.textContent="O endpoint do modelo próprio ainda não está configurado.";
 }
}
async function refreshStatus(){showStatus(await checkEngine())}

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
 if(!engineCanGenerate){$("#hint").textContent="O núcleo próprio ainda não liberou o envio.";return;}
 sending=true; send.disabled=true;
 ensureSession();
 const content=typed+pendingAttachment;
 pendingAttachment="";
 add("user",content);
 input.value="";
 showPending("Gerando com o modelo próprio…");
 $("#hint").textContent="HARUNEXA está pensando…";
 const slow=setTimeout(()=>showPending("Acordando o núcleo próprio… a primeira vez pode levar um minuto."), 4000);
 try{
  const engineStatus=await checkEngine();
  showStatus(engineStatus);
  if(!engineCanGenerate){
   add("assistant","O serviço bloqueou a geração deste checkpoint. A sua mensagem ficou nesta conversa, mas o núcleo não produziu uma resposta.");
   return;
  }
  const compact=!engineStatus.context_tokens || engineStatus.context_tokens<=128;
  const result=await respondWithCognition(history,memory,planner,{max_new_tokens:48,temperature:0.7,top_k:40,top_p:0.9,repetition_penalty:1.12,compact},knowledge);
  add("assistant",result.answer);
  $("#hint").textContent=isIllegible(result.answer)?"Saída ilegível barrada. Pode enviar outra mensagem.":"Resposta do modelo próprio.";
 } catch(error){
  if(error instanceof ModelNotConfiguredError){
   add("assistant","Ainda não estou conectada ao meu modelo próprio. Configure a URL do serviço em harunexa-config.js. Não uso outras IAs.");
  } else if(error instanceof EngineUnavailableError){
   add("assistant","Não consegui alcançar o meu núcleo agora. "+error.message+" Toque na seta para tentar de novo.");
  } else {
   add("assistant","Falha na geração. "+error.message);
   console.error(error);
  }
  await refreshStatus();
 } finally {
  clearTimeout(slow);
  sending=false;
  send.disabled=!engineCanGenerate;
  if(window.matchMedia("(pointer: fine)").matches) input.focus();
 }
});
input.addEventListener("keydown",event=>{if(event.key==="Enter"&&!event.shiftKey){event.preventDefault();form.requestSubmit()}});
input.addEventListener("focus",()=>setTimeout(pinComposer, 60));
window.visualViewport?.addEventListener("resize", pinComposer);
window.visualViewport?.addEventListener("scroll", pinComposer);
if(engineCanGenerate){
  send.disabled=false;
  $("#hint").textContent="Toque na seta para enviar ao modelo próprio.";
}
renderSessions();renderMemories();render();refreshStatus();
