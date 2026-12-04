const $=id=>document.getElementById(id);
let current=null,view='observer',camera='cam_high',frameBusy=false,frameQueued=false,lastFrame=0;
const active=new Set(['observing','thinking','moving','checking','paused']);
const phases={
 loading:['工作台准备中','正在加载物体和机器人。'],
 ready:['这份套餐，交给机器人。','根据当前画面，完成抓取与装盘。'],
 observing:['看一眼工作台','读取桌面和双手相机。'],
 thinking:['正在生成下一段动作','SmolVLA 根据画面、指令和当前状态预测动作。'],
 moving:['正在装盘','执行模型动作，随后重新观察。'],
 paused:['已暂停','继续时从当前动作位置接着执行。'],
 checking:['检查这份套餐','确认食物位置、夹爪松开和物体稳定。'],
 success:['装盘完成。','两份食物已放入托盘，并保持稳定。'],
 incomplete:['这次还没装好。','可以查看执行情况，再从相同场景试一次。'],
 stopped:['本次任务已结束','重新摆放后，可以开始下一次尝试。'],
 error:['暂时无法继续','请查看下方提示。']
};
function notice(text){$('notice').textContent=text;$('notice').hidden=false;clearTimeout(notice.timer);notice.timer=setTimeout(()=>$('notice').hidden=true,6000)}
async function control(action,seed){try{const r=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,seed})});const data=await r.json();if(!r.ok)throw Error(data.error);render(data)}catch(e){notice(e.message)}}
function render(s){current=s;document.body.dataset.phase=s.phase;document.querySelectorAll(".cycle [data-phase]").forEach(el=>{const selected=el.dataset.phase===s.phase;el.classList.toggle("is-current",selected);if(selected)el.setAttribute("aria-current","step");else el.removeAttribute("aria-current")});const [title,hint]=phases[s.phase]||['正在连接','请稍候。'];$('stateTitle').textContent=title;$('stateHint').textContent=s.error||hint;const running=active.has(s.phase);$('primary').disabled=!(s.phase==='ready'||running)&&s.phase!=='paused';if(s.phase==='checking')$('primary').disabled=true;$('primary').textContent=s.phase==='paused'?'继续执行 ↗':running?'暂停':'开始装盘 ↗';$('reset').disabled=running||s.phase==='loading';if($('reset').disabled)closeLayouts();$('layoutLabel').textContent='场景 '+s.seed;$('stop').hidden=!running;$('stateDot').className='state-dot'+(s.phase==='success'?' success':running?' active':'');$('calls').textContent=s.calls+' 次';$('steps').textContent=s.steps+' 步';const checkpoint=s.policy?.checkpoint||'';const match=checkpoint.match(/checkpoint-(\d+)/);$('model').textContent=match?'SmolVLA · '+Number(match[1]).toLocaleString()+' 步检查点':'SmolVLA · 本地';$('check').textContent=s.phase==='success'?'装盘、松爪、稳定':s.grade?.dropped?'食物掉落':running?'执行中':s.phase==='ready'?'等待开始':s.phase==='loading'?'尚未开始':'未完成全部检查';if(s.frame_time&&s.frame_time!==lastFrame){lastFrame=s.frame_time;updateFrame()}}
async function poll(){try{const r=await fetch('/api/state');if(!r.ok)throw Error('无法连接工作台');render(await r.json())}catch(e){$('stateTitle').textContent='工作台连接已断开';$('stateHint').textContent='确认本地服务仍在运行。';$('primary').disabled=true;$('reset').disabled=true}finally{setTimeout(poll,450)}}
function updateFrame(force=false){
  frameQueued=true;
  if(frameBusy)return;
  frameQueued=false;
  frameBusy=true;
  const requestedCamera=view==='observer'?'observer':camera;
  const requestedTime=lastFrame;
  const next=new Image();
  next.onload=()=>{
    const selectedCamera=view==='observer'?'observer':camera;
    if(requestedCamera===selectedCamera){
      $('scene').src=next.src;
      $('scene').hidden=false;
      $('loading').hidden=true;
    }
    frameBusy=false;
    // A final frame or a camera switch may arrive while this image loads.
    if(frameQueued||requestedCamera!==selectedCamera||requestedTime!==lastFrame)updateFrame();
  };
  next.onerror=()=>{frameBusy=false;lastFrame=0};
  next.src='/frame/'+requestedCamera+'?t='+Date.now();
}
$('primary').onclick=()=>{if(!current)return;control(current.phase==='ready'?'start':current.phase==='paused'?'resume':'pause')};
function closeLayouts(){$('layoutMenu').hidden=true;$('reset').setAttribute('aria-expanded','false')}
$('reset').onclick=()=>{const open=$('layoutMenu').hidden;$('layoutMenu').hidden=!open;$('reset').setAttribute('aria-expanded',String(open));if(open)$('retryLayout').focus()};
$('retryLayout').onclick=()=>{closeLayouts();control('reset',current?.seed??0)};
$('nextLayout').onclick=()=>{closeLayouts();control('reset',((current?.seed??0)+1)%10000)};
document.addEventListener('click',e=>{if(!e.target.closest('.layout-picker'))closeLayouts()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('layoutMenu').hidden){closeLayouts();$('reset').focus()}});
$('stop').onclick=()=>control('stop');
$('viewButton').onclick=()=>{view=view==='observer'?'camera':'observer';$('scene').parentElement.classList.toggle('camera',view==='camera');$('cameraSwitch').hidden=view==='observer';$('sceneLabel').hidden=view==='camera';$('viewTitle').textContent=view==='observer'?'小食铺 · 全景':'机器人视角';$('viewButton').textContent=view==='observer'?'机器人看到什么 ↗':'回到全景 ↗';updateFrame(true)};
document.querySelectorAll('[data-camera]').forEach(button=>button.onclick=()=>{camera=button.dataset.camera;document.querySelectorAll('[data-camera]').forEach(b=>b.classList.toggle('selected',b===button));updateFrame(true)});
$('detailsButton').onclick=()=>{const open=$('details').hidden;$('details').hidden=!open;$('detailsButton').setAttribute('aria-expanded',String(open));$('detailsButton').textContent=open?'收起执行情况 −':'看看这次执行 ＋'};
$('fullscreen').onclick=async()=>{try{document.fullscreenElement?await document.exitFullscreen():await document.documentElement.requestFullscreen()}catch{notice('当前浏览器暂不支持全屏')}};
$('help').onclick=()=>$('guide').showModal();
function closeGuide(){$('guide').close();localStorage.setItem('robot-shop-guide','seen')}
$('closeGuide').onclick=closeGuide;$('gotIt').onclick=closeGuide;
if(!localStorage.getItem('robot-shop-guide'))$('guide').showModal();
poll();
