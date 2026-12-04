let current=null, currentProject=null, config=null, versionShown=null, shotsShown=null;
const $=s=>document.querySelector(s);
const escapeText=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,method='GET',body){const r=await fetch(path,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const data=await r.json();if(!r.ok)throw Error(data.detail||'请求失败');return data;}
function toast(text){$('#toast').textContent=text;$('#toast').hidden=false;setTimeout(()=>$('#toast').hidden=true,6500);}
function fileURL(path){return '/files/'+current+'/'+path.replaceAll('\\','/').split('/').map(encodeURIComponent).join('/');}
const names={new:'等待开始',planning:'成员正在创作',awaiting_review:'等待你确认',approved:'分镜已确认',producing:'素材制作中',pilot_ready:'首镜头可试看',images_ready:'分镜图已就绪',preview_ready:'可以放映',needs_attention:'需要处理'};
function renderTasks(p){const tasks=p.media_tasks||[],unknown=tasks.filter(t=>['unknown','submitting'].includes(t.state));const states={complete:'已取得素材',queued:'已接单，可继续查询',unknown:'提交结果待核对',submitting:'正在提交',rejected:'请求被拒绝',failed:'服务任务失败',ready_download:'已生成，等待下载',retry_ready:'已允许重试，等待继续制作'};$('#media-tasks').innerHTML=tasks.map(t=>`<div class="media-task"><strong>${escapeText(states[t.state]||t.state)}</strong><small>${escapeText(t.endpoint)} · ${escapeText(t.fingerprint)}</small><p>${escapeText(t.prompt||'早期记录，请结合原分镜核对')}</p>${t.http_status?`<small>HTTP ${escapeText(t.http_status)}</small>`:''}${t.state==='rejected'?`<button class="outline" data-retry="${escapeText(t.fingerprint)}" ${p.busy?'disabled':''}>配置已修正，允许下次重试</button>`:''}</div>`).join('')||'<p class="hint">开始 API 媒体制作后，这里显示每次请求。</p>';$('#recovery').hidden=!unknown.length;const selected=$('#recovery-asset').value;$('#recovery-asset').innerHTML=unknown.map(t=>`<option value="${escapeText(t.fingerprint)}">${escapeText(t.kind||'素材')} · ${escapeText(t.fingerprint)}</option>`).join('');if(unknown.some(t=>t.fingerprint===selected))$('#recovery-asset').value=selected;$('#reconcile').disabled=p.busy;}
function renderShots(p){
 const shots=p.plan?.shots||[], context=JSON.stringify([p.id,p.revision,shots]);
 if(shotsShown!==context){
   shotsShown=context;
   $('#shots').innerHTML=shots.map(s=>`<article class="shot" data-shot="${s.id}"></article>`).join('')||'<p class="hint">故事与分镜会在这里逐步展开。</p>';
 }
 for(const s of shots){
   const asset=p.assets?.[s.id],card=$(`#shots [data-shot="${s.id}"]`), signature=JSON.stringify(asset||{});
   if(card.dataset.asset===signature)continue;
   card.dataset.asset=signature;
   card.innerHTML=`<div class="frame">${asset?.image?`<img src="${fileURL(asset.image)}" alt="${escapeText(s.title)}">`:s.id.toUpperCase()}</div><div class="copy"><small>${s.id.toUpperCase()} / ${s.seconds} 秒</small><h3>${escapeText(s.title)}</h3><p>${escapeText(s.action)}</p>${asset?.video?`<video controls preload="metadata" src="${fileURL(asset.video)}" style="width:100%"></video>`:''}</div>`;
 }
}
async function list(){const ps=await api('/api/projects');$('#projects').innerHTML=ps.map(p=>`<button data-id="${p.id}" class="${p.id===current?'selected':''}">${escapeText(p.plan?.title||p.brief.slice(0,18))}</button>`).join('');}
async function refresh(){if(!current)return;const p=await api('/api/projects/'+current);currentProject=p;$('#welcome').hidden=true;$('#work').hidden=false;$('#title').textContent=p.plan?.title||'故事正在起笔';$('#logline').textContent=p.plan?.logline||'先让成员读懂你的创作意图。';$('#mode-label').textContent=p.mode==='rehearsal'?'流程预演 / 固定示例，不使用 API':'原创短片 / API 创作';$('#status').textContent=names[p.status]||p.status;$('#brief-display').textContent=p.brief;$('#cast').textContent=p.plan?'角色约定：'+p.plan.character+' · '+p.plan.style:'';$('#version').textContent=p.revision?'分镜版本 '+p.revision:'';$('#error').hidden=!p.error;$('#error').textContent=p.error||'';
renderShots(p);
if(versionShown!==p.revision){$('#plan-json').value=p.plan?JSON.stringify(p.plan,null,2):'';versionShown=p.revision;}
document.querySelectorAll('[data-action]').forEach(b=>{const action=b.dataset.action;b.disabled=p.busy||(action==='plan'&&p.mode==='live'&&!config.llm_ready)||(action==='approve'&&(!p.plan||p.approved===p.revision))||(['images','film','pilot'].includes(action)&&(!p.plan||p.approved!==p.revision||(p.mode==='live'&&!config.media_ready)));});$('#revise').disabled=p.busy||!p.plan||p.mode==='rehearsal';$('#save-plan').disabled=p.busy||!p.plan;
$('#production-note').textContent=p.mode==='rehearsal'?'预演只生成带明确标识的分镜卡与无声视频，用于体验流程。':`媒体制作使用真实付费 API。首轮约 1 张角色参考图、${p.plan?.shots.length||6} 张分镜图及同数视频片段；每项目提交上限 ${config.max_media_requests} 次。可先试一个镜头，检查画面与运动，再决定是否制作成片。`;
$('#events').innerHTML=(p.events||[]).slice().reverse().map(e=>`<div class="event"><time>${new Date(e.at*1000).toLocaleTimeString('zh-CN',{hour12:false})}</time><strong>${escapeText(e.actor)}</strong><span>${escapeText(e.action)}${e.shot?' · '+escapeText(e.shot):''}${e.review?' · '+escapeText(JSON.stringify(e.review)):''}</span></div>`).join('');
const out=p.current_export;$('#screening').hidden=!out;if(out){const url=fileURL(out.path);if($('#film').getAttribute('src')!==url)$('#film').src=url;$('#download').href=url;$('#film-note').textContent=out.rehearsal?'流程预演视频：固定分镜卡、无声，未使用图像或视频模型。':`${out.duration_seconds} 秒 · ${out.shots} 个镜头。请播放检查角色、动作、镜头衔接和声音；自动编码检查不代表成片质量已通过。`;}}
async function select(id){current=id;versionShown=null;$('#receipt').value='';$('#confirmed-input').checked=false;await refresh();renderTasks(currentProject);await list();}
$('#projects').onclick=e=>{const id=e.target.closest('button')?.dataset.id;if(id)select(id).catch(e=>toast(e.message));};
$('#new-project').onclick=()=>{current=null;currentProject=null;$('#welcome').hidden=false;$('#work').hidden=true;list();};
$('#create').onsubmit=async e=>{e.preventDefault();try{const p=await api('/api/projects','POST',{brief:$('#brief').value,mode:$('#mode').value});await select(p.id);}catch(e){toast(e.message);}};
async function action(action,feedback=''){try{await api('/api/projects/'+current+'/action','POST',{action,feedback,revision:currentProject.revision});await refresh();}catch(e){toast(e.message);}}
document.querySelectorAll('[data-action]').forEach(b=>b.onclick=()=>action(b.dataset.action));$('#revise').onclick=()=>{if(!$('#feedback').value.trim())return toast('先写下想调整的地方');action('plan',$('#feedback').value);};
$('#save-plan').onclick=async()=>{try{await api('/api/projects/'+current+'/plan','PUT',{revision:currentProject.revision,plan:JSON.parse($('#plan-json').value)});await refresh();toast('新版本已保存，请重新确认');}catch(e){toast(e.message);}};
$('#reconcile').onclick=async()=>{try{await api('/api/projects/'+current+'/reconcile','POST',{fingerprint:$('#recovery-asset').value,receipt:JSON.parse($('#receipt').value),confirmed_input:$('#confirmed-input').checked});$('#receipt').value='';$('#confirmed-input').checked=false;await refresh();renderTasks(currentProject);toast('已关联原任务。点击制作 / 继续成片可查询结果。');}catch(e){toast(e.message);}};
(async()=>{try{config=await api('/api/config');if(config.media_provider==='ark'){$('#receipt').placeholder=JSON.stringify({id:'cgt-原视频任务编号'});$('#recovery-note').textContent='在火山方舟核对模型、提示和首帧，填入原视频任务编号。此入口只关联视频；同步图片的未知提交需另行核对服务记录。';}$('#connection').textContent=config.llm_ready?(config.media_ready?'创作服务已配置':'文字已配置 · 待接媒体'):'API 尚未配置';await list();}catch(e){toast(e.message);}})();
setInterval(()=>{if(current)refresh().then(()=>renderTasks(currentProject)).catch(e=>toast(e.message));},3000);

$('#media-tasks').onclick=async e=>{const fingerprint=e.target.closest('[data-retry]')?.dataset.retry;if(!fingerprint)return;try{await api('/api/projects/'+current+'/retry-rejected','POST',{fingerprint});await refresh();renderTasks(currentProject);toast('已安排重试。下一次继续制作会计入请求上限。');}catch(error){toast(error.message);}};
