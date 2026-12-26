'use strict';
const $ = sel => document.querySelector(sel);
const esc = text => String(text ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tones = {GPT:'#4b786e',DeepSeek:'#4871a5',Claude:'#995a4b',Gemini:'#796ba7','GPT Image 2':'#746f87'};
const statusLabels = {all:'全部',todo:'待筛选',keep:'已保留',skip:'已略过'};
const roles = ['仅收藏','脸部','服装','画风','动作','整体'];
const facets = {who:'角色',kind:'类型',author:'来源',group:'版本',lic:'授权',mark:'标志'};
const aliases = {GPT:'白龙娘 龙娘',DeepSeek:'肥鱼 小肥鱼 蓝鲸 深度求索',Claude:'克劳德',Gemini:'双子 双子座'};
const labels = {DeepSeek:'肥鱼 · DeepSeek',GPT:'GPT · 白龙娘','需核对':'需核对标志','已去标':'已去标','未标注':'标志未标注','项目生成':'项目生成'};
const shortWho = x => x.who === 'DeepSeek' ? '肥鱼' : x.who;

const light = $('#light'), multi = $('#multi'), collect = $('#collect'), gallery = $('#gallery');
const creator = $('#creator'), records = $('#records'), importer = $('#importer');
const closeButton = '<button type="button" class="x" data-act="close" aria-label="关闭">×</button>';
const state = id => marks[id]?.decision || 'todo';
const kept = () => all.filter(x => state(x.id) === 'keep');
const activeItem = () => byId.get(active);
const shortRef = x => ({id:x.id, digest:x.digest});
const tone = x => Object.hasOwn(tones, x.who) ? tones[x.who] : '#58677f';
const here = () => all.filter(x => !!library[x.id] === owned);
let panels=[];
const currentDialog = () => panels.findLast(d=>d.open);
function showPanel(dialog){
  if(dialog.open) return;
  panels=panels.filter(d=>d.open);
  panels.push(dialog);
  dialog.showModal();
}
const mobile = () => matchMedia('(max-width:760px)').matches;
const refFor = id => task.refs.find(r => r.id === id);
let token, revision, marks, library, task, archive, owned=false, working=false;
let all=[], byId=new Map(), shown=[], active='', tab='all', comparing=false, batch=[];
let undos=[], toastTimer, dirty=0, synced=0, saving=null, failed=null, debounce;
let lastDetail='', pageReady=false;

function toast(message, warning=false){
  const messageBox = currentDialog()?.querySelector('.message');
  if(messageBox){
    messageBox.textContent = message;
    messageBox.classList.toggle('warn',warning);
    return;
  }
  const t = $('#info');
  (currentDialog() || document.body).append(t);
  t.textContent = message;
  t.hidden = false;
  t.classList.toggle('warn', warning);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(()=>{t.hidden=true;document.body.append(t);},warning?5200:2600);
}
function savedStatus(code,label){
  $('#save').dataset.state = code;
  $('#save').innerHTML = '<i></i> '+esc(label);
}
async function request(endpoint, body, file){
  const headers = {};
  if(token) headers['X-DragonLab-Request']=token;
  const options={headers};
  if(body){
    options.method='POST';
    if(file){
      headers['X-DragonLab-Art']=encodeURIComponent(JSON.stringify(body));
      options.body=file;
    } else {
      headers['Content-Type']='application/json';
      options.body=JSON.stringify(body);
      if(endpoint==='draft' && options.body.length<30000) options.keepalive=true;
    }
  }
  const r=await fetch('/api/materials/'+endpoint,options).catch(()=>{
    throw Error('暂时连不上龙巢，请从桌面重新打开开发入口。');
  });
  if(!r.ok){
    const info=await r.json().catch(()=>({}));
    const error=Error(info.detail || '操作失败，请刷新龙巢后再试。');
    error.status=r.status;
    throw error;
  }
  return r.headers.get('Content-Type')?.startsWith('application/zip') ? r : r.json();
}
function receive(data){
  ({revision,marks,library,task,history:archive}=data);
  all=data.items;
  byId=new Map();
  for(const x of all){
    x.src='/api/materials/image/'+encodeURIComponent(x.id);
    x.mark=x.logo?'需核对':x.group==='适配'?'已去标':'未标注';
    const extra=x.author==='小叶子XIYZ'?'小叶子xiyi':x.author==='喵了个猫'?'喵了个猫了个咪了个猫':'';
    x.query=[x.title,x.who,aliases[x.who],x.tags,x.author,x.kind,x.group,x.lic,x.mark,
      extra,x.lic==='待核对'?x.hint:'',x.group==='适配'?'透明 单人':'',x.kind==='三视图'?'原稿 设定图':'',
      x.id.endsWith('-draw')?'平局':'',x.id.endsWith('-loss')?'失败':'',x.id.endsWith('-win')?'胜利':''
    ].join(' ').toLowerCase();
    byId.set(x.id,x);
  }
  makeFilters();
  lastDetail='';
  gallery.dataset.ids='';
  savedStatus('saved','已存本机');
}
function warnConflict(error){
  const modal=$('#conflict');
  modal.innerHTML=`<div class="fullline"><h2>草稿尚未同步</h2></div>
    <p>${esc(error.message)}<br>不会覆盖另一页的修改。可先保存本页草稿，再刷新核对。</p>
    <div class="actions"><button data-act="rescue">下载草稿</button>
    <button data-act="retry">重试保存</button>
    <button data-act="reload" class="primary">刷新核对</button></div>
    <div class="message" role="status">无法完成文字检查时，只备份选图和分工。</div>`;
  showPanel(modal);
}
function save(later=false){
  dirty++;
  savedStatus('saving','保存中…');
  clearTimeout(debounce);
  if(later) debounce=setTimeout(flush,180);
  else flush();
}
async function flush(){
  clearTimeout(debounce);
  if(failed){warnConflict(failed);return false;}
  if(saving) return saving;
  if(synced===dirty) return true;
  saving=(async()=>{
    try {
      while(synced!==dirty){
        const next=dirty;
        const result=await request('draft',{revision,marks,task});
        revision=result.revision;
        synced=next;
      }
      savedStatus('saved','已存本机');
      return true;
    }catch(error){
      if(error.status===422){
        savedStatus('failed','未保存');
        toast(error.message+' 修改创作任务后将自动重试。',true);
        return false;
      }
      failed=error;
      savedStatus('failed','未保存');
      warnConflict(error);
      return false;
    }finally{saving=null;}
  })();
  return saving;
}
// All committing operations wait for outstanding edits, and take one immutable revision.
async function exclusive(fn){
  if(working) return;
  working=true;
  document.body.classList.add('working');
  try {
    if(await flush()) await fn();
  } catch(error) {
    if(error.status===403 || error.status===409 && error.message.includes('另一页')){
      failed=error;
      warnConflict(error);
    } else toast(error.message,true);
  } finally{
    working=false;
    document.body.classList.remove('working');
  }
}
function remember(){
  undos.push({marks:structuredClone(marks),task:structuredClone(task),active,tab,owned});
  if(undos.length>80) undos.shift();
}
function undo(){
  const prev=undos.pop();
  if(!prev) return;
  if(prev.removed){
    return exclusive(async()=>{
      receive(await request('undo-remove',{revision}));
      owned=true; active=prev.removed; render(true); toast('已恢复到我的素材');
    });
  }
  ({marks,task,active,tab,owned}=prev);
  save(); render(true);
  if(collect.open) review(true);
  else if(!light.open) toast('已撤销上一步');
}
function assign(ids,next,advance=false){
  if(!ids.length || (owned && !(collect.open && next==='todo'))) return;
  ids=ids.filter(id=>byId.has(id) && !library[id] && (byId.get(id).available || next!=='keep'));
  if(!ids.length) return;
  const pos=shown.findIndex(x=>x.id===active);
  const nextId=shown.slice(pos+1).find(x=>state(x.id)==='todo' && !ids.includes(x.id))?.id ||
    shown.slice(0,pos).find(x=>state(x.id)==='todo' && !ids.includes(x.id))?.id || shown[pos+1]?.id || shown[pos-1]?.id;
  remember();
  for(const id of ids){
    if(next==='todo') delete marks[id];
    else marks[id]={decision:next,role:next==='keep'?marks[id]?.role||roles[0]:roles[0],digest:byId.get(id).digest};
  }
  if(advance && nextId) active=nextId;
  else if(ids.length===1 && !advance && !collect.open) active=ids[0];
  if(ids.length===1 && nextId && tab!=='all' && next!==tab && !collect.open) active=nextId;
  save();render(advance);
  if(collect.open) review(true);
}
function makeFilters(){
  const selected=Object.fromEntries([...document.querySelectorAll('[data-facet]')].map(el=>[el.dataset.facet,el.value]));
  $('#filters').innerHTML = Object.entries(facets).map(([key,label])=>{
    const values = [...new Set(all.map(x=>x[key]))];
    return `<select id="sel-${key}" data-facet="${key}" aria-label="按${label}筛选"><option value="">全部${label}</option>${values.map(v=>`<option value="${esc(v)}">${esc(labels[v]||v)}</option>`).join('')}</select>`;
  }).join('');
  for(const f of document.querySelectorAll('[data-facet]')){
    f.value=selected[f.dataset.facet]||'';
    f.classList.toggle('is-on',!!f.value);
  }
}
function match(){
  const terms = $('#search').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const fields = [...document.querySelectorAll('[data-facet]')].filter(el=>el.value);
  return here().filter(x=>fields.every(el=>x[el.dataset.facet]===el.value) && terms.every(t=>x.query.includes(t)));
}
function reset(){
  $('#search').value=''; tab='all';
  for(const f of document.querySelectorAll('[data-facet]')) f.value='';
  onFilters();
}
function onFilters(){
  for(const f of document.querySelectorAll('[data-facet]')) f.classList.toggle('is-on',!!f.value);
  active=''; gallery.scrollTop=0; render();
}
function tileClass(x){
  if(owned) return 'tile'+(active===x.id?' active':'');
  return 'tile'+ (active===x.id?' active':'')+(state(x.id)==='keep'?' selected':state(x.id)==='skip'?' ignored':'');
}
function shot(x,extra=''){
  const profile=x.kind==='三视图'?'sheet':x.group==='适配'?'thumb':x.kind==='立绘'?'bust':'';
  return `<span class="imgbox ${profile}" style="--tone:${tone(x)}">${x.available?`<img loading="lazy" decoding="async" src="${x.src}?thumb=true" alt="${esc(x.title)}">`:'<i class="missing">待找回原图</i>'}${extra}</span>`;
}
function checkLabel(x){
  return (state(x.id)==='todo'?'保留':state(x.id)==='keep'?'取消保留':'恢复待筛选')+' · '+x.title;
}

function tile(x){
  const who=esc(shortWho(x)), title=esc(x.title);
  const direct=!owned && x.available;
  return `<article class="${tileClass(x)}" data-id="${x.id}">
    <button type="button" data-act="${direct?'select-image':'pick'}" title="${direct?'点击保留，再点取消':'查看图片'}"
      ${direct?`aria-pressed="${state(x.id)==='keep'}"`:''} aria-label="${direct?'选取':'查看'} ${title} · ${who} · ${esc(x.kind)}">
    ${shot(x,`<span class="tag">${esc(x.kind)}</span>`)}</button>
    <button class="cap" type="button" data-act="pick" title="只预览，双击放大" aria-label="预览 ${title}">
      <b>${title}</b><small>${who} · ${esc(x.author)}</small></button>
    ${owned?'':`<button type="button" class="check" data-act="toggle" aria-pressed="${state(x.id)==='keep'}"
      title="${esc(checkLabel(x))}" aria-label="${esc(checkLabel(x))}" ${!x.available&&state(x.id)==='todo'?'disabled':''}>${state(x.id)==='skip'?'↶':'✓'}</button>`}</article>`;
}
function updateCounts(){
  const n=Object.keys(library).length, k=kept().length;
  const s=all.filter(x=>state(x.id)==='skip').length, total=all.length-n;
  $('#pending b').textContent=total; $('#owned b').textContent=n;
  $('#owned').setAttribute('aria-pressed',owned);
  $('#pending').setAttribute('aria-pressed',!owned);
  $('#finish').textContent=`查看入选 ${k}　→`;
  $('#task b').textContent=task.refs.length;
  $('#progress').textContent=`${k+s} / ${total}`;
  $('#bar i').style.width=k/(total||1)*100+'%';
  $('#bar em').style.width=s/(total||1)*100+'%';
  $('.progress').hidden=owned;
  $('#undo').disabled=!undos.length;
  $('#batch').hidden=owned;
  $('#batch').disabled=!shown.some(x=>x.available && state(x.id)==='todo');
  $('h1').textContent=owned?'我的素材':'挑选素材';
  $('#sub').textContent=owned?'已确认入库的原图。移出可撤销，当前立绘不变。':'点图保留，再点取消。点标题只预览，确认后才入库。';
}
function render(scroll=false){
  const matched=match();
  const counts={all:matched.length,todo:0,keep:0,skip:0};
  for(const x of matched) counts[state(x.id)]++;
  shown=matched.filter(x=>owned || tab==='all'||state(x.id)===tab);
  if(!shown.some(x=>x.id===active)) active=shown[0]?.id || '';
  $('#states').innerHTML=owned ? `<span>已入库 <b>${Object.keys(library).length}</b> 张</span>` :
    Object.entries(statusLabels).map(([k,n])=>`<button data-tab="${k}" aria-pressed="${k===tab}">${n}<b>${counts[k]}</b></button>`).join('');
  $('#count').innerHTML=`找到 <b>${shown.length}</b> 张${matched.length!==here().length?' · 共 '+here().length+' 张':''}`;
  $('#reset').hidden=tab==='all'&&!$('#search').value&&!$('.is-on');
  updateCounts();
  const rows=(owned?'owned:':'draft:')+shown.map(x=>x.id).join(',');
  if(!shown.length){
    let title='没有符合条件的图', note='试试减少筛选条件，已勾选的图片会保留。', action='reset', label='清空筛选';
    if(!here().length){
      title=owned?'还没有入库素材':'这一批都已入库';
      note=owned?'先勾选候选图，再到「查看入选」中确认。':'可以从本机添加新图，或到我的素材选参考。';
      action=owned?'pending':'owned';label=owned?'去挑选':'我的素材';
    } else if(matched.length){
      title=({todo:'这一组已筛完',keep:'这一组还没有保留的图',skip:'这一组还没有略过的图'})[tab];
      note='切回全部，检查刚才挑的图片。'; action='all';label='查看本组全部';
    }
    gallery.innerHTML=`<div class="empty"><h2>${title}</h2><p>${note}</p><button data-act="${action}">${label}</button></div>`;
  }else if(gallery.dataset.ids!==rows) gallery.innerHTML=shown.map(tile).join('');
  else for(const el of gallery.children){
    const x=byId.get(el.dataset.id);
    el.className=tileClass(x);
    el.querySelector('[data-act="select-image"]')?.setAttribute('aria-pressed',String(state(x.id)==='keep'));
    const b=el.querySelector('.check');
    if(!b) continue;
    b.setAttribute('aria-pressed',String(state(x.id)==='keep'));
    b.title=checkLabel(x); b.setAttribute('aria-label',b.title); b.textContent=state(x.id)==='skip'?'↶':'✓';
    b.disabled=!x.available && state(x.id)==='todo';
  }
  gallery.dataset.ids=rows;
  renderDetail();
  if(light.open) renderLight();
  if(scroll) reveal();
}
function reveal(){
  const el=gallery.querySelector('.active'); if(!el) return;
  const r=el.getBoundingClientRect(), g=gallery.getBoundingClientRect();
  if(matchMedia('(max-width:760px)').matches){
    if(!currentDialog() && (r.top<62 || r.bottom>$('#detail').getBoundingClientRect().top)) el.scrollIntoView({block:'center'});
  }else if(r.top<g.top+1) gallery.scrollTop+=r.top-g.top-2;
  else if(r.bottom>g.bottom-2) gallery.scrollTop+=r.bottom-g.bottom+3;
}
function move(dir){
  const i=shown.findIndex(x=>x.id===active); if(!shown.length) return;
  active=shown[(i+dir+shown.length)%shown.length].id; render(true);
}
function navButtons(){
  const i=shown.findIndex(x=>x.id===active);
  return `<div class="canvas-tools"><small>${i+1} / ${shown.length}</small><button data-act="prev" aria-label="上一张">‹</button><button data-act="next" aria-label="下一张">›</button></div>`;
}

function decisions(x){
  const s=state(x.id), addLabel=refFor(x.id)?'已加参考 ✓':'＋ 加入参考';
  if(owned) return `<button data-act="remove-owned">移出素材库</button><button class="primary" data-act="to-task" ${x.available?'':'disabled'}>${addLabel}</button>`;
  return `<button data-act="${s==='skip'?'restore':'skip'}">${s==='skip'?'撤回略过':'略过 <kbd>2</kbd>'}</button>
    <button class="primary" data-act="${s==='keep'?'restore':'keep'}" ${!x.available&&s!=='keep'?'disabled':''}>${s==='keep'?'✓ 已保留 · 取消':'✓ 保留 <kbd>1</kbd>'}</button>`;
}
function pairFor(x){
  const other=byId.get(x.pair || x.parent?.id);
  return other?.available ? other : null;
}
function detailInfo(x){
  const link=x.link?` <a href="${esc(x.link)}" target="_blank" rel="noreferrer noopener">查看来源 ↗</a>`:'';
  const note=x.group==='原图'?'产品标志不在授权内。':x.group==='适配'?'使用时需署名并注明改动。':
    x.group==='社区'?'保留 MIT 声明，另核对产品标志。':x.lic==='待核对'?'授权与产品标志待核对。':'对外使用前请核对权利。';
  const parent=byId.get(x.parent?.id);
  return `<b>${esc(x.hint||x.tags)}</b>
    ${parent?`<small>源图 · ${esc(parent.title)}</small>`:''}
    ${x.task_id?`<button class="plain" data-act="source-task">查看创作记录 ↗</button>`:''}
    <small><span class="${x.logo?'warn':''}">${note}</span>${link}</small>`;
}
function renderDetail(){
  const x=activeItem();
  if(!x){ $('#detail').innerHTML=''; lastDetail=''; return; }
  const button=owned?'':`<button class="plain add-ref" data-act="to-task" ${x.available?'':'disabled'}>${refFor(x.id)?'已加参考 ✓':'＋ 加入参考'}</button>`;
  const preview=x.available ? `<button class="pic" data-act="${owned?'light':'select-image'}" style="--tone:${tone(x)}"
      title="${owned?'查看大图':'点图保留，再点取消'}" aria-label="${owned?'放大查看':'选取'} ${esc(x.title)}">
      <img src="${x.src}" alt="${esc(x.title)}"></button>`
    : `<button class="pic missing" data-act="restore-file">原图缺失或已更改<br>添加同一原件</button>`;
  const same=lastDetail===x.id;
  const previous=same?$('#detail .pic'):null;
  const pairName=x.parent?'源图':x.group==='原图'?'适配图':'原图';
  $('#detail').innerHTML=`<div class="dhead"><h2>素材预览</h2>${button}${navButtons()}</div>
    <div class="preview-area">${same?'<span class="holder"></span>':preview}
      ${x.available?'<button class="scale" data-act="light">⤢ 放大</button>':''}</div>
    <div class="caption"><div class="row"><h2 title="${esc(x.title)}">${esc(x.title)}<em>${esc(shortWho(x))}</em></h2>
    ${pairFor(x)&&x.available?`<button class="plain" data-act="pair">对照${pairName} ↗</button>`:''}</div>
    <small>${esc(x.author)} · ${esc(x.lic)} · ${x.w} × ${x.h}</small></div>
    <div class="refs">${detailInfo(x)}</div>
    <div class="actions">${decisions(x)}</div><div class="dfoot"><span><kbd>←</kbd> <kbd>→</kbd> 切换</span><span><kbd>空格</kbd> 看大图</span><span><kbd>Ctrl Z</kbd> 撤销</span></div>`;
  if(previous) $('#detail .holder').replaceWith(previous);
  if(!owned && x.available) $('#detail .pic').setAttribute('aria-pressed',String(state(x.id)==='keep'));
  lastDetail=x.id;
}
function view(pair){
  if(!active || !activeItem().available) return;
  comparing=!!pair; renderLight(); showPanel(light);
}
function renderLight(){
  const x=activeItem();
  if(!x?.available){light.close();return;}
  const other=pairFor(x), dual=!!(comparing && other);
  const picture=y=>`<img data-act="zoom" alt="${esc(y.title)}" src="${y.src}">`;
  const pane=y=>`<div style="--tone:${tone(y)}"><span>${esc(y.group)+' · '+esc(y.kind)}${y===x?'　当前主图':'　仅对照'}</span>${picture(y)}</div>`;
  light.innerHTML=`<div class="fullline"><h2>${esc(x.title)} · ${x.kind}</h2><div class="op">
  ${other?`<button style="width:auto;font-size:12px;padding:0 10px" data-act="compare">${dual?'单图':'对照'}</button>`:''}
  ${navButtons()}${closeButton}</div></div>
  ${dual?`<div class="pair">${pane(x)}${pane(other)}</div>`:`<div class="zoom" style="--tone:${tone(x)}">${picture(x)}</div>`}
  <div class="image-source"><small>${esc(x.author)} · ${esc(x.lic)}${x.logo?' · 标志需核对':''}
    ${x.link?` <a href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">来源 ↗</a>`:''}</small>
    ${owned?'':`<button class="plain" data-act="to-task">${refFor(x.id)?'已加参考 ✓':'＋ 加入参考'}</button>`}</div>
  <div class="actions"><button data-act="undo" ${undos.length?'':'disabled'}>↶ 撤销</button>${decisions(x)}${dual&&shown.some(y=>y.id===(x.pair||x.parent?.id))?'<button data-act="swap">切换主图</button>':''}</div>`;
}

function openBatch(){
  batch=shown.filter(x=>x.available&&state(x.id)==='todo').map(x=>x.id);
  if(!batch.length) return;
  const summary=[...document.querySelectorAll('[data-facet]')].filter(f=>f.value).map(f=>f.selectedOptions[0].textContent);
  if($('#search').value) summary.push('“'+$('#search').value+'”');
  multi.innerHTML=`<div class="fullline"><h2>批量处理 ${batch.length} 张待筛选图片</h2>${closeButton}</div>
  <p>${esc(summary.join(' · ')||'当前没有设置筛选条件')}<br>仅处理当前结果中可用的待筛选图片。已保留和已略过的图片不变，可一步撤销。</p>
  <div class="actions"><button data-act="close">取消</button><button data-act="skipBatch">批量略过</button><button data-act="keepBatch" class="primary">批量保留</button></div>`;
  showPanel(multi);
}
