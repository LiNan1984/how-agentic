const $ = s => document.querySelector(s);
let state, selectedChoice=null, activeTab='overview', lastStamp='', polling=false, serviceOnline=true, submitting=false, actionError='';
const esc = x => String(x ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const clock = m => `${String(Math.floor(m/60)).padStart(2,'0')}:${String(m%60).padStart(2,'0')}`;
const beats={
 arrival:['第一幕 / 广场试灯','小灯，来搭把手！','广场的灯笼还没挂好，居民们等着今晚的灯会。先去看看场地和物资，完成第一份安排，再把用得上的方法记下来。','陪小灯去试灯','团团 · 活动组织者','今晚灯会就要开始了。先替广场试一次灯吧！'],
 reuse:['第二幕 / 河岸接力','换个地方，再出发。','河岸的来宾更多，电箱却更小。小灯将从一段新对话开始，只带上刚刚整理的技能，重新读取现场要求。','带上技能去河岸','阿栗 · 杂货铺主','物资我另备了一批。可别把广场的数量直接搬过去呀。'],
 workshop:['第三幕 / 工坊升级','做一件自己的工具。','灯笼、椅子、音箱，每份安排都要核对。让小灯把这些检查写成程序；通过检查后，再用于开场活动的新方案。','生成程序，筹备开场','阿栗 · 杂货铺主','我总在重复数这些东西。你能给自己做个核对工具吗？'],
 choice:['第四幕 / 另一种灯会','热闹，有不同的样子。','广场的做法已经用起来了。图书馆提出新的活动要求：先由你确认用途，再让小灯补充对应的技能版本。','确认用途，点亮图书馆','墨墨 · 图书管理员','图书馆也想参加。灯下静读，还是轻声讲故事？'],
 finale:['终幕 / 灯火亮起','每一处，都刚刚好。','今晚的安排都已通过检查。小灯留下了有来源的经验、可以复用的技能，以及真正运行过的核对程序。','翻开小灯的手册','小灯 · 小镇管理员','明天还有新的事情。不过，这一次我知道可以带上什么了。']};
async function api(path,data){const r=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const body=await r.json();if(!r.ok)throw Error(body.error||'请求未完成');return body;}
function showError(message){$('#error').hidden=false;$('#error').textContent=message;}
function render(s){
 s={...s,busy:s.busy||submitting};
 state=s;const b=beats[s.stage],index=['arrival','reuse','workshop','choice','finale'].indexOf(s.stage);
 $('#connection').textContent=s.service.configured?'模型已配置':'等待连接模型';$('#connection').classList.toggle('ready',s.service.configured);
 $('#act-label').textContent=b[0];$('#page-no').textContent=`0${Math.min(index+1,4)}—04`;$('#story-title').textContent=b[1];$('#story-description').textContent=b[2];
 if(s.stage==='arrival'&&s.deliveries.m1&&!s.skills.v1){$('#story-title').textContent='灯已点亮，把方法留下。';$('#story-description').textContent='广场的安排已经交付。小灯接下来会从保存的操作和检查结果中整理经验，无需重新布置广场。';}
 $('#advance').textContent=s.busy?'小灯正在处理…':(!s.service.configured?'先连接模型':s.error?'从留下的记录继续':b[3]);$('#advance').disabled=!serviceOnline||s.busy||(s.service.configured&&s.stage==='choice'&&!selectedChoice&&!s.choice);
 $('#mission-title').textContent=s.mission.title;$('#mission-facts').innerHTML=`<span>${esc(s.mission.request.guests)} 位来宾</span><span>${clock(s.mission.request.start)}—${clock(s.mission.request.end)}</span>`;
 $('#npc-name').textContent=b[4];$('#npc-line').textContent=b[5];
 $('#choice-box').hidden=s.stage!=='choice';if(s.choice)selectedChoice=s.choice;
 document.querySelectorAll('[data-choice]').forEach(el=>{el.classList.toggle('selected',selectedChoice===el.dataset.choice);el.setAttribute('aria-pressed',String(selectedChoice===el.dataset.choice));el.disabled=s.busy||!!s.choice;});
 $('#error').hidden=!(s.error||actionError);if(s.error||actionError)$('#error').textContent=s.error||actionError;
 const current=s.events.at(-1);$('#latest-event').textContent=current?`${current.title}${current.text?' · '+current.text:''}`:'小灯刚刚到任。';
 $('#pulse').classList.toggle('busy',s.busy);$('#world-time').textContent=s.completed?'灯会开幕 · 今晚的安排已就绪':s.busy?'小灯正在行动':'灯会筹备中';
 const count=Object.keys(s.deliveries).length;$('#delivery-count').textContent=`${count} / 4 项安排已检查`;window.townGame?.update(s);
 $('#skill-status').textContent=s.active_skill?`${s.active_skill} · ${s.skills[s.active_skill].steps.length} 条做法`:'等待第一段经历';
 $('#program-status').textContent=s.component?'已检查并采用':'尚未生成';
 $('#usage').textContent=s.usage.requests?`${s.usage.requests} 次模型请求`:'尚未调用模型';
 $('#action-note').textContent=s.busy?'模型正在实际调用工具。可以打开手册查看已发生的行动，刷新不会重复运行。':s.completed?'切换版本只改变以后读取的技能，不会撤销今晚的活动。':s.service.configured?'点击开始后调用模型；你可以继续逛小镇。':'先连接模型，再由你决定何时开始。';
 $('#ending').hidden=!s.completed;$('#new-button').disabled=s.busy;
 document.querySelectorAll('.acts button').forEach((el,i)=>{el.classList.toggle('active',i===Math.min(index,3));el.classList.toggle('done',i<index);el.setAttribute('aria-current',i===Math.min(index,3)?'step':'false');});
 updateMissionPresentation(s);
 const stamp=[s.id,s.events.length,s.busy,s.active_skill].join('|');
 if($('#notebook').open && lastStamp!==stamp)renderNotebook();lastStamp=stamp;
}
async function refresh(){if(polling)return;polling=true;try{const fresh=await api('/api/state');serviceOnline=true;render(fresh);}catch(e){serviceOnline=false;$('#connection').textContent='服务连接中断';$('#connection').classList.remove('ready');$('#advance').disabled=true;$('#action-note').textContent='暂时无法连接本机服务，恢复后可以继续；请保留当前页面。';$('#world-time').textContent='本机服务连接中断';}finally{polling=false;}}
function openNotebook(tab='overview'){$('#mission-dialog').close();$('#notebook-error').hidden=true;activeTab=tab;if(!$('#notebook').open)$('#notebook').showModal();renderNotebook();$('#notebook-body').scrollTop=0;window.dispatchEvent(new CustomEvent('town:notebook'));}
async function renderNotebook(){
 if(!state)return;const s=state,body=$('#notebook-body');document.querySelectorAll('.tabs button').forEach(b=>{b.classList.toggle('active',b.dataset.tab===activeTab);b.setAttribute('aria-pressed',String(b.dataset.tab===activeTab));});
 $('#notebook-summary').innerHTML=notebookSummary(s);
 if(activeTab==='overview'){
  body.innerHTML=renderNotebookOverview(s);
 }else if(activeTab==='skills'){
  body.innerHTML=renderNotebookSkills(s);
 }else if(activeTab==='program'){
  body.innerHTML=renderNotebookProgram(s);
  document.querySelectorAll('.source-button').forEach(b=>b.onclick=async()=>{try{const r=await api(`/api/artifact/${b.dataset.source}/checker.py`);$('#source-'+b.dataset.source).innerHTML=`<pre>${esc(r.text)}</pre>`;}catch(e){b.textContent=e.message;}});
 }else if(activeTab==='history'){
  body.innerHTML=renderNotebookHistory(s);
 }else if(activeTab==='journeys'){
  body.innerHTML='<h3>选择一段旅程</h3><p>每段旅程保留各自的故事、版本和调用记录。</p>'+s.sessions.map(id=>`<div class="note-card"><button class="session-button" data-session="${esc(id)}" ${s.busy?'disabled':''}><strong>${/^\d{8}-\d{6}-/.test(id)?`${id.slice(4,6)} 月 ${id.slice(6,8)} 日 · ${id.slice(9,11)}:${id.slice(11,13)}`:esc(id)}</strong><small>${id===s.id?'正在查看 · ':''}旅程 ${esc(id.slice(-6))}</small></button></div>`).join('');
  document.querySelectorAll('.session-button').forEach(b=>b.onclick=async()=>{if(state.busy)return;try{selectedChoice=null;activeTab='history';render(await api('/api/select',{id:b.dataset.session}));renderNotebook();}catch(e){body.textContent=e.message;}});
 }else if(activeTab==='versions'){
  body.innerHTML=renderNotebookVersions(s);
  document.querySelectorAll('[data-version]').forEach(b=>b.onclick=async()=>{try{render(await api('/api/version',{version:b.dataset.version}));}catch(e){$('#notebook-error').textContent=e.message;$('#notebook-error').hidden=false;}});
 }
}
$('#advance').onclick=async()=>{if(!state||!serviceOnline||submitting||state.busy)return;if(state.completed){openNotebook();return;}if(!state.service.configured){openSettings();return;}try{actionError='';submitting=true;render(state);$('#mission-dialog').close();await api('/api/advance',{choice:selectedChoice});}catch(e){actionError=e.message;openMission();showError(e.message);}finally{submitting=false;await refresh();}};
document.querySelectorAll('[data-choice]').forEach(b=>b.onclick=()=>{selectedChoice=b.dataset.choice;render(state);});
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>openNotebook(b.dataset.tab));
$('#notebook-body').addEventListener('click',e=>{const b=e.target.closest('[data-notebook-tab]');if(b)openNotebook(b.dataset.notebookTab);});
$('#journal-button').onclick=()=>openNotebook();$('#ending-journal').onclick=()=>openNotebook();$('#close-notebook').onclick=()=>$('#notebook').close();
$('#new-button').onclick=async()=>{if(!confirm('开启新的旅程？已有的行动和版本会留在历史旅程中。新旅程将使用新的调用预算。'))return;try{selectedChoice=null;render(await api('/api/new',{}));}catch(e){showError(e.message);}};
$('#history-button').onclick=()=>openNotebook('journeys');
document.querySelectorAll('[data-place]').forEach(el=>{const show=()=>{const p=state?.places[el.dataset.place];if(!p)return;$('#resident-title').textContent=p.name+' · '+p.host;const d=Object.values(state.deliveries).filter(x=>x.plan.place===el.dataset.place).at(-1);$('#resident-line').textContent=p.line+(d?`\n最新布置已通过检查：${d.plan.lanterns} 盏灯笼，${d.plan.chairs} 把椅子，${d.plan.speakers} 个音箱，音量 ${d.plan.volume}。`:'');$('#residents').showModal();};el.onclick=show;el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show();}};});
$('#close-residents').onclick=()=>$('#residents').close();
function openMission(){if(state?.completed){openNotebook();return;}if(!$('#mission-dialog').open)$('#mission-dialog').showModal();}
$('#close-mission').onclick=()=>$('#mission-dialog').close();$('#mission-later').onclick=()=>$('#mission-dialog').close();$('#mission-locate').onclick=()=>{$('#mission-dialog').close();window.townGame?.goGoal();};
function openSettings(){$('#mission-dialog').close();$('#base-url').value=state?.service.base_url||'';$('#model-id').value=state?.service.model||'';$('#config-error').hidden=true;$('#settings').showModal();}
function completeBasePath(){
 try{const url=new URL($('#base-url').value.trim());if(url.pathname==='/'&&!url.search&&!url.hash){url.pathname='/v1';$('#base-url').value=url.href;}}
 catch{/* The form and service will show an invalid address instead of guessing. */}
}
$('#base-url').addEventListener('blur',completeBasePath);
$('#settings').addEventListener('close',()=>{$('#api-key').value='';});
$('#connection').onclick=openSettings;$('#close-settings').onclick=()=>{$('#api-key').value='';$('#settings').close();};
$('#config-form').onsubmit=async e=>{e.preventDefault();completeBasePath();try{const s=await api('/api/config',{base_url:$('#base-url').value,model:$('#model-id').value,key:$('#api-key').value});$('#api-key').value='';$('#settings').close();render(s);}catch(err){$('#config-error').textContent=err.message;$('#config-error').hidden=false;}};
refresh();setInterval(refresh,1500);
