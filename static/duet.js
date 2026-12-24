"use strict";

// Each reaction is four separately illustrated cels. The table registers eye
// centers in the source quadrants so switching cels doesn't move the camera.
const duet=(()=>{
  const sheets={
    'jade-win': [[332,314,100],[324,334,100],[327,322,100],[309,329,101]],
    'jade-draw':[[328,317,100],[338,328,100],[316,326,100],[299,303,99]],
    'jade-loss':[[358,321,100],[316,354,100],[313,370,100],[327,352,100]],
    'rice-win': [[267,222,118],[270,218,118],[300,219,116],[283,237,118]],
    'rice-draw':[[285,243,113],[290,243,113],[320,246,113],[309,239,113]],
    'rice-loss':[[266,229,115],[312,280,114],[296,242,113],[262,318,114]],
    'jade-snack':[[346,318,99],[337,329,99],[336,338,99],[341,315,99]],
    'rice-star':[[275,223,115],[274,252,115],[295,257,115],[279,240,115]]
  };
  const labels={star:'送星光',rice:'分饭团',five:'再击掌',sigh:'打打气',awkward:'和好击掌'};
  const label=type=>icon('spark')+labels[type];
  const follow={star:'gift',rice:'share',five:'five',sigh:'cheer',awkward:'cheer'};
  const clap=kind=>kind==='five'||kind==='cheer';
  const giving=kind=>kind==='gift'||kind==='share';
  function kind(looks,results,actions){
    if(looks.length!==2||results.length!==2||!looks.every(l=>l.sequence)||looks[0].id===looks[1].id)return '';
    if(results.every(r=>r==='draw'))return actions?.every(a=>a==='D')?'awkward':'five';
    if(results.every(r=>r==='loss'))return 'sigh';
    return looks[results.indexOf('win')].id==='jade'?'star':'rice';
  }
  function button(type){
    if(!type)return '';
    return `<button class="duet-action" data-do="interact" title="再来一次双人互动，不推进比赛">${label(type)}</button>`;
  }

  // The winner turns towards the other player. The recipient has a separate
  // four-cel response. Only the revealed result drives the performance.
  function sequence(look,result,type){
    let cues=[0,1,2,3].map(i=>[result,i]);
    if(type==='awkward')cues=[['loss',0],['loss',1],['loss',3],['draw',0]];
    if(type==='cheer')cues=[['loss',3],['draw',1],['draw',2],['draw',3]];
    if(giving(type))cues=result==='win'?
      [['win',3],['draw',1],['draw',0],['draw',3]]:
      [0,1,2,3].map(i=>[type==='share'?'snack':'star',i]);
    return cues.map(([outcome,cel])=>({key:look.id+'-'+outcome,cel}));
  }
  function beats(type,result,index){
    if(clap(type))return [index ? .205 : .14,.375,.70];
    if(giving(type))return result==='win'?[.19,.46,.735]:[.49,.665,.825];
    if(type==='sigh'||type==='awkward')return index?[.28,.48,.75]:[.15,.37,.62];
    if(result==='win')return [.125,.315,.54];
    if(result==='loss')return type?[.36,.535,.755]:[.17,.39,.67];
    return [.18,.39,.68];
  }

  const clamp=t=>Math.min(1,Math.max(0,t));
  function ease(t,a,b){
    const u=clamp((t-a)/(b-a));
    return u*u*(3-2*u);
  }
  function arc(t,a,b){
    const u=clamp((t-a)/(b-a));
    return 4*u*(1-u);
  }
  function paint(actor,t){
    const {ctx,canvas,avatar,result,sequence,beats,type,closeup,reach}=actor;
    const dragon=avatar==='dragon',side=dragon?1:-1;
    const [b,c,d]=beats,frame=t<b?0:t<c?1:t<d?2:3;
    const {key,cel,image}=sequence[frame];
    const [eyeX,eyeY,zoom]=sheets[key][cel];
    const size=closeup?zoom:96,scale=size/627;
    // Keep the natural lean and gaze, with a short anticipation and follow-through.
    let x=closeup?0:eyeX*scale-size/2;
    let y=closeup?(dragon?51:49):eyeY*scale+1;
    if(clap(type)){
      const lean=ease(t,b,.52)-ease(t,.58,.805);
      const contact=frame===2?(ease(t,.375,.525)-ease(t,.585,.70)):0;
      // The contact cels have their palms at (621,382) and (11,320).
      // Register both to the same point even when the stage resizes mid-gesture.
      const handX=dragon?621:11,handY=dragon?382:320;
      const dx=side*reach.x-(handX-eyeX)*scale;
      const dy=reach.y-(handY-eyeY)*scale;
      const advance=side*(12*lean-1.5*arc(t,.04,b));
      x+=advance+(dx-advance-x)*contact;
      y+=(dy-y)*contact+2.1*arc(t,.06,.28)-2.9*arc(t,.26,.51)+1.5*arc(t,.62,.80);
    }else if(giving(type)){
      const send=result==='win';
      x+=side*(send?6*arc(t,0,.4):4*arc(t,.08,.58));
      y+=send?2*arc(t,0,.19)-3*arc(t,.19,.41):
        -2*arc(t,.08,.49)+3.5*arc(t,.49,.665)+2*arc(t,.665,.9);
    }else if(result==='win'){
      const lift=arc(t,.22,.50);
      y+=2*arc(t,.03,.22)-4.6*lift+1.3*arc(t,.50,.64);
      x+=side*(3*ease(t,.25,.53)+2.6*arc(t,.5,.85));
    }else if(type==='awkward'||result==='draw'){
      x+=side*(2*arc(t,.05,b)-3*arc(t,b,d));
      y+=4*arc(t,b,.92);
    }else{
      const recoil=arc(t,b-.06,c),sink=ease(t,c-.05,d+.04);
      x+=side*(-4*recoil+2*arc(t,c,d+.14));
      y+=-2.6*recoil+5.2*sink+1.5*arc(t,c,d);
    }
    if(!closeup){
      x*=.72;
      y=Math.min(y,eyeY*scale+4);
    }
    // Leave the transparent gutter out. Never stretch or blend faces across cels.
    const sx=cel%2*627,sy=cel<2?0:627;
    const top=cel<2?0:4;
    ctx.clearRect(-80,-12,160,124);
    ctx.drawImage(image,sx+1,sy+top,625,616,x+(1-eyeX)*scale,y+(top-eyeY)*scale,625*scale,616*scale);
    if(canvas.dataset.sheet!==key)canvas.dataset.sheet=key;
    if(canvas.dataset.frame!==String(frame))canvas.dataset.frame=frame;
  }

  // Effects live in stage coordinates, separate from the two facing sprites.
  // A shared contact point also keeps handedness correct after swapping seats.
  function measure(actor,stage){
    const rect=actor.canvas.parentNode.getBoundingClientRect(),arena=stage.getBoundingClientRect();
    const unit=Math.max(1,rect.width)/100;
    actor.reach={
      x:Math.abs(arena.left+arena.width/2-rect.left-rect.width/2)/unit,
      y:(arena.top+arena.height*contactY(arena)-rect.top)/unit
    };
  }
  const contactY=r=>r.width/r.height<1.7 ? .503 : .578;
  function layer(stage,type){
    const canvas=document.createElement('canvas');
    canvas.className='exchange';canvas.dataset.exchange=type;
    canvas.setAttribute('aria-hidden','true');
    stage.append(canvas);
    const fx={canvas,stage,type,ctx:canvas.getContext('2d')};
    resize(fx);
    return fx;
  }
  function resize(fx){
    const rect=fx.stage.getBoundingClientRect();
    fx.canvas.width=800;
    fx.h=fx.canvas.height=Math.round(800*rect.height/Math.max(1,rect.width));
    fx.y=fx.h*contactY(rect);
  }
  function star(ctx,x,y,r,color){
    ctx.fillStyle=color;
    ctx.beginPath();
    for(let i=0;i<8;i++){
      const radius=i%2?r*.32:r;
      ctx.lineTo(x+Math.cos(i*Math.PI/4)*radius,y+Math.sin(i*Math.PI/4)*radius*1.18);
    }
    ctx.closePath();ctx.fill();
  }
  function burst(ctx,x,y,t,color){
    if(t<=0||t>=1)return;
    ctx.save();
    ctx.globalAlpha=1-t;
    ctx.strokeStyle=color;ctx.lineWidth=3*(1-t)+.5;
    ctx.beginPath();ctx.arc(x,y,4+48*Math.sqrt(t),0,Math.PI*2);ctx.stroke();
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6+.31,r=(22+Math.sqrt(t)*(30+9*(i%4)));
      star(ctx,x+r*Math.cos(a),y+r*.68*Math.sin(a),2+6*(1-t),i%2?'#ffebac':color);
    }
    star(ctx,x,y,23*(1-t),'#fff7da');
    ctx.restore();
  }
  function token(ctx,x,y,scale,snack){
    ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);
    ctx.shadowColor=snack?'#89baff':'#ffe992';ctx.shadowBlur=14;
    if(snack){
      ctx.fillStyle='#fffbf2';ctx.strokeStyle='#443e6d';ctx.lineWidth=2.2;
      ctx.beginPath();ctx.moveTo(-7,-12);ctx.quadraticCurveTo(0,-22,7,-12);
      ctx.lineTo(17,4);ctx.quadraticCurveTo(22,14,11,14);ctx.lineTo(-11,14);
      ctx.quadraticCurveTo(-22,14,-17,4);ctx.closePath();ctx.fill();ctx.stroke();
      ctx.shadowBlur=0;ctx.fillStyle='#203f45';ctx.fillRect(-7,1,14,13);
      ctx.fillStyle='#60898c';ctx.fillRect(-5,3,5,2);
    }else{
      star(ctx,0,0,20,'#ffcd65');star(ctx,0,0,13,'#fffdea');
    }
    ctx.restore();
  }
  function exchange(fx,actors,t){
    const {type,stage,ctx,h,y}=fx;
    ctx.clearRect(0,0,800,h);
    const beat=t<.48?'approach':t<.62?'contact':'answer';
    if(stage.dataset.beat!==beat)stage.dataset.beat=beat;
    if(clap(type)){
      burst(ctx,400,y,(t-.51)/.32,'#8ef6df');
      return;
    }
    if(type==='awkward'||type==='sigh'){
      // A hesitant glance travels across the gap, followed by the partner's reply.
      for(let i=0;i<3;i++){
        const p=arc(t,.12+i*.13,.69+i*.11);
        ctx.fillStyle=type==='sigh'?'#abc9ff':'#ffd394';
        ctx.beginPath();ctx.arc(376+24*i,y+6-10*p,5*p,0,Math.PI*2);ctx.fill();
      }
      return;
    }
    const dir=actors[0].result==='win'?1:-1,extra=giving(type);
    const snack=type==='rice'||type==='share';
    const start=extra ? .19 : .255,end=extra ? .49 : .46;
    const progress=clamp((t-start)/(end-start));
    const startX=400-dir*(extra?82:86),span=dir*(extra?(snack?223:258):190);
    const x=startX+span*progress;
    // A short ballistic pass from the giver's hand to the recipient's palms.
    const flightY=p=>y+(extra ? .066 : 0)*h+(1-p)*.084*h-4*p*(1-p)*h*(extra ? .19 : .134);
    if(progress>0&&progress<1){
      for(let i=1;i<=5;i++){
        const p=clamp(progress-.042*i);
        star(ctx,startX+span*p,flightY(p),6-i,snack?'#b7ddff':'#ffdb86');
      }
      token(ctx,x,flightY(progress),extra?1.18+.28*Math.sin(progress*Math.PI):.89*Math.sin(progress*Math.PI)**.35,snack&&extra);
    }
    burst(ctx,startX+span,flightY(1),(t-end)/.25,snack?'#b0dfff':'#9bffe0');
  }
  return {kind,button,label,follow,sequence,beats,measure,paint,layer,exchange,resize};
})();
