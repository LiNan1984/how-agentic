/* Presentation of persisted journey evidence. No model calls or state mutations. */
function notebookIcon(name){return `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;}
function notebookEvidence(event){
 if(!event)return '<p class="nb-muted">这条来源记录暂未找到。</p>';
 return `<details class="nb-evidence"><summary>${esc(event.id)} · ${esc(event.title)} · 原始记录</summary><pre>${esc(JSON.stringify({input:event.arguments,result:event.result,text:event.text},null,2))}</pre></details>`;
}
function notebookFacts(event){
 const r=event?.result;
 if(!r)return '<p class="nb-muted">还没有取得这处现场的资料。</p>';
 if(r.venue&&r.request)return `<dl class="nb-facts"><div><dt>来宾</dt><dd>${esc(r.request.guests)} <small>人</small></dd></div><div><dt>供电上限</dt><dd>${esc(r.venue.power_limit)} <small>W</small></dd></div></dl>`;
 if(r.inventory)return `<p class="nb-stock">本批库存：${esc(r.inventory.lanterns)} 盏灯笼 · ${esc(r.inventory.chairs)} 把椅子 · ${esc(r.inventory.speakers)} 个音箱</p>`;
 return `<p class="nb-muted">${esc(event.title)} · 已保留工具返回内容</p>`;
}
function notebookSummary(s){
 const skill=s.skills?.[s.active_skill];
 const done=Object.keys(s.deliveries||{}).length;
 return `<div class="nb-portrait"><img src="notebook-art.png" alt="小灯在灯下整理自己的手册" width="768" height="512"></div>
 <p class="nb-aside-kicker">今晚的经历，明天的办法</p>
 <h3>${s.completed?'灯会亮起，方法留下。':skill?'带上方法，再出发。':'手册的第一页，等你来写。'}</h3>
 <p class="nb-aside-copy">${skill?'从一次行动找到依据，让下一次有方法可循。':'先到广场找团团，完成试灯，再回来看看留下了什么。'}</p>
 <dl class="nb-stats"><div><dt>已交付</dt><dd>${done}<small> / 4</small></dd></div><div><dt>经验</dt><dd>${skill?.lessons?.length||0}<small> 条</small></dd></div><div><dt>技能步骤</dt><dd>${skill?.steps?.length||0}<small> 条</small></dd></div></dl>
 <div class="nb-current"><span class="nb-status-dot"></span>${skill?'当前采用 '+esc(s.active_skill):'尚未形成技能'}</div>
 <small class="nb-journey">本次旅程 · ${esc(s.id.slice(-6))}</small>`;
}
function renderNotebookOverview(s){
 const events=s.events||[], skill=s.skills?.v1||s.skills?.[s.active_skill];
 if(!skill)return `<div class="nb-intro"><span class="nb-overline">从第一件小事开始</span><h3>每次经历，都可以留下点什么。</h3><p>先完成广场试灯，再来追踪一条做法的来源与使用。</p></div><div class="nb-empty-route"><div>${notebookIcon('map')}<b>完成委托</b><span>查现场，定方案</span></div><span>→</span><div>${notebookIcon('book')}<b>整理做法</b><span>从真实操作留下经验</span></div><span>→</span><div>${notebookIcon('path')}<b>带到下一次</b><span>读新条件，重新安排</span></div></div><p class="nb-muted">整理出第一份技能后，这里会逐步展开；已有操作可以在“行动记录”中查看。</p>`;
 // Select a lesson backed by a site inspection, not an invented summary.
 const lesson=skill.lessons?.find(l=>l.source_event_ids.some(id=>events.find(e=>e.id===id)?.tool==='inspect'))||skill.lessons?.[0];
 const sourceEvents=(lesson?.source_event_ids||[]).map(id=>events.find(e=>e.id===id)).filter(Boolean);
 const initial=sourceEvents.find(e=>e.result?.venue);
 const stock=sourceEvents.find(e=>e.result?.inventory);
 const sourceMission=sourceEvents.find(e=>e.mission)?.mission;
 const reuse=events.find(e=>e.tool==='load_skill'&&e.mission!==sourceMission&&e.result?.version===skill.version);
 const reuseSite=reuse&&events.find(e=>e.mission===reuse.mission&&e.tool==='inspect'&&e.result?.venue);
 const delivery=reuse&&s.deliveries?.[reuse.mission];
 const missionName=id=>events.find(e=>e.kind==='mission'&&e.mission===id)?.title||'任务记录';
 const sourceName=sourceMission?missionName(sourceMission):'来源记录';
 const candidates=events.filter(e=>e.kind==='candidate');
 const componentRuns=events.filter(e=>e.tool==='run_component'&&e.result?.version&&e.result?.accepted===true);
 const componentNote=s.component?`${esc(s.component)} · ${componentRuns.length} 次调用返回通过`:`${candidates.length} 个候选 · 尚未采用`;
 const versionCount=Object.keys(s.skills||{}).length;
 return `<div class="nb-intro"><span class="nb-overline">一条做法的来路与去处</span><h3>经历怎样变成下一次的帮手？</h3><p>沿着这段旅程，看现场记录怎样留下做法，又在哪一次任务中被读到。</p></div>
 <div class="nb-chain">
 <section class="nb-panel nb-origin"><div class="nb-panel-head"><span class="nb-number">01</span><span>原始经历<small>从现场取得依据</small></span>${notebookIcon('map')}</div>
 <h4>${esc(sourceName)}</h4>${notebookFacts(initial||sourceEvents[0])}${stock?notebookFacts(stock):''}
 <div class="nb-source-links">${sourceEvents.map(notebookEvidence).join('')||'<p class="nb-muted">尚无可展开的来源。</p>'}</div>
 <p class="nb-panel-note">记下当时的条件，保留做法的来源。</p></section>
 <section class="nb-panel nb-method"><div class="nb-panel-head"><span class="nb-number">02</span><span>留下做法<small>从经历整理为技能</small></span>${notebookIcon('book')}</div>
 <h4>这次留下的一条经验</h4><blockquote>${esc(lesson?.lesson||'尚未整理经验。')}</blockquote>
 <div class="nb-skill-slip"><span class="nb-small-label">写入技能 ${esc(skill.version)}</span><strong>${esc(skill.title)}</strong><span>${skill.steps.length} 个步骤 · 查看完整操作说明</span></div>
 <button class="nb-text-button" data-notebook-tab="skills">翻开经验与技能 ${notebookIcon('arrow')}</button></section>
 <section class="nb-panel nb-reuse"><div class="nb-panel-head"><span class="nb-number">03</span><span>后续使用<small>带着方法重新安排</small></span>${notebookIcon('path')}</div>
 <h4>${reuse?esc(missionName(reuse.mission)):'下一次委托'}</h4>
 ${reuse?`<p class="nb-loaded">${esc(reuse.id)} · 已读取技能 ${esc(reuse.result.version)}</p>${notebookFacts(reuseSite)}${delivery?`<div class="nb-delivery"><strong>${delivery.grade?.ok?'交付检查通过':'交付检查未通过'}</strong><span>${esc(delivery.plan.lanterns)} 盏灯笼 · ${esc(delivery.plan.chairs)} 把椅子 · ${esc(delivery.plan.speakers)} 个音箱</span></div>`:'<p class="nb-muted">尚未完成交付。</p>'}${notebookEvidence(reuse)}`:'<p class="nb-muted">还没有后续任务读取这份技能。继续旅程后，这里会显示实际使用记录。</p>'}
 <p class="nb-panel-note">方法可以复用，现场条件仍需重新读取。</p></section></div>
 <div class="nb-next-pages"><button data-notebook-tab="program">${notebookIcon('tool')}<span><strong>把检查写成程序</strong><small>${componentNote}</small></span><span>↗</span></button><button data-notebook-tab="versions">${notebookIcon('spark')}<span><strong>为新用途保留版本</strong><small>${versionCount} 个版本 · ${s.choice?(s.choice==='quiet'?'图书馆：灯下静读':'图书馆：轻声故事会'):'用途尚未确认'}</small></span><span>↗</span></button></div>`;
}
function renderNotebookSkills(s){
 const skill=s.skills?.[s.active_skill];
 if(!skill)return renderNotebookOverview(s);
 const additional=(skill.library_steps||[]).filter(step=>!skill.steps.includes(step));
 return `<div class="nb-intro"><span class="nb-overline">经验与技能 · ${esc(s.active_skill)}</span><h3>${esc(skill.title)}</h3><p>每条经验保留来源，操作步骤用于后续任务。具体人数与设备数量仍从现场取得。</p></div>
 <div class="nb-skill-columns"><section><div class="nb-section-label">可复用的步骤 <span>${skill.steps.length}</span></div><ol class="nb-step-list">${skill.steps.map((step,i)=>`<li><span>${String(i+1).padStart(2,'0')}</span><p>${esc(step)}</p></li>`).join('')}</ol>
 ${additional.length?`<div class="nb-local-rule"><span class="nb-small-label">仅用于图书馆</span>${additional.map(x=>`<p>${esc(x)}</p>`).join('')}</div>`:''}</section>
 <section><div class="nb-section-label">这些做法从哪里来 <span>${skill.lessons.length}</span></div><div class="nb-lesson-list">${skill.lessons.map((l,i)=>`<article><span class="nb-small-label">经验 ${String(i+1).padStart(2,'0')}</span><p>${esc(l.lesson)}</p>${l.source_event_ids.map(id=>notebookEvidence(s.events.find(e=>e.id===id))).join('')}</article>`).join('')}</div></section></div>`;
}
function renderNotebookVersions(s){
 const versions=Object.values(s.skills||{});
 const reason=s.busy?'小灯正在处理任务，完成后可以切换。':!s.completed?'完成四幕故事后，可以在这里切回旧版或恢复新版。':'';
 return `<div class="nb-intro"><span class="nb-overline">版本 · 保留每一次变化</span><h3>新方法留下，旧做法也有来处。</h3><p>选一份操作说明用于后续任务。可以先比较适用范围，再决定采用哪一版。</p></div>
 ${versions.length?`<div class="nb-version-grid">${versions.map(v=>{const current=s.active_skill===v.version;return `<article class="nb-version-card ${current?'is-current':''}"><div class="nb-version-top"><span class="nb-version-number">${esc(v.version)}</span><span class="nb-badge ${current?'good':''}">${current?'当前采用':'已保存'}</span></div><h4>${v.library_policy?'为图书馆补充做法':'通用活动筹备'}</h4><p>${v.library_policy?`图书馆采用${v.library_policy.mode==='quiet'?'灯下静读，不使用音箱。':'轻声故事会，保留低音量扩音。'}`:'查现场、点物资、计算设备，再检查交付。具体条件由每次任务提供。'}</p><ul><li>${v.steps.length} 条通用步骤</li><li>${v.lessons.length} 条经验保留来源</li><li>${v.library_policy?'新增要求只用于图书馆':'适用于不同场地的筹备任务'}</li></ul><button data-version="${esc(v.version)}" ${!s.completed||s.busy||current?'disabled':''}>${current?'正在使用':v.version==='v1'?'切回 v1':'采用 '+esc(v.version)}</button></article>`;}).join('')}</div>`:'<div class="note-card empty-note"><h3>第一份技能还在路上。</h3><p>完成广场试灯并整理做法后，就会留下第一个版本。</p></div>'}
 ${reason?`<p class="nb-version-reason">${esc(reason)}</p>`:''}
 <div class="nb-preserved">${notebookIcon('book')}<div><strong>换的是方法，留下的是经历。</strong><p>已确认的用途和已完成的活动不会随版本切换而撤销。旧版若没有新用途的说明，需要补充要求后再用。</p></div></div>
 ${s.events.filter(e=>e.regression).map(e=>`<details class="nb-evidence"><summary>查看新旧用途的检查记录</summary><pre>${esc(JSON.stringify(e.regression,null,2))}</pre></details>`).join('')}`;
}
function renderNotebookProgram(s){
 const candidates=s.events.filter(e=>e.kind==='candidate');
 return `<div class="nb-intro"><span class="nb-overline">工坊 · 从做法到工具</span><h3>让反复核对，有自己的程序。</h3><p>生成候选，检查有效与违规方案，再用于交付。最终安排仍由环境独立验收。</p></div>`+
 (candidates.length?candidates.map(e=>{
  const cases=e.grade?.cases||[],matched=cases.filter(c=>c.actual===c.expected).length;
  const calls=s.events.filter(x=>x.tool==='run_component'&&x.result?.version===e.version);
  const active=s.component===e.version;
  return `<article class="nb-tool-card"><div class="nb-tool-heading">${notebookIcon('tool')}<div><h4>${esc(e.version)}</h4><small>${esc(e.id)} · 设备核对组件</small></div><span class="nb-badge ${e.grade?.ok?'good':'pending'}">${active?'已启用':e.grade?.ok?'检查通过':'需要修订'}</span></div><p>${esc(e.text)}</p><dl class="nb-tool-metrics"><div><dt>样例符合预期</dt><dd>${matched}<small> / ${cases.length}</small></dd></div><div><dt>实际调用记录</dt><dd>${calls.length}<small> 次</small></dd></div></dl><details><summary>查看每项样例的检查结果</summary><pre>${esc(JSON.stringify(e.grade,null,2))}</pre></details><button class="source-button" data-source="${esc(e.version)}">展开生成的源码</button><div id="source-${esc(e.version)}"></div></article>`;
 }).join(''):'<div class="note-card empty-note"><span class="empty-mark">⚒</span><h3>工作台还空着。</h3><p>第三幕到工坊，把重复核对的方法变成自己的工具。候选、检查和源码都会保存在这里。</p></div>');
}
function renderNotebookHistory(s){
 const kind={tool:'工具操作',mission:'开始委托',speech:'小灯的说明',skill:'整理技能',candidate:'检查候选',adopt:'采用版本',rollback:'切换版本',delivered:'完成交付',human:'用途确认',version:'更新技能',ending:'旅程完成'};
 return `<div class="nb-intro"><span class="nb-overline">行动记录 · ${esc(s.id.slice(-6))}</span><h3>每一步，都有迹可循。</h3><p>从最近的行动往前看。展开一条工具记录，可以核对它收到什么、返回什么。</p></div><dl class="nb-history-stats"><div><dt>模型请求</dt><dd>${s.usage.requests}<small> 次</small></dd></div><div><dt>已报告 token</dt><dd>${s.usage.reported_tokens.toLocaleString()}</dd></div><div><dt>用量未知</dt><dd>${s.usage.unknown_usage}<small> 次</small></dd></div></dl><div class="nb-timeline">${s.events.slice().reverse().map(e=>`<article><div class="nb-event-meta"><span>${esc(kind[e.kind]||'旅程记录')}</span><time>${new Date(e.at*1000).toLocaleTimeString('zh-CN')}</time><small>${esc(e.id)}</small></div><h4>${esc(e.title)}</h4>${e.text?`<p>${esc(e.text)}</p>`:''}${e.result?`<details class="nb-evidence"><summary>${esc(e.tool)} · 查看输入与结果</summary><pre>${esc(JSON.stringify({input:e.arguments,result:e.result},null,2))}</pre></details>`:''}</article>`).join('')}</div><p class="nb-muted">用量来自服务返回的信息，未取得用量的请求单独记录；费用以服务商账单为准。</p>`;
}
