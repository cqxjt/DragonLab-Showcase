"use strict";

// Templates are private to this installation. Selection is per match and defaults to off.
const profiles=(()=>{
  const phases=['talk','note','act'], phaseName={talk:'公开发言',note:'决策前摘要',act:'秘密行动'};
  const features=[
    ['cooperation','合作意愿','sides','独立','协作'],
    ['risk','风险偏好','spark','稳健','冒险'],
    ['forgiveness','宽容程度','heart','记仇','宽容']
  ];
  let draft=null,saved=null,current=null;
  const names={dragon:'白龙娘',whale:'肥鱼'};
  const team=i=>i?'B':'A';
  const clone=x=>structuredClone(x);
  function active(number,phase){
    return g.persona_log?.findLast(e=>e.round<number?e.scope==='match':e.round===number&&phases.indexOf(e.phase)<=phases.indexOf(phase));
  }
  function point(){
    if(replay&&!view&&!talking)return {number:1,phase:'talk'};
    if(replay||g.winner)return {number:view+Number(talking),phase:talking?'talk':'act'};
    return {number:g.rounds.length+1,phase:g.live?.next_phase||(g.pending?'act':'talk')};
  }
  function selectedCard(i){
    const {number,phase}=point();
    return active(number,phase)?.cards[i]||null;
  }
  function matchLabel(){
    if(!cfg.persona_presets)return '';
    const {number,phase}=point(), pair=active(number,phase)?.cards||[];
    const label=pair.every(Boolean)&&pair.length?'双人设':pair.some(Boolean)?(pair[0]?'A':'B')+' 方人设':isLive()?'纯模型':'原始策略';
    return `<button class="card-tag ${pair.some(Boolean)?'enabled':''}" data-do="personas" title="查看本场人设">${icon('card')}${label}</button>`;
  }
  function summary(round,i){
    const pairs=phases.filter(x=>x!=='note'||round.decision_notes&&isLive())
      .map(p=>[phaseName[p],active(round.number,p)?.cards[i]?.title]);
    if(!pairs.some(([,c])=>c))return '';
    const text=pairs.every(p=>p[1]===pairs[0][1])?'人设 · '+pairs[0][1]:
      pairs.map(([p,c])=>p+' '+(c||'未启用')).join(' / ');
    return `<small class="card-trace">${esc(text)}</small>`;
  }
  function setup(liveMode){
    if(!cfg.persona_presets)return '';
    if(!dialog.open||!$('#persona-setup'))draft=null;
    const select=draft?.cards;
    const caption=select?.some(Boolean)?select.map((p,i)=>team(i)+' · '+(p?.title||'未启用')).join('　')+(draft.scope==='round'?'（仅首轮）':''):
        liveMode?'纯模型对决 · 无设定':'原始策略 · 无设定';
    return `<div id="persona-setup" class="${select?.some(Boolean)?'chosen':''}">
       ${icon('card')}<span>${esc(caption)}</span><button data-do="setup-personas">人设卡 ${icon('right')}</button></div>`;
  }
  function fields(){
    return draft?.cards.some(Boolean)?{personas:draft.cards,persona_scope:draft.scope}:{};
  }
  function modeButtons(s){
    const pure=s.live?'纯模型对决':'原始策略';
    return `<div class="personality-mode" role="group" aria-label="人设模式">
      <button data-card="pure">${icon('lab')}${pure}</button>
      <button data-card="on">${icon('card')}${s.live?'人设对决':'人设模拟'}</button></div>`;
  }
  function avatarLabel(p){
    return ['GPT','DeepSeek'].includes(p.name)?names[p.avatar]:p.name;
  }
  function headerArt(p){
    const look=artbook.get(p.avatar);
    return `<img class="card-illustration ${esc(look.style)} ${p.avatar==='whale'?'toward-right':'toward-left'}"
       src="${esc(artbook.hero(look))}" alt="${esc(avatarLabel(p))}">`;
  }
  function card(p,i){
    const item=current.cards[i], presets=cfg.persona_presets;
    const heading=avatarLabel(p),id='person-'+i;
    return `<section class="persona-card side-${i}" data-seat="${i}" aria-label="${esc(heading)}人设卡">
      <div class="persona-hero">
        <div class="card-orbit" aria-hidden="true"></div><div class="hero-art">${headerArt(p)}</div>
        <div class="persona-info">
          <small><b>${team(i)}</b> ${esc(p.name)}${current.live?'':' · 模拟'}</small>
          <h3>${esc(heading)}</h3>
          <button class="illustration-link" data-card="look" data-i="${i}">${icon('gallery')}换立绘</button>
        </div>
        <button class="persona-switch" data-card="enable" data-i="${i}" role="switch" aria-label="启用${esc(heading)}的人设"><span></span><i></i></button>
      </div>
      <div class="card-edit">
        <div class="preset-options" role="group" aria-label="套用${esc(heading)}的性格">
          ${presets.map((c,k)=>`<button data-card="preset" data-i="${i}" data-preset="${k}">${icon(['shield','spark','sword','heart'][k])}${esc(c.title)}</button>`).join('')}
        </div>
        <div class="identity-row">
          <label for="${id}-title">称号</label><input name="title" id="${id}-title" maxlength="12" autocomplete="off" value="${esc(item.title)}">
          <button class="revert" data-card="revert" data-i="${i}" title="载入这位角色的常用卡">${icon('history')}载入常用</button>
        </div>
        <div class="card-bio">
          <label for="${id}-bio">性格与行事风格</label><small><span class="bio-count"></span> / 120</small>
          <textarea rows="3" maxlength="120" id="${id}-bio" name="bio" spellcheck="false" placeholder="写下说话方式、目标，以及遭遇背叛时的反应…">${esc(item.bio)}</textarea>
        </div>
        <div class="trait-list">
          ${features.map(([key,name,iconName,low,high])=>`<label class="trait">
            <span>${icon(iconName)}${name}</span>
            <input type="range" min="0" max="100" name="${key}" value="${item[key]}" title="${low} → ${high}" aria-label="${esc(heading)}的${name}">
            <output></output>
          </label>`).join('')}
        </div>
      </div>
    </section>`;
  }
  function draw(){
    const s=current,d=s.el;
    d.innerHTML=`<div class="editor-title">
      <div><h2 id="profile-title">${icon('card')} 人设卡</h2><small>${esc(s.context)}</small></div>
      ${modeButtons(s)}
      <button class="editor-close" data-card="close" aria-label="关闭人设卡">${icon("close")}</button>
    </div>
    <div class="editor-content">
      <div class="editor-info" role="status"></div>
      <div class="card-tabs" role="group" aria-label="切换角色">${s.players.map((p,i)=>`<button data-card="tab" data-i="${i}">${portrait(p)}${esc(avatarLabel(p))}<i></i></button>`).join('')}</div>
      <div class="card-pair">${s.players.map(card).join('')}</div>
      <div class="editor-privacy">${icon("lock")}<span>${s.live?'仅向对应模型发送启用的卡，计入输入用量。':'离线版用三项数值模拟选择，文字设定仅真实模型读取。'}启用的设定会随对局导出，请勿填写密钥或隐私。</span></div>
    </div>
    <div class="editor-bottom"><div class="editor-note" id="card-feedback" role="status"></div>
      <div class="editor-actions">
        <div class="card-term" role="group" aria-label="生效范围">
          <button data-card="round">${s.setup?'仅首轮':'仅本轮'}</button><button data-card="match">${s.setup?'整场实验':'本场余下轮次'}</button>
        </div>
        <button data-card="save" class="outline">${icon('db')}保存常用</button>
        <button data-card="apply" class="primary">${icon('check')}<span></span></button>
      </div>
    </div>`;
    update();
  }
  function update(){
    const s=current,d=s.el,enabled=s.on.some(Boolean);
    d.querySelector('[data-card=pure]').setAttribute("aria-pressed",!enabled);
    d.querySelector('[data-card=on]').setAttribute("aria-pressed",enabled);
    for(let i=0;i<2;i++){
      const box=d.querySelector('[data-seat="'+i+'"]'),sw=box.querySelector('.persona-switch');
      const tab=d.querySelector('[data-card=tab][data-i="'+i+'"]');
      tab.setAttribute('aria-pressed',i===s.tab);tab.classList.toggle('card-on',s.on[i]);
      box.classList.toggle('card-on',s.on[i]);box.classList.toggle('selected',i===s.tab);
      sw.setAttribute('aria-checked',s.on[i]);
      sw.querySelector('span').textContent=s.on[i]?'已启用':'未启用';
      const value=s.cards[i];
      box.querySelector('.bio-count').textContent=Array.from(value.bio).length;
      box.querySelectorAll('[data-preset]').forEach(e=>{
        const preset=cfg.persona_presets[e.dataset.preset];
        e.setAttribute('aria-pressed',Object.keys(preset).every(k=>value[k]===preset[k]));
      });
      for(const [key,, ,low,high] of features){
        const input=box.querySelector('[name='+key+']'),num=value[key];
        const label=num<40?low:num>60?high:'均衡';
        input.style.setProperty('--progress',num+'%');
        input.setAttribute('aria-valuetext',num+'，'+label);
        input.nextElementSibling.innerHTML=`<em>${label}</em><b>${num}</b>`;
      }
    }
    d.querySelectorAll('.card-term button').forEach(b=>b.setAttribute('aria-pressed',s.scope===b.dataset.card));
    d.querySelector('.card-term').hidden=s.locked;
    const apply=d.querySelector('[data-card=apply]');
    apply.querySelector('span').textContent=s.setup?'确认选择':s.locked?'用于新实验':enabled?'应用到本场':(s.live?'使用纯模型':'使用原始策略');
    const detail=enabled?s.players.filter((p,i)=>s.on[i]).map(p=>avatarLabel(p)).join('、')+'已选人设。'+
         (s.live?'性格影响谈判与选择，行动由模型决定。':'已启用的一方按卡片数值模拟。'):
       s.live?(!s.setup&&g.persona_log?.length?'后续不附加人设，已发生的对话和行动仍会保留。':'不附加人设。双方按相同比赛规则独立决策。'):
         '不附加人设。双方使用选定的离线策略。';
    d.querySelector('.editor-info').textContent=(s.locked?'原对局只读。':'')+detail+
       (s.scope==='round'&&!s.locked&&(enabled||!s.setup)?' 下一轮恢复原设置。':'');
  }
  function refreshArt(){
    if(!current)return;
    current.el.querySelectorAll('.hero-art').forEach((h,i)=>h.innerHTML=headerArt(current.players[i]));
    current.el.querySelectorAll('.card-tabs .portrait').forEach((h,i)=>h.outerHTML=portrait(current.players[i]));
  }
  function feedback(msg,error=false){
    const feedback=$('#card-feedback');feedback.textContent=msg;
    feedback.classList.toggle('invalid',error);
  }
  function assign(i,next){
    current.cards[i]=clone(next);
    const box=current.el.querySelector('[data-seat="'+i+'"]');
    for(const [k,v] of Object.entries(next))box.querySelector('[name='+k+']').value=v;
    current.on[i]=true;
  }
  function selection(s){
    return {scope:s.scope,cards:s.cards.map((card,i)=>s.on[i]?clone(card):null)};
  }
  function close(s){
    if(current===s)current=null;
    s.el.close();
  }
  async function commit(s,save){
    const cards=save?s.cards:selection(s).cards;
    const invalid=cards.findIndex(c=>c&&(!c.title.trim()||/sk-[\w-]{12,}|bearer\s+\S{8,}|eyJ[\w-]{8,}\.[\w-]+\.[\w-]+/i.test(c.title+' '+c.bio)));
    if(invalid!==-1){
      s.tab=invalid;update();
      const bad=s.el.querySelector('[data-seat="'+invalid+'"]');
      feedback('请填写称号，且不要在设定里写入密钥。',true);
      bad.querySelector(s.cards[invalid].title.trim()?'textarea':'[name=title]').focus();
      return;
    }
    s.pending=true;
    s.el.setAttribute('aria-busy','true');
    const controls=[...s.el.querySelectorAll('input,button,textarea')];
    controls.forEach(c=>c.disabled=true);
    try{
      if(save){
        saved=await api('personas',{revision:saved.revision,cards});
        feedback('两张常用卡已保存到本机。新实验默认不启用。');
      }else if(s.setup||s.locked){
        if(s.locked)await action(s.live?'live':'new');
        draft={cards,scope:s.locked?'match':s.scope};
        $('#persona-setup').outerHTML=setup(s.live);
        close(s);
      }else{
        const game=await api(gamePath()+'/personas',{revision:s.revision,cards,scope:s.scope});
        close(s);setGame(game);
        toast(s.context+' · 已应用。比赛保持暂停。');
      }
    }catch(err){
      feedback(err instanceof TypeError?'无法连接本地服务，请稍后再试。':err.message,true);
    }finally{
      s.pending=false;
      s.el.removeAttribute('aria-busy');
      controls.forEach(c=>c.disabled=false);
    }
  }
  function onClick(e){
    const button=e.target.closest('[data-card]'),s=current;
    if(!button||s.pending)return;
    const i=Number(button.dataset.i);
    feedback('');
    switch(button.dataset.card){
      case 'close':close(s);return;
      case 'tab':s.tab=i;break;
      case 'pure':s.on=[false,false];break;
      case 'on':s.on=[true,true];break;
      case 'enable':s.on[i]=!s.on[i];break;
      case 'preset':assign(i,cfg.persona_presets[button.dataset.preset]);break;
      case 'revert':assign(i,saved.cards[i]);break;
      case 'round':case 'match':s.scope=button.dataset.card;break;
      case 'look':artbook.open(s.players[i].avatar);return;
      case 'save':case 'apply':return commit(s,button.dataset.card==='save');
    }
    update();
  }
  async function open(fromSetup=false){
    if(current||!cfg.persona_presets)return;
    halt(true);
    saved=await api('personas');
    const live=fromSetup?!$('#role0'):isLive();
    const players=fromSetup?(live?cfg.beta.providers:[0,1].map(i=>cfg.roles[$('#role'+i).value])):g.players;
    const {number,phase}=point();
    const existing=fromSetup?draft:active(number,phase);
    const locked=!fromSetup&&!!(replay||g.winner||g.live?.error||g.live?.busy);
    const context=fromSetup?'新实验 · 从第 1 轮开始':
      locked?'实验 '+pad(g.id)+' · 当前对局只读':'第 '+number+' 轮 · 从'+phaseName[phase]+'生效';
    const el=document.createElement('dialog');
    el.id='profiles';el.setAttribute('aria-labelledby','profile-title');
    const s=current={el,live,players,setup:fromSetup,locked,context,tab:0,revision:g.revision,
      scope:existing?.scope||'match',on:[0,1].map(i=>!!existing?.cards[i]),
      cards:saved.cards.map((c,i)=>clone(existing?.cards[i]||c))};
    el.addEventListener('input',e=>{
      const seat=e.target.closest('[data-seat]');
      if(!seat||s.pending)return;
      const i=Number(seat.dataset.seat);
      s.cards[i][e.target.name]=e.target.type==='range'?e.target.valueAsNumber:e.target.value;
      s.on[i]=true;feedback('');update();
    });
    el.addEventListener('click',onClick);
    el.addEventListener('cancel',e=>{if(s.pending)e.preventDefault()});
    el.addEventListener('close',()=>{if(current===s)current=null;el.remove()},{once:true});
    document.body.append(el);
    draw();el.showModal();
  }
  return {open,setup,fields,summary,matchLabel,selectedCard,refreshArt};
})();
