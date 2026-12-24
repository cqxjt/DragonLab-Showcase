"use strict";
// The only data submitted from the UI are service names, account slots and model choices.
// Secret entry belongs to the native Windows dialog and the system browser's OAuth flow.
const usageLink='<a href="https://chatgpt.com/settings/usage" target="_blank" rel="noopener noreferrer">管理用量 ↗</a>';
const planMode=()=>g?.gpt_access==='subscription';
const canRun=()=>planMode()?cfg.beta.plan_ready:cfg.beta.api_ready;
let selectedModel='', chosenRoute='subscription';
const privateRetry=new URLSearchParams(location.search).get('private')==='1';

function modelChoice(){
  const auth=cfg.beta.chatgpt, list=auth.models;
  if(!list.length)return '';
  if(!list.some(m=>m.slug===selectedModel)){
    selectedModel=(list.find(m=>m.slug==='gpt-6-luna')||list.find(m=>m.slug==='gpt-5.4-mini')||list.find(m=>m.slug.includes('mini'))||list[0]).slug;
  }
  return `<select id="plan-model" aria-label="订阅模型">${list.map(m=>
    `<option value="${esc(m.slug)}" ${m.slug===selectedModel?'selected':''}>${esc(m.name)}</option>`
  ).join('')}</select>`;
}

function apiRow(p){
  const ds=p.provider==='deepseek';
  const source={windows:'Windows 加密保存',session:'仅本次运行',environment:'启动环境变量'};
  const label=ds?'DeepSeek':'OpenAI';
  const link=ds?'https://platform.deepseek.com/api_keys':'https://platform.openai.com/api-keys';
  return `<div class="api-row">
    ${ds?portrait(p):icon('lock')}
    <div class="detail"><strong>${ds?'肥鱼 · DeepSeek':'OpenAI API'}</strong>
      <small class="${p.configured?'positive':''}">${p.configured?source[p.source]:'未配置'} · <a href="${link}" target="_blank" rel="noreferrer noopener">申请密钥 ↗</a></small>
    </div><div class="key-actions">
      ${p.source?`<button class="forget" data-do="key-remove" data-idx="${ds?1:0}">移除</button>`:''}
      <button class="outline" data-do="key-add" data-idx="${ds?1:0}">${p.configured?'更换':'添加密钥'}</button>
    </div></div>`;
}

async function showAccess(note='', optional=false){
  halt(true);
  cfg=await api('config');
  const beta=cfg.beta, a=beta.chatgpt, active=a.accounts.find(p=>p.slot===a.selected);
  const main=a.authorized?'使用 ChatGPT 订阅':active?'尚未授权使用订阅':'使用你的 Pro 订阅';
  const info=note|| (a.locked?'无法读取加密配置。请使用保存时的 Windows 账号。':
    a.welcome?'已连接。GPT 将消耗你的 ChatGPT 订阅额度，可在「管理用量」中为龙巢设限。':
    privateRetry&&!active?'请从这里重新登录。旧登录链接将失效，请勿返回旧页面输入验证码。':
    a.waiting?'尚未收到 OpenAI 回调。若上次登录失效，请重新发起。':a.notice);
  const saved=a.accounts.filter(p=>p.slot!==a.selected);
  const latest=saved.at(-1);
  modal('添加 API 与订阅',`
    <div class="access-panel">
      ${info?`<div role="status" class="setup-note">${esc(info)}${a.waiting?' <button data-do="login-cancel">取消登录</button>':''}</div>`:''}
      <div class="plan-card">
        <div class="api-row">
          ${portrait(beta.providers[0])}
          <div class="detail"><strong>白龙娘 · ChatGPT</strong>
            <small class="${a.authorized?'positive':''}">${main}${active?' · 账号 '+Number(active.slot):''}</small>
          </div>
          ${a.authorized?usageLink:'<span class="chip">首选</span>'}
        </div>
        ${a.authorized?`<div class="model-pick">${modelChoice()||'<small>模型列表暂不可用</small>'}
          <button data-do="plan-refresh" class="outline">刷新模型</button></div>`:
          `<button class="chat-login" data-do="login" data-idx="${Number(active?.slot||latest?.slot||0)}" ${a.locked?'disabled':''}>Continue with ChatGPT</button>`}
        <small>${a.authorized?'订阅用量与 API 费用分开记录。额度不足时暂停。':
          '在 OpenAI 页面授权使用订阅，无需 API Key。'}</small>
        ${!a.authorized&&!privateRetry?'<button class="retry-private" data-do="private">登录失效？在隐私窗口重试 ↗</button>':''}
        ${a.accounts.length?`<div class="account-tools">
          ${saved.map(p=>`<button data-do="${p.signed?'account-use':'login'}" data-idx="${Number(p.slot)}">${p.signed?'切换到':'登录'}账号 ${Number(p.slot)}</button>`).join('')}
          <button data-do="login" data-idx="0">添加账号</button>
          ${active?`<button data-do="login" data-idx="${Number(active.slot)}">重新授权</button>
          <button data-do="account-logout" data-idx="${Number(active.slot)}">退出登录</button>`:''}
        </div>`:''}
      </div>
      <div class="fish-card">${apiRow(beta.providers[1])}</div>
      <details ${optional?'open':''}><summary>可选 · OpenAI API 单独计费</summary>
        ${apiRow(beta.providers[0])}
        <small>只有新建对战时手动选择 API 才会使用这把密钥。</small>
      </details>
      <div class="safety-line">${icon('lock')}<small>API 密钥只在 Windows 窗口输入。默认关服清除，也可在本机加密保存。</small></div>
      <div class="actions"><button class="outline" data-do="access">刷新状态</button>
        <button class="primary" data-do="live">双模型对战 ${icon('right')}</button>
      </div>
    </div>`);
  if(a.welcome&&!note)await api('access/welcome',{});
}

async function accessAction(key,n){
  // The launcher may have been restarted since this tab was opened. Never resubmit a paid step.
  if(['private','login','key-add'].includes(key))cfg=await api('config');
  if(key==='private'){
    await api('access/private',{});
    return showAccess('已打开独立窗口，请在新窗口里点击 Continue with ChatGPT。');
  }
  if(key==='login'){
    const reply=await api('access/login',n?{slot:n}:{});
    const link=new URL(reply.target);
    if(link.origin!=='https://auth.openai.com'||link.pathname!=='/api/accounts/authorize')
      throw new Error('登录地址未通过验证。');
    location.assign(link.href);
    return;
  }
  if(key==='key-add'||key==='key-remove'){
    const p=cfg.beta.providers[n];
    if(key==='key-remove'){
      if(!confirm('移除 '+p.name+' 的密钥？已保存的本机副本也会删除。系统环境变量如有配置，重启后仍会生效。'))return;
      await api('access/key/remove',{provider:p.provider});
      return showAccess('已从龙巢移除此密钥。',!n);
    }
    const clicked=dialog.querySelector(`[data-do=key-add][data-idx="${n}"]`);
    clicked.textContent='等待输入…';clicked.disabled=true;
    $('.error').textContent='请在 Windows 窗口中输入 '+p.name+' 密钥，按回车保存或 Esc 取消。';
    try{
      const result=await api('access/key/prompt',{provider:p.provider});
      cfg=await api('config');
      const message=result.saved?'已配置，首次实际调用时验证。':'已取消，原配置未变。';
      if(dialog.open)return showAccess(message,!n);
      render();toast(message);
    }finally{clicked.textContent=p.configured?'更换':'添加密钥';clicked.disabled=false}
    return;
  }
  if(key==='account-logout'){
    if(!confirm('退出此账号并清除本机授权？历史对局仍可回放。'))return;
    const result=await api('access/logout',{slot:n});
    selectedModel='';
    return showAccess(result.revoked?'已退出，续期凭据已撤销。':'已清除本机授权。未确认远端撤销，请到 ChatGPT 设置中断开龙巢。');
  }
  if(key==='account-use'){
    await api('access/select',{slot:n});selectedModel='';
    return showAccess('已切换账号，历史对局仍绑定原账号。');
  }
  if(key==='plan-refresh'||key==='login-cancel'){
    await api(key==='plan-refresh'?'access/refresh':'access/cancel',{});
    return showAccess(key==='plan-refresh'?'模型列表已刷新。':'登录已取消。');
  }
}
function refreshAccessOnReturn(){
  if(!document.hidden&&dialog.open&&dialog.querySelector('.access-panel')&&!changing){
    changing=true;
    showAccess('',!!dialog.querySelector('details[open]')).catch(fail).finally(()=>{changing=false});
  }
}
document.addEventListener('visibilitychange',refreshAccessOnReturn);
window.addEventListener('focus',refreshAccessOnReturn);

function updateTrialQuote(){
  const plan=chosenRoute==='subscription',beta=cfg.beta;
  const withNotes=!!$('#note-new')?.checked;
  const trial=Number(beta.trial_rounds);
  const reserve=Number(plan?beta.plan_trial_cny:beta.trial_reserve_cny)
    +(withNotes?trial*Number(beta.note_round_cny[chosenRoute]):0);
  const estimate=(Math.ceil(reserve*100)/100).toFixed(2);
  $('#trial-quote').innerHTML=`试跑 ${trial} 轮 · ${trial*(withNotes?6:4)} 次请求，不含重试 · ${plan?'肥鱼':'API'}最多预留 <b>¥${estimate}</b>`;
}
function liveSetup(route='subscription'){
  const beta=cfg.beta, auth=beta.chatgpt;
  chosenRoute=route;
  const plan=route==='subscription', ready=plan?beta.plan_ready:beta.api_ready;
  const {budget,providers}=beta;
  const modelSelect=plan?modelChoice():'';
  const remaining=[];
  if(plan&&!auth.authorized)remaining.push('登录 ChatGPT 并允许使用订阅');
  else if(plan&&!auth.models.length)remaining.push('刷新订阅模型');
  if(!plan&&!providers[0].configured)remaining.push('配置 OpenAI 密钥');
  if(!providers[1].configured)remaining.push('配置肥鱼的 DeepSeek 密钥');
  modal('新建实验',modeSwitch(true)+`
    <div class="route-choice"><b>GPT 接入</b>
      <button data-do="route-plan" aria-pressed="${plan}">ChatGPT 订阅</button>
      <button data-do="route-api" aria-pressed="${!plan}">API 计费</button>
    </div>
    <div class="pair">${providers.map((p,i)=>{
      const via=plan&&!i, linked=via?auth.authorized:p.configured;
      return `<div class="model-card ${i?'whale':'dragon'}">
        <img data-avatar-choice="${p.avatar}" class="${artbook.get(p.avatar).style}" src="${characters[p.avatar].src}" alt="">
        <strong>${esc(p.name)} · ${i?'肥鱼':'白龙娘'}</strong>
        ${via?modelSelect||'<small>登录后选择模型</small>':`<small>${esc(p.model)}</small>`}
        <span class="key-state ${linked?'positive':'gold'}">${via?(linked?'使用 ChatGPT 订阅':'尚未连接订阅'):linked?'API 已配置':'缺少密钥'}</span>
      </div>`;
    }).join('')}</div>
    <div class="limits">
      <div>单局 API 上限<b>¥ ${Number(beta.match_limit)}</b></div><div>每日上限<b>¥ ${Number(budget.day.limit)}</b></div><div>阶段上限<b>¥ ${Number(budget.stage.limit)}</b></div>
    </div>
    ${!ready?'<div class="setup-note">请在「添加 API」中'+remaining.join('，并')+'。</div>':''}
    ${rulePicker()}
    ${profiles.setup(true)}
    ${noteOption('new',newMatchNotes,route)}
    <p class="fine" id="trial-quote" aria-live="polite"></p>
    <small>${plan?'GPT 消耗订阅用量，受限时暂停，不会切换到付费 API。'+usageLink:'本局双方都用 API，按用量计费。'}<br>创建免费。「试跑」或「单步」开始调用，试跑后自动暂停。DeepSeek 按高峰价估算。</small>
    <div class="actions"><button data-do="access" class="outline">${icon('lock')}添加 API</button>
      <button data-do="create-live" class="primary" ${ready?'':'disabled'}>创建真实对战</button></div>`);
  updateTrialQuote();
}
