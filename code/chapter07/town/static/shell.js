/* First-visit guidance is local UI state: it never starts model work. */
(() => {
 'use strict';
 const q=s=>document.querySelector(s),welcome=q('#welcome'),guide=q('#guide-card');
 const storageKey='lanternfield-intro-v2';let step=-1;
 const steps=[['先走两步','方向键或 WASD，带小灯走上小路。也可以点地面，触屏用左下角方向键。'],['去打个招呼','跟着黄色标记走，或点“带我过去”。靠近居民、告示或工作台，按 E 或“互动”。'],['把经历装进口袋','按 J 或点下方“手册”。这里会留下技能、自己生成的工具，以及每次行动的记录。']];
 const markSeen=()=>{try{localStorage.setItem(storageKey,'done');}catch{}};
 function showStep(n){step=n;guide.hidden=n<0;document.body.classList.toggle('guide-active',n>=0);if(n<0)return;q('#guide-count').textContent=`0${n+1} / 03`;q('#guide-title').textContent=steps[n][0];q('#guide-copy').textContent=steps[n][1];document.querySelectorAll('.guide-track i').forEach((el,i)=>el.classList.toggle('active',i<=n));}
 function finish(message){showStep(-1);markSeen();if(message)window.townGame?.toast(message);}
 function start(){welcome.close();window.townGame?.resetWalkGuide();showStep(0);q('#town-canvas').focus();}
 function openWelcome(){q('#town-menu').close();q('#controls-help').close();showStep(-1);if(!welcome.open)welcome.showModal();}
 q('#welcome-start').onclick=start;q('#welcome-skip').onclick=()=>{welcome.close();finish();q('#town-canvas').focus();};
 welcome.addEventListener('cancel',()=>finish());
 q('#guide-skip').onclick=()=>finish('随时可以在菜单里重看引导。');
 q('#guide-restart').onclick=openWelcome;
 window.addEventListener('town:walked',()=>{if(step===0)showStep(1);});
 window.addEventListener('town:interacted',()=>{if(step===1)showStep(2);});
 window.addEventListener('town:notebook',()=>{if(step===2)finish('你已经准备好了。去发现自己的小镇故事吧。');});
 q('#menu-button').onclick=()=>q('#town-menu').showModal();
 q('#help-button').onclick=()=>q('#controls-help').showModal();
 q('#activity-button').onclick=()=>window.openNotebook('history');
 document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>q('#'+b.dataset.close).close());
 // Close the menu before a button opens another native dialog.
 document.addEventListener('click',e=>{if(e.target.closest('#history-button,#new-button,#ending-journal'))q('#town-menu').close();},true);
 document.querySelectorAll('dialog').forEach(d=>d.addEventListener('close',()=>{if(!document.querySelector('dialog[open]'))q('#town-canvas').focus();}));
 const full=q('#fullscreen-button');
 full.onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else if(document.documentElement.requestFullscreen)await document.documentElement.requestFullscreen();else window.townGame.toast('当前浏览器不支持原生全屏，画面已铺满窗口。');}catch{window.townGame.toast('当前浏览器限制原生全屏，画面已铺满窗口。');}};
 document.addEventListener('fullscreenchange',()=>{const label=document.fullscreenElement?'退出全屏':'进入全屏';full.setAttribute('aria-label',label);full.title=label;});
 let seen=false;try{seen=localStorage.getItem(storageKey)==='done';}catch{}
 if(!seen)openWelcome();
})();
