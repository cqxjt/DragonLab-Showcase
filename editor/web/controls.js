'use strict';

function switchTo(mine){
  if(mine===owned) return;
  owned=mine;
  reset();
  if(mobile()) window.scrollTo(0,0);
}
const recordId=el=>el.closest('[data-record]').dataset.record;
const actions={
  'select-image':(el,id=active)=>assign([id],state(id)==='keep'?'todo':'keep'),
  pick:(el,id)=>{active=id;render();if(mobile()) view(false);},
  toggle:(el,id)=>assign([id],state(id)==='todo'?'keep':'todo'),
  remove:(el,id)=>assign([id],'todo'),
  prev:()=>move(-1),next:()=>move(1),
  keep:()=>assign([active],'keep',true), skip:()=>assign([active],'skip',true),
  restore:()=>assign([active],'todo'),undo,
  reset,all:()=>{tab='all';onFilters();},
  pending:()=>switchTo(false),owned:()=>switchTo(true),
  light:()=>view(false),pair:()=>view(true),compare:()=>view(!comparing),
  swap:()=>{const id=pairFor(activeItem())?.id;if(shown.some(x=>x.id===id)){active=id;render(true);}},
  zoom:el=>el.parentElement.classList.toggle('enlarged'),
  close:el=>el.closest('dialog').close(),
  keepBatch:()=>{multi.close();assign(batch,'keep');toast('已保留 '+batch.length+' 张，可撤销。');},
  skipBatch:()=>{multi.close();assign(batch,'skip');toast('已略过 '+batch.length+' 张，可撤销。');},
  confirm:confirmPicks, json:()=>downloadJSON(pickManifest(),'龙巢入选清单'),
  pack:()=>pack('picks'), 'remove-owned':removeOwned,
  'to-task':()=>addRefs([activeItem()]),'add-refs':()=>addRefs(uses(),true),
  'remove-ref':(el,id)=>{
    remember();task.refs=task.refs.filter(r=>r.id!==id);
    save();render();openTask();
  },
  'clear-task':()=>{
    remember();task={title:'',prompt:'',refs:[]};save();render();openTask();
    toast('已清空本次任务。关闭后可按 Ctrl+Z 撤销。');
  },
  'export-task':()=>pack('task'), copy:copyPrompt,
  history:()=>historyView(), reuse:el=>reuse(recordId(el)), repack:el=>pack('task',recordId(el)),
  result:el=>openImport(recordId(el)),
  'source-task':()=>historyView(activeItem().task_id),
  'image-tab':()=>importTab(false),'list-tab':()=>importTab(true),
  'restore-file':()=>openImport(), 'read-list':readList,upload,rescue,
  retry:()=>{$('#conflict').close();failed=null;flush();},
  reload:()=>{dirty=synced;location.reload();}
};
async function requestStudioClose(){
  if(working) return;
  if(currentDialog()){currentDialog().close();return;}
  if(pageReady && !await flush()) return;
  if(parent!==window) parent.postMessage('dragonlab:close-materials',location.origin);
  else location.assign('/');
}
function shortcuts(e){
  if(e.isComposing || e.keyCode===229 || e.altKey || e.target.matches('input,select,textarea,[contenteditable]')) return;
  if(working){e.preventDefault();return;}
  if(e.key==='Escape' && !currentDialog() && parent!==window){
    e.preventDefault();requestStudioClose();return;
  }
  if(currentDialog() && !light.open) return;
  if(e.ctrlKey||e.metaKey){
    if(e.key.toLowerCase()==='z'&&!e.shiftKey){e.preventDefault();undo();}
    return;
  }
  if(e.key==='/'&&!light.open){e.preventDefault();$('#search').focus();return;}
  if(!active) return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();move(e.key==='ArrowLeft'?-1:1);}
  if(e.repeat) return;
  if(e.key===' '){
    if(e.target.matches('button:focus-visible') && !['pick','select-image'].includes(e.target.dataset.act) && !light.open) return;
    e.preventDefault(); if(light.open) light.close();else view(false);
  }
  if(!owned && (e.key==='1'||e.key==='2')){
    e.preventDefault();assign([active],e.key==='1'?'keep':'skip',true);
  }
}
function listen(){
  $('#filters').addEventListener('change',e=>{onFilters();e.target.blur();});
  $('#search').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.isComposing)e.target.blur();});
  $('#search').addEventListener('input',onFilters);
  $('#reset').onclick=reset;
  $('#undo').onclick=undo;
  $('#batch').onclick=openBatch;
  $('#finish').onclick=()=>review();
  $('#owned').onclick=actions.owned; $('#pending').onclick=actions.pending;
  $('#task').onclick=openTask; $('#add').onclick=()=>openImport();
  $('#dense').onclick=()=>{$('#dense').setAttribute('aria-pressed',String(gallery.classList.toggle('compact')));reveal();};
  gallery.addEventListener('dblclick',e=>{if(e.target.closest('[data-act=pick]'))view(false);});
  collect.addEventListener('change',e=>{
    const id=e.target.dataset.role;
    if(!id||!marks[id])return;
    remember(); marks[id].role=e.target.value; save();updateUses();$('#undo').disabled=false;
  });
  creator.addEventListener('change',e=>{
    const id=e.target.dataset.taskRole;
    if(!id)return;
    remember();refFor(id).role=e.target.value;save();$('#undo').disabled=false;
  });
  creator.addEventListener('input',e=>{
    if(!['task-title','prompt'].includes(e.target.id)) return;
    if(!e.target.dataset.edited){remember();e.target.dataset.edited='1';$('#undo').disabled=false;}
    task[e.target.id==='prompt'?'prompt':'title']=e.target.value;save(true);
  });
  importer.addEventListener('change',e=>{
    if(e.target.id==='image-file' && e.target.files[0]){
      $('#art-title').value=e.target.files[0].name.replace(/\.[^.]+$/,'').slice(0,60);
    }
    if(e.target.id==='art-parent' && e.target.value && !$('#art-who').value){
      $('#art-who').value=byId.get(e.target.value).who;
    }
  });
  document.addEventListener('click',e=>{
    const t=e.target.closest('[data-act],[data-tab]');
    if(t?.dataset.tab){tab=t.dataset.tab;onFilters();return;}
    if(t) actions[t.dataset.act]?.(t,t.closest('[data-id]')?.dataset.id);
    if(e.target.localName==='dialog' && e.target.id!=='conflict'){
      const b=e.target.getBoundingClientRect();
      if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)e.target.close();
    }
  });
  document.addEventListener('click',e=>{
    if(working && !e.target.closest('a[download]')){e.preventDefault();e.stopImmediatePropagation();}
  },true);
  for(const dialog of document.querySelectorAll('dialog')){
    dialog.addEventListener('cancel',e=>{if(working || dialog.id==='conflict')e.preventDefault();});
    dialog.addEventListener('close',()=>{
      if(dialog.contains($('#info'))){$('#info').hidden=true;document.body.append($('#info'));}
    });
  }
  document.addEventListener('keydown',shortcuts);
  window.addEventListener('beforeunload',e=>{
    if(dirty!==synced || working){e.preventDefault();e.returnValue=true;}
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden && dirty!==synced) flush();});
}
async function start(){
  $('#back').onclick=requestStudioClose;
  if(parent!==window) $('#back').title='返回龙巢';
  token=(await request('session')).token;
  receive(await request('state'));
  listen(); render(); pageReady=true;
}
start().catch(error=>{
  savedStatus('failed','未连接');
  gallery.innerHTML=`<div class="empty"><h2>素材加载失败</h2><p>${esc(error.message)}</p><button id="retry-load">重试</button></div>`;
  $('#retry-load').onclick=()=>location.reload();
});
