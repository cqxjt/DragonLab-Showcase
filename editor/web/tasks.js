'use strict';

function download(data,name){
  const url=URL.createObjectURL(data);
  const a=document.createElement('a');
  a.href=url; a.download=name;
  (currentDialog()||document.body).append(a);
  a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
const downloadJSON=(data,name)=>download(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),name+'.json');
async function checkShare(values){
  const result=await request('check-share',{values});
  if(result?.ok!==true) throw Error('未完成隐私检查，已取消导出。');
}
const options=(values,selected)=>values.map(v=>`<option value="${esc(v)}" ${selected===v?'selected':''}>${esc(v)}</option>`).join('');
const uses=()=>kept().filter(x=>marks[x.id].role!==roles[0]);
const taskImages=()=>task.refs.map(r=>byId.get(r.id));
const unavailable=list=>list.some(x=>!x?.available);
function rights(list){
  const logos=list.filter(x=>x.logo).length, unverified=list.filter(x=>!['MIT','CC BY 4.0'].includes(x.lic)).length;
  return `<div class="rights">
    <span class="${logos?'warn':''}">涉及产品标志 ${logos} 张</span>
    <span class="${unverified?'warn':''}">权利待核对 ${unverified} 张</span>
    <span>原图共 ${(list.reduce((a,x)=>a+x.bytes,0)/1048576).toFixed(1)} MB</span>
  </div>`;
}
function row(x,role,isTask=false){
  const removeLabel=isTask?'移除参考':'取消保留';
  return `<div class="pick" data-id="${x.id}">${shot(x)}
    <div class="grow"><b title="${esc(x.title)}">${esc(x.title)}</b>
      <small>${esc(shortWho(x))} · ${esc(x.kind)} · ${esc(x.lic)}</small></div>
    ${isTask?`<em class="pill ${library[x.id]?'stored':''}">${library[x.id]?'已入库':'临时'}</em>`:''}
    <select ${isTask?'data-task-role':'data-role'}="${x.id}" aria-label="指定 ${esc(x.title)} 参考用途">
    ${options(isTask?roles.slice(1):roles,role)}</select>
    <button class="x" data-act="${isTask?'remove-ref':'remove'}" title="${removeLabel}" aria-label="${removeLabel} ${esc(x.title)}">×</button></div>`;
}
function review(preserve=false){
  const list=kept(), pos=$('#chosen')?.scrollTop||0;
  collect.innerHTML=`<div class="fullline"><h2>入选清单 · ${list.length} 张</h2>${closeButton}</div>
    ${list.length?`<p>这里汇总所有筛选条件下保留的图片。可以移除图片，或指定创作用途。</p>
    <div id="chosen">${list.map(x=>row(x,marks[x.id].role)).join('')}</div>
    ${rights(list)}
    <div class="review-links"><button class="plain" data-act="add-refs"></button>
      <button class="plain" data-act="json">导出清单</button><button class="plain" data-act="pack">打包分享图</button></div>
    <div class="op">
      <button data-act="close">继续挑选</button>
      <button data-act="confirm" id="confirm" class="primary" ${unavailable(list)?'disabled':''}>确认入库 · ${list.length} 张</button></div>
    <div class="message" role="status">${unavailable(list)?'请找回缺失的原图，或从本次清单中移除。':'入库保留原件。分享图去除元数据，仍需核对画面、署名和备注。'}</div>`:
    '<div class="empty"><h3>还没有入选图片</h3><p>直接点图片即可保留，也可以在预览时按 1。</p><button data-act="close">返回挑选</button></div>'}`;
  showPanel(collect);
  if(preserve && $('#chosen')) $('#chosen').scrollTop=pos;
  updateUses();
}
function updateUses(){
  const btn=$('#collect [data-act="add-refs"]');
  if(!btn) return;
  btn.textContent=uses().length?'＋ 带入创作任务 · '+uses().length+' 张':'指定用途后可带入创作任务';
  btn.disabled=!uses().length;
}
function confirmPicks(){
  const items=kept().map(shortRef);
  if(!items.length || !collect.open) return;
  return exclusive(async()=>{
    const snapshot=await request('confirm',{revision,items});
    collect.close();
    receive(snapshot);
    undos=[];
    render();
    toast(`已入库 ${items.length} 张，可在「我的素材」中查看。`);
  });
}
function removeOwned(){
  if(!owned || !active) return;
  const removed=active;
  return exclusive(async()=>{
    const result=await request('remove',{revision,item:shortRef(activeItem())});
    light.close();
    receive(result);
    undos=[{removed}];
    render();
    toast('已移出，原图仍在待挑选区。可撤销。');
  });
}
function addRefs(images,fromPicks=false){
  if(!images.length) return;
  const refs=new Map(task.refs.map(ref=>[ref.id,ref]));
  for(const x of images){
    const role=(fromPicks?marks[x.id]:library[x.id]||marks[x.id])?.role;
    if(!fromPicks && refs.has(x.id)){light.close();openTask();return;}
    refs.set(x.id,{...shortRef(x),role:role&&role!==roles[0]?role:'整体'});
  }
  if(refs.size>200) return toast('每份创作任务最多 200 张参考。',true);
  remember(); task.refs=[...refs.values()];
  save(); render();
  if(fromPicks){collect.close();openTask();}
  else toast('已加入创作任务，可在任务中调整参考用途。');
}
function brief(){
  return [task.title||'未命名创作','','请按以下分工使用参考图。',
    ...task.refs.map((ref,i)=>{
      const x=byId.get(ref.id);
      return `${i+1}. ${x.who} · ${x.title} ｜ ${ref.role}`;
    }),'',task.prompt,'','只采用指定参考特征，请勿照搬原图中的标志和文字。'].join('\n');
}
function openTask(){
  const list=taskImages(), pos=$('#assigned')?.scrollTop||0;
  creator.innerHTML=`<div class="fullline"><h2>创作任务 <small>· ${list.length} 张参考</small></h2>
    <button data-act="history" class="plain">历史任务 ${archive.length} ↗</button>${closeButton}</div>
    <p>候选和入库图可以混用。临时参考仅参与这次创作，导出不会将它入库。</p>
    <label class="field">任务名称<input id="task-title" maxlength="80" value="${esc(task.title)}" placeholder="例如 · 白龙娘的胜利动作"></label>
    <div id="assigned">${list.length?list.map((x,i)=>row(x,task.refs[i].role,true)).join(''):
      '<div class="empty"><h3>先选几张参考图</h3><p>在图片预览中点「加入参考」，或从入选清单带入已分配用途的图片。</p><button data-act="close">返回选图</button></div>'}</div>
    <label class="field">创作说明<textarea rows="3" id="prompt" maxlength="4000" placeholder="描述神情、配色和动作，参考分工会一起写入提示词。">${esc(task.prompt)}</textarea></label>
    ${rights(list)}
    <div class="op"><button data-act="clear-task">清空任务</button>
      <button data-act="copy" ${list.length?'':'disabled'}>复制提示词</button>
      <button class="primary" data-act="export-task" ${!list.length||unavailable(list)?'disabled':''}>导出创作包 ↓</button></div>
    <div class="message" role="status">${unavailable(list)?'请添加指纹匹配的原件后再导出。':'图片已去除元数据。说明、署名和来源会随包分享，请检查文字与画面。'}</div>`;
  showPanel(creator);
  $('#assigned').scrollTop=pos;
}
async function copyPrompt(){
  const text=brief();
  try {await checkShare([task.title,task.prompt,...text.split('\n').filter(Boolean)]);}
  catch(error){return toast(error.message,true);}
  try {await navigator.clipboard.writeText(text); toast('提示词已复制。');}
  catch {
    const area=document.createElement('textarea');
    area.readOnly=true;area.value=text;
    creator.append(area); area.focus(); area.select();
    toast('提示词已选中，按 Ctrl+C 复制。');
  }
}
function pack(kind,id){
  return exclusive(async()=>{
    toast('正在本机检查文字、生成分享图…');
    const response=await (id?request('reexport',{id}):request('package',{revision,kind}));
    const taskId=response.headers.get('X-DragonLab-Task');
    download(await response.blob(),taskId?'龙巢创作包-'+taskId.slice(-8)+'.zip':'龙巢入选分享图.zip');
    if(kind==='task'&&!id){
      archive=(await request('state')).history;
      $('#creator [data-act="history"]').textContent=`历史任务 ${archive.length} ↗`;
    }
    toast(taskId?'已导出创作包，本机保留了任务记录。':'已导出分享图，入库状态不变。');
  });
}
function historyView(id){
  const list=id?archive.filter(r=>r.id===id):archive;
  records.innerHTML=`<div class="fullline"><h2>历史任务</h2>${closeButton}</div>
    <p>已导出的版本保留原始分工与创作说明。载入后可以继续编辑，旧记录保持不变。</p>
    ${list.length?list.map(record=>{
      const ok=record.items.every(x=>byId.get(x.id)?.digest===x.digest && byId.get(x.id).available);
      return `<section class="record" data-record="${record.id}"><h3>${esc(record.title)}</h3>
        <small>${esc(record.created.replace('T',' ').slice(0,16))} · ${record.items.length} 张 · ${record.id.slice(-8)}</small>
        <p>${esc(record.prompt||'未填写额外说明')}</p>
        <details><summary>查看参考与指纹</summary>${record.items.map(x=>`<div>${esc(x.title)} · ${esc(x.role)}
          <code>${x.digest}</code></div>`).join('')}</details>${rights(record.items)}
        <div class="op"><button data-act="reuse" ${ok?'':'disabled'}>载入任务</button>
          <button data-act="repack" ${ok?'':'disabled'}>重新导出</button>
          <button class="primary" data-act="result">添加生成图</button></div>
        ${ok?'':'<small class="warn">原件缺失或已变动。请在添加素材中选择同一原件。</small>'}</section>`;
    }).join(''):'<div class="empty">导出第一份创作包后，任务记录会出现在这里。</div>'}
    <div class="message" role="status"></div>`;
  showPanel(records);
}
function reuse(id){
  const record=archive.find(r=>r.id===id);
  if(!record) return;
  remember();
  task={title:record.title,prompt:record.prompt,refs:record.items.map(x=>({...shortRef(x),role:x.role}))};
  save(); records.close(); render(); openTask();
}
