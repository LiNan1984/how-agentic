/* Presentation only. Mission facts and outcomes always come from saved state. */
const missionPresentation = {
 arrival: {place:'钟楼广场',tag:'第一次委托',color:'#bf7c4e',keepsake:'留下一份有执行依据的技能',steps:['查看场地与物资','完成并核对安排','从行动中整理做法']},
 reuse: {place:'萤河岸',tag:'带着经验出发',color:'#6d865b',keepsake:'看看已有技能怎样用于新场地',steps:['读取已有技能','重新确认现场','交付河岸方案']},
 workshop: {place:'小灯的工坊',tag:'做一件新工具',color:'#6d865b',keepsake:'把重复检查变成可运行的程序',steps:['编写检查候选','接受正反例检查','用通过的程序核对']},
 choice: {place:'月芽图书馆',tag:'由你决定用途',color:'#8c78a3',keepsake:'为新用途留下有范围的技能版本',steps:['确认活动用途','更新图书馆做法','核对新旧用途']},
 finale: {place:'灯火小镇',tag:'今晚的故事',color:'#5f8274',keepsake:'经验、技能与程序，都留在手册里',steps:['回看实际行动','查看生成的程序','比较与切换版本']}
};
function pixelPortrait(color){return `<svg viewBox="0 0 40 48" aria-hidden="true" shape-rendering="crispEdges"><path fill="#394e43" d="M12 4h16v4h4v17H8V8h4z"/><path fill="#e3bd90" d="M11 13h18v13H11z"/><path fill="#394e43" d="M14 16h3v3h-3zm10 0h3v3h-3z"/><path fill="${color}" d="M10 27h20v15H10zm-4 4h4v9H6zm24 0h4v9h-4z"/><path fill="#e9ddae" d="M17 27h6v5h-6z"/><path fill="#394e43" d="M11 42h7v5h-7zm11 0h7v5h-7z"/></svg>`;}
function missionScene(stage){
 const river=stage==='reuse',library=stage==='choice',workshop=stage==='workshop';
 return `<svg viewBox="0 0 240 180" aria-hidden="true" shape-rendering="crispEdges">
 <rect width="240" height="180" fill="#78916b"/><path d="M0 0h240v47H0z" fill="#526f5b"/><path d="M0 40h240v12H0z" fill="#617e60"/>
 <path d="M98 53h43v127H98zM0 125h240v27H0z" fill="#c3b991"/>
 ${river?'<path d="M163 0h45v180h-45z" fill="#689b93"/><path d="M165 129h41v27h-41z" fill="#b2976d"/><path d="M165 124h41v5h-41zm0 31h41v4h-41z" fill="#766e50"/>':'<path d="M64 63h113v50H64z" fill="#ddd2a8"/><path d="M55 57h131v12H55zm9-9h113v9H64zm8-9h97v9H72z" fill="'+(library?'#758591':workshop?'#7a8c66':'#a38661')+'"/><path d="M108 80h23v33h-23z" fill="#6b6d51"/><path d="M77 79h18v17H77zm69 0h18v17h-18z" fill="#ead08c"/>'}
 <g fill="#526f52"><path d="M12 66h28v28H12zM5 73h42v16H5zM198 65h27v27h-27zM191 73h41v15h-41z"/></g><g fill="#405b47"><path d="M17 90h16v15H17zm185-1h16v16h-16z"/></g>
 <path d="M23 103h4v16h-4zm184 0h4v16h-4z" fill="#8b7854"/>
 <path d="M39 119h3v44h-3zm115 0h3v44h-3z" fill="#6d7253"/><path d="M40 119q56 18 116 0" fill="none" stroke="#e2d5a0" stroke-width="1"/>
 <g fill="#f4d88d"><path d="M47 122h8v11h-8zm24 5h8v11h-8zm25 2h8v11h-8zm25-3h8v11h-8zm22-4h8v11h-8z"/></g>
 <g fill="#cbd89a"><path d="M13 146h3v3h-3zm37 20h3v3h-3zm155-8h3v3h-3zm18-34h2v2h-2z"/></g></svg>`;
}
function updateMissionPresentation(s){
 const meta=missionPresentation[s.stage],panel=document.querySelector('#mission-dialog');
 if(panel.dataset.stage!==s.stage){
  panel.dataset.stage=s.stage;
  document.querySelector('#mission-art').innerHTML=missionScene(s.stage);
  document.querySelector('#npc-initial').innerHTML=pixelPortrait(meta.color);
  document.querySelector('#mission-place').textContent=meta.place;
  document.querySelector('#mission-tag').textContent=meta.tag;
  document.querySelector('#mission-keepsake').textContent=meta.keepsake;
  const icons=['map','tool','book'];
  document.querySelector('#mission-route').innerHTML=meta.steps.map((x,i)=>`<li><span><svg class="icon" aria-hidden="true"><use href="#i-${icons[i]}"/></svg></span><div><small>0${i+1}</small>${x}</div></li>`).join('');
 }
 document.querySelector('#request-policy').textContent=`开始后会调用你连接的模型。本次旅程已使用 ${s.usage.requests} / ${s.call_cap} 次请求；失败记录也会保留。详细用量可在手册中查看。`;
 document.querySelector('#mission-live').hidden=!s.busy;
 document.querySelector('#mission-live-copy').textContent=s.events.at(-1)?.title||'正在等待模型响应';
 document.querySelector('#world-time').title=s.events.at(-1)?.title||'灯会筹备中';
}
