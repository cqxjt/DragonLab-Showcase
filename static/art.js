// All pixel art is drawn locally at a fixed logical resolution.
const art = {};
function sprite(type) {
  const c=document.createElement("canvas"); c.width=96; c.height=80;
  const ctx=c.getContext("2d"), ink="#0c152e";
  const dot=(x,y,w,h,color)=>{ ctx.fillStyle=color;ctx.fillRect(Math.round(x),Math.round(y),w,h) };
  function path(col,...points) {
    ctx.beginPath();
    for(let i=0;i<points.length;i+=2) ctx.lineTo(points[i],points[i+1]);
    ctx.fillStyle=col;ctx.fill();
  }
  function oval(col,x,y,w,h) {
    ctx.beginPath();ctx.ellipse(x,y,w,h,0,0,Math.PI*2);ctx.fillStyle=col;ctx.fill();
  }
  function shine(x,y) {
    dot(x,y-3,1,7,"#fff7b5");dot(x-3,y,7,1,"#fff7b5");dot(x-1,y-1,3,3,"white")
  }
  if(type==="dragon"){
    const w="#f7ffff",t="#b8eaea",s="#6fb9c6",m="#39dfb5",d="#188e91",g="#ffdc86";
    // Raised, curled tail
    path(t,39,59,27,62,16,60,9,53,7,46,4,53,5,60,9,66,19,71,32,72,45,69);
    path(s,7,59,16,66,31,67,41,63,43,69,32,72,19,71,10,66);
    path(m,7,54,2,49,3,42,7,45,10,36,14,45,12,51);
    path("#abffdb",7,51,7,45,10,40,10,48);
    // Dorsal fin and folded bat wing
    path(d,26,63,21,57,27,58,26,50,36,55,39,46,49,57);
    path(d,39,55,29,53,24,46,15,45,19,37,12,34,17,30,8,21,21,22,32,28,39,37);
    path(m,38,52,28,44,19,42,24,37,17,34,24,31,14,24,25,27,33,34);
    path(t,38,53,31,39,27,36,22,35,28,34,23,29,14,24,10,21,21,23,32,29,38,39);
    path(w,13,22,23,24,31,29,35,34,27,28);
    // Body, chest and feet
    oval(t,49,56,18,16);oval(s,43,62,14,10);oval(w,56,57,11,14);
    path(t,52,57,65,56,64,59,56,60);path(t,55,64,64,62,62,65,57,66);
    oval(ink,61,70,9,5);oval(t,61,69,8,4);oval(w,65,69,4,3);
    oval(ink,42,65,11,9);oval(t,42,65,10,8);oval(w,41,63,8,6);
    oval(ink,46,71,9,4);oval(w,46,71,8,3);dot(47,71,1,3,s);dot(51,71,1,3,s);
    // Far horn, mane and face
    path(d,63,24,73,4,76,12,75,23);
    path(m,66,20,73,5,73,16,71,21);
    path(s,39,27,27,22,31,32,25,34,31,40,26,44,37,50,33,54,45,55,53,47);
    oval(t,57,34,24,20); oval(w,59,32,22,18);
    path(w,39,29,44,16,51,18,55,11,58,16,66,13,64,21);
    path(t,40,35,51,23,49,31,58,23,53,32,61,28,56,37,48,46,37,39);
    // Swept back ear
    path(ink,46,33,40,26,26,23,29,34,34,39,44,39);
    path(w,45,32,39,27,27,24,31,34,39,39,44,37);
    path(m,42,33,31,28,34,34,40,36);
    // Near horn, gold bands
    path(ink,43,24,36,17,33,4,41,11,50,14,54,21);
    path(d,44,23,37,16,34,6,43,13,49,15,52,21);
    path(m,41,18,35,7,42,12,49,15,50,18);
    path("#bcffe7",38,11,47,15,46,17);
    path(g,42,22,49,14,52,16,45,24);
    path(g,39,18,44,12,46,13,41,20);
    // Snout
    oval(t,72,43,13,9);oval(w,73,42,12,7);
    dot(81,40,2,2,s);dot(75,40,2,2,s);dot(69,45,4,1,ink);dot(73,46,7,1,ink);
    dot(71,46,2,2,w);dot(75,47,2,2,w);
    oval(ink,77,32,2.6,5);dot(77,29,2,3,w);
    oval(ink,59,35,5,7);dot(57,34,5,6,d);dot(57,37,5,3,m);dot(59,38,3,2,"#91ffd4");
    dot(56,30,4,4,w);dot(61,34,2,2,w);dot(53,29,8,2,ink);
    dot(49,41,7,3,"#ffaeae");dot(50,40,5,2,"#ffd2c5");
    path(w,34,43,46,40,42,45,49,46,41,50,37,49,40,47);
    oval(ink,51,56,6,7);oval(t,51,56,5,6);oval(w,52,54,5,5);
    dot(54,55,1,3,s);dot(51,56,1,3,s);
    shine(22,14);shine(83,58);
  } else {
    const v="#5362d8", u="#858dff", l="#b6c4ff", b="#3642aa", w="#f4fcff", h="#c2e4fc";
    // Flukes and raised tail
    path(v,58,52,71,51,78,43,78,35,70,30,68,20,76,22,83,29,88,23,94,22,93,31,90,37,85,40,83,53,76,62,62,68);
    path(u,78,44,79,35,71,29,69,21,76,24,83,31,88,24,93,23,90,32,83,36,81,47,71,55);
    path(l,69,21,76,23,82,30,75,26,71,27);path(l,86,28,90,23,93,23,90,27);
    path(b,84,37,90,33,86,39,83,55,75,62,70,61,80,51);
    // Main body
    oval(v,41,49,33,24); oval(u,39,45,31,21);oval("#9ba9ff",38,41,28,16);
    oval(u,41,46,29,17);
    path(u,40,48,60,43,69,49,75,47,72,55,64,58);
    path(b,63,58,75,54,70,62,61,67,51,70);
    path(h,9,52,13,54,24,55,41,60,55,62,67,61,77,57,71,65,59,71,47,74,31,73,21,70,14,65,10,59);
    path(w,10,54,25,56,38,60,52,63,63,63,58,68,44,71,31,70,21,67,14,62);
    path("#94b9db",23,58,24,63,29,69,26,68,22,63);
    path("#94b9db",34,61,36,66,41,71,38,71,34,66);
    oval(ink,34,49,5,6);dot(31,49,5,4,b);dot(31,51,4,2,"#87caff");
    dot(32,45,4,4,w);dot(30,50,2,2,w);
    oval(ink,13,48,2.5,4);dot(12,45,2,3,w);
    dot(18,53,2,2,ink);dot(20,55,5,1,ink);dot(25,53,2,2,ink);
    oval("#ffaacb",43,55,5,2);
    oval("#e1efff",27,32,6,2);oval(w,20,35,3,2);
    oval(l,57,40,4,3);oval(l,62,46,2,2);oval(l,54,46,2,2);
    // Small flipper
    path(ink,50,54,56,53,67,57,73,66,68,69,57,67,51,62);
    path(v,49,55,56,54,65,58,71,65,68,68,58,66,51,61);
    path(u,49,54,56,54,65,58,69,63,58,61,52,58);
    // Water spout
    path("#58c9ff",37,24,35,17,29,15,26,17,23,16,24,12,30,10,36,13,39,19,42,10,48,6,54,8,56,12,53,14,47,12,43,15,41,24);
    path("#c6faff",24,14,25,11,31,11,35,14,29,13);
    path("#c6faff",40,18,43,10,49,6,54,8,47,9);
    oval("#8be5ff",57,19,2,3);oval("#8be5ff",18,22,2,2);
    shine(66,13);shine(7,34);
  }
  // Quantize edges and add a consistent pixel outline.
  const img=ctx.getImageData(0,0,96,80), a=img.data, copy=a.slice();
  for(let i=0;i<a.length;i+=4){
    if(copy[i+3]>120) a[i+3]=255;
    else if([4,-4,384,-384,388,-388,380,-380,8,-8,768,-768].some(d=>copy[i+d+3]>120))a.set([10,20,46,255],i);
    else a[i+3]=0;
  }
  ctx.putImageData(img,0,0);return c.toDataURL();
}
for(const t of ["dragon","whale"])art[t]=sprite(t);
function landscape(canvas){
  const ctx=canvas.getContext("2d"), W=canvas.width=480,H=canvas.height=232;
  let seed=5723;
  const rnd=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296);
  const pixel=(x,y,color,w=1,h=1)=>{ctx.fillStyle=color;ctx.fillRect(Math.floor(x),Math.floor(y),w,h)};
  const gradient=(y,y2,cols)=>{
    const g=ctx.createLinearGradient(0,y,0,y2);
    cols.forEach(([t,c])=>g.addColorStop(t,c));pixel(0,y,g,W,y2-y)
  };
  gradient(0,171,[[0,"#090f22"],[.32,"#17274b"],[.66,"#3e5582"],[.87,"#a290ad"],[1,"#ffcca5"]]);
  for(const [x,y,col] of [[0,124,"#008b8966"],[460,130,"#4833a577"],[238,140,"#ff9cd730"]]){
    const g=ctx.createRadialGradient(x,y,1,x,y,230);g.addColorStop(0,col);g.addColorStop(1,"transparent");pixel(0,0,g,W,170);
  }
  for(let i=0;i<340;i++) {
    const x=rnd()*W,y=rnd()*144;
    pixel(x,y,"rgba(225,245,255,"+(.14+rnd()*.7)+")");
    if(i%17===1){pixel(x-1,y,"#c4edff88",3);pixel(x,y-1,"#c4edff88",1,3);pixel(x,y,"white")}
  }
  for(const [x,y,l] of [[66,57,19],[293,47,28],[409,79,13],[139,94,27]]){
    for(let i=0;i<l;i++)pixel(x+i,y-i*.45,"rgba(155,255,239,"+(.8-i/l*.8)+")",2);
    pixel(x,y,"#ecfff9",2,2);
  }
  // Horizontal banks of clouds
  for(let i=0;i<56;i++){
    const x=rnd()*W, y=86+rnd()*69;
    for(let j=0;j<8;j++) pixel(x+rnd()*28,y+rnd()*5,"#ffcee411",Math.floor(4+rnd()*23),1+Math.floor(rnd()*2));
  }
  function tree(x,y,height,c){
    pixel(x,y-height,c,1,height);
    for(let k=2;k<height;k++){
      let wd=Math.floor((k/height)*height*.22*(1-(k%5)*.1)+rnd());
      pixel(x-wd,y-height+k,c,wd*2+1);
    }
  }
  for(let layer=0;layer<4;layer++){
    const col=["#59618c","#414974","#273657","#132540"][layer];
    let wobble=0;
    for(let x=0;x<W;x++){
      wobble=wobble*.96+rnd()*2-1;
      const dist=Math.abs(x-240)/240;
      const y=Math.min(173,Math.floor(141+layer*12-(47+layer*8)*dist+Math.sin(x*.051+layer*3)*8+Math.cos(x*.13+layer)*3+wobble));
      pixel(x,y,col,1,175-y);
      if(layer>1 && rnd()<.38)tree(x,y+3,Math.floor(3+rnd()*dist*layer*6),col);
      if(layer===0 && x%5===0)pixel(x,y+1,"#aa94ae",3);
    }
  }
  gradient(171,H,[[0,"#8888ad"],[.13,"#515c89"],[.5,"#24385c"],[1,"#0a162a"]]);
  for(let i=0;i<980;i++){
    const x=rnd()*W,y=171+rnd()*61;
    pixel(x,y,Math.abs(x-240)<rnd()*42?"#ffe4cc50":rnd()>.5?"#98daff27":"#101e3d55",1+Math.floor(rnd()*15));
  }
  for(const side of [0,1]){
    const p=(x,y,c,w=1,h=1)=>pixel(side?W-x-w:x,y,c,w,h);
    const colors=side?["#9d96fc","#595bbe","#383d83","#20245b","#141937"]:["#83f2ca","#33ad97","#216673","#153b50","#101f36"];
    for(let x=0;x<95;x+=3){
      const y=146+Math.floor(x*.61+Math.sin(x*.12)*4);
      p(x,y,"#0c1930",4,232-y);
      if(x%6===0)tree(side?W-x:x,y+3,Math.floor(10+rnd()*(95-x)*.52),"#0c1930");
    }
    // Moss-covered ledges with strata, vines and crystals
    for(let x=0;x<206;x+=3) {
      const d=Math.abs(x-111);
      const top=Math.round(169+d*d*.0012);
      const width=3+Math.floor(rnd()*3), bottom=194+Math.floor(rnd()*18)-Math.floor(d*.14);
      p(x,top,"#0b1329",width,bottom-top);
      p(x,top+1,colors[3],width,bottom-top-5);
      p(x,top+2,colors[2],width,Math.floor(rnd()*10)+5);
      p(x,top,colors[1],width,Math.floor(rnd()*4)+3);
      p(x,top-1,colors[0],width,2);
      if(rnd()<.3)p(x,top+4,colors[1],1,Math.floor(rnd()*20));
      if(d>49){
        p(x,top-1-rnd()*4,colors[1],1,5);
        if(rnd()<.35)p(x,top-5,colors[0],2,2);
      }
      if(x<168)p(x,bottom-4,"#0c172d",width,Math.max(2,Math.floor((168-x)*.7+(bottom%7))));
    }
    for(const [x,y,h] of [[34,175,19],[42,174,11],[181,175,8],[190,176,13],[197,176,6],[22,179,7]]){
      for(let j=0;j<h;j++){
        const wd=Math.min(3,1+Math.floor((h-j)/3));
        p(x-wd,y-j,colors[1],wd);p(x,y-j,colors[0],wd);p(x+wd-1,y-j,"#eefffe");
      }
    }
    for(let i=0;i<46;i++)p(rnd()*200,116+rnd()*81,colors[0],1,1);
  }
  gradient(193,H,[[0,"#09132300"],[1,"#080f1cdd"]]);
}
