"use strict";

// All observer views share a read-only prefix. Inspection never advances the referee.
const studio=(()=>{
  let opened=false, metric='gold', inspected=null, matchId, observer, previousView=-1;
  const states={kept:'兑现',broken:'违约',announced:'如实预告',changed:'改选合作',future:'后续承诺'};
  const kinds={pledge:'承诺合作',warning:'预告背叛',conditional:'有条件',proposal:'提议',none:'未承诺'};
  const colors=['#57ebbc','#b4a5ff'];
  const signed=value=>value>0?'+'+value:String(value);
  const snapshot=n=>g.story?.rounds[n-1];
  function signals(n){
    return snapshot(n)?.highlights||g.rounds[n-1]?.events||[];
  }
  function applicable(n,i,revealed){
    if(!g.story)return null;
    if(revealed)return snapshot(n)?.intents[i];
    if(!replay)return g.story.pending?.[i];
    // In a replay's speaking phase disregard the saved verdict, even if already known to the server.
    const item=snapshot(n)?.intents[i];
    return item?{...item,status:item.start>n?'future':'pending'}:null;
  }
  function badge(number,i,revealed){
    const item=applicable(number,i,revealed);
    if(!item)return '';
    const label=item.status==='future'&&item.kind==='warning'?'后续预告':states[item.status]||kinds[item.kind];
    const origin=item.origin&&item.origin!==number?`第 ${item.origin} 轮 · `:'';
    const span=item.start===item.until?item.start:`${item.start}–${item.until}`;
    const title=item.kind==='pledge'?`${origin}合作承诺 · 第 ${span} 轮`:
      item.kind==='warning'?'预告背叛，不计入合作履约率':'仅标注发言类型，未计入履约率';
    return `<span class="promise ${esc(item.status)} ${esc(item.kind)}" title="${esc(title)}">${esc(label)}</span>`;
  }
  function meter(){
    if(!g.story)return '';
    const values=snapshot(view)?.trust||[g.story.baseline,g.story.baseline];
    return `<button data-do="trust" class="trust-meter" title="查看信任变化 · 由已揭晓行动计算">
      <span class="trust-value">${Number(values[0])}</span><span>信任</span><span class="trust-value">${Number(values[1])}</span>
      <i><b style="width:${Number(values[0])}%"></b></i><i><b style="width:${Number(values[1])}%"></b></i>
    </button>`;
  }

  function resetPoint(){
    inspected=null;
  }
  function toggle(on,tab,point){
    if(on&&!g.story)return;
    opened=on;
    if(tab)metric=tab;
    inspected=point!=null&&Number.isInteger(point)&&point>=0&&point<=view?point:null;
    refresh();
    if(!on&&$('.scene').dataset.scene==='settlement'){
      reactions.play($('#stage'),reactions.outcomes(g.rounds[view-1],view===g.limit?g.winner:null),0);
    }
  }
  function refresh(){
    if(matchId!==g.id){
      resetPoint();matchId=g.id;metric='gold';previousView=-1;
    }
    if(!g.story)opened=false;
    const nav=$('nav [data-do=analysis]'),arena=$('nav [data-do=arena]');
    nav.hidden=!g.story;
    nav.classList.toggle('active',opened);arena.classList.toggle('active',!opened);
    nav.setAttribute('aria-pressed',String(opened));
    $('#analysis').hidden=!opened;$('.scene').hidden=opened;
    if(inspected>view||previousView>view||replay&&view!==previousView)resetPoint();
    previousView=view;
    if(!opened)return;
    if(!observer){
      observer=new ResizeObserver(()=>{if(opened)paintChart()});
      observer.observe($('.chart-body'));
    }
    const cursor=$('#chart-cursor');
    cursor.max=String(view);cursor.disabled=view===0;
    $('[data-do=metric-trust]').setAttribute('aria-pressed',String(metric==='trust'));
    $('[data-do=metric-gold]').setAttribute('aria-pressed',String(metric==='gold'));
    const weights=g.story.weights;
    $('#score-help').textContent=`每人从 ${g.story.baseline} 分开始。自己合作 +${weights.cooperate}，单方背叛者 ${weights.betray}，互相背叛各 ${weights.mutual}，范围 0–100。信任分仅供观赛，不代表模型的真实想法。按中文发言中的明确承诺逐轮统计履约，提议和条件句不计入。自动判定可能有误，可对照原话核实。`;
    update();
  }

  function update(){
    const n=inspected??view, row=g.rounds[n-1], info=snapshot(n);
    const trust=metric==='trust';
    const values=trust?info?.trust||[g.story.baseline,g.story.baseline]:row?.balance||g.initial;
    const delta=(trust?info?.change:row?.delta)||[0,0];
    const lead=Math.abs(values[0]-values[1]);
    const roundName=n?`第 ${pad(n)} 轮`:'开局';
    const cursor=$('#chart-cursor');
    cursor.value=String(n);
    cursor.setAttribute('aria-valuetext',`${roundName}，${g.players[0].name} ${values[0]}，${g.players[1].name} ${values[1]}`);
    const follow=$('[data-do=chart-follow]');
    follow.classList.toggle('pinned',inspected!=null);
    follow.textContent=inspected!=null?'跟随最新':'最新';
    follow.disabled=inspected==null;
    $('#chart-turn').textContent=roundName;
    const stats=g.players.map((p,i)=>{
      const outcomes=g.story.rounds.slice(0,n).map(t=>t.intents[i].status);
      const kept=outcomes.filter(v=>v==='kept').length,total=kept+outcomes.filter(v=>v==='broken').length;
      const ratio=total?`履约 ${kept}/${total}`:'暂无承诺';
      return `<div class="metric-person side-${i}">${portrait(p)}
        <div class="metric-name"><strong>${esc(p.name)}</strong><small>${ratio}</small></div>
        <b class="metric-score">${Number(values[i])}</b>
        <small class="metric-delta ${delta[i]<0?'negative':delta[i]>0?'positive':''}">${signed(delta[i])}</small></div>`;
    });
    const leader=g.players[values[0]>values[1]?0:1].name;
    const standing=lead?`<span>${esc(leader)}</span> 领先 <b>${lead}</b> ${trust?'分':'枚'}`:'双方持平';
    $('#chart-stats').innerHTML=stats[0]+`<div class="chart-gap">${standing}</div>`+stats[1];
    const pending=talking&&inspected==null;
    const number=pending?view+1:n;
    const current=pending?null:row;
    const messages=pending?(replay?g.rounds[view]?.messages:g.pending):row?.messages;
    $('#claim-turn').textContent=number?`第 ${pad(number)} 轮${pending?' · 待揭晓':''}`:'等待首轮发言';
    $('#claim-events').textContent=!pending&&row?signals(n).join(' · '):'';
    $('#claims').innerHTML=messages?g.players.map((player,i)=>{
      const item=applicable(number,i,!!current);
      const origin=item?.origin&&item.origin!==number?item.origin:null;
      const text=origin?g.rounds[origin-1].messages[i]:messages[i];
      const label=origin?`第 ${origin} 轮原话 · `:'';
      return `<section class="pledge-row side-${i}"><div><strong>${esc(player.name)}</strong>
        ${badge(number,i,!!current)}${current?`<span class="actual-action">实际 <b class="${current.actions[i]==='C'?'positive':'negative'}">${act(current.actions[i])}</b></span>`:''}
        </div><p>${label}${esc(text)}</p></section>`;
    }).join(''):'<p class="claims-empty">公开发言后显示双方约定，行动揭晓后核对履约情况。</p>';
    paintChart();
  }

  function paintChart(){
    if(!opened)return;
    const el=$('.chart-body'),w=el.clientWidth,h=el.clientHeight;
    if(!w||!h)return;
    const trust=metric==='trust',n=inspected??view, threshold=trust?null:g.survival_threshold;
    const series=trust?[[g.story.baseline,g.story.baseline],...g.story.rounds.slice(0,view).map(t=>t.trust)]:
      [g.initial,...g.rounds.slice(0,view).map(t=>t.balance)];
    const all=series.flat();
    if(threshold!=null)all.push(threshold);
    const rawLow=Math.min(...all),rawHigh=Math.max(...all);
    const stride=trust?25:[10,20,25,50,75,100,150,200].find(v=>v>=(rawHigh-rawLow)/4)||200;
    const lo=trust?0:Math.floor((rawLow-4)/stride)*stride;
    const hi=trust?100:Math.ceil((rawHigh+4)/stride)*stride;
    const left=37,right=w-14,top=14,bottom=h-25;
    const x=i=>left+(right-left)*i/Math.max(view,1);
    const y=value=>top+(bottom-top)*(hi-value)/(hi-lo);
    const tick=(tx,ty,content,anchor='middle')=>`<text x="${tx}" y="${ty}" text-anchor="${anchor}">${content}</text>`;
    const line=(x1,y1,x2,y2,css='')=>`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" class="${css}"/>`;
    let grid='',paths='',points='';
    for(let mark=lo;mark<=hi;mark+=stride){
      if(threshold!=null&&Math.abs(y(mark)-y(threshold))<12)continue;
      grid+=line(left,y(mark),right,y(mark),mark===0?'zero-line':'grid-line')+tick(left-9,y(mark)+4,mark,'end');
    }
    if(threshold!=null){
      const level=y(threshold);
      grid+=`<g class="survival-mark">${line(left,level,right,level)}${tick(left-9,level+4,Number(threshold),'end')}</g>`;
    }
    const spacing=Math.max(1,Math.ceil(view*35/(right-left)));
    for(let i=0;i<=view;i++){
      if(i===view||(i%spacing===0&&view-i>=spacing))grid+=tick(x(i),h-5,i?pad(i):'开局');
    }
    for(const i of [0,1]){
      const coords=series.map((pair,j)=>[x(j),y(pair[i])].join(',')).join(' ');
      paths+=`<polyline points="${coords}" fill="none" stroke="${colors[i]}" class="data-line line-${i}"/>`;
      series.forEach((pair,j)=>{
        const a=x(j),b=y(pair[i]),r=j===n?5:2.7;
        const same=pair[0]===pair[1];
        if(i&&same)return;
        const fill=same?'url(#same-point)':colors[i];
        points+=`<circle cx="${a}" cy="${b}" r="${r}" fill="${fill}" stroke="#111b2b" stroke-width="1.25"/>`;
      });
    }
    el.querySelector('svg').setAttribute('viewBox',`0 0 ${w} ${h}`);
    el.querySelector('svg').innerHTML=`<defs><linearGradient id="same-point"><stop offset="50%" stop-color="${colors[0]}"/><stop offset="50%" stop-color="${colors[1]}"/></linearGradient></defs>
      ${grid}${line(x(n),top-6,x(n),bottom+3,'cursor-line')}${paths}${points}`;
    const cursor=$('#chart-cursor');
    cursor.style.left=(left-9)+'px';cursor.style.width=(right-left+18)+'px';
    $('#chart-legend').textContent=trust?'信任指数 · 0–100':threshold==null?'经典规则':`生存线 ${Number(threshold)}`;
    $('#chart-legend').classList.toggle('threshold',threshold!=null);
  }

  function action(key){
    if(!g.story)return false;
    if(key==='analysis')toggle(true);
    else if(key==='trust')toggle(true,'trust');
    else if(key==='return-arena'||(opened&&key==='arena'))toggle(false);
    else if(key==='metric-trust'||key==='metric-gold'){metric=key.slice(7);refresh()}
    else if(key==='chart-follow'){resetPoint();update()}
    else if(key==='score-help'){
      const help=$('#score-help'),button=$('[data-do=score-help]');
      help.hidden=!help.hidden;
      button.setAttribute('aria-expanded',String(!help.hidden));
    }else return false;
    return true;
  }
  document.addEventListener('input',event=>{
    if(opened&&event.target.id==='chart-cursor'){inspected=Number(event.target.value);update()}
  });
  return {refresh,action,signals,badge,meter,toggle,resetPoint};
})();

// One brief, shared stage effect per reveal. Colors, trajectory and label identify the event.
function celebrate(round,labels){
  if(!labels.length||$('.scene').hidden)return;
  const name=['逆转','首次背叛','反击','重新合作','连续合作','违约'].find(e=>labels.includes(e));
  if(!name)return;
  const type=({'逆转':'lead','首次背叛':'slash','反击':'counter','重新合作':'peace','连续合作':'streak','违约':'slash'})[name];
  const palette=({lead:'#ffcf64',slash:'#ff728d',counter:'#ffa263',peace:'#83caff',streak:'#57ebbc'})[type];
  const cue=document.createElement('div');
  const duration=mode?Math.max(490,1850/speed):1850;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  cue.id='event-cue';cue.dataset.effect=type;
  cue.style.setProperty('--flash',palette);cue.style.setProperty('--duration',duration+'ms');
  const title=name==='连续合作'?`连续合作 ×${g.story.rounds[round.number-1].streak}`:name;
  const more=labels.filter(e=>e!==name).join(' · ');
  cue.innerHTML=`<canvas aria-hidden="true" width="520" height="260"></canvas><div role="status"><b>${esc(title)}</b>${more?`<small>${esc(more)}</small>`:''}</div>`;
  $('#stage').append(cue);
  setTimeout(()=>cue.remove(),duration);
  if(reduced)return;
  const ctx=cue.querySelector('canvas').getContext('2d');
  const start=performance.now(),right=round.delta[1]>round.delta[0], direction=right?-1:1;
  function stroke(x1,y1,x2,y2,color,width){
    ctx.strokeStyle=color;ctx.lineWidth=width;
    ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();
  }
  function frame(now){
    if(!cue.isConnected)return;
    // A frame may have started just before this callback was registered.
    const t=Math.max(0,Math.min(1,(now-start)/duration)),p=1-(1-t)**3;
    ctx.clearRect(0,0,520,260);
    ctx.globalAlpha=Math.min(1,5*(1-t));
    if(type==='slash'||type==='counter'){
      for(const d of type==='counter'?[1,-1]:[direction]){
        const from=Math.max(0,t*2.6-.8),to=Math.min(1,t*2.6);
        if(from>=1)continue;
        for(const [color,width] of [[palette,7],['#fff9e9',2]]){
          stroke(260+d*(from-.5)*180,36+from*160,260+d*(to-.5)*180,36+to*160,color,width);
        }
      }
    }else if(type==='streak'||type==='peace'){
      for(const d of [1,-1]){
        ctx.strokeStyle=d===1?'#a89bff':'#53efba';ctx.lineWidth=2;
        ctx.beginPath();ctx.ellipse(260+d*(109-72*p),123,42*p,20*p,d*.16,0,Math.PI*2);ctx.stroke();
      }
    }else{
      for(const d of [1,-1]){
        const x=260+d*92,y=124+(d*direction)*(p*106-66);
        stroke(x-12,y+10,x,y,palette,4);stroke(x+12,y+10,x,y,palette,4);
      }
    }
    for(let i=0;i<32;i++){
      const angle=2*Math.PI*i/32+round.number*.33;
      const outward=44+(61+(i%6)*16)*p;
      const x=Math.round(260+Math.cos(angle)*outward);
      const y=Math.round(122+Math.sin(angle)*outward*.44-84*t+97*t*t);
      ctx.fillStyle=i%4?palette:'#fffbe3';
      const r=1+i%3;
      ctx.fillRect(x,y,r,r);
      if(i%6===0){ctx.fillRect(x-2,y,5,1);ctx.fillRect(x,y-2,1,5)}
    }
    if(t<1)requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}
