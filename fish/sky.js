/* The light in the tanks follows the real sun (Grayslake, IL): dawn, day, sunset, night. Works out the sun's height itself, no internet needed. */
(function(){
const LAT=42.34,LON=-88.04,R=Math.PI/180;
function sun(ms){const d=ms/864e5-10957.5,g=(357.529+.98560028*d)*R,q=280.459+.98564736*d,l=(q+1.915*Math.sin(g)+.02*Math.sin(2*g))*R,e=(23.439-.00000036*d)*R,ra=Math.atan2(Math.cos(e)*Math.sin(l),Math.cos(l)),dec=Math.asin(Math.sin(e)*Math.sin(l)),h=((18.697374558+24.06570982441908*d)*15+LON)*R-ra;return Math.asin(Math.sin(LAT*R)*Math.sin(dec)+Math.cos(LAT*R)*Math.cos(dec)*Math.cos(h))/R}
const ORDER=["dawn","day","sunset","night"],LOOK={
 day:{t:[1,1,1],f:[.022,.115,.145],n:0},dawn:{t:[.72,.62,.74],f:[.085,.075,.145],n:.1},sunset:{t:[.92,.62,.44],f:[.115,.060,.055],n:.1},night:{t:[.085,.165,.38],f:[.005,.014,.045],n:1}};
const force=(/[?&]sky=(dawn|day|sunset|night)/.exec(location.search)||[])[1];
function at(ms){const e=sun(ms),up=sun(ms+3e5)>e,p=force||(e>9?"day":e<-6?"night":up?"dawn":"sunset");return{p:p,dusk:!force&&(p==="dawn"||p==="sunset")?Math.max(0,Math.min(1,-e/6))*.5:0,sun:e}}
const base=(document.currentScript&&document.currentScript.src||"").replace(/sky\.js.*/,""),file=p=>base+"water"+(p==="day"?"":"-"+p);
let box=null,cur=null,now_="",next=null,shade=null,pv=null,fade=8,busy=0;
const K=window.TANKSKY={at,sun,pic:()=>file(at(Date.now()).p)+".jpg",t:[1,1,1],f:[.022,.115,.145],n:0,phase:"",
 start(v){box=v;cur=v;shade=document.createElement("div");shade.style.cssText="position:fixed;inset:0;background:#030818;opacity:0;transition:opacity 4s;pointer-events:none";v.after(shade);const a=at(Date.now());now_=K.phase=a.p;v.style.background="#04101c url("+file(a.p)+".jpg) 50% 100%/cover";v.poster=file(a.p)+".jpg";v.src=file(a.p)+".mp4";K.play();set(a,1);setInterval(tick,500)},
 play(){for(const v of[cur,next])if(v){const p=v.play();p&&p.catch&&p.catch(()=>{})}},
 stop(){for(const v of[cur,next])if(v){try{v.pause();v.removeAttribute("src");v.load()}catch(e){}}},
 /* shows the whole day in about 45 seconds, then goes back to the real time */
 day(){const i=ORDER.indexOf(K.phase);pv={q:[1,2,3,4].map(k=>ORDER[(i+k)%4]),t:0}}};
function set(a,r){const L=LOOK[a.p],k=1-a.dusk*.9;for(let i=0;i<3;i++){K.t[i]+=(L.t[i]*k-K.t[i])*r;K.f[i]+=(L.f[i]*k-K.f[i])*r}K.n+=(Math.max(L.n,a.dusk*1.3)-K.n)*r;shade.style.opacity=a.dusk}
function swap(p){if(busy)return;busy=Date.now();const v=cur.cloneNode(false);v.removeAttribute("id");v.className="sea2";const c=getComputedStyle(cur);v.style.cssText="position:fixed;inset:0;width:100%;height:100%;object-fit:cover;object-position:"+c.objectPosition+";pointer-events:none;opacity:0;transition:opacity "+fade+"s linear";v.muted=true;v.poster=file(p)+".jpg";v.src=file(p)+".mp4";next=v;cur.after(v);const from=cur;let went=false;
 const drop=()=>{v.remove();next=null;busy=0};v.onerror=()=>{if(!went)drop()};
 v.addEventListener("loadedmetadata",()=>{try{v.currentTime=from.currentTime%v.duration}catch(e){}},{once:true});
 v.addEventListener("playing",()=>{if(went)return;went=true;now_=K.phase=p;requestAnimationFrame(()=>requestAnimationFrame(()=>v.style.opacity=1));setTimeout(()=>{try{from.pause();from.removeAttribute("src");from.load()}catch(e){}from.remove();cur=v;next=null;busy=0},fade*1000+400)});
 setTimeout(()=>{if(!went&&next===v)drop()},25e3);K.play()}
function tick(){if(document.hidden)return;let a=at(Date.now());if(pv){fade=3;if(!pv.q.length&&Date.now()-pv.t>11e3)pv=null;else{if(!busy&&Date.now()-pv.t>11e3){pv.p=pv.q.shift();pv.t=Date.now()}a={p:pv.p||now_,dusk:0}}}if(!pv)fade=8;if(a.p!==now_)swap(a.p);set({p:now_,dusk:a.p===now_?a.dusk:0},pv?.16:.07)}
})();
