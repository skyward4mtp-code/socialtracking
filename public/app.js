const accounts = [
  {id:'facebook',name:'Facebook',handle:'@skywardmtp',url:'https://www.facebook.com/skywardmtp',color:'#1877f2',icon:'f'},
  {id:'instagram',name:'Instagram',handle:'@skyward.about.mtp',url:'https://www.instagram.com/skyward.about.mtp/',color:'#d74b92',icon:'◎'},
  {id:'threads',name:'Threads',handle:'@skyward.about.mtp',url:'https://www.threads.com/@skyward.about.mtp',color:'#586577',icon:'@'},
  {id:'tiktok',name:'TikTok',handle:'@skyward.about.mtp',url:'https://www.tiktok.com/@skyward.about.mtp',color:'#119b9b',icon:'♪'},
  {id:'x',name:'X',handle:'@skyward4mtp',url:'https://x.com/skyward4mtp',color:'#273649',icon:'𝕏'}
];

function normalize(rows){return accounts.map(a=>{const x=rows.find(r=>r.id===a.id)||{};return {...a,followers:null,updatedAt:null,postsAt:null,posts:[],history:[],...x,state:x.state==='stale'||(x.updatedAt&&Date.now()-Date.parse(x.updatedAt)>1800000)?'stale':x.state};});}
const $=id=>document.getElementById(id),nf=new Intl.NumberFormat('vi-VN');
let data=[],selected='facebook',busy=false;
const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const number=x=>x==null?'—':nf.format(x);
const date=x=>x?new Date(x).toLocaleString('vi-VN',{timeZone:'Asia/Bangkok',hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit',year:'numeric'}):'Chưa có dữ liệu';
function delta(a,days){if(a.followers==null||a.rounded)return null;const target=Date.parse(a.updatedAt)-days*86400000;const point=[...a.history].reverse().find(x=>Date.parse(x.at)<=target&&target-Date.parse(x.at)<=21600000);return point&&!point.rounded?a.followers-point.followers:null;}
const change=x=>x==null?'—':`<span class="${x>=0?'positive':'negative'}">${x>0?'+':''}${number(x)}</span>`;
const total=p=>[p.likes,p.comments,p.shares].every(x=>x!=null)?p.likes+p.comments+p.shares:null;
const er=a=>a.followers>0&&a.posts.length&&a.posts.every(p=>total(p)!=null)?a.posts.reduce((s,p)=>s+total(p),0)/a.posts.length/a.followers*100:null;
const follower=a=>(a.rounded?'≈ ':'')+number(a.followers);
const state=a=>a.state==='stale'?' · Dữ liệu cũ':a.followers==null?' · Chưa đọc được':'';
const percent=x=>x==null?'—':x.toLocaleString('vi-VN',{maximumFractionDigits:2})+'%';
const icon=a=>`<span class="icon" style="--accent:${a.color}">${a.icon}</span>`;
function draw(){
 $('cards').innerHTML=data.map(a=>`<a class="card" href="${a.url}" target="_blank" rel="noopener noreferrer"><div class="card-top">${icon(a)}<span class="arrow">↗</span></div><h3>${a.name}</h3><div class="number">${follower(a)}</div><div class="small">người theo dõi · ${change(delta(a,1))} / 24h</div></a>`).join('');
 $('overview-rows').innerHTML=data.map(a=>`<tr><td><a href="${a.url}" target="_blank" rel="noopener noreferrer">${icon(a)}<span><strong>${a.name} ↗</strong><small>${a.handle}</small></span></a></td><td><strong>${follower(a)}</strong></td><td>${change(delta(a,1))}</td><td>${change(delta(a,7))}</td><td>${percent(er(a))}</td><td class="small">${date(a.updatedAt)}${state(a)}</td></tr>`).join('');
 $('tabs').innerHTML=data.map(a=>`<button role="tab" id="tab-${a.id}" aria-controls="platform" aria-selected="${selected===a.id}" tabindex="${selected===a.id?0:-1}" data-id="${a.id}">${a.name}</button>`).join('');
 detail();
}
function detail(){const a=data.find(x=>x.id===selected);if(!a)return;$('platform').setAttribute('aria-labelledby',`tab-${a.id}`);
 let chart='<div class="empty"><b>↗</b><span>Hành trình bắt đầu từ điểm dữ liệu đầu tiên.</span><small>Biểu đồ xuất hiện khi có ít nhất 2 mốc ghi nhận.</small></div>';
 if(a.history.length>1){const h=a.history,min=Math.min(...h.map(x=>x.followers)),max=Math.max(...h.map(x=>x.followers)),start=Date.parse(h[0].at),end=Date.parse(h.at(-1).at);const points=h.map(x=>`${10+(Date.parse(x.at)-start)/(end-start||1)*580},${145-(x.followers-min)/(max-min||1)*125}`).join(' ');chart=`<div class="chart"><div class="small">${number(min)} – ${number(max)} follower</div><svg viewBox="0 0 600 170" role="img" aria-label="Biểu đồ follower ${a.name}"><path d="M10 145H590 M10 80H590 M10 20H590" stroke="var(--line)" fill="none"/><polyline points="${points}" fill="none" stroke="var(--blue)" stroke-width="3" stroke-linejoin="round"/></svg><div class="chart-labels"><span>${date(h[0].at)}</span><span>${date(h.at(-1).at)}</span></div></div>`;}
 $('platform').innerHTML=`<div class="detail-grid"><div class="panel"><div class="panel-title"><h3>Follower theo thời gian</h3><a class="small" href="${a.url}" target="_blank" rel="noopener noreferrer">${a.handle} ↗</a></div>${chart}</div><div class="panel"><div class="panel-title"><h3>${a.name} · Snapshot</h3></div><div class="stats-list"><div class="stats-line"><span>Người theo dõi</span><strong>${follower(a)}</strong></div><div class="stats-line"><span>Tăng 24 giờ</span><strong>${change(delta(a,1))}</strong></div><div class="stats-line"><span>Tăng 7 ngày</span><strong>${change(delta(a,7))}</strong></div><div class="stats-line"><span>ER · ${a.posts.length||5} bài gần nhất</span><strong>${percent(er(a))}</strong></div><p class="small">Ghi nhận: ${date(a.updatedAt)}${state(a)}</p></div></div></div><div class="panel"><div class="panel-title"><h3>Bài gần đây${a.posts.length?' · '+a.posts.length+' bài đọc được':''}</h3><span>${a.name} · bài ghi nhận: ${date(a.postsAt)}</span></div>${a.posts.length?`<div class="table-wrap"><table><thead><tr><th>Bài viết</th><th>Đăng lúc</th><th>Thích / cảm xúc</th><th>Bình luận</th><th>Chia sẻ / đăng lại</th><th>ER</th></tr></thead><tbody>${a.posts.map(p=>`<tr><td><a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">${esc(p.title)} ${p.permalink?'↗':'· Mở trang ↗'}</a></td><td>${date(p.at)}</td><td>${p.rounded?'≈ ':''}${number(p.likes)}</td><td>${p.rounded?'≈ ':''}${number(p.comments)}</td><td>${p.rounded?'≈ ':''}${number(p.shares)}</td><td>${percent(a.followers>0&&total(p)!=null?total(p)/a.followers*100:null)}</td></tr>`).join('')}</tbody></table></div>`:'<div class="empty"><b>☷</b><span>Chưa có dữ liệu bài viết từ nguồn.</span></div>'}</div>`;
}
$('tabs').addEventListener('click',e=>{const b=e.target.closest('[data-id]');if(b){selected=b.dataset.id;draw();$('tab-'+selected).focus();}});
$('tabs').addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();let i=data.findIndex(a=>a.id===selected);i=e.key==='Home'?0:e.key==='End'?data.length-1:(i+(e.key==='ArrowRight'?1:-1)+data.length)%data.length;selected=data[i].id;draw();$('tab-'+selected).focus();});
async function load(){if(busy)return;busy=true;$('refresh').disabled=true;try{const r=await fetch('data.json',{cache:'no-store',signal:AbortSignal.timeout(20000)});if(!r.ok)throw Error();const body=await r.json();data=normalize(body.accounts);body.status=data.some(a=>a.state==='stale')?'stale':data.every(a=>a.followers==null)?'unavailable':'ready';draw();$('status').textContent=({unconfigured:'○ Chờ kết nối nguồn dữ liệu tự động · 5 tài khoản đã sẵn sàng',unavailable:'○ Nguồn dữ liệu tạm thời không khả dụng',stale:'◷ Đang hiển thị bản lưu cũ · nguồn tạm gián đoạn',ready:'● Đã đọc dữ liệu thật · xem giờ cập nhật của từng nền tảng'})[body.status]||'Chưa có dữ liệu';}catch{$('status').textContent='○ Không thể tải số liệu. Bấm Làm mới để thử lại.';}finally{busy=false;$('refresh').disabled=false;}}
try{document.body.classList.toggle('dark',localStorage.getItem('skyward-social-theme')==='dark');}catch{}
$('theme').onclick=()=>{document.body.classList.toggle('dark');try{localStorage.setItem('skyward-social-theme',document.body.classList.contains('dark')?'dark':'light');}catch{}};
$('refresh').onclick=load;load();setInterval(()=>{if(!document.hidden)load();},900000);
