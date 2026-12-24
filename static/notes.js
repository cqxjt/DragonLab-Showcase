"use strict";
// The archive shows settled rounds. noteWatch renders the local spectator's live briefs.
let newMatchNotes=true;
function noteOption(kind,checked,route){
  if(!cfg.beta.note_round_cny)return '';
  const amount=Number(cfg.beta.note_round_cny[route]);
  const extra=route==='subscription'?'另用 1 次 GPT 订阅，肥鱼':'两家 API';
  const from=kind==='gate'?`从第 ${g.rounds.length+1} 轮起`:'';
  return `<label class="note-choice" for="note-${kind}">
    <input type="checkbox" id="note-${kind}" ${checked?'checked':''}>
    <span><strong>${from}记录决策前摘要 · 可实时观看</strong><small>每轮多 2 次请求，${extra}额外预留约 ${yuan(amount,4)}。</small></span>
  </label>`;
}

function noteCard(round,i){
  const player=g.players[i], note=round.decision_notes?.[i];
  const before=round.number===1?g.initial:g.rounds[round.number-2].balance;
  const lead=before[i]-before[1-i];
  const standing=lead===0?'持平':`${lead>0?'领先':'落后'} ${Math.abs(lead)}`;
  const time=note?.recorded_at;
  const rule=note?.source==='rule';
  const persona=profiles.summary(round,i);
  const who=rule?(persona?'离线人设模拟':`离线规则 · ${esc(cfg.strategies[player.strategy]?.[0])}`):
    note?esc(note.model||player.model):'';
  const row=(label,body)=>`<div class="note-field"><dt>${label}</dt><dd>${esc(body)}</dd></div>`;
  return `<section class="note-card ${i?'side-b':'side-a'}">
    <header class="note-head">${portrait(player)}<div><strong>${esc(player.name)}</strong>
      ${who?`<small>${who}</small>`:''}${persona}</div></header>
    <div class="note-standing">裁判记录 · 轮前我方 ${Number(before[i])}，对手 ${Number(before[1-i])} <b>${standing}</b></div>
    <div class="note-speech"><small>公开发言</small><p>${esc(round.messages[i])}</p></div>
    ${note?`<dl>
      ${row('局势观察',note.observation)}
      ${row(rule?'收益风险':'主要风险',note.risk)}
      ${row(rule?'策略规则':'优先目标',note.priority)}
    </dl>`:''}
    ${time?`<small class="note-at" title="${esc(time)}">已记录 · ${esc(time.slice(11,19))} 北京时间</small>`:''}
    <div class="note-result"><span>实际行动</span>
      <strong class="${round.actions[i]==='C'?'positive':'negative'}">${act(round.actions[i])}</strong>
      <span>${money(round.delta[i])} ${coin} ${Number(round.balance[i])}</span></div>
  </section>`;
}

function journal(requested){
  const latest=view+Number(talking);
  const index=Number.isInteger(requested)&&requested>=1?Math.min(latest,requested):latest;
  const round=index>0&&index<=view?g.rounds[index-1]:null;
  const pending=index>view;
  const real=isLive();
  const withNotes=!!round?.decision_notes;
  const previous=g.rounds.slice(0,Math.min(index-1,view)).findLast(r=>r.decision_notes);
  const recentLink=!withNotes&&previous?
    `<button class="open-recent" data-do="notes" data-idx="${Number(previous.number)}">${icon('book')}查看第 ${Number(previous.number)} 轮记录 ${icon('right')}</button>`:'';
  const settings=inLiveMatch()&&!g.winner&&!g.pending&&!g.live.busy&&!g.live.error&&cfg.beta.note_round_cny;
  const noteType=real?'这里保存已揭晓回合的决策前摘要。摘要由模型单独填写，不含内部推理。':
    '离线模拟仅展示程序在行动前检查的局势和策略规则，没有调用模型。';
  const blank=pending?
    (replay?'回放到双方揭晓后，才可查看当轮记录。':
     !real?'本轮尚未揭晓，结算后可查看离线规则。':
     !g.record_notes?'本轮未开启决策前摘要。':
     '在「实时思考」中可查看本轮已提交的摘要。双方行动揭晓后，本轮记录会保存在这里。'):
    '本局尚无已揭晓的回合。';
  const amount=Number(cfg.beta.note_round_cny?.[g.gpt_access]);
  const toggle=`<div class="journal-setting">
    <div><strong>第 ${g.rounds.length+1} 轮起 · ${g.record_notes?'已开启':'未开启'}记录</strong>
    <small>开启后每轮多 2 次请求，API 额外预留约 ${yuan(amount,4)}。更改设置不会开始对战。</small></div>
    <button class="outline" data-do="journal-set">${g.record_notes?'关闭记录':'开启记录'}</button></div>`;
  modal(real?'思考记录':'思考记录 · 离线模拟',`
    <div class="note-log">
      ${inLiveMatch()&&g.record_notes&&!g.winner&&cfg.beta.watch_notes?`<button class="watch-return" data-do="watch">${icon('spark')}返回实时思考 ${icon('right')}</button>`:''}
      ${latest?`<div class="note-pager">
        <button data-do="notes" data-idx="${index-1}" ${index<=1?'disabled':''}>‹ 上一轮</button>
        <select id="journal-round" aria-label="选择思考记录回合">
          ${Array.from({length:latest},(_,k)=>`<option value="${k+1}" ${index===k+1?'selected':''}>第 ${pad(k+1)} 回合${k>=view?' · 待揭晓':''}</option>`).join('')}
        </select>
        <button data-do="notes" data-idx="${index+1}" ${index>=latest?'disabled':''}>下一轮 ›</button>
      </div>`:''}
      ${round&&!withNotes?'<div class="setup-note">这轮没有事前摘要，只展示当时保存的发言和行动。不会根据结果补写。</div>':''}
      ${round?`<div class="note-grid">${noteCard(round,0)}${noteCard(round,1)}</div>`:
        `<div class="note-locked">${icon('lock')}<span>${blank}</span></div>`}
      ${recentLink}
      <small class="note-explain">${noteType} 查看记录不再调用模型。</small>
      ${settings?toggle:''}
      <div class="actions">
        <button class="outline" data-do="export">${icon('export')}导出 JSON</button>
        ${inLiveMatch()&&g.live.checkpoint?'<button class="primary" data-do="cost">查看试跑账单</button>':'<button class="primary" data-do="close">返回实验台</button>'}
      </div>
    </div>`);
}

async function updateRecording(){
  const current=Number($('#journal-round')?.value);
  const result=await api(gamePath()+'/recording',{revision:g.revision,enabled:!g.record_notes});
  setGame(result);
  journal(current);
}

document.addEventListener('change',e=>{
  if(e.target.id==='journal-round')journal(Number(e.target.value));
  if(e.target.id==='note-new'){
    newMatchNotes=e.target.checked;
    updateTrialQuote();
  }
});
document.addEventListener('keydown',e=>{
  if(!dialog.open||!$('.note-log')||e.target.tagName==='SELECT')return;
  if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
  const next=Number($('#journal-round')?.value)+(e.key==='ArrowLeft'?-1:1);
  if(next>=1&&next<=view+Number(talking)){e.preventDefault();journal(next)}
});

// Spectator-only view. The model request loop is owned by tick(), never by this panel.
const noteWatch=(()=>{
  let selected=true, roundKey='', briefs=[null,null], controller, failed=false, requestKey='';
  function stop(){
    controller?.abort();controller=null;requestKey='';
  }
  function reset(){
    stop();selected=true;roundKey='';briefs=[null,null];failed=false;
  }
  function select(on){
    selected=on;
    if(on&&failed){stop();failed=false}
    render();
    if(!on)$('#log').scrollTop=$('#log').scrollHeight;
  }
  function card(player,i,number,round,running){
    const before=number===1?g.initial:g.rounds[number-2].balance;
    const diff=before[i]-before[1-i];
    const standing=diff?`${diff>0?'领先':'落后'} ${Math.abs(diff)}`:'持平';
    const speech=(round?.messages||g.pending)?.[i];
    const brief=round?round.decision_notes?.[i]:briefs[i];
    const pending=!round&&!brief;
    const paused=g.live.error&&!running;
    const status=round?act(round.actions[i]):brief?'已提交':paused?'已暂停':
      !running?(speech?'待提交':'待开始'):speech?'撰写中':'发言中';
    const field=(label,value)=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`;
    const waiting=round?'本轮未记录摘要。':failed?'摘要连接中断，点击上方「实时思考」重新连接。':
      paused?'本轮暂停，尚未收到这份摘要。':
      !speech?(running?'正在等待双方公开发言…':'双方发言后，摘要会在这里实时显示。'):
      running?'等待模型提交决策前摘要…':'继续比赛后将请求摘要。';
    return `<section class="watch-card ${i?'side-b':'side-a'}" data-side="${'AB'[i]}">
      <div class="watch-person">${portrait(player,running?'think':'face')}
        <div><strong>${esc(player.name)}</strong><small>轮前 ${Number(before[i])} · ${standing}</small></div>
        <span class="watch-state ${running&&pending?'writing':''}">${status}${round?' '+money(round.delta[i]):''}</span>
      </div>
      ${speech?`<dl class="watch-speech"><div><dt>发言</dt><dd>${esc(speech)} ${studio.badge(number,i,!!round)}</dd></div></dl>`:''}
      ${brief?`<dl class="watch-brief">${field('观察',brief.observation)}${field('风险',brief.risk)}${field('目标',brief.priority)}</dl>`:
        `<p class="watch-wait">${waiting}</p>`}
    </section>`;
  }
  function paint(){
    const panel=$('#watch');
    if(panel.hidden)return;
    const running=busy||g.live.busy;
    const round=(!running&&!g.pending&&!g.live.error)?g.rounds.at(-1):null;
    const number=round?.number||g.rounds.length+1;
    const count=briefs.filter(Boolean).length;
    const stage=round?'行动已揭晓':g.live.error&&!running?'异常暂停':failed?'连接中断':
      !g.pending?(running?'公开发言':'等待开始'):count===2?'等待行动揭晓':`决策摘要 · ${count}/2`;
    const subtitle=round?'本轮已结算，下一轮开始时自动更新。':
      '摘要提交后立即对你显示，双方行动同时揭晓。';
    const html=`<div class="watch-head" role="status"><strong>第 ${pad(number)} 回合</strong><span>${stage}</span></div>
      ${g.players.map((p,i)=>card(p,i,number,round,running)).join('')}
      <small class="watch-caption">${subtitle}</small>`;
    if(panel.dataset.round!==String(number))panel.scrollTop=0;
    panel.dataset.round=String(number);
    panel.innerHTML=html;
  }
  async function receive(number,follow,signal){
    // Wait for the *next* committed brief. A slow model does not delay its peer.
    try{
      do{
        const seen=follow?briefs.filter(Boolean).length:-1;
        const result=await fetch(`/api/${gamePath()}/watch?round_no=${number}&seen=${seen}`,{
          signal,cache:'no-store',headers:{'X-DragonLab-Request':cfg.ui_token}
        });
        if(!result.ok)throw new Error();
        const update=await result.json();
        if(signal.aborted||update.round!==number||update.closed)return;
        briefs=update.notes;
        paint();
      }while(follow&&!signal.aborted&&!briefs.every(Boolean));
    }catch{
      if(!signal.aborted){failed=true;paint()}
    }
  }
  function render(){
    const available=!!(cfg.beta.watch_notes&&inLiveMatch()&&g.record_notes&&!g.winner);
    const show=available&&selected;
    const group=$('#watch-switch'), panel=$('#watch');
    group.hidden=!available;$('#log-title').hidden=available;
    $('.asidehead').classList.toggle('has-watch',available);
    $('.journal-entry span').textContent=available?'历史摘要':'思考记录';
    group.querySelector('[data-do=watch]').setAttribute('aria-pressed',String(show));
    group.querySelector('[data-do=log]').setAttribute('aria-pressed',String(!show));
    group.classList.toggle('running',available&&(busy||g.live.busy));
    panel.hidden=!show;$('#log').hidden=show;
    const key=available&&g.pending?`${g.id}/${g.rounds.length+1}`:'';
    if(key!==roundKey){stop();roundKey=key;briefs=[null,null];failed=false}
    if(!show||document.hidden){stop();panel.replaceChildren();return}
    const follow=g.live.next_phase==='note'&&(busy||g.live.busy);
    const read=key&&!briefs.every(Boolean)&&(follow||g.live.next_phase==='act'||g.live.error);
    const desired=read?`${key}/${g.revision}/${follow}`:'';
    if(desired!==requestKey){
      stop();failed=false;
      if(desired){
        requestKey=desired;
        controller=new AbortController();
        receive(g.rounds.length+1,follow,controller.signal);
      }
    }
    paint();
  }
  return {render,reset,select};
})();
