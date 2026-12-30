'use strict';
const $ = id => document.getElementById(id);
const cities = Object.keys(DATA.locations);
const palette = ['#006f63','#bb4924','#7456a3','#397898'];
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const signed = n => (n > 0 ? '+' : '') + n.toFixed(2);
const selected = () => $('city').value;
const choose = (rows,c=selected()) => rows.filter(r=>r.city===c);
const paths = ['overview','regions','models','methods'];
const put = (id,html) => $(id).innerHTML=html;
const read = id => $(id).value;
const key = (text,color,dash=false) => '<span><i style="border-color:'+color+';border-top-style:'+(dash?'dashed':'solid')+'"></i>'+text+'</span>';
let metric='Mean', exportRows;
function summary(){
  const city=selected(), [lat,lon]=DATA.locations[city];
  put('place',city);
  put('position',lat.toFixed(2)+'° N　 '+lon.toFixed(2)+'° E');
  document.querySelectorAll('.map button').forEach(b=>b.setAttribute('aria-pressed',b.textContent===city));
  const s=choose(DATA.stats)[0], trend=choose(DATA.trends).find(r=>r.period==='Annual');
  const facts=[[s.mean.toFixed(1)+'°C','Mean temperature'],[signed(trend.slope)+'°C','Per decade'],[s.hot_days,'Days ≥35°C']];
  put('numbers',facts.map(([v,k])=>'<div><b>'+v+'</b><span>'+k+'</span></div>').join(''));
  const year=choose(DATA.panel).find(r=>r.period==='Annual'&&r.year===2025);
  put('story','In 2025, '+city+' was '+Math.abs(year.anomaly).toFixed(2)+'°C '+(year.anomaly>0?'above':'below')+' its 1991–2020 mean.');
}
function chart(id,labels,lines,{bars=false,fit=null,unit='°C'}={}){
  const el=$(id), w=el.clientWidth, h=id==='errors'?206:w<560?235:282, m=44, last=w-19, top=18, bottom=h-38;
  const all=lines.flatMap(l=>l.values).concat(fit||[]);
  if(bars)all.push(0);
  const low=Math.min(...all), high=Math.max(...all);
  let step=[.1,.2,.25,.5,1,2,3,4,5,8,10,15].find(v=>v>=(high-low)/5)||10;
  if(unit===' days')step=Math.max(1,Math.ceil(step));
  const min=Math.floor(low/step)*step,max=Math.ceil(high/step)*step+(low===high?step:0);
  const n=labels.length, dx=(last-m)/(n-(bars?0:1)), x=i=>m+dx*(i+(bars?.5:0));
  const y=v=>bottom-(v-min)/(max-min)*(bottom-top);
  const segment=(x1,y1,x2,y2,c,dash='')=>'<line x1="'+x1+'" x2="'+x2+'" y1="'+y1+'" y2="'+y2+'" stroke="'+c+'" stroke-dasharray="'+dash+'"/>';
  const label=(xx,yy,t,anchor='middle')=>'<text x="'+xx+'" y="'+yy+'" text-anchor="'+anchor+'" fill="#516867" font-size="12">'+t+'</text>';
  const path=(v,c,dash='')=>'<polyline points="'+v.map((a,i)=>x(i)+','+y(a)).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+(dash?2:2.5)+'" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>';
  let html='<svg width="100%" height="'+h+'" aria-hidden="true">';
  for(let v=min;v<=max+.00001;v+=step){
    html+=segment(m,y(v),last,y(v),Math.abs(v)<.001?'#92aaa6':'#dce4e1');
    html+=label(m-10,y(v)+4,+v.toFixed(2)+(unit==='°C'?'°':''),'end');
  }
  const skip=Math.ceil(n/(w/49));
  labels.forEach((v,i)=>{
    if(i===0||i===n-1||(i%skip===0 && (n-1-i)*dx>36))html+=label(x(i),bottom+23,v);
  });
  for(const l of lines){
    if(bars)l.values.forEach((v,i)=>{
      html+='<rect x="'+(x(i)-dx*.36)+'" y="'+Math.min(y(0),y(v))+'" width="'+dx*.72+'" height="'+Math.abs(y(v)-y(0))+'" fill="'+(v>=0?palette[1]:palette[3])+'"/>';
    });
    else {
      html+=path(l.values,l.color);
      if(lines.length===1)l.values.forEach((v,i)=>html+='<circle cx="'+x(i)+'" cy="'+y(v)+'" r="3.6" stroke="white" stroke-width="1.4" fill="'+l.color+'"/>');
    }
  }
  if(fit)html+=path(fit,palette[1],'7 5');
  el.innerHTML=html+'<g></g></svg><div class="tip" hidden aria-live="polite"></div>';
  const tip=el.lastChild, cursor=el.querySelector('g');
  let i=n-1;
  function inspect(k){
    i=Math.min(n-1,Math.max(0,k));
    cursor.innerHTML=segment(x(i),top,x(i),bottom,'#52706a','3 3')+lines.map(l=>'<circle cx="'+x(i)+'" cy="'+y(l.values[i])+'" r="5" fill="'+l.color+'" stroke="white" stroke-width="2"/>').join('');
    tip.hidden=false;
    tip.innerHTML='<b>'+labels[i]+'</b><br>'+lines.map(l=>l.name+' '+l.values[i].toFixed(unit===' days'?0:2)+unit).join('<br>');
    tip.style.left=Math.max(0,x(i)+(x(i)+tip.offsetWidth+15>w?-tip.offsetWidth-10:10))+'px';
  }
  el.onpointermove=el.onpointerdown=e=>inspect(Math.round((e.clientX-el.getBoundingClientRect().left-x(0))/dx));
  el.onfocus=()=>inspect(i);
  el.onblur=el.onpointerleave=()=>{tip.hidden=true;cursor.innerHTML=''};
  el.onkeydown=e=>{
    if(e.key==='Escape')el.onblur();
    if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();inspect(i+(e.key==='ArrowLeft'?-1:1))}
  };
}
function historyView(){
  const heat=metric==='Heat days',anom=metric==='Anomaly',period=read('period');
  $('period').disabled=heat;
  const rows=heat?choose(DATA.annual):choose(DATA.panel).filter(r=>r.period===period);
  const values=rows.map(r=>heat?r.hot:anom?r.anomaly:r.temp);
  const t=choose(DATA.trends).find(r=>r.period===period);
  const avg=values.reduce((a,b)=>a+b)/values.length;
  const fit=values.map((v,i)=>avg+t.slope*(i-(values.length-1)/2)/10);
  put('key',heat?key('Maximum ≥35°C',palette[1]):anom?key('Above normal',palette[1])+key('Below normal',palette[3]):
      key(selected()+' mean',palette[0])+key('Linear trend '+signed(t.slope)+'°C / decade',palette[1],true));
  chart('plot',rows.map(r=>r.year),[{name:selected(),color:palette[0],values}],{bars:heat||anom,fit:heat||anom?null:fit,unit:heat?' days':'°C'});
  put('note',heat?'Each qualifying day counts once.':anom?'Reference mean '+rows[0].normal.toFixed(2)+'°C · '+(period==='DJF'?'1992–2020':'1991–2020'):
      'Trend 95% interval　'+signed(t.low)+' to '+signed(t.high)+'°C per decade');
  exportRows=['city,year,period,'+(heat?'days_ge_35':anom?'anomaly_c':'mean_c'),...rows.map((r,i)=>[r.city,r.year,heat?'Annual':period,values[i]].join(','))];
}
function table(id,head,rows){
  const row=(r,tag)=>'<tr>'+r.map(v=>'<'+tag+'>'+v+'</'+tag+'>').join('')+'</tr>';
  put(id,'<table><thead>'+row(head,'th')+'</thead><tbody>'+rows.map(r=>row(r,'td')).join('')+'</tbody></table>');
}
function regions(){
  const monthly=read('regional')==='Monthly mean',field=read('regional')==='Annual anomaly'?'anomaly':'temp';
  const data=monthly?DATA.monthly:DATA.panel.filter(r=>r.period==='Annual');
  put('cities',cities.map((c,i)=>key(c,palette[i])).join(''));
  chart('regionalPlot',monthly?months:choose(data).map(r=>r.year),cities.map((c,i)=>({name:c,color:palette[i],values:choose(data,c).map(r=>r[field])})));
  table('heat',['City','1991–99','2000–09','2010–19','2020–25'],cities.map(c=>[c,...choose(DATA.heat,c).map(r=>r.per_year.toFixed(2))]));
  document.querySelectorAll('#heat td:not(:first-child)').forEach(td=>td.style.setProperty('--level',Number(td.textContent)/10));
}
function models(){
  const city=read('scope')==='Pooled'?'Pooled':selected(), protocol=read('protocol'),stage=read('stage');
  const rows=choose(DATA.scores,city).filter(r=>r.protocol===protocol&&r.stage===stage).sort((a,b)=>a.mae-b.mae);
  put('assumption',(city==='Pooled'?'All cities':city)+' · '+rows[0].n.toLocaleString('en-US')+' predictions. '+(protocol==='Archive'?'Latest temperature input is seven days before the target.':'Hypothetical access to the preceding day’s values before archive release.'));
  table('scores',['Model','MAE °C','RMSE °C','R²','Bias °C'],rows.map(r=>[r.model,r.mae.toFixed(3),r.rmse.toFixed(3),r.r2.toFixed(3),signed(r.bias)]));
  const best=rows.find(r=>['Climatology','Persistence'].includes(r.model));
  const worse=rows.filter(r=>r.mae>best.mae&&!['Climatology','Persistence'].includes(r.model));
  put('verdict',rows[0].model+' has the lowest MAE. '+(worse.length?best.model+' beats '+worse.map(r=>r.model).join(' and ')+'.':'All three fitted models beat both baselines on MAE.'));
  $('diagnostics').hidden=stage!=='Test';
  if(stage!=='Test')return;
  const selectRows=rows=>rows.filter(r=>r.protocol===protocol&&r.model==='Ridge'&&(city==='Pooled'||r.city===city));
  const avg=values=>values.reduce((a,b)=>a+b,0)/values.length;
  const errors=selectRows(DATA.residuals), imp=selectRows(DATA.importance);
  put('diag','Ridge diagnostics');
  chart('errors',months,[{name:'Bias',values:months.map((m,i)=>avg(errors.filter(r=>r.month===i+1).map(r=>r.bias))),color:palette[0]}],{bars:true});
  const ranks=[...new Set(imp.map(r=>r.feature))].map(k=>[k,avg(imp.filter(r=>r.feature===k).map(r=>r.delta_mae))]).sort((a,b)=>b[1]-a[1]);
  const names={tmax:'Latest high',tmin:'Latest low',tmean:'Latest mean',sin1:'Annual sine',cos1:'Annual cosine',sin2:'Half-year sine',cos2:'Half-year cosine',month_mean:'30-day mean',week_max_mean:'7-day mean high',week_max_sd:'7-day high SD',year:'Year',previous_max:'Prior high'};
  put('weights',ranks.slice(0,5).map(([k,v])=>'<div>'+names[k]+'<i style="width:'+Math.max(0,100*v/ranks[0][1])+'%"></i>'+v.toFixed(3)+'</div>').join(''));
}
function render(){
  const page=paths.includes(location.hash.slice(1))?location.hash.slice(1):'overview';
  paths.forEach(p=>{
    $(p).hidden=p!==page;
    const link=document.querySelector('nav a[href="#'+p+'"]');
    if(p===page)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');
  });
  summary();
  if(page==='overview')historyView();
  if(page==='regions')regions();
  if(page==='models')models();
}
document.querySelectorAll('nav a').forEach(a=>a.onclick=e=>{e.preventDefault();history.pushState(null,'',a.hash);render()});
window.onpopstate=render;
document.querySelectorAll('.map button').forEach(b=>b.onclick=()=>{$('city').value=b.textContent;render()});
document.querySelectorAll('select').forEach(s=>s.onchange=render);
document.querySelectorAll('#metric button').forEach(b=>b.onclick=()=>{
  metric=b.textContent;
  document.querySelectorAll('#metric button').forEach(c=>c.setAttribute('aria-pressed',b===c));
  historyView();
});
$('csv').onclick=()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([exportRows.join('\n')],{type:'text/csv'}));
  a.download=selected()+'-'+metric+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
window.onresize=render;
render();
