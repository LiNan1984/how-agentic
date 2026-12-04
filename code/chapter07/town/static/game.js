/* Original tile world. Movement and rendering are local, never model calls. */
(() => {
 'use strict';
 const canvas=document.querySelector('#town-canvas');let ctx=canvas.getContext('2d');
 let scenery=null,treeSprite=null;
 const W=480,H=320,T=16,player={x:224,y:230,dir:'down',walking:false};
 const keys=new Set();let world=null,near=null,path=[],last=0,time=0,journey='',lastStage='',toastUntil=0;
 const view={w:960,h:640,dpr:1,scale:2,x:240,y:190,overview:false};
 const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)').matches;
 let travelled=0,walkNotified=false;
 function resize(){const r=canvas.getBoundingClientRect();view.w=r.width;view.h=r.height;view.dpr=Math.min(devicePixelRatio||1,2);canvas.width=Math.round(r.width*view.dpr);canvas.height=Math.round(r.height*view.dpr);}
 new ResizeObserver(resize).observe(canvas);resize();
 function updateCamera(dt){
  view.scale=view.overview?Math.min(view.w/540,view.h/400):Math.max(view.w/530,view.h/360,1.55);
  const halfW=view.w/view.scale/2,halfH=view.h/view.scale/2;
  const clamp=(n,half,max)=>half>max/2+24?max/2:Math.max(half-24,Math.min(max+24-half,n));
  const x=view.overview?240:clamp(player.x,halfW,W),y=view.overview?160:clamp(player.y-view.h*.07/view.scale,halfH,H);
  const a=reducedMotion?1:1-Math.exp(-dt*7);view.x+=(x-view.x)*a;view.y+=(y-view.y)*a;
 }
 function toggleMap(){view.overview=!view.overview;document.querySelector('#map-button').setAttribute('aria-pressed',String(view.overview));document.querySelector('#map-button').setAttribute('aria-label',view.overview?'回到小灯身边':'查看全镇地图');document.querySelector('#map-caption').hidden=!view.overview;canvas.focus();}
 const solids=[{x:62,y:56,w:80,h:58},{x:53,y:218,w:91,h:43},{x:385,y:52,w:78,h:63},{x:219,y:94,w:25,h:39}];
 const trees=[[25,26],[48,18],[171,22],[202,29],[284,19],[314,32],[399,20],[450,18],[18,98],[165,74],[304,94],[462,184],[405,202],[25,186],[166,240],[278,278],[23,286],[460,287],[413,290],[301,311],[174,302]];
 const places=[
  {id:'square',x:239,y:171,name:'团团',role:'灯会筹备',color:'#c47745'},
  {id:'shop',x:107,y:130,name:'阿栗',role:'杂货铺',color:'#688556'},
  {id:'river',x:309,y:233,name:'河岸告示',role:'萤河岸',sign:true},
  {id:'library',x:420,y:133,name:'墨墨',role:'图书馆',color:'#8672a3'},
  {id:'workbench',x:101,y:270,name:'工作台',role:'技能与程序',sign:true}
 ];
 const missionPlace={arrival:'square',reuse:'river',workshop:'workbench',choice:'library',finale:'workbench'};
 const goalText={arrival:'找团团，准备广场试灯',reuse:'去河岸，把技能带进新任务',workshop:'到工作台，做一个核对工具',choice:'找墨墨，确认图书馆的活动',finale:'灯会就绪，去翻翻自己的手册'};
 const R=(x,y,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(Math.round(x),Math.round(y),w,h);};
 const text=(s,x,y,c='#fff7d8',size=7,align='center')=>{ctx.font=`${size}px "Microsoft YaHei",sans-serif`;ctx.fillStyle=c;ctx.textAlign=align;ctx.fillText(s,Math.round(x),Math.round(y));};
 function pixelCircle(x,y,r,c){for(let dy=-r;dy<=r;dy++)for(let dx=-r;dx<=r;dx++)if(dx*dx+dy*dy<=r*r)R(x+dx,y+dy,1,1,c);}
 function blocked(x,y){
  if(x<9||y<13||x>W-9||y>H-9)return true;
  if(x>336&&x<375&&!((y>157&&y<184)||(y>270&&y<294)))return true;
  if(solids.some(r=>x+4>r.x&&x-4<r.x+r.w&&y+2>r.y&&y-3<r.y+r.h))return true;
  return trees.some(([tx,ty])=>Math.abs(x-tx)<7&&Math.abs(y-ty)<5);
 }
 function savePosition(){try{if(journey)localStorage.setItem('town-position:'+journey,JSON.stringify({x:player.x,y:player.y}));}catch{/* Private browsing may disallow local persistence; movement still works. */}}
 function findPath(x,y){
  const step=8,cols=W/step,rows=H/step;
  const sx=Math.floor(player.x/step),sy=Math.floor(player.y/step),ex=Math.floor(x/step),ey=Math.floor(y/step);
  if(blocked(ex*step+4,ey*step+4))return [];
  const start=sy*cols+sx,end=ey*cols+ex,queue=[start],prev=new Map([[start,null]]);
  for(let i=0;i<queue.length;i++){
   const q=queue[i];if(q===end)break;
   for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]]){
    const nx=q%cols+dx,ny=Math.floor(q/cols)+dy,n=ny*cols+nx;
    if(nx<0||ny<0||nx>=cols||ny>=rows||prev.has(n)||blocked(nx*step+4,ny*step+4))continue;
    prev.set(n,q);queue.push(n);
   }
  }
  if(!prev.has(end))return [];
  const out=[];for(let q=end;q!==start;q=prev.get(q))out.push({x:q%cols*step+4,y:Math.floor(q/cols)*step+4});return out.reverse();
 }
 function ground(){
  R(-600,-600,W+1200,H+1200,'#547b58');
  for(let i=0;i<44;i++){const x=-45+(i*73%570),y=i<22?-10-(i*17%60):345+(i*13%48);pixelCircle(x,y,25,'#456e52');pixelCircle(x-6,y-8,22,'#5c8057');}
  R(0,0,W,H,'#88a36a');
  for(let y=0;y<H;y+=T)for(let x=0;x<W;x+=T){const n=((x*17+y*23)^42)%19;if(n<5)R(x+3,y+7,4,2,'#92ad6a');if(n===8){R(x+9,y+3,1,3,'#7b9a60');R(x+11,y+4,1,2,'#7b9a60');}}
  // Worn footpaths join every destination, including both river crossings.
  [[91,112,23,179],[102,154,321,27],[209,128,29,155],[222,269,216,22],[410,115,22,164],[280,171,29,101]].forEach(r=>{R(...r,'#c9b28a');R(r[0]+3,r[1]+2,r[2]-6,r[3]-4,'#dccc9e');});
  R(180,135,104,77,'#c0bba0');for(let y=139;y<210;y+=11)for(let x=184;x<280;x+=17){R(x,y,15,9,'#d7d2b8');R(x,y+8,15,1,'#b5af95');}
  // The river is an actual collision boundary; bridges are walkable.
  R(333,-200,46,H+400,'#3e807d');R(338,-200,36,H+400,'#5a9b97');R(340,-200,32,H+400,'#6caca1');
  for(const [x,y] of [[345,54],[365,96],[349,218],[365,251]]){pixelCircle(x,y,4,'#538d79');R(x+1,y-2,3,2,'#9dbd83');R(x-1,y-3,2,2,'#e4cda1');}
  for(const y of [158,271]){R(331,y,50,25,'#725b45');for(let x=332;x<380;x+=6){R(x,y+2,5,21,'#b89565');R(x,y+3,4,1,'#dfc390');}R(329,y-2,54,3,'#654b3e');R(329,y+24,54,3,'#654b3e');}
  // Vegetable beds and flowers remain scenery; no hidden farming mechanics.
  for(const [x,y] of [[42,147],[124,175],[168,268]]){R(x,y,39,25,'#9b7654');for(let j=0;j<3;j++)for(let i=0;i<5;i++){R(x+4+i*7,y+4+j*7,4,3,'#5d8051');R(x+5+i*7,y+3+j*7,2,2,'#bbcc71');}}
  for(let i=0;i<36;i++){const x=14+(i*53%310),y=35+(i*37%268);if(blocked(x,y)||y>130&&y<214)continue;R(x,y,2,3,'#728e51');R(x-1,y-2,4,3,i%3?'#e9cf8b':'#e5a09a');}
  fence(17,306,135);fence(389,308,76);fence(172,54,115);
  // Small terrain details give paths and banks texture without adding obstacles.
  for(let i=0;i<30;i++){const x=16+i*15%305,y=38+i*29%260;if(!blocked(x,y)&&!(x>175&&x<285&&y>130&&y<213)){R(x,y,3,1,'#c8d09288');R(x+2,y-2,1,2,'#aebf7a');}}
  for(let i=0;i<16;i++){const y=15+i*19;if(y>150&&y<190||y>265&&y<300)continue;R(330,y,1,7,'#576e44');R(327,y+2,1,5,'#6a8148');R(328,y-1,3,3,'#b6b276');}
 }
 function fence(x,y,w){R(x,y-5,w,2,'#aa8d5e');R(x,y-1,w,2,'#aa8d5e');for(let i=0;i<w;i+=11){R(x+i,y-9,3,14,'#eee0ad');R(x+i+2,y-8,1,13,'#a58c65');}}
 function house(x,y,w,h,roof,name){
  R(x+3,y+h-2,w+5,8,'#7e916351');R(x,y+18,w,h-18,'#e3cf9e');R(x+3,y+21,w-6,h-24,'#f0dfb9');R(x,y+h-5,w,5,'#a98766');
  R(x+8,y+24,16,16,'#665b54');R(x+10,y+26,12,12,'#9bbbbe');R(x+15,y+26,2,12,'#efe0af');R(x+10,y+31,12,2,'#efe0af');
  R(x+w-26,y+24,17,16,'#665b54');R(x+w-24,y+26,13,12,'#9bbbbe');R(x+w-18,y+26,2,12,'#efe0af');
  R(x+w/2-8,y+h-22,16,22,'#715546');R(x+w/2-6,y+h-20,12,20,'#9a7555');R(x+w/2+3,y+h-10,2,2,'#e9cb81');
  for(let row=0;row<7;row++){const inset=(6-row)*3;R(x-6+inset,y-7+row*4,w+12-inset*2,4,roof);R(x-6+inset,y-7+row*4,w+12-inset*2,1,'#fff2cc22');}
  for(let row=0;row<6;row++){const inset=(6-row)*3;for(let tx=x+inset+(row%2)*6;tx<x+w-inset;tx+=12)R(tx,y-6+row*4,1,3,'#514b4026');}
  R(x-7,y+21,w+14,3,'#674e45');R(x+w-17,y-11,8,14,'#9e8870');R(x+w-19,y-13,12,3,'#6b645a');
  R(x+2,y+24,w-4,3,'#89734b32');R(x+7,y+41,19,2,'#aa8b5d');R(x+w-28,y+41,21,2,'#aa8b5d');
  R(x+w/2-10,y+h,20,3,'#d4b98e');R(x+w/2-12,y+h+3,24,2,'#b09a75');
  for(const px of [x+5,x+w-9]){R(px,y+h-10,6,8,'#9d7151');R(px-1,y+h-12,8,3,'#b78d60');pixelCircle(px+3,y+h-15,5,'#688b51');R(px+1,y+h-18,2,2,'#ebc69c');R(px+5,y+h-16,2,2,'#e5b987');}
  R(x+w/2-20,y+24,40,10,'#6d634d');text(name,x+w/2,y+31,'#fff0c7',6);
 }
 function tree(x,y){R(x-2,y-17,5,20,'#8b7453');R(x+1,y-12,2,13,'#5d6645');pixelCircle(x,y-23,13,'#577d54');pixelCircle(x-6,y-27,10,'#6f965d');pixelCircle(x+5,y-25,10,'#779e60');pixelCircle(x-1,y-33,9,'#8aac68');R(x-7,y-33,5,2,'#abc580');}
 function prepareScenery(){
  // Draw static pixel geometry once, so large screens do not redraw thousands of tiles.
  const display=ctx;scenery=document.createElement('canvas');scenery.width=1920;scenery.height=1440;
  ctx=scenery.getContext('2d');ctx.scale(3,3);ctx.translate(80,80);ground();decorations();
  treeSprite=document.createElement('canvas');treeSprite.width=48;treeSprite.height=58;
  ctx=treeSprite.getContext('2d');tree(24,54);ctx=display;
 }
 function person(p,robot=false){
  const x=Math.round(p.x),y=Math.round(p.y),walk=p.walking?Math.sin(time*13):0,step=Math.round(walk*2);
  R(x-6,y+1,12,2,'#4c645344');
  if(robot){
   R(x-5,y-12,10,10,'#4d7370');R(x-6,y-24,12,12,'#617d74');R(x-4,y-25,8,1,'#d9ddae');R(x-4,y-22,9,8,'#e4dfaa');
   R(x-1,y-29,2,4,'#657c69');R(x-2,y-31,4,3,'#edc562');
   if(p.dir!=='up'){R(x+(p.dir==='left'?-4:-2),y-20,2,2,'#344f4d');R(x+(p.dir==='right'?3:2),y-20,2,2,'#344f4d');}
   R(x-3,y-10,6,4,'#d6c78d');R(x-8,y-11+step,3,7,'#92a292');R(x+5,y-11-step,3,7,'#92a292');
   R(x-4,y-3+step,3,5,'#365c5b');R(x+2,y-3-step,3,5,'#365c5b');
  }else{
   R(x-5,y-17,10,16,p.color);R(x-5,y-25,10,11,'#e4b28c');R(x-6,y-27,12,5,'#615346');R(x-6,y-23,2,6,'#615346');
   R(x-3,y-21,1,2,'#554c43');R(x+3,y-21,1,2,'#554c43');R(x-4,y-1,3,4,'#5c5548');R(x+2,y-1,3,4,'#5c5548');
   if(p.id==='shop'){R(x-8,y-28,16,3,'#d8bb7c');R(x-5,y-32,10,5,'#d8bb7c');R(x-4,y-12,8,11,'#d7c9a2');}
   if(p.id==='library'){R(x-6,y-21,12,1,'#635b63');R(x+5,y-13,4,8,'#a6a7bb');}
  }
 }
 function sign(p){R(p.x-1,p.y-10,2,12,'#8e7558');R(p.x-9,p.y-22,19,13,'#745d47');R(p.x-7,p.y-20,15,9,'#dbc893');text(p.id==='workbench'?'工坊':'河岸',p.x,p.y-13,'#645746',5);}
 function decorations(){
  house(62,56,80,58,'#b87c52','阿栗杂货铺');house(385,52,78,63,'#688f88','月芽图书馆');house(53,218,91,43,'#89946a','小灯的工坊');
  // Square clock tower.
  R(220,91,23,42,'#d4c398');R(223,94,17,34,'#eadeb7');R(217,88,29,5,'#6d8172');R(222,80,19,8,'#708d78');R(229,73,4,8,'#9a7956');pixelCircle(232,103,7,'#7c8070');pixelCircle(232,103,5,'#fff0c5');R(231,99,1,5,'#696657');R(231,103,4,1,'#696657');
  // Supply crates, tools, a bench, and pennants.
  for(const [x,y] of [[70,119],[82,122],[132,119],[58,268]]){R(x,y,10,9,'#9a7953');R(x+1,y+1,8,2,'#c8a473');R(x+4,y+2,2,7,'#b38e5e');}
  R(68,268,15,6,'#7c694f');R(69,274,2,6,'#705d4a');R(80,274,2,6,'#705d4a');R(72,265,8,3,'#a2b9a0');
  R(190,123,1,17,'#827354');R(280,123,1,17,'#827354');R(190,122,91,1,'#877e5e');for(let i=0;i<8;i++){R(196+i*11,123,6,4,i%2?'#dba16f':'#e4ce87');R(198+i*11,127,2,2,i%2?'#dba16f':'#e4ce87');}
  for(const p of places)if(p.sign)sign(p);
  for(const [x,y] of [[179,148],[287,146],[318,194],[388,180],[151,261]]){R(x,y-24,2,26,'#53664b');R(x-3,y-27,8,3,'#4a5f48');R(x-2,y-24,6,9,'#b9934d');R(x-1,y-23,4,6,'#f8d482');R(x,y-22,2,5,'#fff0ac');R(x-3,y+1,8,2,'#596c49');}
 }
 function atmosphere(){
  R(-30,-30,W+60,H+60,'#d99e5810');
  for(const [x,y,r] of [[180,126,33],[288,124,30],[319,171,28],[389,157,28],[152,239,31],[77,87,16],[411,84,18],[player.x,player.y-27,16]]){
   const glow=ctx.createRadialGradient(x,y,1,x,y,r);glow.addColorStop(0,'#ffdc9544');glow.addColorStop(.3,'#f9d48520');glow.addColorStop(1,'#f9d48500');ctx.fillStyle=glow;ctx.fillRect(x-r,y-r,r*2,r*2);
  }
  for(let i=0;i<27;i++){const x=18+(i*57%446)+Math.sin(time*.5+i)*5,y=32+(i*31%270)+Math.cos(time*.4+i)*4;const alpha=.3+.5*(Math.sin(time*1.4+i)+1)/2;ctx.globalAlpha=alpha;R(x,y,1,1,'#fff0a4');ctx.globalAlpha=1;}
  // Slow chimney smoke is ambient scenery.
  for(let i=0;i<3;i++){const t=(time*.2+i*.32)%1;R(129+Math.sin(t*5)*3,37-t*18,4+t*5,2,'#f0d6a927');}
 }
 function deliveries(){
  const points={square:[197,189],river:[285,239],library:[397,149]};const latest={};
  Object.values(world?.deliveries||{}).forEach(d=>latest[d.plan.place]=d.plan);
  for(const [place,p] of Object.entries(latest)){
   const [x,y]=points[place];
   for(let i=0;i<p.chairs;i++){const cx=x+(i%6)*9,cy=y+Math.floor(i/6)*9;R(cx,cy,6,2,'#85704d');R(cx,cy+2,6,4,'#e1c58c');R(cx,cy+6,1,2,'#85704d');R(cx+5,cy+6,1,2,'#85704d');}
   for(let i=0;i<p.lanterns;i++){const lx=x+i*9,ly=y-12;R(lx,ly-6,1,9,'#756c4a');pixelCircle(lx,ly,5,'#f4da8133');R(lx-2,ly-3,5,6,'#f7d46c');R(lx-1,ly-2,3,4,'#fff0a4');}
   for(let i=0;i<p.speakers;i++){R(x-9-i*7,y,5,9,'#536462');R(x-8-i*7,y+2,3,3,'#9baba0');}
  }
 }
 function labels(){
  for(const p of places){const active=world&&missionPlace[world.stage]===p.id;const dy=active?Math.round(Math.sin(time*3)*2):0;
   if(active){pixelCircle(p.x,p.y-37+dy,9,'#f8d78122');R(p.x-5,p.y-42+dy,10,10,'#f3db8e');text('!',p.x,p.y-34+dy,'#705d37',8);}
   if(!p.sign){R(p.x-14,p.y+7,28,10,'#354d3bba');text(p.name,p.x,p.y+14,'#fff0ce',6);}
  }
  if(near){const s='E · '+(near.id==='workbench'?'打开工作台':near.name);const width=s.length*6+14;R(player.x-width/2,player.y-49,width,14,'#243f36');text(s,player.x,player.y-39,'#fff3d0',6);}
 }
 function draw(){
  if(!scenery)prepareScenery();
  const z=view.scale*view.dpr;ctx.setTransform(z,0,0,z,Math.round((view.w/2-view.x*view.scale)*view.dpr),Math.round((view.h/2-view.y*view.scale)*view.dpr));ctx.imageSmoothingEnabled=false;
  R(-600,-600,W+1200,H+1200,'#547b58');ctx.drawImage(scenery,-80,-80,640,480);
  for(let i=0;i<28;i++){const y=(i*19+time*5)%H,x=342+(i*7%23);if(y>154&&y<187||y>267&&y<300)continue;R(x,y,6,1,'#b0dbcb88');}
  deliveries();
  const actors=[...trees.map(([x,y])=>({x,y,tree:true})),...places.filter(p=>!p.sign),{...player,robot:true}].sort((a,b)=>a.y-b.y);
  for(const a of actors)if(a.tree)ctx.drawImage(treeSprite,a.x-24,a.y-54);else person(a,a.robot);
  // Fireflies and warm lamps at the end, without concealing the geography.
  if(world?.completed){R(0,0,W,H,'#37495d19');for(let i=0;i<22;i++){const x=20+(i*57%440)+Math.sin(time+i)*3,y=30+(i*31%270)+Math.cos(time*.7+i)*3;R(x,y,1,1,'#fff1b6');}}
  atmosphere();labels();
  if(path.length){const d=path[path.length-1];R(d.x-3,d.y,7,1,'#fff1c7');R(d.x,d.y-3,1,7,'#fff1c7');}
 }
 function modalOpen(){return !!document.querySelector('dialog[open]');}
 function move(dt){
  player.walking=false;if(modalOpen())return;
  let dx=(keys.has('ArrowRight')||keys.has('d')?1:0)-(keys.has('ArrowLeft')||keys.has('a')?1:0);
  let dy=(keys.has('ArrowDown')||keys.has('s')?1:0)-(keys.has('ArrowUp')||keys.has('w')?1:0);
  if(dx||dy)path=[];
  else if(path.length){const n=path[0],dist=Math.hypot(n.x-player.x,n.y-player.y);if(dist<2){path.shift();return;}dx=(n.x-player.x)/dist;dy=(n.y-player.y)/dist;}
  const norm=Math.hypot(dx,dy);if(!norm)return;
  const speed=keys.has('Shift')?90:58,step=speed*dt;dx=dx/norm*step;dy=dy/norm*step;
  const before=[player.x,player.y];if(!blocked(player.x+dx,player.y))player.x+=dx;if(!blocked(player.x,player.y+dy))player.y+=dy;
  player.walking=Math.hypot(player.x-before[0],player.y-before[1])>.01;
  travelled+=Math.hypot(player.x-before[0],player.y-before[1]);
  if(travelled>18&&!walkNotified){walkNotified=true;window.dispatchEvent(new CustomEvent('town:walked'));}
  if(Math.abs(dx)>Math.abs(dy))player.dir=dx>0?'right':'left';else player.dir=dy>0?'down':'up';
  if(!player.walking)path=[];
 }
 function updateNear(){
  near=places.filter(p=>Math.hypot(p.x-player.x,p.y-player.y)<26).sort((a,b)=>Math.hypot(a.x-player.x,a.y-player.y)-Math.hypot(b.x-player.x,b.y-player.y))[0]||null;
  const hint=document.querySelector('#interaction-hint');hint.textContent=near?'就在身边 · '+near.name:'靠近居民，打个招呼';
  document.querySelector('#interact-label').textContent=near?.sign?'查看':near?'交谈':'互动';
  document.querySelector('#interact-button').disabled=!near;
  document.querySelector('#player-position').textContent=`小灯 · ${near?near.role:'小镇小径'}`;
 }
 function interact(){
  if(!near||!world||modalOpen())return;
  keys.clear();path=[];
  window.dispatchEvent(new CustomEvent('town:interacted'));
  if(near.id===missionPlace[world.stage]&&world.stage!=='finale'){window.openMission();return;}
  if(near.id==='workbench'){window.openNotebook(world.component?'program':'skills');return;}
  const p=world.places[near.id];if(!p)return;
  document.querySelector('#resident-title').textContent=p.host+' · '+p.name;
  const delivered=Object.values(world.deliveries).filter(d=>d.plan.place===near.id).at(-1);
  document.querySelector('#resident-line').textContent=p.line+(delivered?`\n这里已经安排了 ${delivered.plan.lanterns} 盏灯笼和 ${delivered.plan.chairs} 把椅子。`:'');
  document.querySelector('#residents').showModal();
 }
 function goGoal(){const p=places.find(p=>p.id===missionPlace[world?.stage]);if(p)path=findPath(p.x,p.y+18);if(view.overview)toggleMap();canvas.focus();}
 window.townGame={update(s){
  world=s;
  if(journey!==s.id){journey=s.id;path=[];player.x=224;player.y=230;try{const saved=JSON.parse(localStorage.getItem('town-position:'+journey));if(saved&&Number.isFinite(saved.x)&&Number.isFinite(saved.y)&&!blocked(saved.x,saved.y)){player.x=saved.x;player.y=saved.y;}}catch{} }
  if(lastStage&&lastStage!==s.stage){document.querySelector('#town-toast').textContent=s.completed?'灯会开幕了。今晚的方法，留在你的手册里。':'新的委托 · '+goalText[s.stage];toastUntil=performance.now()+6500;}
  lastStage=s.stage;document.querySelector('#quest-name').textContent=goalText[s.stage];
  document.querySelector('#game-progress').textContent=Object.keys(s.deliveries).length+' / 4';
  document.querySelector('#quest-chapter').textContent=s.completed?'今晚的灯火，已经就绪':({arrival:'第一幕 · 广场试灯',reuse:'第二幕 · 河岸接力',workshop:'第三幕 · 工坊升级',choice:'第四幕 · 另一种灯会'}[s.stage]);
  document.querySelector('#skill-dot').hidden=!s.active_skill;document.querySelector('#program-dot').hidden=!s.component;
 },interact,goGoal,toggleMap,resetWalkGuide(){travelled=0;walkNotified=false;},toast(message){document.querySelector('#town-toast').textContent=message;toastUntil=performance.now()+4500;}};
 window.addEventListener('keydown',e=>{
  if(modalOpen()||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)||e.target.isContentEditable||e.ctrlKey||e.metaKey||e.altKey)return;
  const key=e.key.length===1?e.key.toLowerCase():e.key;
  if(key===' '&&e.target.closest('button,a'))return;
  if(['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','w','a','s','d','Shift','e',' '].includes(key))e.preventDefault();
  if(key==='e'||key===' '){if(!e.repeat)interact();return;}if(key==='j'&&!e.repeat){window.openNotebook();return;}if(key==='m'&&!e.repeat){toggleMap();return;}
  keys.add(key);
 });
 window.addEventListener('keyup',e=>keys.delete(e.key.length===1?e.key.toLowerCase():e.key));
 window.addEventListener('blur',()=>{keys.clear();savePosition();});
 document.addEventListener('visibilitychange',()=>{keys.clear();if(document.hidden)savePosition();});
 canvas.addEventListener('pointerdown',e=>{if(modalOpen())return;const r=canvas.getBoundingClientRect();path=findPath(view.x+(e.clientX-r.left-view.w/2)/view.scale,view.y+(e.clientY-r.top-view.h/2)/view.scale);canvas.focus();});
 document.querySelectorAll('[data-move]').forEach(b=>{b.addEventListener('pointerdown',e=>{e.preventDefault();keys.add(b.dataset.move);b.setPointerCapture(e.pointerId);});for(const name of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(name,()=>keys.delete(b.dataset.move));});
 document.querySelector('#interact-button').onclick=interact;document.querySelector('#walk-goal').onclick=goGoal;
 document.querySelector('#mission-button').onclick=()=>window.openMission();
 document.querySelector('#map-button').onclick=toggleMap;
 setInterval(savePosition,2500);
 function frame(now){const dt=Math.min((now-last)/1000,.04);last=now;time=reducedMotion?0:now/1000;move(dt);updateCamera(dt);updateNear();draw();document.querySelector('#town-toast').hidden=now>toastUntil;requestAnimationFrame(frame);}
 requestAnimationFrame(frame);
})();
