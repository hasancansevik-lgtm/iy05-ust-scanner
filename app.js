const defaults={prob:85,sample:30,limit:10,odds:1.30};
const get=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}};
let settings=get("scannerSettings",defaults), history=get("scannerHistory",[]);
const $=id=>document.getElementById(id);
function render(){
  $("prob").value=settings.prob;$("sample").value=settings.sample;$("limit").value=settings.limit;$("odds").value=settings.odds;
  $("dailyLimitView").textContent=settings.limit;$("countView").textContent=`${history.length} / 100`;
  const settled=history.filter(x=>x.result==="win"||x.result==="loss");
  $("rateView").textContent=settled.length?`${Math.round(settled.filter(x=>x.result==="win").length/settled.length*100)}%`:"—";
  $("historyCount").textContent=`${history.length} kayıt`;
  $("historyList").textContent=history.length?"Kayıtlar yüklendi.":"Henüz kayıt yok.";
}
document.querySelectorAll(".tab").forEach(btn=>btn.addEventListener("click",()=>{
 document.querySelectorAll(".tab,.panel").forEach(x=>x.classList.remove("active"));
 btn.classList.add("active");$(btn.dataset.tab).classList.add("active");
}));
$("saveSettings").addEventListener("click",()=>{
 const next={prob:+$("prob").value,sample:+$("sample").value,limit:+$("limit").value,odds:+$("odds").value};
 if(next.prob<50||next.prob>99||next.sample<5||next.sample>100||next.limit<1||next.limit>20||next.odds<1||!Object.values(next).every(Number.isFinite)){
  $("saveMsg").textContent="Lütfen geçerli değerler gir.";return;
 }
 settings=next;localStorage.setItem("scannerSettings",JSON.stringify(settings));$("saveMsg").textContent="Ayarlar bu cihaza kaydedildi.";render();
});
$("clearHistory").addEventListener("click",()=>{
 if(confirm("Bu cihazdaki tahmin geçmişi silinsin mi?")){history=[];localStorage.setItem("scannerHistory","[]");render();}
});
render();
if("serviceWorker" in navigator) window.addEventListener("load",()=>navigator.serviceWorker.register("./sw.js").catch(()=>{}));
async function loadScanResults(){
 const box=$("scanResults"), status=$("connectionStatus");
 try{
  const res=await fetch('./data/latest.json?ts='+Date.now(),{cache:'no-store'});
  if(!res.ok) throw new Error('Sonuç dosyası bulunamadı');
  const data=await res.json();
  if(data.status==='waiting_for_first_workflow_run') throw new Error('İlk otomatik tarama henüz çalışmadı');
  status.innerHTML='<i></i> Veri güncellendi';
  const date=data.date||'—';
  if(!data.picks?.length){
   box.innerHTML=`<div class="empty-icon">⌕</div><h3>Bugün kriterlere uyan maç yok</h3><p>${date} · ${data.fixtures_scanned||0} fikstür kontrol edildi.</p><b>Veri olmayan maçlar için tahmin üretilmedi.</b>`;
  }else{
   box.className='scan-results';
   box.innerHTML=`<p class="muted">${date} · ${data.picks.length} aday · Geçmiş frekans ortalaması</p>`+data.picks.map(m=>`<article class="match-card"><small>${m.league||'Lig'} · ${m.date?.replace('T',' ').slice(0,16)||''}</small><h3>${m.home} – ${m.away}</h3><div class="match-metric"><b>%${m.historical_rate}</b><span>İY gol geçmiş frekansı</span></div><p>Ev sahibi: %${m.home_rate} · Deplasman: %${m.away_rate}</p><small>Her takımın son ${m.sample_each} maçı · Oran: mevcut değil</small></article>`).join('');
  }
  const note=document.createElement('p'); note.className='footnote'; note.textContent=data.note||'Geçmiş frekans gelecek maç için garanti veya kalibre edilmiş olasılık değildir. Oran kaynağı bağlı değildir.'; box.appendChild(note);
 }catch(e){status.innerHTML='<i></i> İlk tarama bekleniyor';box.innerHTML=`<div class="empty-icon">⌕</div><h3>Henüz sonuç yok</h3><p>${e.message}. GitHub deposunda Actions bölümünden Daily Football Data iş akışını çalıştır.</p>`;}
}
loadScanResults();
