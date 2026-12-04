/* Local looping soundtrack. Playback starts only after the music button. */
(() => {
 'use strict';
 const audio=document.querySelector('#town-music');
 const quick=document.querySelector('#music-button');
 const toggle=document.querySelector('#music-toggle');
 const volume=document.querySelector('#music-volume');
 const output=document.querySelector('#music-volume-value');
 const status=document.querySelector('#music-status');
 const key='lanternfield-music-volume-v1';
 let wanted=false,loading=false,notice='',generation=0,frame=0;
 let level=.22;
 try{const saved=localStorage.getItem(key);if(saved!==null&&Number.isFinite(Number(saved)))level=Math.max(0,Math.min(1,Number(saved)));}catch{}
 volume.value=String(Math.round(level*100));audio.volume=level;
 function cancelFade(){cancelAnimationFrame(frame);frame=0;}
 function fadeIn(){
  cancelFade();const started=performance.now();
  const tick=now=>{audio.volume=level*Math.min(1,(now-started)/600);if(now-started<600&&!audio.paused)frame=requestAnimationFrame(tick);};
  frame=requestAnimationFrame(tick);
 }
 function paint(){
  const playing=!audio.paused&&!audio.ended;
  const name=playing?'暂停小镇音乐':'播放小镇音乐';
  quick.setAttribute('aria-label',name);quick.title=name;
  quick.setAttribute('aria-pressed',String(playing));quick.classList.toggle('is-playing',playing);
  quick.disabled=loading;toggle.disabled=loading;
  toggle.textContent=loading?'正在载入…':playing?'暂停音乐':'播放音乐';
  toggle.setAttribute('aria-pressed',String(playing));
  document.querySelector('#music-card').classList.toggle('is-playing',playing);
  status.textContent=notice||(loading?'正在读取本地音乐…':playing?(level===0?'音量为零 · 循环播放中':'轻轻播放 · 自动循环'):wanted&&document.hidden?'已暂停 · 回到小镇后继续':'轻拨弦与钟琴 · 点击后播放');
  output.value=String(Math.round(level*100))+'%';output.textContent=output.value;
 }
 async function play(){
  wanted=true;notice='';loading=true;const token=++generation;
  cancelFade();audio.volume=0;paint();
  try{
   await audio.play();
   if(token!==generation||!wanted||document.hidden){audio.pause();return;}
   fadeIn();
  }catch{if(token===generation){wanted=false;notice='暂时无法播放，请再点一次音乐按钮。';}}
  finally{if(token===generation){loading=false;paint();}}
 }
 function pause(){wanted=false;++generation;loading=false;notice='';cancelFade();audio.pause();paint();}
 function switchMusic(){if(wanted&&!audio.paused)pause();else play();}
 quick.addEventListener('click',switchMusic);toggle.addEventListener('click',switchMusic);
 volume.addEventListener('input',()=>{level=Number(volume.value)/100;cancelFade();audio.volume=level;try{localStorage.setItem(key,String(level));}catch{}paint();});
 for(const event of ['playing','pause','ended'])audio.addEventListener(event,paint);
 audio.addEventListener('error',()=>{wanted=false;loading=false;notice='音乐文件暂时不可用，其他功能仍可使用。';paint();});
 document.addEventListener('visibilitychange',()=>{
  if(document.hidden){++generation;loading=false;cancelFade();audio.pause();paint();}
  else if(wanted)play();
 });
 window.addEventListener('pagehide',()=>{++generation;cancelFade();audio.pause();});
 paint();
})();
