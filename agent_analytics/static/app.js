"use strict";
const $ = id => document.getElementById(id);
const integer = n => Number(n).toLocaleString("en-US");
const pct = n => Number(n).toFixed(1) + "%";
const usd = n => "$" + Number(n).toFixed(2);
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function empty(id, msg) { $(id).replaceChildren(el("p", msg, "empty")); }
function bar(parent, name, value, fraction, style) {
  const item=el("div",undefined,"bar-item "+(style||""));
  const label=el("div",undefined,"bar-label");
  label.append(el("span",name),el("strong",value));
  const track=el("div",undefined,"track"), fill=el("div",undefined,"fill");
  // Use a width attribute on an inert progress element, not inline CSS.
  const progress=document.createElement("progress");
  progress.max=100; progress.value=Math.max(0,Math.min(100,fraction)); progress.setAttribute("aria-label",name);
  track.append(progress); item.append(label,track); parent.append(item);
}
function render(data) {
  const t=data.totals;
  $("kpis").replaceChildren();
  for (const [label,value,caption] of [
    ["Task starts",integer(t.started),"Reported starts"],
    ["Task completion",pct(t.completion_pct),integer(t.completed)+" completed"],
    ["Conversion",pct(t.conversion_pct),integer(t.converted)+" converted"],
    ["Reported cost",usd(t.cost_usd),integer(t.tokens)+" tokens"]]) {
    const card=el("article",undefined,"kpi"); card.append(el("p",label),el("strong",value),el("small",caption)); $("kpis").append(card);
  }
  $("trend").replaceChildren();
  const max=Math.max(1,...data.days.map(d=>d.started));
  // SVG is constructed from numeric values and static labels, never parsed as HTML.
  const ns="http://www.w3.org/2000/svg";
  const chart=document.createElementNS(ns,"svg"); chart.setAttribute("viewBox","0 0 480 180");chart.setAttribute("width","100%");chart.setAttribute("height","180");chart.setAttribute("role","img");chart.setAttribute("aria-label","Daily task starts and completions");
  const step=480/Math.max(1,data.days.length);
  data.days.forEach((day,i)=>[day.started,day.completed].forEach((v,j)=>{
    const r=document.createElementNS(ns,"rect"),height=v/max*166;
    for(const [key,val] of Object.entries({x:i*step+j*step*.4,y:180-height,width:step*.36,height,rx:2,fill:j?"#1ca69b":"#4169e1"}))r.setAttribute(key,String(val));
    const title=document.createElementNS(ns,"title");title.textContent=day.day+": "+integer(v)+(j?" completed":" started");r.append(title);chart.append(r);
  }));
  $("trend").append(chart);
  $("platforms").replaceChildren(); data.platforms.forEach(p=>bar($("platforms"),p.platform,integer(p.started),100*p.started/Math.max(1,t.started)));
  $("funnel").replaceChildren(); data.funnel.forEach(p=>bar($("funnel"),p.stage[0].toUpperCase()+p.stage.slice(1),integer(p.count)+" · "+pct(100*p.count/Math.max(1,t.started)),100*p.count/Math.max(1,t.started),"funnel"));
  $("workflows").replaceChildren(); data.workflows.forEach(p=>bar($("workflows"),p.workflow,integer(p.started)+" · "+pct(p.completion_pct),p.completion_pct));
  $("resourceRows").replaceChildren();
  data.platforms.forEach(p=>{const tr=el("tr");[p.platform,integer(p.calls),pct(p.error_pct),integer(p.avg_call_ms)+" ms",integer(p.tokens),usd(p.cost_usd)].forEach(v=>tr.append(el("td",v)));$("resourceRows").append(tr);});
  $("recommendations").replaceChildren();
  if(!data.recommendations.length) empty("recommendations","No threshold findings for this selection.");
  data.recommendations.forEach(p=>{const card=el("article",undefined,"insight");const review=data.reviews.find(r=>r.id===p.id);
    card.append(el("h3",p.title),el("p","Observed "+p.observed+" · reference threshold "+p.threshold),el("p",p.recommendation),el("small",review?review.decision.toUpperCase():"PENDING HUMAN REVIEW · "+p.id));$("recommendations").append(card);});
  $("reviews").replaceChildren();if(!data.reviews.length) empty("reviews","No operator reviews recorded.");
  data.reviews.forEach(r=>$("reviews").append(el("p",r.created+" UTC · "+r.rule+" · "+r.decision,"empty")));
  if(!t.started) $("message").textContent="No aggregate data in selected period.";
}
function iso(d){return d.toISOString().slice(0,10);}
const end=new Date(),start=new Date(end);start.setUTCDate(start.getUTCDate()-29);
$("end").value=iso(end);$("start").value=iso(start);
let generation=0;
async function refresh(){
  const current=++generation; $("message").textContent="Loading report…";
  const query=new URLSearchParams({start:$("start").value,end:$("end").value});
  if($("platform").value)query.set("platform",$("platform").value);
  try{const response=await fetch("/api/report?"+query);if(!response.ok)throw Error("Report request failed");
    const data=await response.json();if(current!==generation)return;
    $("message").textContent="Report updated";render(data);
  }catch(error){if(current===generation)$("message").textContent=error.message+"; previous report may be displayed.";}
}
$("filters").addEventListener("submit",event=>{event.preventDefault();refresh();});refresh();
