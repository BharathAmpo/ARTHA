const titles={overview:"System overview",artha:"ARTHA",performance:"Baseline performance",data:"Data health",operations:"Data operations",notes:"Project notes",stocks:"Stock explorer",models:"Model lab"};
const colors=["#47e6a0","#62a8ff","#ffca68","#cc8cff","#ff7f91"];
const rangeSessions={"1D":2,"1W":6,"1M":22,"3M":66,"6M":126,"1Y":253,"5Y":1261};
let dashboard=null,selectedRange="5Y",customRange=null,stockIndex=[],stockData=null,chartMode="comparative",notesData=null,equityWindow=null,stockWindow=null,equityRender=null,stockRender=null;
const percent=value=>`${value>=0?"+":""}${(value*100).toFixed(2)}%`;
const fileSize=bytes=>bytes>=1073741824?`${(bytes/1073741824).toFixed(2)} GB`:bytes>=1048576?`${(bytes/1048576).toFixed(1)} MB`:bytes>=1024?`${(bytes/1024).toFixed(1)} KB`:`${bytes} B`;
let companyIdentity=null;
function renderStockIdentityCounts(){
  if(!stockIndex.length)return;
  const symbols=new Set(stockIndex.map(row=>row.symbol)).size;
  const estimate=companyIdentity?.observed_tickers===symbols
    ? companyIdentity.observed_company_estimate
    : null;
  document.getElementById("stock-identity-counts").textContent=
    `${symbols.toLocaleString()} tickers · ${Number.isInteger(estimate)?`≈${estimate.toLocaleString()} companies`:"company count unavailable"}`;
}
function applyOperations(data){
  companyIdentity=data.company_identity;
  renderStockIdentityCounts();
  const summary=data.summary;document.getElementById("ops-downloaded").textContent=summary.downloaded_sessions.toLocaleString();document.getElementById("ops-range").textContent=`${data.download.start_date} to ${data.download.end_date}`;document.getElementById("ops-storage").textContent=fileSize(summary.data_bytes);document.getElementById("ops-files").textContent=summary.data_files.toLocaleString();document.getElementById("ops-ledger").textContent=summary.ledger_rows.toLocaleString();document.getElementById("ops-releases").textContent=`Combined from ${summary.release_files} release files`;document.getElementById("ops-generated").textContent=`Scanned ${new Date(data.generated_at).toLocaleString()}`;
  const membershipTotal = summary.membership_sessions;
  document.getElementById("ops-above-500").textContent = membershipTotal
    ? summary.sessions_above_500.toLocaleString()
    : "—";
  document.getElementById("ops-membership-total").textContent = membershipTotal
    ? `Of ${membershipTotal.toLocaleString()} sessions in the dashboard dataset · ledger under review`
    : "Membership counts unavailable";
  document.getElementById("ops-stages").innerHTML=data.stages.map(stage=>`<li class="${stage.status==='complete'?'done':stage.status==='attention'?'next':''}"><span>${stage.name}</span><small>${stage.detail}</small></li>`).join("");
  document.getElementById("ops-categories").innerHTML=data.categories.map(item=>`<div><span><strong>${item.name}</strong><small>${item.files.toLocaleString()} files</small></span><b>${fileSize(item.bytes)}</b></div>`).join("");
  document.getElementById("ops-recent-files").innerHTML=data.recent_files.map(item=>`<tr><td title="${item.path}">${item.path}</td><td>${fileSize(item.bytes)}</td><td>${new Date(item.modified).toLocaleString()}</td></tr>`).join("");
}
function refreshOperations(){return fetch(`operations.json?t=${Date.now()}`).then(response=>{if(!response.ok)throw new Error("Operations snapshot unavailable");return response.json()}).then(applyOperations)}
function renderNotesIndex(){
  if(!notesData)return;document.getElementById("notes-index").hidden=false;document.getElementById("notes-detail").hidden=true;document.getElementById("page-title").textContent="Project notes";document.getElementById("notes-grid").innerHTML=notesData.sections.map(section=>`<button class="note-card ${section.accent||''}" data-note="${section.id}"><span class="note-number">SECTION ${section.number}</span><h2>${section.title}</h2><p>${section.summary}</p><span class="tag">${section.status}</span></button>`).join("");document.querySelectorAll(".note-card").forEach(card=>card.addEventListener("click",()=>openNote(card.dataset.note)));
}
function noteBlock(block){
  const image=block.image?`<figure class="notes-figure"><img src="${block.image.src}" alt="${block.image.alt}" loading="lazy"><figcaption>${block.image.caption||block.image.alt}</figcaption></figure>`:"";const paragraphs=(block.paragraphs||[]).map(text=>`<p>${text}</p>`).join("");const bullets=block.bullets?`<ul>${block.bullets.map(text=>`<li>${text}</li>`).join("")}</ul>`:"";const formulas=(block.formulas||[]).map(text=>`<div class="formula">${text}</div>`).join("");const code=block.code?`<div class="notes-code">${block.code.join("\n")}</div>`:"";return `<section class="notes-block"><h2>${block.heading}</h2>${image}${paragraphs}${bullets}${formulas}${code}</section>`;
}
function openNote(id){
  const section=notesData?.sections.find(item=>item.id===id);if(!section)return;document.getElementById("notes-index").hidden=true;document.getElementById("notes-detail").hidden=false;document.getElementById("page-title").textContent=section.title;document.getElementById("notes-article").innerHTML=`<p class="eyebrow">SECTION ${section.number} · UPDATED ${notesData.updated.toUpperCase()}</p><h1>${section.title}</h1><p>${section.summary}</p>${section.details.map(noteBlock).join("")}`;window.scrollTo({top:0,behavior:"smooth"});
}
function renderRanking(id,rows){document.getElementById(id).innerHTML=rows.map((row,i)=>`<div class="rank-row"><span class="rank-num">${String(i+1).padStart(2,"0")}</span><strong>${row.symbol}</strong><span class="rank-return ${row.return<0?"down":""}">${percent(row.return)}</span></div>`).join("")}
function dateLabel(value){const d=new Date(`${value}T00:00:00`);return `${String(d.getDate()).padStart(2,"0")} ${d.toLocaleString("en",{month:"short"})}`}
function selectedDates(){
  const dates=dashboard.equity_curve.map(point=>point.date);
  if(customRange){const inside=dates.filter(day=>day>=customRange.start&&day<=customRange.end);if(!inside.length)return [];const firstIndex=dates.indexOf(inside[0]);return firstIndex>0?[dates[firstIndex-1],...inside]:inside}
  return dates.slice(-Math.min(rangeSessions[selectedRange]||dates.length,dates.length));
}
function normalizedPoints(points,dates){
  const wanted=new Set(dates),selected=points.filter(point=>wanted.has(point.date));if(!selected.length)return [];
  const base=selected[0].wealth;return selected.map(point=>({...point,wealth:point.wealth/base}));
}
function updateSelectedMetrics(points){
  if(!points.length)return;const base=points[0].wealth,last=points.at(-1).wealth,returns=points.slice(1).map((point,i)=>point.wealth/points[i].wealth-1);
  const mean=returns.reduce((a,b)=>a+b,0)/Math.max(returns.length,1),variance=returns.length>1?returns.reduce((a,b)=>a+(b-mean)**2,0)/(returns.length-1):0;
  let peak=1,drawdown=0;points.forEach(point=>{const value=point.wealth/base;peak=Math.max(peak,value);drawdown=Math.min(drawdown,value/peak-1)});
  document.getElementById("metric-return").textContent=percent(last/base-1);document.getElementById("metric-volatility").textContent=percent(Math.sqrt(variance*252)).replace("+","");document.getElementById("metric-drawdown").textContent=percent(drawdown);
  document.getElementById("metric-period").textContent=customRange?`${customRange.start} to ${customRange.end}`:`${selectedRange} selected period`;document.getElementById("metric-sessions").textContent=`${Math.max(points.length-1,1)}-session estimate`;
}
function visibleBounds(view,total,minSize){if(!view||view.total!==total)return {start:0,end:total,total};const size=Math.max(minSize,Math.min(total,view.end-view.start)),start=Math.max(0,Math.min(total-size,view.start));return {start,end:start+size,total}}
function zoomBounds(view,total,minSize,factor,anchor=.5){const current=visibleBounds(view,total,minSize),oldSize=current.end-current.start,newSize=Math.max(minSize,Math.min(total,Math.round(oldSize*factor))),focus=current.start+oldSize*anchor;let start=Math.round(focus-newSize*anchor);start=Math.max(0,Math.min(total-newSize,start));return {start,end:start+newSize,total}}
function panBounds(view,total,minSize,shift){const current=visibleBounds(view,total,minSize),size=current.end-current.start,start=Math.max(0,Math.min(total-size,current.start+shift));return {start,end:start+size,total}}
function tooltipPosition(event,wrap,tooltip){const rect=wrap.getBoundingClientRect(),left=Math.min(rect.width-tooltip.offsetWidth-8,Math.max(8,event.clientX-rect.left+14)),top=Math.min(rect.height-tooltip.offsetHeight-8,Math.max(8,event.clientY-rect.top+14));tooltip.style.left=`${left}px`;tooltip.style.top=`${top}px`}
function syncChartScroll(kind,bounds){
  const slider=document.getElementById(`${kind}-scroll`);
  slider.max=Math.max(0,bounds.total-(bounds.end-bounds.start));
  slider.value=bounds.start;
  slider.disabled=Number(slider.max)===0;
}
function setChartStart(kind,start){
  const state=kind==="equity"?equityRender:stockRender;
  if(!state)return;
  const {bounds}=state,size=bounds.end-bounds.start;
  const nextStart=Math.max(0,Math.min(start,bounds.total-size));
  const next={...bounds,start:nextStart,end:nextStart+size};
  if(kind==="equity"){equityWindow=next;renderChart()}else{stockWindow=next;renderStockChart()}
}
for(const kind of ["equity","stock"]){
  document.getElementById(`${kind}-scroll`).addEventListener("input",event=>setChartStart(kind,Number(event.target.value)));
}
const money=value=>value.toLocaleString("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2,signDisplay:"auto"});
function arthaSelectedPeriod(){
  if(!dashboard)return null;
  const dates=selectedDates();
  if(!dates.length)return null;
  const hasAnchor=customRange?dates[0]<customRange.start:dates[0]!==dashboard.equity_curve[0]?.date;
  const first=dates[hasAnchor?1:0],last=dates.at(-1);
  const curve=dashboard.strategy?.curve??[];
  const start=curve.findIndex(point=>point.date===first);
  const end=curve.findIndex(point=>point.date===last);
  if(start<0||end<start)return null;
  const base=curve[start-1]?.wealth??1;
  return {curve,start,end,base,first,last};
}
function renderArthaPnl(){
  const period=arthaSelectedPeriod();
  const capital=document.getElementById("artha-capital").valueAsNumber;
  const net=period?period.curve[period.end].wealth/period.base-1:NaN;
  const ending=capital*(1+net);
  const canScale=capital>=1&&Number.isFinite(ending);
  document.getElementById("artha-pnl-period").textContent=period
    ? `${period.first} to ${period.last} · ${(period.end-period.start+1).toLocaleString()} sessions`
    : "No strategy results for these dates";
  document.getElementById("artha-net-return").textContent=Number.isFinite(net)?percent(net):"—";
  document.getElementById("artha-net-pnl").textContent=canScale?money(capital*net):"—";
  document.getElementById("artha-ending-value").textContent=canScale?money(ending):"—";
}
document.getElementById("artha-capital").addEventListener("input",renderArthaPnl);
function renderChart(){
  if(!dashboard)return;renderArthaPnl();const baseDates=selectedDates();if(!baseDates.length){document.getElementById("equity-chart").textContent="No trading sessions in this range.";equityRender=null;syncChartScroll("equity",{total:0,start:0,end:0});return;}const bounds=visibleBounds(equityWindow,baseDates.length,3),dates=baseDates.slice(bounds.start,bounds.end);
  const arthaView=document.getElementById("artha").classList.contains("active");
  const host=document.getElementById("equity-chart"),w=Math.max(host.clientWidth,500),h=290,p={l:42,r:16,t:18,b:arthaView?46:32};
  const comparative=[{name:"ARTHA Equal Weight",points:dashboard.equity_curve,color:colors[0]},...Object.entries(dashboard.benchmarks).map(([name,points],i)=>({name,points,color:colors[i+1]}))];
  const stockCount=dashboard.strategy?.summary?.selected_stocks;
  const strategy=[{name:stockCount?`ARTHA Momentum ${stockCount} · net`:"ARTHA Momentum · net",points:dashboard.strategy?.curve||[],color:colors[0]},{name:"ARTHA Equal Weight",points:dashboard.equity_curve,color:colors[1]},{name:"Nifty 500",points:dashboard.benchmarks["Nifty 500"]||[],color:colors[2]}];
  const raw=arthaView?strategy.slice(0,2):chartMode==="strategy"?strategy:comparative,series=raw.map(item=>({...item,points:normalizedPoints(item.points,dates)}));if(!arthaView)updateSelectedMetrics(series[0].points);
  document.getElementById("growth-title").textContent=chartMode==="strategy"?"Strategy vs benchmarks":"Comparative growth";document.getElementById("growth-eyebrow").textContent=chartMode==="strategy"?"WALK-FORWARD · AFTER COSTS":"PORTFOLIO VS PRICE INDICES";
  const values=series.flatMap(item=>item.points.map(point=>point.wealth)),min=Math.min(...values)-.005,max=Math.max(...values)+.005,x=i=>p.l+i*(w-p.l-p.r)/Math.max(dates.length-1,1),y=v=>p.t+(max-v)*(h-p.t-p.b)/Math.max(max-min,.001);
  let grid="";for(let i=0;i<4;i++){const v=min+(max-min)*i/3;grid+=`<line class="chart-grid" x1="${p.l}" y1="${y(v)}" x2="${w-p.r}" y2="${y(v)}"/><text class="axis-label" x="0" y="${y(v)+4}">${v.toFixed(2)}</text>`}
  const lines=series.map(item=>{const byDate=new Map(item.points.map(point=>[point.date,point.wealth]));const points=dates.map((day,i)=>byDate.has(day)?`${x(i)},${y(byDate.get(day))}`:null).filter(Boolean).join(" ");return `<polyline class="chart-line" style="stroke:${item.color}" points="${points}"/>`}).join("");
  if(arthaView){
    document.getElementById("growth-title").textContent="ARTHA strategy vs equal weight";
    document.getElementById("growth-eyebrow").textContent="HISTORICAL SIMULATION";
  }
  document.getElementById("session-marker-label").textContent=arthaView
    ?"Mark gains (▲) and losses (▼) · upper row: strategy · lower row: equal weight"
    :"Mark positive equal-weight sessions (▲)";
  const showPositive=document.getElementById("positive-sessions").checked;
  const markerWidth=Math.min(4,Math.max(0.4,(w-p.l-p.r)/dates.length*.4));
  const markerY=h-p.b+4;
  const markerSeries=arthaView?raw:[comparative[0]];
  const markers=showPositive?markerSeries.map((item,row)=>{
    const returns=new Map(item.points.map(point=>[point.date,point.return]));
    return dates.map((day,i)=>{
      const value=returns.get(day);
      if(!value||(!arthaView&&value<0)||(customRange&&day<customRange.start))return "";
      const center=x(i),top=markerY+row*9;
      const tip=value>0?top:top+5,base=value>0?top+5:top;
      return `<path fill="${value>0?colors[0]:colors[4]}" d="M${center} ${tip} L${center-markerWidth} ${base} H${center+markerWidth} Z"/>`;
    }).join("");
  }).join(""):"";
  const step=Math.max(Math.floor((dates.length-1)/4),1),labelIndices=[0,step,step*2,step*3,dates.length-1].filter((v,i,a)=>v<dates.length&&a.indexOf(v)===i),labels=labelIndices.map(i=>`<text class="axis-label" x="${x(i)-16}" y="${h-7}">${dateLabel(dates[i])}</text>`).join("");
  host.innerHTML=`<svg width="100%" height="100%" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">${grid}${lines}${markers}${labels}<line id="equity-crosshair" class="chart-crosshair" x1="0" y1="${p.t}" x2="0" y2="${h-p.b}" hidden/></svg>`;document.getElementById("chart-legend").innerHTML=series.map(item=>`<span style="--series-color:${item.color}">${item.name}</span>`).join("");equityRender={baseDates,bounds,dates,series,w,h,p,x};
  syncChartScroll("equity",bounds);
}
document.getElementById("positive-sessions").addEventListener("change",renderChart);
function renderStockChart(){
  if(!stockData)return;const count=Number(document.getElementById("stock-range").value),mode=document.getElementById("price-mode").value,baseRows=stockData.candles.slice(-count),bounds=visibleBounds(stockWindow,baseRows.length,8),rows=baseRows.slice(bounds.start,bounds.end),host=document.getElementById("stock-chart"),w=Math.max(host.clientWidth,600),h=430,p={l:58,r:18,t:18,b:34},volumeHeight=82,priceBottom=h-p.b-volumeHeight-14;
  const prices=rows.flatMap(row=>row[mode].slice(0,4)),min=Math.min(...prices),max=Math.max(...prices),pad=Math.max((max-min)*.06,.01),low=min-pad,high=max+pad,x=i=>p.l+(i+.5)*(w-p.l-p.r)/rows.length,y=value=>p.t+(high-value)*(priceBottom-p.t)/(high-low),maxVolume=Math.max(...rows.map(row=>row.volume),1),volumeY=value=>h-p.b-value/maxVolume*volumeHeight,candleWidth=Math.max(1.5,Math.min(9,(w-p.l-p.r)/rows.length*.62));
  let grid="";for(let i=0;i<5;i++){const value=low+(high-low)*i/4;grid+=`<line class="chart-grid" x1="${p.l}" y1="${y(value)}" x2="${w-p.r}" y2="${y(value)}"/><text class="axis-label" x="2" y="${y(value)+4}">₹${value.toFixed(value<100?2:0)}</text>`}
  const candles=rows.map((row,i)=>{const [open,dayHigh,dayLow,close]=row[mode],gain=close>=open,color=gain?"#47e6a0":"#ff6f78",top=Math.min(y(open),y(close)),body=Math.max(Math.abs(y(open)-y(close)),1),cx=x(i),volumeTop=volumeY(row.volume),action=row.action?`<circle cx="${cx}" cy="${Math.max(y(dayHigh)-7,7)}" r="3.5" fill="#ffca68"><title>${row.action}</title></circle>`:"";return `<line x1="${cx}" y1="${y(dayHigh)}" x2="${cx}" y2="${y(dayLow)}" stroke="${color}"/><rect x="${cx-candleWidth/2}" y="${top}" width="${candleWidth}" height="${body}" fill="${color}"/><rect x="${cx-candleWidth/2}" y="${volumeTop}" width="${candleWidth}" height="${h-p.b-volumeTop}" fill="${color}" opacity=".34"/>${action}`}).join("");
  const labelStep=Math.max(Math.floor(rows.length/4),1),labels=[0,labelStep,labelStep*2,labelStep*3,rows.length-1].filter((v,i,a)=>v<rows.length&&a.indexOf(v)===i).map(i=>`<text class="axis-label" x="${x(i)-18}" y="${h-8}">${dateLabel(rows[i].date)}</text>`).join("");host.innerHTML=`<svg width="100%" height="100%" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">${grid}<line class="chart-grid" x1="${p.l}" y1="${priceBottom+7}" x2="${w-p.r}" y2="${priceBottom+7}"/>${candles}${labels}<line id="stock-crosshair" class="chart-crosshair" x1="0" y1="${p.t}" x2="0" y2="${h-p.b}" hidden/></svg>`;stockRender={baseRows,bounds,rows,w,h,p,x,mode};
  syncChartScroll("stock",bounds);
  let wealth=1,peak=1,drawdown=0;rows.forEach(row=>{wealth*=1+row.return;peak=Math.max(peak,wealth);drawdown=Math.min(drawdown,wealth/peak-1)});const last=rows.at(-1);document.getElementById("stock-symbol").textContent=stockData.symbol;document.getElementById("stock-series").textContent=`${last.series} series · ${rows.length} sessions`;document.getElementById("stock-return").textContent=percent(wealth-1);document.getElementById("stock-return").className=wealth<1?"negative":"";document.getElementById("stock-close").textContent=`₹${last.adjusted[3].toLocaleString("en-IN",{maximumFractionDigits:2})}`;document.getElementById("stock-date").textContent=`Latest candle · ${last.date}`;document.getElementById("stock-drawdown").textContent=percent(drawdown);document.getElementById("stock-drawdown").className="negative";document.getElementById("stock-chart-title").textContent=`${stockData.symbol} · ${mode==="adjusted"?"adjusted":"raw"} candles`;
}
async function loadStock(symbol){
  const item=stockIndex.find(row=>row.symbol===symbol.trim().toUpperCase());if(!item)return;stockData=await fetch(`stocks/${item.file}`).then(response=>response.json());stockWindow=null;document.getElementById("stock-search").value=item.symbol;renderStockChart();
}
function initializeStockExplorer(index){
  stockIndex=index;document.getElementById("stock-symbols").innerHTML=index.map(row=>`<option value="${row.symbol}"></option>`).join("");document.getElementById("stock-tape").innerHTML=[...index].sort((a,b)=>b.period_return-a.period_return).map(row=>`<button class="stock-chip ${row.period_return<0?"loss":""}" data-symbol="${row.symbol}"><strong>${row.symbol}</strong><span>${percent(row.period_return)}</span></button>`).join("");document.querySelectorAll(".stock-chip").forEach(button=>button.addEventListener("click",()=>loadStock(button.dataset.symbol)));loadStock(index.find(row=>row.symbol==="RELIANCE")?.symbol||index[0].symbol);
}
function applySnapshot(data){
  dashboard=data;document.getElementById("snapshot-label").textContent=`Dataset · ${data.summary.start_date} to ${data.summary.end_date}`;document.getElementById("metric-coverage").textContent=data.quality.symbols.toLocaleString();document.getElementById("benchmark-count").textContent=`${Object.keys(data.benchmarks).length} series in the dashboard dataset`;document.getElementById("pipeline-summary").textContent=`${data.quality.sessions} sessions processed · ${data.quality.output_rows.toLocaleString()} adjusted candles · ${data.quality.missing_numeric_values} missing values`;
  const capital=document.getElementById("artha-capital");
  if(!capital.value)capital.value=data.strategy?.summary?.starting_capital??data.cost_scenarios?.buy_and_hold?.starting_capital??"";
  renderArthaPnl();
  document.getElementById("perf-positive").textContent=data.summary.positive_sessions.toLocaleString();document.getElementById("perf-session-count").textContent=`of ${data.summary.sessions.toLocaleString()} sessions`;document.getElementById("perf-winning").textContent=data.summary.winning_stocks.toLocaleString();document.getElementById("perf-symbol-count").textContent=`of ${data.summary.symbols.toLocaleString()} observed symbols`;document.getElementById("perf-median").textContent=percent(data.summary.median_stock_return);document.getElementById("perf-window").textContent=`${data.summary.start_date} to ${data.summary.end_date}`;document.getElementById("perf-worst").textContent=percent(data.summary.worst_session_return);
  document.getElementById("health-rows").textContent=data.quality.output_rows.toLocaleString();document.getElementById("health-coverage").textContent=`${data.quality.symbols.toLocaleString()} historical symbols across ${data.quality.sessions.toLocaleString()} sessions`;document.getElementById("health-missing").textContent=data.quality.missing_numeric_values.toLocaleString();document.getElementById("health-duplicates").textContent=data.quality.duplicate_symbol_sessions.toLocaleString();document.getElementById("health-extremes").textContent=data.quality.extreme_return_rows.toLocaleString();document.getElementById("health-sessions").textContent=data.quality.sessions.toLocaleString();document.getElementById("health-zero-volume").textContent=data.quality.zero_volume_rows.toLocaleString();document.getElementById("health-series").textContent=data.quality.series_changes.toLocaleString();document.getElementById("health-review-title").textContent=`${data.quality.extreme_return_rows.toLocaleString()} extreme moves`;
  for(const id of ["range-start","range-end"]){const input=document.getElementById(id);input.min=data.summary.start_date;input.max=data.summary.end_date}document.getElementById("range-start").value=data.summary.start_date;document.getElementById("range-end").value=data.summary.end_date;
  const labels={buy_and_hold:"Buy-and-hold",weekly:"Weekly rebalance",monthly:"Monthly rebalance"};document.getElementById("cost-scenarios").innerHTML=Object.entries(data.cost_scenarios||{}).map(([name,item])=>`<div><span>${labels[name]||name} · net ${percent(item.net_return)}</span><strong>₹${Math.round(item.total_cost_rupees).toLocaleString("en-IN")} costs</strong></div>`).join("");renderRanking("leaders",data.leaders);renderRanking("laggards",data.laggards);renderChart();
}
function arthaDailyPnl(date){
  const period=arthaSelectedPeriod();
  const index=period?.curve.findIndex(point=>point.date===date)??-1;
  if(!period||index<period.start||index>period.end)return "";
  const previous=period.curve[index-1]?.wealth??1;
  const current=period.curve[index].wealth;
  const change=current/previous-1;
  const capital=document.getElementById("artha-capital").valueAsNumber;
  const pnl=capital*(current-previous)/period.base;
  return `<span><i>ARTHA daily net P/L</i><b>${capital>=1&&Number.isFinite(pnl)?money(pnl)+" · ":""}${percent(change)}</b></span>`;
}
function showEquityTooltip(event){if(!equityRender)return;const host=document.getElementById("equity-chart"),rect=host.getBoundingClientRect(),{dates,series,w,p,x}=equityRender,localX=(event.clientX-rect.left)*w/rect.width,index=Math.max(0,Math.min(dates.length-1,Math.round((localX-p.l)/(w-p.l-p.r)*Math.max(dates.length-1,1)))),date=dates[index],tooltip=document.getElementById("equity-tooltip"),crosshair=document.getElementById("equity-crosshair");tooltip.innerHTML=`<strong>${date}</strong>${series.map(item=>{const point=item.points.find(row=>row.date===date),dailyReturn=item.points.find(row=>row.date===date)?.return;return `<span><i style="color:${item.color}">${item.name}</i><b>${point?`${point.wealth.toFixed(3)} (${percent(point.wealth-1)})${Number.isFinite(dailyReturn)?` · Day ${percent(dailyReturn)}`:""}`:"—"}</b></span>`}).join("")}`;if(document.getElementById("artha").classList.contains("active"))tooltip.insertAdjacentHTML("beforeend",arthaDailyPnl(date));tooltip.hidden=false;if(crosshair){crosshair.hidden=false;crosshair.setAttribute("x1",x(index));crosshair.setAttribute("x2",x(index))}tooltipPosition(event,host.parentElement,tooltip)}
function showStockTooltip(event){if(!stockRender)return;const host=document.getElementById("stock-chart"),rect=host.getBoundingClientRect(),{rows,w,p,x,mode}=stockRender,localX=(event.clientX-rect.left)*w/rect.width,index=Math.max(0,Math.min(rows.length-1,Math.floor((localX-p.l)/(w-p.l-p.r)*rows.length))),row=rows[index],values=row[mode],tooltip=document.getElementById("stock-tooltip"),crosshair=document.getElementById("stock-crosshair");if(!row)return;tooltip.innerHTML=`<strong>${row.date} · ${stockData.symbol}</strong><span><i>Open</i><b>₹${values[0].toLocaleString("en-IN")}</b></span><span><i>High</i><b>₹${values[1].toLocaleString("en-IN")}</b></span><span><i>Low</i><b>₹${values[2].toLocaleString("en-IN")}</b></span><span><i>Close</i><b>₹${values[3].toLocaleString("en-IN")}</b></span><span><i>Daily return</i><b>${percent(row.return)}</b></span><span><i>Volume</i><b>${row.volume.toLocaleString("en-IN")}</b></span>${row.action?`<span><i>Action</i><b>${row.action}</b></span>`:""}`;tooltip.hidden=false;if(crosshair){crosshair.hidden=false;crosshair.setAttribute("x1",x(index));crosshair.setAttribute("x2",x(index))}tooltipPosition(event,host.parentElement,tooltip)}
function hideTooltip(kind){document.getElementById(`${kind}-tooltip`).hidden=true;const line=document.getElementById(`${kind}-crosshair`);if(line)line.hidden=true}
function bindInteractiveChart(kind){const host=document.getElementById(kind==="equity"?"equity-chart":"stock-chart"),render=()=>kind==="equity"?equityRender:stockRender,redraw=()=>kind==="equity"?renderChart():renderStockChart(),min=kind==="equity"?3:8,show=kind==="equity"?showEquityTooltip:showStockTooltip;let drag=null;
  host.addEventListener("wheel",event=>{const state=render();if(!state)return;event.preventDefault();if(event.shiftKey||Math.abs(event.deltaX)>Math.abs(event.deltaY)){const direction=Math.sign(event.deltaX||event.deltaY);setChartStart(kind,state.bounds.start+direction*Math.max(1,Math.round((state.bounds.end-state.bounds.start)/8)));return;}const rect=host.getBoundingClientRect(),anchor=Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),next=zoomBounds(kind==="equity"?equityWindow:stockWindow,state.baseDates?.length||state.baseRows.length,min,event.deltaY<0?.72:1.38,anchor);if(kind==="equity")equityWindow=next;else stockWindow=next;redraw()},{passive:false});
  host.addEventListener("pointerdown",event=>{const state=render();if(!state||event.pointerType==="touch")return;drag={x:event.clientX,bounds:{...state.bounds}};host.setPointerCapture(event.pointerId);host.parentElement.classList.add("dragging")});
  host.addEventListener("pointermove",event=>{if(event.pointerType==="touch")return;if(!drag){show(event);return}const state=render(),total=state.baseDates?.length||state.baseRows.length,size=drag.bounds.end-drag.bounds.start,shift=Math.round(-(event.clientX-drag.x)/host.clientWidth*size),next=panBounds(drag.bounds,total,min,shift);if(kind==="equity")equityWindow=next;else stockWindow=next;redraw()});
  const stop=()=>{drag=null;host.parentElement.classList.remove("dragging")};host.addEventListener("pointerup",stop);host.addEventListener("pointercancel",stop);host.addEventListener("pointerleave",()=>{if(!drag)hideTooltip(kind)});
  bindTouchChart(host,kind,render,redraw,show,min);
}
function bindTouchChart(host,kind,render,redraw,show,min){
  let gesture=null;
  const distance=(a,b)=>Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY);
  const begin=touches=>{
    const state=render();
    if(!state||!touches.length)return null;
    const [first,second]=Array.from(touches);
    const rect=host.getBoundingClientRect();
    const plotLeft=rect.left+state.p.l/state.w*rect.width;
    const plotWidth=Math.max(1,(state.w-state.p.l-state.p.r)/state.w*rect.width);
    const midpoint=second?(first.clientX+second.clientX)/2:first.clientX;
    return {bounds:{...state.bounds},x:first.clientX,y:first.clientY,plotLeft,plotWidth,
      anchor:Math.max(0,Math.min(1,(midpoint-plotLeft)/plotWidth)),
      span:second?Math.max(1,distance(first,second)):1,mode:second?"pinch":"pending"};
  };
  host.addEventListener("touchstart",event=>{
    gesture=begin(event.touches);
    if(gesture?.mode==="pinch"&&event.cancelable)event.preventDefault();
  },{passive:false});
  host.addEventListener("touchmove",event=>{
    if(!gesture||!event.touches.length||gesture.mode==="page")return;
    const [first,second]=Array.from(event.touches);
    const {bounds,plotWidth}=gesture,size=bounds.end-bounds.start;
    let next;
    if(second){
      if(gesture.mode!=="pinch")gesture=begin(event.touches);
      const pinchRatio=gesture.span/Math.max(1,distance(first,second));
      // A short pinch should produce a visible change even on a small screen.
      const zoomed=zoomBounds(gesture.bounds,bounds.total,Math.min(min,bounds.total),
        pinchRatio**4,gesture.anchor);
      const midpoint=(first.clientX+second.clientX)/2;
      const shift=Math.round((gesture.anchor-(midpoint-gesture.plotLeft)/plotWidth)*(zoomed.end-zoomed.start));
      next=panBounds(zoomed,bounds.total,Math.min(min,bounds.total),shift);
    }else{
      const dx=first.clientX-gesture.x,dy=first.clientY-gesture.y;
      if(gesture.mode==="pending"){
        if(Math.max(Math.abs(dx),Math.abs(dy))<8)return;
        gesture.mode=Math.abs(dx)>Math.abs(dy)?"pan":"page";
      }
      if(gesture.mode!=="pan")return;
      next=panBounds(bounds,bounds.total,Math.min(min,bounds.total),Math.round(-dx/plotWidth*size));
    }
    if(event.cancelable)event.preventDefault();
    hideTooltip(kind);
    if(kind==="equity")equityWindow=next;else stockWindow=next;
    redraw();
  },{passive:false});
  host.addEventListener("touchend",event=>{
    if(event.touches.length){gesture=begin(event.touches);if(gesture)gesture.mode="pan";return;}
    if(gesture?.mode==="pending"&&event.changedTouches.length)show(event.changedTouches[0]);
    gesture=null;
  });
  host.addEventListener("touchcancel",()=>{gesture=null;hideTooltip(kind)});
}
function zoomChart(kind,factor){const state=kind==="equity"?equityRender:stockRender;if(!state)return;const total=state.baseDates?.length||state.baseRows.length,next=zoomBounds(kind==="equity"?equityWindow:stockWindow,total,kind==="equity"?3:8,factor,.5);if(kind==="equity"){equityWindow=next;renderChart()}else{stockWindow=next;renderStockChart()}}
bindInteractiveChart("equity");bindInteractiveChart("stock");document.getElementById("equity-zoom-in").addEventListener("click",()=>zoomChart("equity",.72));document.getElementById("equity-zoom-out").addEventListener("click",()=>zoomChart("equity",1.38));document.getElementById("equity-reset").addEventListener("click",()=>{equityWindow=null;renderChart()});document.getElementById("stock-zoom-in").addEventListener("click",()=>zoomChart("stock",.72));document.getElementById("stock-zoom-out").addEventListener("click",()=>zoomChart("stock",1.38));document.getElementById("stock-reset").addEventListener("click",()=>{stockWindow=null;renderStockChart()});
document.querySelectorAll(".range-controls button[data-range]").forEach(button=>button.addEventListener("click",()=>{selectedRange=button.dataset.range;customRange=null;equityWindow=null;document.querySelectorAll(".range-controls button[data-range]").forEach(item=>item.classList.toggle("active",item===button));renderChart()}));
document.getElementById("apply-custom").addEventListener("click",()=>{const start=document.getElementById("range-start").value,end=document.getElementById("range-end").value;if(start&&end&&start<=end){customRange={start,end};equityWindow=null;document.querySelectorAll(".range-controls button[data-range]").forEach(item=>item.classList.remove("active"));renderChart()}});
document.getElementById("load-stock").addEventListener("click",()=>loadStock(document.getElementById("stock-search").value));document.getElementById("stock-search").addEventListener("keydown",event=>{if(event.key==="Enter")loadStock(event.target.value)});document.getElementById("stock-range").addEventListener("change",()=>{stockWindow=null;renderStockChart()});document.getElementById("price-mode").addEventListener("change",renderStockChart);
document.getElementById("dashboard-chart-select").addEventListener("change",event=>{if(event.target.value==="stocks"){document.querySelector('.nav-item[data-view="stocks"]').click();return}chartMode=event.target.value;document.querySelector('.nav-item[data-view="overview"]').click();renderChart()});
document.querySelectorAll(".nav-item").forEach(button=>button.addEventListener("click",()=>{document.querySelectorAll(".nav-item,.view").forEach(el=>el.classList.remove("active"));button.classList.add("active");document.getElementById(button.dataset.view).classList.add("active");document.getElementById("page-title").textContent=titles[button.dataset.view];if(button.dataset.view==="overview"||button.dataset.view==="artha"){const panel=document.getElementById("portfolio-chart-panel");if(button.dataset.view==="artha")document.getElementById("artha-chart-slot").append(panel);else document.querySelector("#overview .two-one").prepend(panel);setTimeout(renderChart,0);}if(button.dataset.view==="notes")renderNotesIndex()}));
document.getElementById("refresh-button").addEventListener("click",async()=>{const button=document.getElementById("refresh-button");button.textContent="Refreshing…";try{applySnapshot(await fetch(`data.json?t=${Date.now()}`).then(response=>{if(!response.ok)throw new Error("Snapshot unavailable");return response.json()}));await refreshOperations();button.textContent="View refreshed"}catch{button.textContent="Refresh failed"}setTimeout(()=>button.textContent="Refresh view",1400)});
fetch("data.json").then(response=>{if(!response.ok)throw new Error("Snapshot unavailable");return response.json()}).then(applySnapshot).catch(()=>{document.getElementById("refresh-button").textContent="Snapshot unavailable"});window.addEventListener("resize",renderChart);
fetch("stocks/index.json").then(response=>response.json()).then(index=>{initializeStockExplorer(index);renderStockIdentityCounts()});window.addEventListener("resize",renderStockChart);
refreshOperations().catch(()=>{document.getElementById("ops-generated").textContent="Snapshot unavailable"});
document.getElementById("notes-back").addEventListener("click",renderNotesIndex);fetch("notes.json?v=5",{cache:"no-store"}).then(response=>{if(!response.ok)throw new Error(`Notes unavailable (${response.status})`);return response.json()}).then(data=>{notesData=data;const activeView=document.querySelector(".nav-item.active").dataset.view;renderNotesIndex();if(activeView!=="notes")document.getElementById("page-title").textContent=titles[activeView]}).catch(error=>{document.getElementById("notes-grid").innerHTML=`<div class="alert warning"><strong>Notes unavailable</strong><p>${error.message}. Restart the dashboard server and refresh this page.</p></div>`});
