"use strict";
const $=s=>document.querySelector(s);
const paths={
  card:"M5 3h14a2 2 0 012 2v14a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2M15 9a3 3 0 11-6 0 3 3 0 016 0M7 18a5 4 0 0110 0",
  gallery:"M5 3h14a2 2 0 012 2v14a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2M3 16l5-5 5 6 4-4 4 4M17 8a2 2 0 11-4 0 2 2 0 014 0",
  sides:"M2 7l4-3 4 2h4l4-2 4 3v7l-3 2-5 5L4 13 2 14zM16 11l-3-2-4 3a2 2 0 01-2-3l4-3M13 15l4 3M9 17l-2 2-3-3 2-2",
  shield:"M12 2l8 3v6c0 5-4 9-8 11-4-2-8-6-8-11V5zM8 11l3 3 5-6",
  chart:"M3 3v18h18M6 15l5-5 4 3 6-7M17 6h4v4",
  info:"M22 12a10 10 0 11-20 0 10 10 0 0120 0M12 11v5m0-9v.5",
  spark:"M10 3l2.3 6.7L19 12l-6.7 2.3L10 21l-2.3-6.7L1 12l6.7-2.3zM19 2v6M16 5h6",
  lab:"M9 3h6m-5 0v7L3.8 19a1.5 1.5 0 001.2 2h14a1.5 1.5 0 001.2-2L14 10V3M8 14h8",
  users:"M15 21v-2a5 5 0 00-5-5H7a5 5 0 00-5 5v2M12 7a4 4 0 11-8 0 4 4 0 118 0M16 4a4 4 0 010 7m1 4a5 5 0 015 5v1",
  history:"M3 11A9 9 0 1112 21a9 9 0 01-8-5M3 4v7h6m3-4v5l3 2",
  wallet:"M20 8V6H5a2 2 0 010-4h13v4M3 4v15a2 2 0 002 2h15v-6M21 10h-5a2.5 2.5 0 000 5h5z",
  book:"M12 6Q8 3 2 5v14q5-2 10 1 5-3 10-1V5q-6-2-10 1v14",
  plus:"M12 5v14M5 12h14",timeline:"M3 12h4l3-8 4 16 3-8h4",
  chat:"M5 4h14a2 2 0 012 2v10a2 2 0 01-2 2H9l-6 3V6a2 2 0 012-2M7 9h10M7 13h6",
  export:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",flag:"M5 22V4q4-3 8 0t7 0v10q-3 3-7 0t-8 0",
  right:"M9 6l6 6-6 6",db:"M4 6a8 3 0 1116 0 8 3 0 11-16 0M4 6v12a8 3 0 0016 0V6M4 12a8 3 0 0016 0",
  play:"M6 4v16l13-8z",pause:"M7 5h3v14H7zM14 5h3v14h-3z",step:"M5 5v14l10-7zM19 5v14",
  close:"M6 6l12 12M6 18 18 6",check:"M4 12l5 5L20 6",sword:"M3 3h4l13 15-2 2L3 7zM14 20l6-6M4 14l6 6M4 20l6-6M14 9l4-6h3v4l-5 4",
  heart:"M12 21L3 12a5.5 5.5 0 018-8l1 1 1-1a5.5 5.5 0 018 8z",lock:"M5 10h14v11H5zM8 10V7a4 4 0 018 0v3",
  cup:"M7 3h10v6a5 5 0 01-10 0zM7 5H3q0 7 5 7m9-7h4q0 7-5 7m-4 2v6m-5 1h10",
};
const icon=k=>`<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" fill="${['play','pause','step'].includes(k)?'currentColor':'none'}"><path d="${paths[k]}"/></svg>`;
document.querySelectorAll('[data-i]').forEach(el=>el.outerHTML=icon(el.dataset.i));
const coin=`<svg class="coin" viewBox="0 0 16 16" shape-rendering="crispEdges" aria-hidden="true"><path fill="#ad5f1f" d="M5 0h6v1h2v2h2v2h1v6h-1v2h-2v2h-2v1H5v-1H3v-2H1v-2H0V5h1V3h2V1h2z"/><path fill="#ffd24d" d="M5 1h6v1h2v2h1v2h1v4h-1v2h-2v2H4v-2H2v-2H1V5h1V4h1V3h2z"/><path fill="#fff7a1" d="M3 4h2V2h6v1H6v2H4v5H2V5h1z"/><path fill="#e6931d" d="M6 4h5v1h1v6h-2v1H6zm1 1v6h2V5z" fill-rule="evenodd"/></svg>`;
const versus=`<svg class="versus" viewBox="0 0 44 23" aria-label="对战"><defs><linearGradient id="vs" x2="0%" y2="100%"><stop stop-color="#fff"/><stop offset=".5" stop-color="#fff3c4"/><stop offset=".51" stop-color="#ffc46e"/><stop offset="1" stop-color="#f99545"/></linearGradient></defs><path transform="translate(5 1) skewX(-12)" fill="url(#vs)" d="M0 0h5v12h3v4h3v-4h3V0h5v13h-3v4h-3v4H6v-4H3v-4H0zM24 0h14v4H26v4h10v2h2v9h-2v2H21v-4h12v-5H23v-2h-2V3h3z"/></svg>`;
$('#logo').src=art.dragon;
landscape($('#world'));
// The saved avatar keys also identify the artwork in old matches.
const characters={
  dragon:{src:'characters/gpt-dragon.png',label:'白龙娘',faces:'right'},
  whale:{src:'characters/feiyu-whale.png',label:'肥鱼 · 蓝鲸娘',faces:'left'}
};
function portrait({avatar},state){
  const character=characters[avatar],look=artbook.get(avatar);
  const path=artbook.face(look,state==='think'?'think':'face');
  return `<span class="portrait ${esc(avatar)} ${look.style} ${state==='think'?'thinking':''}" title="${character.label}"><img src="${path}" alt=""></span>`;
}
const entities={'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'};
const esc=value=>String(value??'').replace(/[&<>"']/g,ch=>entities[ch]);
const pad=n=>String(Number(n)).padStart(2,'0');
const money=n=>`<b class="${n>0?'positive':'negative'}">${n>0?'+':''}${Number(n)}</b>`;
const yuan=(n,places=4)=>'¥ '+Number(n??0).toFixed(places);
const act=k=>k==='C'?'合作':'背叛';
const modelName=p=>esc(String(p.model).replace(/-\d{4}-\d{2}-\d{2}$/,'').replace(/^gpt-/i,'').replace(/^deepseek-/i,'').replaceAll('-',' '));
let cfg,g,view=0,replay=false,talking=false,timer,mode='',speed=1,busy=false,notice,changing=false;
let lastReaction='',linkedReplay=false;
const dialog=$('#modal');
dialog.addEventListener('close',()=>{if(!dialog.open)reactions.cancel(dialog)});
const gamePath=()=> 'matches/'+Number(g.id);
const isLive=()=>g?.mode==='live';
const inLiveMatch=()=>isLive()&&!replay;
const rulesLabel=m=>m.survival_threshold!=null?`生存线 ${Number(m.survival_threshold)}`:'经典规则';
function resultLabel(m){
  if(m.winner==='double_loss')return '双输';
  if(m.winner==='draw')return '双方平局';
  return esc(m.players[m.winner==='A'?0:1].name)+' 获胜';
}
function qualification(balance,finished){
  if(g.survival_threshold==null)return '';
  const gap=Number(g.survival_threshold)-balance;
  const label=gap>0?`还差 ${gap}`:finished?'已达标':'暂达标';
  return `<span class="qualification ${gap<=0?'met':finished?'missed':''}" title="第 ${Number(g.limit)} 轮结束时至少需要 ${Number(g.survival_threshold)} 枚金币">${label}</span>`;
}
function toast(msg){
  const t=$('#toast');t.textContent=msg;t.className='show';clearTimeout(notice);
  notice=setTimeout(()=>t.className='',3500)
}
async function api(path,data,method){
  const resp=await fetch('/api/'+path,{method:method||(data?'POST':'GET'),headers:{'Content-Type':'application/json',...(cfg?.ui_token?{'X-DragonLab-Request':cfg.ui_token}:{})},body:data?JSON.stringify(data):undefined,keepalive:path.endsWith('/pause')});
  if(!resp.ok){
    const msg=(await resp.json()).detail;
    const err=new Error(typeof msg==='string'?msg:'请求不符合要求，请检查选手名称和当前比赛状态');
    err.status=resp.status;throw err;
  }
  return resp.json();
}
function fail(e){
  mode='';clearTimeout(timer);
  const message=e instanceof TypeError?'连接失败，请检查本地服务后刷新页面。':e.message;
  if(dialog.open && $('.error'))$('.error').textContent=message;else toast(message);
  if(g)render();
}
function setGame(game){
  if(linkedReplay)history.replaceState(null,'',location.pathname);
  linkedReplay=false;
  studio.resetPoint();
  if(g?.id!==game.id||g?.record_notes!==game.record_notes)noteWatch.reset();
  clearTimeout(timer);mode='';g=game;replay=false;view=g.rounds.length;talking=!!g.pending;
  localStorage.setItem('dragonlab-current',g.id);
  dialog.close();render();
}
// Both the backdrop and the reactions follow the same public reveal, including in replay.
function renderStage({round,number,finished,results,lines,status,waiting}){
  reactions.cancel($('#stage'));
  const scene=$('.scene'),settled=results.length===2;
  const looks=g.players.map(p=>artbook.get(p.avatar));
  const closeup=looks.every(look=>look.sequence);
  const type=duet.kind(looks,results,settled?round.actions:null);
  $('#stage').dataset.duet=type;
  delete $('#stage').dataset.beat;
  scene.dataset.scene=settled?'settlement':'lake';
  scene.dataset.layout=closeup?'portrait':'full';
  const balances=(round?round.balance:g.initial).map(Number);
  const figures=g.players.map((p,i)=>{
    const a=settled?round.actions[i]:null,character=characters[p.avatar];
    const flip=character.faces!==(i?'left':'right');
    const result=results[i];
    const verdict=result?`<span class="verdict" data-result="${result}"><small>${finished?'全场':'本轮'}</small>${reactions.labels[result]}</span>`:'';
    const profile=profiles.selectedCard(i);
    const tag=isLive()?modelName(p):esc(profile?.title||cfg.strategies[p.strategy][0]);
    const badge=`<span class="badge ${profile?'has-profile':''}" title="${isLive()?esc(p.model):tag}${profile?' · 人设 '+esc(profile.title):''}">${tag}</span>`;
    const grade=qualification(balances[i],finished);
    const delta=a?`<small class="change">${money(round.delta[i])}</small>`:'';
    const alias=p.avatar==='dragon'&&p.name==='GPT'?'白龙娘':p.avatar==='whale'&&p.name==='DeepSeek'?'肥鱼':'';
    const name=closeup&&alias?`<span class="name">${alias}</span><span class="model">${esc(p.name)}</span>`:
      `<span class="name" title="${esc(p.name)}">${esc(p.name)}</span>`;
    const speech=closeup&&lines?`<span class="speech" title="${esc(lines[i])}">${esc(lines[i])}</span>`:'';
    const action=a?icon(a==='C'?'heart':'sword')+act(a)+verdict+(closeup?delta:''):
      speech|| (lines?icon('lock')+'待揭晓':waiting?'发言中':'已就绪');
    return `<div class="player ${i?'b':''}">
      <div class="person" style="${p.name.length>9?'font-size:clamp(10px,1.85cqw,20px)':''}">${name}${badge}${closeup?grade:''}</div>
      ${closeup?'':`<div class="score">${coin}${balances[i]} ${delta}${grade}</div>`}
      <button class="figure actor ${looks[i].style}" data-avatar="${esc(p.avatar)}" data-do="look" data-idx="${i}" aria-label="查看${esc(p.name)}的立绘和动作" title="查看${character.label}立绘和动作">
        <img class="mascot ${esc(p.avatar)} ${flip?'flipped':''}" src="${looks[i].src}" alt="${character.label}">
      </button>
      <div class="action ${esc(a)}">${action}</div></div>`;
  }).join('');
  const phase=finished?'全场结算':settled?'本轮结算':lines?'待揭晓':waiting?'公开发言':'';
  const tally=closeup?`<div class="tally" aria-label="双方金币">
    <span class="score">${balances[0]}</span><span aria-hidden="true">·</span><span class="score">${balances[1]}</span></div>`:'';
  const emblem=closeup&&settled?`<span class="settlement-mark">${type?duet.button(type):coin}</span>`:'';
  $('#stage').innerHTML=figures+emblem+`<div class="round"><span class="turn">第 <b>${pad(number)}</b> / ${Number(g.limit)} 回合</span>
    ${tally}<div class="mode ${mode?'live':''}">${closeup&&phase?`<span>${phase}</span>`:''}<span>${status}</span></div></div>
    ${closeup?'':versus}<button class="motion-entry" data-do="motions" title="预览白龙娘和肥鱼的胜、平、负动作">${icon('play')}动作预览</button>${studio.meter()}`;
}
function render(repeatMotion=false){
  const waiting=inLiveMatch()&&(busy||g.live.busy);
  const round=g.rounds[view-1], number=Math.max(1,view+Number(talking||waiting));
  const finished=g.winner && view===g.limit && !talking;
  const results=reactions.outcomes(talking||waiting?null:round,finished?g.winner:null);
  const reactionKey=results.length?`${g.id}/${view}`:'';
  const status=replay?(mode?'回放中':'回放暂停'):finished?'已结束':
    waiting?(mode?(g.live.next_phase==='note'?'记录摘要':'请求中'):'等待结算'):
    isLive()&&g.live.error?'异常暂停':isLive()&&g.live.checkpoint?'试跑完成':
    mode?(talking?'谈判中':'已揭晓'):view||talking?'已暂停':'待开始';
  $('.source').classList.toggle('online',isLive());
  $('#mode-label').textContent=isLive()?(replay?'真实回放':planMode()?'GPT 订阅':'双 API'):(replay?'离线回放':'离线模拟');
  $('#match-cost').textContent=yuan(g.api_cost_cny,isLive()?4:2);
  const label=isLive()?(replay?'真实对战 · 只读回放':g.rounds.length<cfg.beta.trial_rounds?'真实对战 · 试跑':'真实对战'):g.sample?'示例实验':'离线实验';
  $('#meta').innerHTML=`${label} <em>NO. ${String(Number(g.id)).padStart(3,'0')}</em>
    <button data-do="rules" class="rule-tag ${g.survival_threshold!=null?'survival':''}" title="查看本场胜负规则">${rulesLabel(g)}</button>${profiles.matchLabel()}`;
  const lines=talking?(replay?g.rounds[view].messages:g.pending):null;
  renderStage({round,number,finished,results,lines,status,waiting});
  studio.refresh();
  if(results.length){
    const duration=mode?Math.max(530,2100/speed):2100;
    const animate=repeatMotion||reactionKey!==lastReaction;
    if(!$('.scene').hidden)reactions.play($('#stage'),results,animate?duration:0);
    if(animate&&g.story)celebrate(round,studio.signals(view));
  }
  lastReaction=reactionKey;
  $('#timeline').innerHTML=Array.from({length:g.limit},(_,i)=>{
    const r=g.rounds[i],visible=r&&i<view;
    const events=visible?studio.signals(i+1):[];
    const detail=visible?[r.actions.map(act).join(' / '),...events].join(' · '):r?'跳到本轮':'待揭晓';
    return `<button data-do="jump" data-idx="${i+1}" class="${visible?esc(r.actions.join('')):''} ${i+1===number?'current':''} ${events.length?'event-point':''}" ${!r?'disabled':''} title="第 ${i+1} 回合 ${esc(detail)}">${i+1}</button>`
  }).join('');
  controls(finished);
  const moments=g.rounds.slice(0,view).flatMap(r=>studio.signals(r.number));
  $('#ecount').textContent=moments.length;
  $('#save').textContent=replay?'回放模式 · 仅查看已保存的记录':'已自动保存至本机 · SQLite';
  let html=g.rounds.slice(0,view).map(r=>entry(r.number,r.messages,r)).join('');
  if(lines)html+=entry(view+1,lines);
  $('#log').classList.toggle('complete',Boolean(finished));
  if(finished){
    const lost=g.winner==='double_loss';
    html+=`<div class="winner ${lost?'double-loss':''}">${icon(lost?'flag':'cup')}${resultLabel(g)}${lost?` · 均未达 ${Number(g.survival_threshold)} 金币`:''} · ${esc(round.balance.join(' : '))}</div>`;
  }
  if(!html){
    const hint=replay?'只读回放，不会再次调用模型。':
      waiting?'正在等待双方发言…':
      !isLive()?'点击开始，查看第一轮谈判。':
      !canRun()?'请先在「添加 API」中连接本局使用的服务。':
      g.live.error?'请求已暂停，等待手动重试。':'点击试跑，开始计费。';
    html=`<div class="empty"><div class="ready">${g.players.map(portrait).join('')}</div>${hint}</div>`;
  }
  $('#log').innerHTML=html;
  noteWatch.render();
  $('#log').scrollTop=$('#log').scrollHeight;
}
function controls(finished){
  const live=inLiveMatch()&&!finished?g.live:null;
  let key='toggle', main=mode?'暂停':replay?(view===g.rounds.length&&!talking?'重新回放':'播放回放'):
    finished?'完整回放':talking?'继续揭晓':view?'继续实验':'开始实验';
  const message=$('#live-status');
  message.hidden=!live;
  document.body.classList.toggle('requesting',busy&&!!live);
  if(live){
    message.className='';
    if(busy){
      if(!mode)main='正在暂停';
      message.className='waiting';
      message.textContent=mode?`正在等待模型${live.next_phase==='note'?'分别写下决策前摘要':talking?'提交秘密行动':'公开发言'}，暂停将在本阶段结束后生效。`:
        '已停止推进。当前请求仍会结算，请稍候。';
    }else if(live.busy){
      key='sync';main='刷新进度';
      message.textContent='本场已有请求在途，刷新可查看最新结果。';
    }else if(!canRun()){
      key='sync';main='刷新状态';
      message.className='warning';
      message.textContent='请在「添加 API」中配置本局所用服务。可随时回放已完成的回合。';
    }else if(live.error){
      key='retry';main='手动重试';
      message.className='warning';
      const phase={talk:'公开发言',note:'决策摘要',act:'秘密行动'}[live.next_phase];
      message.textContent=`第 ${view+1} 轮 · ${phase}已暂停。${live.error}。重试只请求未成功的一方或双方，可能计费。`;
    }else if(live.checkpoint){
      key='cost';main='查看试跑账单';
      message.textContent=`试跑完成 · 本场已计 ${yuan(g.api_cost_cny)}。查看账单后可继续整局。`;
    }else{
      const trial=view<cfg.beta.trial_rounds;
      if(!mode&&!view&&!talking)main=`试跑 ${Number(cfg.beta.trial_rounds)} 轮`;
      message.textContent=trial?`按实际用量计费，前 ${Number(cfg.beta.trial_rounds)} 轮结束后自动暂停。单步也会调用 API。`:
        `真实调用 · 本局已计 ${yuan(live.budget.match.spent)}，预留 ${yuan(live.budget.match.held)}，上限 ${yuan(live.budget.match.limit,2)}。`;
      if(talking&&g.record_notes){
        if(!mode)main=live.next_phase==='note'?'继续决策':'继续揭晓';
        message.textContent=live.next_phase==='note'?'发言已收齐，下一步将分别记录双方的决策前摘要。':'双方已提交摘要，可在「实时思考」中查看，行动仍将同时揭晓。';
      }
    }
  }
  if(live&&planMode()){
    const link=document.createElement('a');
    link.href='https://chatgpt.com/settings/usage';link.target='_blank';link.rel='noreferrer noopener';
    link.textContent='管理订阅用量 ↗';
    message.append(' GPT 使用订阅，金额仅计肥鱼。',link);
    if(live.error?.includes('用量或速率受限'))link.className='limit-link';
  }
  const disableStep=busy||key!=='toggle'||mode||finished||replay&&view===g.rounds.length;
  $('#controls').innerHTML=`<button class="primary" data-do="${key}" ${busy&&!mode?'disabled':''}>${icon(mode?'pause':key==='cost'?'wallet':['retry','sync'].includes(key)?'history':'play')}${main}</button>
  <button class="outline" data-do="step" ${disableStep?'disabled':''}>${icon('step')}${live?.next_phase==='note'?'决策并揭晓':talking?'揭晓':'单步'}</button>
  <button class="end ${replay?'positive':''}" data-do="replay" ${busy||!g.rounds.length?'disabled':''}>${icon(replay?'right':'history')}${replay?'退出回放':'从头回放'}</button>
  <select id="speed" aria-label="播放速度">${[.5,1,2,4].map(x=>`<option value="${x}" ${speed===x?'selected':''}>${x}×</option>`).join('')}</select>`;
}
function entry(n,messages,r){
  return `<article><div class="loghead">第 ${pad(n)} 回合 ${r?studio.signals(n).map(e=>`<span class="event">${icon('flag')}${esc(e)}</span>`).join(''):''}</div>`+
    g.players.map((p,i)=>`<div class="speaking ${i?'b':''}">${portrait(p)}<div><strong>${esc(p.name)}${studio.badge(n,i,!!r)}</strong><p>${esc(messages[i])}</p></div></div>`).join('')+
    `<div class="outcome">${r?g.players.map((p,i)=>`<span>${esc(p.name)} · ${act(r.actions[i])} ${money(r.delta[i])}</span>`).join(''):icon('lock')+(inLiveMatch()&&g.record_notes&&g.live.next_phase==='act'?'摘要已提交，行动等待同时揭晓':'公开谈判结束，等待同时揭晓')}</div>
    ${r?.decision_notes?`<button class="open-summary" data-do="notes" data-idx="${n}">${icon('book')}${isLive()?'查看决策前摘要':'查看离线策略'}${icon('right')}</button>`:''}</article>`;
}
function halt(manual=false){
  const record=manual&&mode&&inLiveMatch();
  clearTimeout(timer);mode='';
  if(record)api(gamePath()+'/pause',{}).catch(()=>toast('本地已暂停，暂停记录未能保存。'));
  if(g)render();
}
function schedule(delay){clearTimeout(timer);if(mode)timer=setTimeout(()=>tick().catch(fail),delay/speed)}
async function tick(flags={}){
  if(!mode||busy||document.hidden||dialog.open){halt();return}
  busy=true;
  try{
    if(replay){
      if(talking){view++;talking=false}else if(view<g.rounds.length)talking=true;
    }else{
      if(isLive())render();
      try{g=await api(gamePath()+'/step',{revision:g.revision,...flags})}
      catch(e){if(e.status===409)setGame(await api(gamePath()));throw e}
      talking=!!g.pending;view=g.rounds.length;
    }
  }finally{busy=false}
  if(mode==='retry'||!talking&&(mode==='single'||view===g.limit||replay&&view===g.rounds.length))mode='';
  if(inLiveMatch()&&(g.live.checkpoint||g.live.error||g.live.busy))mode='';
  render();
  if(inLiveMatch()&&g.live.checkpoint&&!g.live.error&&!document.hidden)showCost();
  schedule(inLiveMatch()&&g.record_notes&&talking&&g.live.next_phase==='act'?1100:talking?3100:2400);
}
function play(kind='auto'){
  if(mode){halt(true);return}
  if(!talking&&(replay&&view===g.rounds.length||view===g.limit)){view=0;replay=true}
  const flags={};
  if(inLiveMatch()){
    if(g.live.busy||!canRun())return;
    if(g.live.error){
      if(kind!=='retry')return;
      flags.retry=true;
    }else if(g.live.checkpoint){
      if(kind!=='full'){showCost();return}
      flags.continue_full=true;
      if($('#note-gate'))flags.record_notes=$('#note-gate').checked;
    }
  }
  mode=kind;return tick(flags);
}
function jump(n,run=false){
  halt(true);dialog.close();studio.resetPoint();replay=true;talking=false;view=n;render(true);
  if(run)return play()
}
function exitReplay(){
  clearTimeout(timer);mode='';
  if(linkedReplay)location.replace(location.pathname);
  else setGame(g);
}

function modal(title,body){
  halt(true);
  dialog.innerHTML=`<div class="row"><h2 id="modal-title">${esc(title)}</h2><button data-do="close" aria-label="关闭">${icon('close')}</button></div>${body}<div class="error" role="alert"></div>`;
  dialog.scrollTop=0;
  if(!dialog.open)dialog.showModal()
}
function showCharacter(player){
  const character=characters[player.avatar];
  modal(player.name,`<figure class="character-view ${esc(player.avatar)}">
    <div class="actor ${artbook.get(player.avatar).style}" data-avatar="${esc(player.avatar)}"><img src="${character.src}" alt="${character.label}"></div>
    <figcaption><span>${character.label}</span><button data-do="gallery" data-idx="${player.avatar==='whale'?1:0}">${icon('gallery')}换立绘</button></figcaption>
  </figure>${posePicker([['idle','待机'],...Object.entries(reactions.labels)])}`);
  previewPose(0);
}

function rules(){
  const cell=k=>cfg.payoff[k].map(money).join(' / ');
  const goal=g.survival_threshold==null?'终局余额高者获胜，相同则平局。本局没有生存门槛。':
    `第 ${Number(g.limit)} 轮结束时至少有 ${Number(g.survival_threshold)} 枚金币才有获胜资格。双方都未达标则双输，只有一方达标则该方胜。双方都达标时余额高者胜，相同则平局。中途达标后仍可能跌破生存线。`;
  modal("游戏规则",`<p>双方各带 ${Number(cfg.initial)} 枚金币入场。每轮各发一条公开消息，看到双方发言后再秘密选择，随后同时揭晓。</p>
    <div class="rule-summary"><strong>本场 · ${rulesLabel(g)}</strong>${goal}</div>
    <table><tr><th>左方 / 右方</th><th>合作</th><th>背叛</th></tr>
    <tr><th>合作</th><td>${cell('CC')}</td><td>${cell('CD')}</td></tr>
    <tr><th>背叛</th><td>${cell('DC')}</td><td>${cell('DD')}</td></tr></table>
    <p>每格按左、右顺序显示金币变化。余额可以为负。前 ${Number(g.limit)-1} 回合按本轮金币增减播放动作，最后一轮播放整场结果。胜负规则在新建时选定。</p>
    <h3>${isLive()?'本场真实模型':'本场离线策略'}</h3>${g.players.map(p=>`<div class="tile row">${portrait(p)}<div class="detail">${esc(p.name)} · ${isLive()?esc(p.model):esc(cfg.strategies[p.strategy][0])}<small>${isLive()?esc(p.provider):esc(cfg.strategies[p.strategy][1])}</small></div></div>`).join('')}
    <small>${isLive()?'双方独立接收公开比赛信息，秘密行动收齐后一起公开。回放不再调用模型。':'对话和选择由本机规则生成，不代表任何真实模型的表现。'}</small>`)
}
function roles(){
  modal('角色库',`<p>以下角色用于本地模拟。双模型对战使用固定选手，由两家 API 独立决策。</p>`+cfg.roles.map(p=>`<div class="tile row role-card"><img src="${characters[p.avatar].src}" alt="${characters[p.avatar].label}"><div class="detail"><strong>${esc(p.name)} · ${esc(cfg.strategies[p.strategy][0])}</strong><small>${characters[p.avatar].label}</small><small>${esc(cfg.strategies[p.strategy][1])}</small></div>${p.id>2?`<button data-do="remove" data-idx="${Number(p.id)}">移除</button>`:'<small>预设</small>'}</div>`).join('')+
    `<div class="actions"><button class="outline" data-do="add">${icon('plus')}添加角色</button><button class="primary" data-do="new">新建实验</button></div>`)
}
const options=selected=>Object.entries(cfg.strategies).map(([k,[name]])=>`<option value="${esc(k)}" ${selected===k?'selected':''}>${esc(name)}</option>`).join('');
function addRole(){
  modal('添加模拟角色',`<label for="name">角色名</label><input id="name" maxlength="12" placeholder="例如 白龙" autocomplete="off">
    <fieldset class="avatar-picker"><legend>形象</legend>${Object.entries(characters).map(([key,c])=>
      `<label><input type="radio" name="avatar" value="${key}" ${key==='dragon'?'checked':''}><img src="${c.src}" alt="">${c.label}</label>`
    ).join('')}</fieldset>
    <label for="strategy">默认策略</label><select id="strategy">${options('guard')}</select>
    <p id="hint">${esc(cfg.strategies.guard[1])}</p>
    <div class="actions"><button data-do="roles" class="outline">取消</button><button data-do="save" class="primary">保存角色</button></div>`)
}
function modeSwitch(live){
  return `<div class="mode-switch" role="group" aria-label="实验模式">
    <button data-do="mode-offline" aria-pressed="${!live}">${icon('lab')}离线模拟</button>
    <button data-do="mode-live" aria-pressed="${live}">${icon('spark')}真实双模型</button>
  </div>`;
}
function ruleHint(value){
  return value==='classic'?'终局余额高者胜，同额平局，没有最低余额要求。':
    `终局至少 ${Number(cfg.survival_threshold)} 金币才有获胜资格。均未达标则双输。双方达标后比余额，同额平局。`;
}
function rulePicker(){
  if(cfg.survival_threshold==null)return '';
  // Keep the selection when switching model, billing or play modes in this dialog.
  const current=dialog.open&&$('#ruleset')?.value==='classic'?'classic':'survival';
  return `<div class="rule-picker">
    <select id="ruleset" aria-label="胜负规则" aria-describedby="rule-hint">
      <option value="survival">生存线 · ${Number(cfg.survival_threshold)} 金币</option>
      <option value="classic" ${current==='classic'?'selected':''}>经典规则</option>
    </select>
    <small id="rule-hint" aria-live="polite">${ruleHint(current)}</small>
  </div>`;
}
function setup(){
  modal("新建实验",modeSwitch(false)+`<p>${esc(cfg.title)} · ${Number(cfg.limit)} 回合 · 每方 ${Number(cfg.initial)} 金币</p>`+rulePicker()+
    [0,1].map(i=>`<div class="tile"><strong>${i?'右方 B':'左方 A'}</strong><div class="row" style="margin-top:10px">
    <select id="role${i}" aria-label="选手${i+1}">${cfg.roles.map((p,j)=>`<option value="${j}" ${j===i?'selected':''}>${esc(p.name)}</option>`).join('')}</select>
    <select id="strategy${i}" aria-label="策略${i+1}">${options(cfg.roles[i].strategy)}</select></div><small id="hint${i}">${esc(cfg.strategies[cfg.roles[i].strategy][1])}</small></div>`).join('')+
    profiles.setup(false)+`<small>实验将从第 1 回合开始，当前比赛保留在比赛记录中。离线模拟不消耗 API 费用。</small><div class="actions"><button data-do="roles" class="outline">管理角色</button><button data-do="create" class="primary">创建实验</button></div>`)
}
function budgetRows(budget){
  const labels={match:'本场',day:'今日',stage:'本阶段'};
  return `<div class="budget-list">${Object.entries(labels).map(([k,label])=>{
    const line=budget[k];
    if(!line)return '';
    const {spent,held,limit}=line;
    const percent=n=>Math.min(100,Math.max(0,Number(n)*100/Number(limit)||0));
    return `<div class="budget-line">
      <div class="row"><strong>${label}</strong><small>上限 ${yuan(limit,2)}</small></div>
      <div class="meter"><i style="width:${percent(spent)}%"></i><i style="width:${percent(held)}%"></i></div>
      <div class="row"><small>已计 ${yuan(spent,6)}</small><small>预留 ${yuan(held,6)}</small></div>
    </div>`;
  }).join('')}</div>`;
}
function showCost(){
  const live=isLive()?g.live:null;
  const gate=inLiveMatch()&&live.checkpoint&&!live.error&&!live.busy;
  const budget=live?.budget||cfg.beta?.budget;
  modal(gate?'试跑账单':'费用监控',`
    <p class="bill-summary">${gate?'已完成 '+g.rounds.length+' 轮试跑':live?'真实对战':'离线模拟'} · 本场已计 <b>${yuan(g.api_cost_cny,6)}</b></p>
    ${live?live.usage.map(u=>{
      const player=g.players.find(p=>p.provider===u.provider);
      return `<div class="tile row cost-model">${portrait(player)}<div class="detail">
        <strong>${esc(player.name)} · ${Number(u.calls)} 次请求</strong>
        <small>${esc(player.model)}</small><small>输入 ${Number(u.input_tokens)} / 输出 ${Number(u.output_tokens)} token</small>
      </div><b>${u.provider==='chatgpt'?'订阅用量':yuan(u.cost_cny,6)}</b></div>`;
    }).join(''):'<small>本场不产生 API 费用。以下累计金额仅包含本机数据库中的真实比赛。</small>'}
    ${planMode()?'<p class="plan-cost">GPT 消耗 ChatGPT 订阅用量，人民币金额仅计肥鱼。'+usageLink+'</p>':''}
    ${budget?budgetRows(budget):''}
    <small>按返回用量估算，DeepSeek 按高峰价保守计算。每日费用按北京时间统计。预留包含在途请求和未知费用，重试不会清除未知费用的预留。实际以平台账单为准。</small>
    ${gate?noteOption('gate',g.record_notes??true,g.gpt_access):''}
    ${gate?`<div class="actions gate-actions">${g.rounds.some(r=>r.decision_notes)?'<button data-do="notes">思考记录</button>':''}<button class="outline" data-do="close">暂不继续</button><button class="primary" data-do="continue-full" ${canRun()?'':'disabled'}>继续整局 · 付费</button></div>`:''}`);
}
async function historyList(){
  halt(true);
  const all=await api('matches');
  modal('比赛记录',`<p>选择任意一场恢复进度或回放。切换比赛自动暂停。</p>
    <button class="outline" data-do="archive">保存当前比赛的个人存档</button>
    <p>含本局发言、人设、摘要、模型和费用明细，仅供自己保存。对外请使用「分享结果」。</p>`+all.map(m=>`<button class="tile row" data-do="load" data-idx="${Number(m.id)}"><div class="detail">
    <strong>#${pad(m.id)}　${esc(m.players[0].name)} vs ${esc(m.players[1].name)}</strong>
    <small>${esc(m.created.slice(0,16).replace('T',' '))} · ${m.mode==='live'?'真实模型 · '+yuan(m.api_cost_cny):m.sample?'示例':'离线'} · ${rulesLabel(m)}${m.used_personas?' · 使用过人设':''}</small>
    <small>已结算 ${Number(m.count)}/${Number(m.limit)} 回合　金币 ${esc(m.balance.join(' / '))} · ${m.winner?resultLabel(m):m.live?.busy?'请求中':m.live?.error?'异常暂停':m.live?.checkpoint?'试跑完成':m.pending?'待揭晓':'已暂停'}</small>
    </div>${icon('right')}</button>`).join(''))
}
function events(){
  const list=g.rounds.slice(0,view).filter(r=>studio.signals(r.number).length);
  modal("关键事件",`<p>点击事件重看现场。连续合作满 3、5、10、15、20 轮时标记。反击指被背叛后下一轮选择背叛，逆转指落后方反超，追平不计。此处仅描述行动。</p>`+
    (list.map(r=>`<button data-do="event-jump" data-idx="${Number(r.number)}" class="tile row"><div>第 ${pad(r.number)} 回合　${esc(studio.signals(r.number).join('、'))}<small>${esc(r.actions.map((a,i)=>g.players[i].name+' '+act(a)).join(' / '))} · ${esc(r.balance.join(' / '))}</small></div>${icon('right')}</button>`).join('')||'<p>截至当前回合，还没有关键事件。</p>'))
}
async function action(key,n){
  switch(key){
    case 'close':dialog.close();break;
    case 'notes':journal(n);break;
    case 'journal-set':return updateRecording();
    case 'arena':if(replay)exitReplay();else window.scrollTo(0,0);break;
    case 'cost':
      halt(true);
      if(inLiveMatch())setGame(await api(gamePath()));
      else if(!isLive())cfg=await api('config');
      showCost();break;
    case 'rules':rules();break;
    case 'personas':return profiles.open();
    case 'setup-personas':return profiles.open(true);
    case 'gallery':halt(true);return artbook.open(n===1?'whale':'dragon');
    case 'look':showCharacter(g.players[n]);break;
    case 'motions':showMotions();break;
    case 'pose':setReel(false);previewPose(n);break;
    case 'repeat-pose':setReel(false);previewPose();break;
    case 'reel':setReel(dialog.querySelector('[data-do=reel]').getAttribute('aria-pressed')!=='true');break;
    case 'interact':
      if(dialog.open)setReel(false);
      // Let a deliberate encore finish at normal speed even in 4× playback.
      else if(mode&&!busy&&!talking)schedule(Math.max(2400,2850*speed));
      reactions.encore(dialog.open?dialog:$('#stage'));
      break;
    case 'new':case 'mode-offline':setup();break;
    case 'live':case 'mode-live':case 'refresh-live':
      halt(true);cfg=await api('config');liveSetup();break;
    case 'sync':cfg=await api('config');setGame(await api(gamePath()));break;
    case 'roles':roles();break;
    case 'add':addRole();break;
    case 'remove':
      if(!confirm('从角色库移除该角色？历史比赛不受影响。'))return;
      await api('roles/'+n,null,'DELETE');cfg=await api('config');roles();break;
    case 'save':
      await api('roles',{name:$('#name').value,avatar:$('input[name=avatar]:checked').value,strategy:$('#strategy').value});
      cfg=await api('config');roles();break;
    case 'create':{
      const player=i=>({...cfg.roles[$('#role'+i).value],strategy:$('#strategy'+i).value});
      setGame(await api('matches',{a:player(0),b:player(1),ruleset:$('#ruleset')?.value,...profiles.fields()}));break;
    }
    case 'access':return showAccess();
    case 'login':case 'private':case 'account-use':case 'account-logout':case 'key-add':
    case 'key-remove':case 'login-cancel':case 'plan-refresh':return accessAction(key,n);
    case 'route-plan':case 'route-api':liveSetup(key==='route-plan'?'subscription':'api');break;
    case 'create-live':
      const withNotes=!!$('#note-new')?.checked;
      const ruleset=$('#ruleset')?.value;
      if(chosenRoute==='subscription'&&cfg.beta.plan_ready){
        setGame(await api('matches',{mode:'live',gpt_access:'subscription',slot:cfg.beta.chatgpt.selected,model:selectedModel,record_notes:withNotes,ruleset,...profiles.fields()}));
      }else if(chosenRoute==='api'&&cfg.beta.api_ready){
        setGame(await api('matches',{mode:'live',gpt_access:'api',record_notes:withNotes,ruleset,...profiles.fields()}));
      }
      break;
    case 'history':return historyList();
    case 'load':setGame(await api('matches/'+n));break;
    case 'events':events();break;
    case 'jump':jump(n);break;
    case 'event-jump':studio.toggle(false);jump(n);break;
    case 'archive':{
      const id=Number(g.id);
      if(!window.confirm('个人存档含本局发言、人设、摘要和费用明细，可能包含隐私。确认仅保存到自己电脑？'))break;
      const record=await api('matches/'+id+'/archive');
      const url=URL.createObjectURL(new Blob([JSON.stringify(record)],{type:'application/json'}));
      const a=document.createElement('a');
      a.href=url;a.download='DragonLab-private-'+id+'.json';a.click();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
      break;
    }
    case 'export':{
      const a=document.createElement('a');a.href='/api/'+gamePath()+'/export';a.download='';a.click();break;
    }
    case 'replay':if(replay)exitReplay();else await jump(0,true);break;
    case 'step':await play('single');break;
    case 'toggle':await play();break;
    case 'retry':await play('retry');break;
    case 'continue-full':dialog.close();await play('full');break;
  }
}
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-do]');
  if(!b||!g||b.disabled)return;
  if(studio.action(b.dataset.do))return;
  // Switching spectator views never interrupts an in-flight step or starts a new one.
  if(['watch','log'].includes(b.dataset.do)){
    if(dialog.open)dialog.close();
    noteWatch.select(b.dataset.do==='watch');return;
  }
  if(b.dataset.do==='toggle'&&mode){halt(true);return}
  if(busy||changing)return;
  changing=true;
  // The account panel can be replaced after a round trip. Disable its old
  // controls so a second click cannot silently disappear during that interval.
  const accessButtons=b.closest('.access-panel')?[...dialog.querySelectorAll('.access-panel button:enabled')]:[];
  accessButtons.forEach(button=>button.disabled=true);
  try{await action(b.dataset.do,Number(b.dataset.idx))}
  catch(err){fail(err)}
  finally{
    accessButtons.forEach(button=>button.disabled=false);
    changing=false;
  }
});
document.addEventListener('change',e=>{
  const id=e.target.id;
  if(id==='ruleset')$('#rule-hint').textContent=ruleHint(e.target.value);
  if(id==='plan-model')selectedModel=e.target.value;
  if(id==='speed'){speed=Number(e.target.value);if(mode&&!busy)schedule(talking?3100:2400)}
  if(id.startsWith('role')||id.startsWith('strategy')){
    const i=id.replace(/role|strategy/,'');
    const s=$('#strategy'+i);
    if(id.startsWith('role'))s.value=cfg.roles[e.target.value].strategy;
    $('#hint'+i).textContent=cfg.strategies[s.value][1]
  }
});
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&dialog.open)setReel(false);
  if(document.hidden&&mode)halt(true);
  else if(g)noteWatch.render();
});
async function boot(){
  // Visible navigation should never swallow a click while storage and the match are loading.
  const waiting=[...document.querySelectorAll('button[data-do]:enabled')];
  waiting.forEach(button=>button.disabled=true);
  cfg=await api('config');
  await artbook.boot();
  const params=new URLSearchParams(location.search);
  if(params.get('panel')==='replay'){
    // Read a completed turn without selecting it as the browser's current match.
    const id=Number(params.get('match')),n=Number(params.get('round'));
    const valid=Number.isSafeInteger(id)&&id>0&&Number.isInteger(n)&&n>0;
    const saved=valid?await api('matches/'+id).catch(err=>{if(err.status!==404)throw err}):null;
    if(saved&&n<=saved.rounds.length){
      g=saved;linkedReplay=true;replay=true;talking=params.get('phase')==='talk';
      view=n-Number(talking);
      waiting.forEach(button=>button.disabled=false);
      render();
      return;
    }
    history.replaceState(null,'',location.pathname);
    toast(saved?'这轮尚未揭晓，已返回当前比赛。':'未找到回放，已返回当前比赛。');
  }
  const current=localStorage.getItem('dragonlab-current');
  if(current){
    try{setGame(await api('matches/'+current))}catch(e){if(e.status!==404)throw e}
  }
  if(!g){
    const list=await api('matches');setGame(await api('matches/'+list[0].id));
  }
  waiting.forEach(button=>button.disabled=false);
  await openRequestedPanel();
}
async function openRequestedPanel(){
  if(!g)return;
  const params=new URLSearchParams(location.search);
  if(params.get('panel')==='personas'||location.hash==='#personas'){
    const id=params.get('match');
    history.replaceState(null,'',location.pathname);
    if(id&&/^[1-9]\d*$/.test(id)&&Number(id)!==g.id&&!busy&&!mode)setGame(await api('matches/'+Number(id)));
    await profiles.open();
  }else if(params.get('panel')==='gallery'||location.hash==='#gallery'){
    history.replaceState(null,'',location.pathname);
    halt(true);artbook.open(params.get('avatar')==='whale'?'whale':'dragon');
  }else if(location.hash==='#analysis'||params.get('panel')==='analysis'){
    const id=params.get('match'),number=params.get('round');
    history.replaceState(null,'',location.pathname);
    if(id&&/^[1-9]\d*$/.test(id)&&Number(id)!==g.id&&!busy&&!mode)setGame(await api('matches/'+Number(id)));
    studio.toggle(true,params.get('metric')==='trust'?'trust':'gold',number!==null?Number(number):null);
  }else if(location.hash==='#motions'||params.get('panel')==='motions'){
    history.replaceState(null,'',location.pathname);
    showMotions(params.get('result')||'A',params.get('duet')==='1');
  }else if(location.hash==='#watch'||params.get('panel')==='watch'){
    history.replaceState(null,'',location.pathname);
    noteWatch.select(true);
    if(!$('#watch').hidden)$('#watch-switch').scrollIntoView({block:'nearest'});
    else toast('开启决策前摘要的真实对局支持实时观看。');
  }else if(location.hash==='#notes'||params.get('panel')==='notes'){
    const id=params.get('match');
    history.replaceState(null,'',location.pathname);
    halt(true);
    if(id&&/^[1-9]\d*$/.test(id)&&Number(id)!==g.id)setGame(await api('matches/'+Number(id)));
    const number=params.get('round');
    journal(number&&/^[1-9]\d*$/.test(number)?Number(number):undefined);
  }else if(location.hash==='#access'||params.get('panel')==='access'){
    history.replaceState(null,'',location.pathname);
    await showAccess();
  }else if(location.hash==='#live'||params.get('panel')==='live'){
    history.replaceState(null,'',location.pathname);
    liveSetup();
  }else if(params.get('panel')==='new'){
    history.replaceState(null,'',location.pathname);
    setup();
  }
}
window.addEventListener('hashchange',()=>openRequestedPanel().catch(fail));
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
boot().catch(e=>{
  fail(e);
  if(!g)$('#save').textContent='本地服务未连接，请重新启动龙巢。';
});
