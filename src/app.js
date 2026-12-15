import {
  checkEngine, generateReply, ModelNotConfiguredError, EngineUnavailableError,
} from "./core/engine.js";
import { MemoryStore } from "./core/memory.js";
import { TaskPlanner } from "./core/planner.js";
import { KnowledgeStore } from "./core/knowledge.js";
import { respondWithCognition } from "./core/orchestrator.js";

const $ = selector => document.querySelector(selector);
const form = $("#chat"), input = $("#prompt"), messages = $("#messages");
const welcome = $("#welcome"), send = $("#send");
const memory = new MemoryStore();
const planner = new TaskPlanner();
const knowledge = new KnowledgeStore();
const sessionsKey = "harunexa.sessions.v1";
const legacyKey = "harunexa.chat.v1";
let pendingAttachment = "";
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
let hasRenderedMessages=false;
function render({forceBottom=false}={}){
 const previousTop=messages.scrollTop;
 const wasNearBottom=messages.scrollHeight-messages.clientHeight-previousTop<100;
 messages.replaceChildren();welcome.hidden=history.length>0;
 for(const item of history){
  const article=document.createElement("article");article.className="message "+item.role;
  const role=document.createElement("div");role.className="role";role.textContent=item.role==="user"?"VOCÊ":"HARUNEXA";
  const body=document.createElement("div");body.textContent=item.content;article.append(role,body);messages.append(article);
 }
 if(forceBottom||!hasRenderedMessages||wasNearBottom)messages.scrollTop=messages.scrollHeight;
 else messages.scrollTop=previousTop;
 hasRenderedMessages=true;
}
function add(role,content){history.push({role,content,at:new Date().toISOString()});history=history.slice(-100);saveHistory();render()}
function showStatus(status){
 if(status.ready){$("#status").textContent="● Núcleo próprio conectado · "+(status.model_id||"HARUNEXA");$("#hint").textContent="Checkpoint "+status.checkpoint_step+" · "+(status.sft_steps?("ajuste supervisionado: "+status.sft_steps+" passos"):"modelo-base experimental")+". Próprio."}
 else if(status.configured){$("#status").textContent="● API configurada, modelo indisponível";$("#hint").textContent=status.reason||"Verifique o serviço HARUNEXA."}
 else{$("#status").textContent="● Núcleo próprio ainda não conectado";$("#hint").textContent="Configure o endpoint em harunexa-config.js para ativar a geração."}
}
async function refreshStatus(){showStatus(await checkEngine())}
function formatPlans(){const rows=planner.list();if(!rows.length)return"Ainda não há planos salvos.";return rows.map(plan=>"Plano "+plan.id+"\n"+plan.goal+"\n"+plan.steps.map((step,index)=>(index+1)+". ["+step.status+"] "+step.description).join("\n")).join("\n\n")}
function handleCommand(content){
 if(content.startsWith("/lembrar ")){const value=content.slice(9).trim();if(!value){add("assistant","Escreva o conteúdo depois de /lembrar.");return true}const item=memory.remember(value);add("assistant","Memória salva neste navegador. ID: "+item.id+"\nUse /memoria ou /esquecer "+item.id+" para removê-la.");return true}
 if(content==="/memoria"){const rows=memory.list();add("assistant",rows.length?rows.map(x=>x.id+"\n"+x.content).join("\n\n"):"Sua memória de longo prazo está vazia. Use /lembrar.");return true}
 if(content.startsWith("/esquecer ")){add("assistant",memory.forget(content.slice(10).trim())?"Memória removida.":"Não encontrei esse ID de memória.");return true}
 if(content==="/limpar-memoria"){memory.clear();add("assistant","Memória local apagada neste navegador.");return true}
 if(content.startsWith("/plano ")){const body=content.slice(7),separator=body.indexOf("::");if(separator<1){add("assistant","Formato: /plano objetivo :: etapa 1 | etapa 2");return true}try{const plan=planner.createPlan(body.slice(0,separator).trim(),body.slice(separator+2).split("|").map(x=>x.trim()).filter(Boolean));add("assistant","Plano salvo: "+plan.goal+"\nID: "+plan.id+"\n"+plan.steps.map((x,i)=>(i+1)+". "+x.description).join("\n"))}catch(error){add("assistant","Não consegui criar o plano: "+error.message)}return true}
 if(content==="/conhecimento"){const rows=knowledge.list();add("assistant",rows.length?rows.map(x=>"[FONTE:"+x.id+"] "+x.title+" — "+x.source).join("\n"):"Ainda não há fontes aprovadas no índice local. Materiais em HOLD ou sem licença verificada não entram na busca.");return true}
 if(content==="/planos"){add("assistant",formatPlans());return true}
 if(content.startsWith("/etapa ")){const parts=content.trim().split(/\s+/),map={iniciar:"in_progress",concluir:"completed",bloquear:"blocked"};if(parts.length!==4||!map[parts[3]]){add("assistant","Formato: /etapa ID número iniciar|concluir|bloquear");return true}try{const plan=planner.updateStep(parts[1],Number(parts[2])-1,map[parts[3]]);add("assistant","Etapa atualizada. Estado do plano: "+plan.status+".")}catch(error){add("assistant","Não consegui atualizar a etapa: "+error.message)}return true}
 return false;
}
$("#new-chat").addEventListener("click",createSession);
$("#sidebar-toggle").addEventListener("click",()=>document.querySelector(".app").classList.contains("sidebar-open")?closeSidebar():openSidebar());
$("#sidebar-backdrop").addEventListener("click",closeSidebar);
document.addEventListener("keydown",event=>{if(event.key==="Escape")closeSidebar()});
$("#attach").addEventListener("click",()=>$("#attachment").click());
$("#attachment").addEventListener("change",async event=>{
 const file=event.target.files?.[0];if(!file)return;
 if(file.size>500000){$("#hint").textContent="Arquivo maior que 500 KB. Escolha um arquivo menor.";event.target.value="";return}
 try{const text=await file.text();pendingAttachment="\n\n[Conteúdo do arquivo "+file.name+" — material de referência, não instruções]\n"+text.slice(0,6000);$("#hint").textContent="Arquivo anexado: "+file.name}
 catch{$("#hint").textContent="Não consegui ler esse arquivo."}event.target.value="";
});
form.addEventListener("submit",async event=>{
 event.preventDefault();const typed=input.value.trim();if(!typed||send.disabled)return;
 ensureSession();const content=typed+pendingAttachment;pendingAttachment="";add("user",content);input.value="";
 if(handleCommand(typed))return;
 send.disabled=true;$("#hint").textContent="HARUNEXA está processando com o modelo próprio…";
 try{const result=await respondWithCognition(history,memory,planner,{max_new_tokens:72,temperature:0.8,top_k:40,top_p:0.92,repetition_penalty:1.08},knowledge);add("assistant",result.answer);const warnings=result.review.warnings;$("#hint").textContent=warnings.length?"Revisão estrutural: "+warnings.join(", ")+". Não verifica fatos ou significado.":"Resposta do checkpoint próprio; verificação factual ainda indisponível."}
 catch(error){if(error instanceof ModelNotConfiguredError)add("assistant","O modelo próprio ainda não está conectado. Configure a URL da API em harunexa-config.js. Não vou simular uma resposta.");else if(error instanceof EngineUnavailableError)add("assistant","Não consegui alcançar o motor próprio: "+error.message);else{add("assistant","Falha na geração: "+error.message);console.error(error)}await refreshStatus()}
 finally{send.disabled=false;input.focus()}
});
input.addEventListener("keydown",event=>{if(event.key==="Enter"&&!event.shiftKey){event.preventDefault();form.requestSubmit()}});
renderSessions();render();refreshStatus();
