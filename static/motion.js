"use strict";

// Reactions only read revealed results. Both sides share one animation clock.
const reactions=(()=>{
  const labels={win:"胜利",draw:"平局",loss:"失败"};
  const pairs={A:["win","loss"],B:["loss","win"],draw:["draw","draw"],double_loss:["loss","loss"]};
  function outcomes(round,winner){
    if(!round)return [];
    if(winner)return pairs[winner];
    const [a,b]=round.delta;
    return pairs[a===b?"draw":a>b?"A":"B"];
  }

  // Source rectangle, foot anchor X on the sheet and height relative to the idle pose.
  // The sheet is hand registered so a change in hair or wing span never shifts the feet.
  const frames={
    "dragon-win":[[59,15,473,580,337,87],[638,8,571,597,969,87],
                  [12,639,574,606,361,88],[643,643,581,602,969,96]],
    "whale-win":[[100,17,443,600,307,89],[714,7,511,614,895,88],
                 [58,660,508,584,287,87],[731,638,461,607,893,96]],
    "dragon-draw":[[78,14,449,574,364,96],[705,14,425,573,1010,96],
                   [94,643,460,574,330,85],[698,643,484,574,995,96]],
    "whale-draw":[[126,7,420,567,298,96],[750,9,413,566,902,96],
                  [118,636,465,575,296,94],[715,629,476,582,921,96]],
    "dragon-loss":[[46,9,564,588,355,96],[708,11,448,586,959,92],
                   [96,643,456,593,333,86],[723,654,441,582,961,82]],
    "whale-loss":[[101,6,485,623,277,96],[692,40,480,587,881,88],
                  [85,676,478,563,276,76],[675,714,496,525,860,69]],
  };
  const sheets=new Map();
  const reduced=matchMedia("(prefers-reduced-motion: reduce)");
  function sheet(key){
    if(!sheets.has(key)){
      const img=new Image();
      img.src=key;
      sheets.set(key,img.decode().then(()=>img).catch(()=>{
        sheets.delete(key); // Keep the idle portrait if loading fails. Retry next time.
        return null;
      }));
    }
    return sheets.get(key);
  }

  function sparkle(ctx,x,y,r,color){
    ctx.fillStyle=color;
    ctx.beginPath();
    for(let i=0;i<8;i++){
      const size=i%2?r*.32:r;
      ctx.lineTo(x+Math.cos(i*Math.PI/4)*size,y+Math.sin(i*Math.PI/4)*size*1.22);
    }
    ctx.closePath();ctx.fill();
  }

  // Accents are drawn around the silhouette, leaving the face and scoreboard clear.
  function effects(ctx,result,dragon,t){
    const color=dragon?"#83ffce":"#aadaff";
    if(result==="loss"){
      const p=(t-.16)/.65;
      if(p<0||p>1)return;
      ctx.globalAlpha=Math.sin(Math.PI*p);
      ctx.lineCap="round";
      for(let i=0;i<3;i++){
        const x=(dragon?1:-1)*(35+i*4.5), y=9+i*3+17*p;
        ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x,y+12-i*2);
        ctx.strokeStyle="#182450";ctx.lineWidth=3.6;ctx.stroke();
        ctx.strokeStyle="#a5caff";ctx.lineWidth=2;ctx.stroke();
      }
      return;
    }
    const win=result==="win";
    const count=win?14:6;
    for(let i=0;i<count;i++){
      const p=(t-.1-(i%4)*.063)/.7;
      if(p<=0||p>=1)continue;
      const sign=i%2?1:-1;
      const x=sign*((win?31:34)+p*(12+(i*7)%19));
      const y=win?71-((i*13)%57)-68*p+97*p*p:64-(i%3)*15-12*p;
      const a=Math.sin(Math.PI*p);
      ctx.globalAlpha=a;
      if(!dragon&&i%3===0){
        const r=(win?4.4:3)*Math.sqrt(a);
        ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
        ctx.fillStyle="#80dcff44";ctx.fill();
        ctx.strokeStyle=color;ctx.lineWidth=.8;ctx.stroke();
        ctx.fillStyle="white";ctx.fillRect(x-r*.55,y-r*.55,r*.46,r*.46);
      }else{
        sparkle(ctx,x,y,(win?3.5:2.4)*a,(i%3&&win)?"#ffdb6f":color);
      }
    }
  }

  const beats={win:[.15,.47,.62],draw:[.18,.39,.68],loss:[.19,.38,.65]};
  function resize({canvas,ctx}){
    // A little oversampling smooths the outlines on phones. Cap at sheet resolution.
    const ratio=Math.min(6,Math.max(1.7,canvas.parentNode.clientHeight*devicePixelRatio/60));
    canvas.width=Math.round(160*ratio);canvas.height=Math.round(124*ratio);
    ctx.setTransform(canvas.width/160,0,0,canvas.height/124,canvas.width/2,canvas.height*12/124);
    ctx.imageSmoothingQuality="high";
  }
  function paint(actor,t){
    if(actor.sequence){
      duet.paint(actor,t);
      return;
    }
    const {ctx,image,avatar,result,canvas,pose}=actor;
    const dragon=avatar==="dragon", [b,c,d]=beats[result];
    const frame=t<b?0:t<c?1:t<d?2:3;
    const [x,y,w,h,foot,height]=pose||frames[avatar+"-"+result][frame];
    const scale=height/h;
    // The airborne frame follows a ballistic arc. The other frames stay on the ledge.
    const u=(t-b)/(c-b);
    const lift=result==="win"&&frame===1?(dragon?11:12)*4*u*(1-u):0;
    const cx=pose?0:dragon?5:-7, floor=98;
    ctx.clearRect(-80,-12,160,124);
    ctx.save();
    const settle=pose&&result==='loss'?5*Math.sin(Math.PI*t):0;
    ctx.fillStyle="#06122e88";
    ctx.beginPath();ctx.ellipse(cx,floor,19-lift*.46,2.3,0,0,Math.PI*2);ctx.fill();
    ctx.drawImage(image,x,y,w,h,cx-(foot-x)*scale,floor-lift-height+settle,w*scale,height);
    if(t<1)effects(ctx,result,dragon,t);
    ctx.restore();
    if(canvas.dataset.frame!==String(frame))canvas.dataset.frame=frame;
  }

  // One controller per arena. Replacing a running sequence invalidates its decode,
  // resize and animation callbacks, including when the next reveal reuses #stage.
  const runs=new WeakMap();
  function cancel(root){
    const run=runs.get(root);
    if(!run)return;
    cancelAnimationFrame(run.raf);
    clearTimeout(run.next);
    run.fx?.canvas.remove();
    delete run.stage.dataset.beat;
    runs.delete(root);
  }
  function encore(root,complete){
    const run=runs.get(root);
    if(!run||!run.kind||!run.slots.every(slot=>slot.isConnected))return;
    play(root,run.results,2450,!run.extra||run.kind==='five',complete);
  }
  function draw(run,t){
    for(const actor of run.cast){
      actor.time=t;
      paint(actor,t);
    }
    if(run.fx){
      if(t<1)duet.exchange(run.fx,run.cast,t);
      else{
        run.fx.canvas.remove();
        run.fx=null;
        delete run.stage.dataset.beat;
      }
    }
  }
  window.addEventListener('resize',()=>{
    for(const root of [document.querySelector('#stage'),dialog]){
      const run=runs.get(root);
      if(!run?.cast?.length||!run.stage.clientWidth||!run.slots.every(slot=>slot.isConnected))continue;
      for(const actor of run.cast){
        resize(actor);
        if(actor.sequence)duet.measure(actor,run.stage);
      }
      if(run.fx)duet.resize(run.fx);
      draw(run,run.cast[0].time);
    }
  });

  async function play(root,results,duration=2100,followUp=false,complete){
    cancel(root);
    const stage=root.querySelector('.mini-stage,.character-view')||root;
    const slots=[...stage.querySelectorAll('.actor')];
    const looks=slots.map(slot=>artbook.get(slot.dataset.avatar,slot.dataset.previewLook));
    const kind=stage.dataset.duet??duet.kind(looks,results);
    const type=followUp?duet.follow[kind]:kind;
    const run={stage,slots,results,kind,extra:followUp};
    const action=root.querySelector('[data-do=interact]');
    if(action)action.innerHTML=followUp&&kind!=='five'?icon('history')+'重看结算':duet.label(kind);
    runs.set(root,run);
    const current=()=>runs.get(root)===run&&slots.every(slot=>slot.isConnected)&&(root!==dialog||root.open);
    const cast=await Promise.all(slots.map(async (slot,i)=>{
      const result=results[i],avatar=slot.dataset.avatar,look=looks[i];
      // Hold the last painted pixels while the next sheet decodes, without
      // reporting them as a completed frame of the newly selected outcome.
      slot.querySelector('canvas')?.removeAttribute('data-frame');
      if(!result){
        slot.querySelector('canvas')?.remove();
        slot.classList.remove('posed');
        return;
      }
      const canvas=document.createElement('canvas');
      canvas.className='motion'+(slot.querySelector('.flipped')?' flipped':'');
      canvas.setAttribute('aria-hidden','true');
      canvas.dataset.look=look.id;
      const actor={canvas,ctx:canvas.getContext('2d'),result,avatar,type,time:0,
        closeup:!!slot.closest('[data-layout="portrait"]')};
      if(look.sequence){
        actor.beats=duet.beats(type,result,i);
        actor.sequence=duet.sequence(look,result,type);
        await Promise.all(actor.sequence.map(async cue=>{
          cue.image=await sheet(`characters/motions/${cue.key}.png`);
        }));
        if(actor.sequence.some(cue=>!cue.image))return;
      }else{
        const classic=look.style==='classic';
        const img=slot.querySelector('img');
        actor.image=look.style==='local'?await img.decode().then(()=>img).catch(()=>null):
          await sheet(classic?`characters/motions/${avatar}-${result}.png`:artbook.face(look,result));
        if(!actor.image)return;
        if(!classic){
          const w=actor.image.naturalWidth,h=actor.image.naturalHeight;
          actor.pose=[0,0,w,h,w/2,Math.min(96,110*h/w)];
        }
      }
      return actor;
    }));
    if(!current())return;
    for(const [i,slot] of slots.entries()){
      slot.querySelector('canvas')?.remove();
      slot.classList.toggle('posed',!!cast[i]);
      if(!cast[i])continue;
      slot.append(cast[i].canvas);
      resize(cast[i]);
      if(cast[i].sequence)duet.measure(cast[i],stage);
    }
    run.cast=cast.filter(Boolean);
    if(!run.cast.length)return;
    const start=performance.now();
    if(type&&run.cast.length===2&&duration&&!reduced.matches&&!document.hidden)run.fx=duet.layer(stage,type);
    function render(now){
      if(!current())return;
      const t=!duration||reduced.matches||document.hidden?1:Math.min(1,Math.max(0,now-start)/duration);
      draw(run,t);
      if(t<1)run.raf=requestAnimationFrame(render);
      else if(complete)run.next=setTimeout(()=>{if(current()&&!document.hidden)complete()},reduced.matches?2100:780);
    }
    render(start);
  }
  return {outcomes,labels,pairs,play,encore,cancel};
})();

// Both preview modes are local. Switching poses never changes the match.
function posePicker(choices){
  return `<div class="pose-picker" role="group" aria-label="选择动作">
    ${choices.map(([key,label],i)=>`<button data-do="pose" data-idx="${i}" data-pose="${key}" aria-pressed="false">${label}</button>`).join("")}
    <button data-do="repeat-pose" title="重播动作" aria-label="重播动作">${icon("history")}</button>
  </div>`;
}

function previewPose(index,complete){
  const choices=[...dialog.querySelectorAll("[data-pose]")];
  const active=choices[index]||dialog.querySelector("[data-pose][aria-pressed=true]")||choices[0];
  const key=active.dataset.pose;
  for(const btn of choices)btn.setAttribute("aria-pressed",String(btn===active));
  dialog.querySelector("[data-do=repeat-pose]").disabled=key==="idle";
  const stage=dialog.querySelector('.mini-stage');
  // "draw" is both a single pose and the name of a paired outcome.
  const results=stage?reactions.pairs[key==='awkward'?'draw':key]:[key==='idle'?null:key];
  dialog.querySelectorAll(".preview-result").forEach((label,i)=>{
    label.dataset.result=results[i];label.textContent=reactions.labels[results[i]];
  });
  if(stage){
    const looks=[...stage.querySelectorAll('.actor')].map(slot=>artbook.get(slot.dataset.avatar,slot.dataset.previewLook));
    stage.dataset.duet=duet.kind(looks,results,key==='awkward'?['D','D']:null);
    stage.dataset.layout=stage.dataset.duet?'portrait':'full';
    dialog.querySelector('.duet-extra').innerHTML=duet.button(stage.dataset.duet);
  }
  reactions.play(dialog,results,2100,false,complete);
}

function setReel(on){
  const button=dialog.querySelector('[data-do=reel]');
  if(!button)return;
  button.setAttribute('aria-pressed',String(on));
  button.innerHTML=on?icon('pause')+'停止连播':icon('play')+'连播互动';
  if(!on)return;
  const order=['draw','A','reply','B','reply','awkward','double_loss','reply'];
  function step(i){
    if(!dialog.open||!button.isConnected||button.getAttribute('aria-pressed')!=='true')return;
    const next=()=>step((i+1)%order.length);
    if(order[i]==='reply')reactions.encore(dialog,next);
    else previewPose([...dialog.querySelectorAll('[data-pose]')].findIndex(b=>b.dataset.pose===order[i]),next);
  }
  step(0);
}

function showMotions(key="A",showcase=false){
  const choices=[["A","白龙娘胜"],["draw","平局"],["B","肥鱼胜"],["double_loss","双输"]];
  const cast=['dragon','whale'].map((avatar,i)=>({avatar,look:artbook.get(avatar,showcase?(i?'rice':'jade'):undefined)}));
  const featured=cast.every(p=>p.look.sequence);
  if(featured)choices.splice(3,0,['awkward','互相背叛']);
  modal("动作预览",`<div class="duet">
    <div class="mini-stage">
      <canvas class="scenery" aria-hidden="true"></canvas>
      ${cast.map(({avatar,look})=>`<div class="performer ${avatar}">
        <div class="actor ${look.style}" data-avatar="${avatar}" data-preview-look="${look.id}"><img src="${look.src}" alt="${characters[avatar].label}"></div>
        <span class="preview-result"></span>
      </div>`).join("")}
    </div>
    <div class="duet-extra"></div>
    ${posePicker(choices)}
    ${featured?`<div class="duet-tools"><span>点击上方金色按钮，看她们回应对方。</span>
      <button data-do="reel" aria-pressed="false">${icon('play')}连播互动</button></div>`:''}
  </div>`);
  landscape(dialog.querySelector(".scenery"));
  if(showcase&&featured&&!matchMedia('(prefers-reduced-motion: reduce)').matches)setReel(true);
  else previewPose(choices.findIndex(([id])=>id===key));
}
