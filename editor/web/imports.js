'use strict';

function pickManifest(){
  return {
    format:'dragonlab-picks-1',
    items:kept().map(x=>({id:x.id,sha256:x.digest,name:x.title,character:x.who,role:marks[x.id].role,
        author:x.author,source:x.link,license:x.lic,version:x.group,changes:x.hint,brand:x.mark}))
  };
}
async function exportPicks(){
  const doc=pickManifest();
  try {
    await checkShare(doc.items.map(({id,sha256,...info})=>Object.values(info).join('\n')));
    downloadJSON(doc,'龙巢入选清单');
  } catch(error){toast(error.message,true);}
}
function openImport(taskId=''){
  const who=[...new Set(all.map(x=>x.who))];
  importer.innerHTML=`<div class="fullline"><h2>添加素材</h2>${closeButton}</div>
    <p>新图先放到待挑选区。相同内容会定位已有版本，重名不会覆盖原图。</p>
    <nav class="import-tabs"><button data-act="image-tab" aria-pressed="true">本机图片</button>
      <button data-act="list-tab" aria-pressed="false">导入清单</button></nav>
    <section id="local-file">
      <label class="file-box">选择图片 <input type="file" id="image-file" accept="image/png,image/jpeg,image/webp">
        <small>PNG、JPEG 或 WebP · 单张不超过 16 MB · 仅保存在本机</small></label>
      <div class="form-grid">
        <label class="field">素材名称<input id="art-title" maxlength="60" placeholder="给这张图起名"></label>
        <label class="field">角色<input id="art-who" list="character-names" maxlength="60" placeholder="选择或填写角色">
          <datalist id="character-names">${options(who)}</datalist></label>
        <label class="field">类型<select id="art-kind">${options(['立绘','头像','动作','表情','三视图','场景','其他'])}</select></label>
        <label class="field">来源或作者<input id="art-author" maxlength="50" placeholder="可选 · 默认待核权利"></label>
        <label class="field">原始版本<select id="art-parent"><option value="">独立新图</option>
          ${all.map(x=>`<option value="${x.id}">${esc(shortWho(x))} · ${esc(x.title)} · ${esc(x.group)} · ${x.digest.slice(0,6)}</option>`).join('')}</select></label>
        <label class="field">关联创作任务<select id="art-task"><option value="">暂不关联</option>
          ${archive.map(x=>`<option value="${x.id}" ${x.id===taskId?'selected':''}>${esc(x.title)} · ${esc(x.created.slice(0,10))} · ${x.id.slice(-8)}</option>`).join('')}</select></label>
      </div>
      <label class="field">标签<input id="art-tags" maxlength="120" placeholder="例如 · 白角 淡紫瞳 微笑"></label>
      <label class="field">改动与备注<input id="art-note" maxlength="200" placeholder="可选 · 记录所做改动或来源说明"></label>
      <div class="op"><button data-act="close">取消</button><button class="primary" data-act="upload">添加到待挑选</button></div>
    </section>
    <section id="from-list" hidden>
      <p>支持样稿入选清单、工作台草稿和创作包内的 manifest.json。按编号和内容指纹匹配，只更新草稿。</p>
      <label class="file-box">选择 JSON 清单<input type="file" id="manifest-file" accept=".json,application/json"></label>
      <fieldset class="merge-options"><legend>恢复冲突草稿</legend>
        <small>默认只补充还没决定的图。下面的选项只对草稿备份生效。</small>
        <label><input type="checkbox" id="replace-marks">用备份覆盖已保留、已略过的选择</label>
        <label><input type="checkbox" id="replace-task">用备份替换当前创作任务和说明</label>
      </fieldset>
      <div class="op"><button data-act="close">取消</button><button data-act="read-list" class="primary">读取到草稿</button></div>
    </section><div class="message" role="status"></div>`;
  showPanel(importer);
}
function importTab(list){
  $('#local-file').hidden=list;
  $('#from-list').hidden=!list;
  $('#importer [data-act="image-tab"]').setAttribute('aria-pressed',!list);
  $('#importer [data-act="list-tab"]').setAttribute('aria-pressed',list);
  $('#importer .message').textContent='';
}
function upload(){
  const file=$('#image-file').files[0];
  if(!file) return toast('请先选择本机图片。',true);
  if(file.size>16*1024*1024) return toast('单张图片最大 16 MB。',true);
  const value=name=>$('#art-'+name).value.trim();
  const title=value('title'), parent=byId.get(value('parent'));
  if(!title) return toast('请填写素材名称。',true);
  const meta={title,who:value('who')||parent?.who||'未指定', kind:value('kind'), author:value('author'),
    tags:value('tags'),note:value('note'),parent:parent?shortRef(parent):null,task_id:value('task')||null};
  return exclusive(async()=>{
    toast('正在验证图片…');
    const result=await request('upload',{...meta,revision},file);
    importer.close(); records.close(); creator.close(); light.close();
    receive(result); undos=[]; owned=!!library[result.focus];
    reset(); active=result.focus; render(true);
    toast(({added:'已添加到待挑选，尚未入库。',duplicate:'已有内容相同的版本，已定位原图。',restored:'已找回指纹一致的原件。'})[result.status]);
  });
}
async function readList(){
  const file=$('#manifest-file').files[0];
  if(!file || file.size>2*1024*1024) return toast('请选择 2 MB 以内的 JSON 清单。',true);
  let doc;
  try {doc=JSON.parse(await file.text());} catch {return toast('无法解析这份清单。',true);}
  const format=doc?.format||doc?.schema;
  if(!['dragonlab-picks-1','dragonlab-task-1','dragonlab-draft-1'].includes(format)
    || !Array.isArray(doc.items) || doc.items.length>4096) return toast('清单格式不匹配。',true);
  const problems=[], matched=new Map();
  let already=0, preserved=0;
  function matchItem(item,n){
    const x=byId.get(item?.id);
    if(!x || x.digest!==(item.source_digest||item.digest||item.sha256) || !x.available){
      problems.push(String(item?.id||'第 '+(n+1)+' 项').slice(0,80));return null;
    }
    return x;
  }
  const isTask=format==='dragonlab-task-1';
  const backup=format==='dragonlab-draft-1';
  const overwrite=backup && $('#replace-marks').checked;
  doc.items.forEach((item,i)=>{
    const x=matchItem(item,i); if(!x) return;
    if(!isTask && library[x.id]){already++;return;}
    if(backup && !overwrite && marks[x.id]){preserved++;return;}
    const role=roles.includes(item.role)?item.role:roles[0];
    if(isTask){
      if(role===roles[0]) problems.push(x.id);
      else matched.set(x.id,{...shortRef(x),role});
    }else{
      const skip=format==='dragonlab-draft-1' && item.decision==='skip';
      matched.set(x.id,{digest:x.digest,decision:skip?'skip':'keep',role:skip?roles[0]:role});
    }
  });
  const draft=doc.task;
  let restored=null;
  if(backup && $('#replace-task').checked && Array.isArray(draft?.refs)){
    const refs=new Map();
    draft.refs.forEach((r,i)=>{
      const x=matchItem(r,i);
      if(x && roles.slice(1).includes(r.role)) refs.set(x.id,{...shortRef(x),role:r.role});
    });
    // A selection-only backup should never erase the current draft text.
    restored={title:String(draft.title??task.title).slice(0,80),prompt:String(draft.prompt??task.prompt).slice(0,4000),refs:[...refs.values()]};
  }
  if(isTask && matched.size) restored={title:String(doc.title||'').slice(0,80),prompt:String(doc.prompt||'').slice(0,4000),refs:[...matched.values()]};
  if(restored?.refs.length>200) return toast('一份任务最多可用 200 张参考图。',true);
  if(!importer.open || working) return;
  if(matched.size || restored){
    remember();
    if(restored) task=restored;
    if(!isTask) for(const [id,mark] of matched) marks[id]=mark;
    save(); render();
  }
  const message=`已匹配 ${matched.size} 项，仅更新草稿。${already?'跳过已入库 '+already+' 张。':''}${preserved?'保留本页已有选择 '+preserved+' 张。':''}`;
  if(problems.length) return toast(message+'未匹配 '+problems.length+' 项 · '+problems.slice(0,10).join('、'),true);
  if(!matched.size && !restored) return toast(message);
  importer.close();records.close();creator.close();
  if(isTask||restored) openTask();
  else review();
  toast(message);
}
async function rescue(){
  // This must work even when the local service is offline or this tab is stale.
  const items=Object.entries(marks).map(([id,{decision,digest,role}])=>({id,decision,digest,role}));
  const backup={format:'dragonlab-draft-1',items,task:{refs:task.refs.map(({id,digest,role})=>({id,digest,role}))}};
  const {title,prompt}=task;
  try {
    await checkShare([title,prompt]);
    Object.assign(backup.task,{title,prompt});
    toast('草稿含任务名称与说明，请仅用于本机恢复。');
  } catch {
    toast('文字含敏感信息或无法检查。已仅备份选图和分工，未写入名称和说明。',true);
  }
  downloadJSON(backup,'龙巢待核对草稿');
}
