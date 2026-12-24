"use strict";

// Appearance belongs to this browser. Never add looks or image data to a match request.
const artbook=(()=>{
  const key='dragonlab-looks-v1', defaults={dragon:'jade',whale:'rice'};
  const names={dragon:'GPT · 白龙娘',whale:'DeepSeek · 肥鱼'};
  const prefix='/api/portraits/arena/';
  const source='https://github.com/chen-006/meow-ai-arena';
  let ids={...defaults},local=[],database=null,editor=null;
  function looks(avatar){
    const dragon=avatar==='dragon',name=dragon?'astra':'deep';
    const classic={id:'classic',style:'classic',title:dragon?'翡翠白龙':'蓝鲸水手',origin:'经典 · 四帧动作',
      src:dragon?'characters/gpt-dragon.png':'characters/feiyu-whale.png'};
    const list=[dragon?
      {id:'jade',title:'青玉结',style:'jade',origin:'原画 · 双人互动',sequence:true,
        src:'characters/gallery/jade-dragon.png'}:
      {id:'rice',title:'饭团日常',style:'visual',origin:'原画 · 双人互动',sequence:true,
        src:'characters/gallery/rice.png',thinking:'characters/gallery/rice-poses.png'},classic];
    if(cfg.arena_pack){
      for(const [id,title] of [['formal',dragon?'白蔷薇':'深海水手'],['plaid','格纹假日'],['suit','正装时刻']]){
        const base=prefix+name+'-'+id;
        list.push({id,title,origin:'社区 · MIT',base,src:base+'.png',style:'arena'+(dragon&&id==='formal'?' wide':'')});
      }
    }
    return list.concat(local.filter(l=>l.avatar===avatar));
  }
  function get(avatar,id=ids[avatar]){
    const list=looks(avatar);
    return list.find(l=>l.id===id)||list[0];
  }
  function face(look,state='face'){
    if(look.base)return look.base+'-'+state+'.png';
    if(look.thinking&&state==='think')return look.thinking;
    return look.src;
  }
  function applyIds(){
    for(const avatar of Object.keys(defaults)){
      const look=get(avatar);
      ids[avatar]=look.id;characters[avatar].src=look.src;
    }
  }
  function refresh(){
    applyIds();
    try{localStorage.setItem(key,JSON.stringify(ids))}catch{toast('未能保存立绘偏好，本次仍然有效。')}
    render();profiles.refreshArt();
    dialog.querySelectorAll('[data-avatar-choice]').forEach(img=>{
      const look=get(img.dataset.avatarChoice);
      img.src=look.src;img.className=look.style;
    });
    const actor=dialog.open&&dialog.querySelector('.character-view .actor');
    if(actor){
      const look=get(actor.dataset.avatar);
      actor.className='actor '+look.style;actor.querySelector('img').src=look.src;
      previewPose();
    }
  }
  function localRecord(record){
    return {id:record.id,avatar:record.avatar,title:record.title,style:'local',origin:'本机导入',
      src:URL.createObjectURL(record.file)};
  }
  function connect(){
    return new Promise((resolve,reject)=>{
      const q=indexedDB.open('dragonlab-wardrobe',1);
      q.onupgradeneeded=()=>q.result.createObjectStore('looks',{keyPath:'id'});
      q.onsuccess=()=>resolve(q.result);
      q.onerror=q.onblocked=()=>reject(new Error('浏览器未允许使用本机图片库'));
    });
  }
  function operate(verb,arg){
    return new Promise((resolve,reject)=>{
      const tx=database.transaction('looks',verb==='getAll'?'readonly':'readwrite');
      const store=tx.objectStore('looks');
      const request=verb==='getAll'?store.getAll():store[verb](arg);
      tx.oncomplete=()=>resolve(request.result);
      tx.onabort=tx.onerror=()=>reject(new Error('本机图片库读写失败，请检查浏览器剩余空间。'));
    });
  }
  async function boot(){
    try{
      const saved=JSON.parse(localStorage.getItem(key));
      for(const avatar in defaults)if(typeof saved?.[avatar]==='string')ids[avatar]=saved[avatar];
    }catch{}
    try{
      database=await connect();
      database.onversionchange=()=>{database.close();database=null};
      local=(await operate('getAll')).filter(r=>Object.hasOwn(defaults,r.avatar)&&
        /^import-[0-9a-f-]+$/.test(r.id)&&validFile(r.file)).map(localRecord);
    }catch{database=null}
    applyIds();
  }
  function validFile(file){
    return file instanceof Blob&&file.size>0&&file.size<=5*1024*1024&&
      ['image/png','image/jpeg','image/webp'].includes(file.type);
  }
  async function importFile(file,s){
    if(!file)return;
    const err=new Error('请选择 5 MB 以内的 PNG、JPEG 或 WebP 图片。');
    if(!validFile(file))throw err;
    const bytes=new Uint8Array(await file.slice(0,12).arrayBuffer());
    const starts=(values,offset=0)=>values.every((v,i)=>bytes[i+offset]===v);
    const signature=file.type==='image/png'?starts([137,80,78,71,13,10,26,10]):
        file.type==='image/jpeg'?starts([255,216,255]):starts([82,73,70,70])&&starts([87,69,66,80],8);
    if(!signature)throw err;
    const url=URL.createObjectURL(file);
    try{
      const probe=new Image();probe.src=url;
      await probe.decode().catch(()=>{throw err});
      if(probe.naturalWidth>4096||probe.naturalHeight>4096)throw new Error('图片的宽和高都不能超过 4096 像素。');
    }finally{URL.revokeObjectURL(url)}
    const record={id:'import-'+crypto.randomUUID(),avatar:s.avatar,file,
      title:file.name.replace(/\.[^.]+$/,'').slice(0,40)||'自定义立绘'};
    await operate('add',record);
    local.push(localRecord(record));
    s.id=record.id;
    draw(s);
    message(s,'已保存在本浏览器，点击「使用立绘」切换。');
  }
  function message(s,text,error=false){
    const node=s.el.querySelector('#art-feedback');
    node.textContent=text;node.classList.toggle('invalid',error);
  }
  function credit(look){
    if(look.base)return `<div class="look-credit">
      <b>社区选装包 · <a href="${prefix}LICENSE.txt" rel="noopener noreferrer" target="_blank">MIT 许可</a></b>
      <small>角色形象设计参考：小叶子XIYZ（B 站）</small>
      <small>美术和制作：<a href="${source}" rel="noopener noreferrer" target="_blank">喵了个猫了个咪了个猫 ↗</a></small>
      <small>保留作者与许可声明。发饰含品牌图形，发布前另核品牌授权。</small>
    </div>`;
    if(look.style==='local')return `<div class="look-credit">
      <b>仅存于本浏览器</b><small>只应用通用动作效果。请自行确认发布权限，清除站点数据会移除导入的图片。</small>
      <button data-art="delete">删除这张图片</button>
    </div>`;
    const detail=look.sequence?'胜、平、负各有四帧动作。青玉结与饭团日常同场可击掌、送星光和分饭团。':
      '含胜利、平局和失败三组四帧动作。';
    return `<div class="look-credit"><b>龙巢内置 · AI 辅助创作</b>
       <small>${detail}形象仅供实验展示，与模型提供方无隶属关系。</small></div>`;
  }
  function tile(look,s){
    return `<button data-look="${esc(look.id)}" class="look-choice ${look.style==='local'?'imported':''}"
        aria-pressed="${s.id===look.id}" title="${esc(look.title)}">
      <div class="look-thumb ${look.style}"><img src="${face(look)}" alt=""></div>
      <span>${esc(look.title)}</span><small>${look.origin}</small>
      ${ids[s.avatar]===look.id?`<b>${icon('check')}使用中</b>`:''}
    </button>`;
  }
  function draw(s){
    const look=get(s.avatar,s.id);
    s.el.dataset.seat=s.avatar;
    s.el.innerHTML=`<div class="editor-title">
      <div><h2 id="look-title">${icon('gallery')} 立绘库</h2><small>换装只影响本机画面，双方的决策与人设保持不变。</small></div>
      <button class="editor-close" data-art="close" aria-label="关闭立绘库">${icon('close')}</button>
    </div>
    <div class="wardrobe-grid">
      <div class="large-look">
        <div class="look-orbit" aria-hidden="true"></div>
        <img class="${look.style}" src="${look.src}" alt="${esc(look.title)}">
        <div class="look-name"><small>${names[s.avatar]}</small><h3>${esc(look.title)}</h3></div>
      </div>
      <div class="look-controls">
        <div class="look-tabs" role="group" aria-label="选择角色">
          ${Object.entries(names).map(([id,name])=>`<button data-figure="${id}" aria-pressed="${id===s.avatar}">${portrait({avatar:id})}${name}</button>`).join('')}
        </div>
        <div class="look-list" role="group" aria-label="预览立绘">
          ${looks(s.avatar).map(l=>tile(l,s)).join('')}
          <button data-art="add" class="add-look" ${database?'':'disabled'}>${icon('plus')}导入图片<small>仅本机</small></button>
        </div>
        <input id="look-file" type="file" accept="image/png,image/jpeg,image/webp" hidden>
        ${credit(look)}
        <small id="art-feedback" role="status">${database?'请使用有权使用的图片，支持 PNG、JPEG、WebP，最大 5 MB。':'浏览器存储不可用，仍可选择内置立绘。'}</small>
      </div>
    </div>
    <div class="editor-bottom">
      <button data-art="reset-all">${icon('history')}恢复双方默认</button>
      <button data-art="apply" class="primary">${icon('check')}使用立绘</button>
    </div>`;
  }
  async function interact(s,e){
    const b=e.target.closest('button');
    if(!b||s.pending)return;
    if(b.dataset.figure){s.avatar=b.dataset.figure;s.id=ids[s.avatar];draw(s)}
    if(b.dataset.look){s.id=b.dataset.look;draw(s)}
    const selector=b.dataset.look?'[data-look="'+s.id+'"]':b.dataset.figure?'[data-figure="'+s.avatar+'"]':null;
    if(selector){s.el.querySelector(selector).focus({preventScroll:true});return}
    switch(b.dataset.art){
      case 'close':s.el.close();break;
      case 'add':s.el.querySelector('#look-file').click();break;
      case 'delete':{
        const target=local.find(l=>l.id===s.id&&l.avatar===s.avatar);
        if(!target||!confirm('从此浏览器移除「'+target.title+'」？原始文件不受影响。'))return;
        await protect(s,async()=>{
          await operate('delete',s.id);
          local=local.filter(l=>l.id!==s.id);
          if(ids[s.avatar]===s.id){ids[s.avatar]=defaults[s.avatar];refresh()}
          URL.revokeObjectURL(target.src);s.id=ids[s.avatar];draw(s);
        });
        break;
      }
      case 'reset-all':ids={...defaults};refresh();s.el.close();break;
      case 'apply':ids[s.avatar]=s.id;refresh();s.el.close();break;
    }
  }
  async function protect(s,task){
    s.pending=true;s.el.setAttribute('aria-busy','true');
    try{await task()}catch(err){message(s,err.message,true)}
    finally{s.pending=false;s.el.removeAttribute('aria-busy')}
  }
  function open(avatar){
    if(editor)return;
    const el=document.createElement('dialog');
    const s=editor={avatar,id:ids[avatar],el};
    el.id='wardrobe';el.setAttribute('aria-labelledby','look-title');
    el.addEventListener('click',e=>interact(s,e));
    el.addEventListener('change',e=>{
      if(e.target.id==='look-file'){
        const file=e.target.files[0];e.target.value='';
        protect(s,()=>importFile(file,s));
      }
    });
    el.addEventListener('cancel',e=>{if(s.pending)e.preventDefault()});
    el.addEventListener('close',()=>{editor=null;el.remove()},{once:true});
    document.body.append(el);
    draw(s);el.showModal();
  }
  return {boot,get,open,face,hero:face};
})();
