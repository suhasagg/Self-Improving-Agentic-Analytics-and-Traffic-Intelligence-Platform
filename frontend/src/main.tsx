import React,{useState} from "react";
import {createRoot} from "react-dom/client";
import "./style.css";
type Totals={started:number;completed:number;converted:number;calls:number;errors:number;tokens:number;cost_usd:number;completion_pct:number;error_pct:number;avg_call_ms:number};
type CatalogReport={id:string;category:string;title:string;description:string;unit:string;dimension:string;kind:string;points:{label:string;value:number|null}[]};
type Report={catalog:CatalogReport[];totals:Totals;platforms:(Totals&{platform:string})[];workflows:(Totals&{workflow:string})[];days:(Totals&{day:string})[];funnel:{stage:string;count:number}[];forecast:{status:string;method:string;points:{day:string;predicted_starts:number}[]};recommendations:{id:string;title:string;recommendation:string;observed:number;threshold:number;sources:{id:string;title:string;text:string}[]}[]};
const num=(n:number)=>n.toLocaleString();
const money=(n:number)=>n.toLocaleString("en-US",{style:"currency",currency:"USD"});
const pct=(n:number)=>n.toFixed(1)+"%";
const categories=["Acquisition","Outcomes","Operations","Economics","Trends","Data quality"];
function formatValue(v:number|null,unit:string){if(v===null)return "Unavailable";if(unit==="USD"||unit==="USD/task")return "$"+v.toLocaleString("en-US",{minimumFractionDigits:unit==="USD"?2:3,maximumFractionDigits:unit==="USD"?2:4});if(unit==="%")return pct(v);return v.toLocaleString("en-US",{maximumFractionDigits:2})+" "+unit}
function ReportLibrary({reports,onExport}:{reports:CatalogReport[];onExport:(id:string)=>void}){
 const [category,setCategory]=useState("Acquisition");
 return <article><h2>Report library</h2><p>{reports.length} aggregate reports</p>
 <label>Report category<select value={category} onChange={e=>setCategory(e.target.value)}>{categories.map(c=><option key={c}>{c}</option>)}</select></label>
 <section className="grid">{reports.filter(r=>r.category===category).map(r=>{
  const max=r.unit==="%"?100:Math.max(1,...r.points.filter(p=>p.value!==null).map(p=>p.value!));
  const first=r.points.length?Date.parse(r.points[0].label):0,last=r.points.length?Date.parse(r.points[r.points.length-1].label):0,day=86400000;
  const step=390/Math.max(1,(last-first)/day+1);
  return <section className="report-card" key={r.id}><h3>{r.title}</h3><p>{r.description}</p>
   {r.points.length===0?<p>Insufficient observations.</p>:r.kind==="series"?<svg role="img" aria-label={r.title} viewBox="0 0 400 134" width="100%">{r.points.map(p=>p.value===null?null:<rect key={p.label} x={5+(Date.parse(p.label)-first)/day*step} y={128-p.value/max*118} width={Math.max(.5,step*.78)} height={p.value/max*118} fill="#3159ce"><title>{p.label}: {formatValue(p.value,r.unit)}</title></rect>)}</svg>:r.points.map(p=><div className="bar" key={p.label}><span>{p.label} · {formatValue(p.value,r.unit)}</span>{p.value!==null&&<progress max={max} value={p.value}/>}</div>)}
   <details><summary>View data table</summary><div className="table"><table><thead><tr><th>{r.dimension}</th><th>Value ({r.unit})</th></tr></thead><tbody>{r.points.map(p=><tr key={p.label}><td>{p.label}</td><td>{formatValue(p.value,r.unit)}</td></tr>)}</tbody></table></div></details>
   <button type="button" onClick={()=>onExport(r.id)}>Export report CSV</button></section>
 })}</section></article>
}
function App(){
 const [tenant,setTenant]=useState("demo"),[token,setToken]=useState(""),[start,setStart]=useState(""),[end,setEnd]=useState(""),[platform,setPlatform]=useState(""),[data,setData]=useState<Report|null>(null),[status,setStatus]=useState(""),[busy,setBusy]=useState(false),[loaded,setLoaded]=useState("");
 const query=()=>{const q=new URLSearchParams();if(start)q.set("start",start);if(end)q.set("end",end);if(platform)q.set("platform",platform);return q};
 const path=(suffix:string)=>"/api/v2/"+encodeURIComponent(tenant)+"/"+suffix+"?"+query();
 const headers=()=>token?{Authorization:"Bearer "+token}:{};
 const load=async(e:React.FormEvent)=>{e.preventDefault();setBusy(true);setStatus("Loading…");setData(null);setLoaded("");try{const r=await fetch(path("report"),{headers:headers() as HeadersInit});if(!r.ok)throw Error("Report unavailable ("+r.status+")");setData(await r.json());setLoaded(tenant+"?"+query());setStatus("Report loaded");}catch(e){setStatus(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}};
 const download=async(id?:string)=>{try{const r=await fetch(path(id?"reports/"+encodeURIComponent(id)+".csv":"export.csv"),{headers:headers() as HeadersInit});if(!r.ok)throw Error("Export denied or unavailable");const url=URL.createObjectURL(await r.blob());const a=document.createElement("a");a.href=url;a.download=id?id+".csv":"aggregate-report.csv";a.click();URL.revokeObjectURL(url)}catch(e){setStatus(e instanceof Error?e.message:"Export failed")}};
 return <main><header><div><p className="sub">ENTERPRISE ANALYTICS</p><h1>Agent activity intelligence</h1><p>Authorized aggregate reporting for your workspace.</p></div><span>Read-only</span></header>
 <form onSubmit={load}><label>Tenant<input value={tenant} onChange={e=>{setTenant(e.target.value);setData(null)}} required pattern="[a-z0-9][a-z0-9_-]{0,39}"/></label><label>Access token<input type="password" value={token} autoComplete="off" onChange={e=>{setToken(e.target.value);setData(null)}} placeholder="SSO access token"/></label><label>From<input type="date" value={start} onChange={e=>setStart(e.target.value)}/></label><label>To<input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label><label>Platform<select value={platform} onChange={e=>setPlatform(e.target.value)}>{["","Gemini","ChatGPT","Claude","Copilot","Enterprise","Other"].map(p=><option key={p} value={p}>{p||"All"}</option>)}</select></label><button disabled={busy}>Apply</button></form><p role="status">{status}</p>
 {data&&<><section className="cards">{[["Task starts",num(data.totals.started)],["Completion",pct(data.totals.completion_pct)],["Conversions",num(data.totals.converted)],["Cost",money(data.totals.cost_usd)]].map(([k,v])=><article key={k}><p>{k}</p><strong>{v}</strong></article>)}</section>
 <section className="grid"><article><h2>Acquisition</h2>{data.platforms.map(p=><div className="bar" key={p.platform}><span>{p.platform} · {num(p.started)}</span><progress max={Math.max(1,data.totals.started)} value={p.started}/></div>)}</article><article><h2>Journey funnel</h2>{data.funnel.map(p=><div className="bar" key={p.stage}><span>{p.stage} · {num(p.count)}</span><progress max={Math.max(1,data.totals.started)} value={p.count}/></div>)}</article></section>
 <article><h2>Reliability and usage</h2><div className="table"><table><thead><tr><th>Platform</th><th>Calls</th><th>Errors</th><th>Mean latency</th><th>Tokens</th><th>Cost</th></tr></thead><tbody>{data.platforms.map(p=><tr key={p.platform}><td>{p.platform}</td><td>{num(p.calls)}</td><td>{pct(p.error_pct)}</td><td>{p.avg_call_ms} ms</td><td>{num(p.tokens)}</td><td>{money(p.cost_usd)}</td></tr>)}</tbody></table></div></article>
 <section className="grid"><article><h2>Workflow performance</h2>{data.workflows.map(w=><div className="bar" key={w.workflow}><span>{w.workflow} · {pct(w.completion_pct)}</span><progress max={100} value={w.completion_pct}/></div>)}</article><article><h2>Baseline forecast</h2><p>{data.forecast.method} · {data.forecast.status}</p>{data.forecast.points.map(p=><div key={p.day} className="forecast"><span>{p.day}</span><b>{num(p.predicted_starts)}</b></div>)}</article></section>
 <article><h2>Evaluation insights</h2>{data.recommendations.length===0&&<p>No threshold findings.</p>}{data.recommendations.map(r=><section className="insight" key={r.id}><h3>{r.title}</h3><p>Observed {r.observed} · threshold {r.threshold}</p><p>{r.recommendation}</p>{r.sources.map(s=><details key={s.id}><summary>{s.id} · {s.title}</summary><p>{s.text}</p></details>)}</section>)}</article>
 <ReportLibrary reports={data.catalog||[]} onExport={id=>{if(loaded===tenant+"?"+query())void download(id);else setStatus("Apply the selected filters before exporting.")}}/><button type="button" disabled={loaded!==tenant+"?"+query()} onClick={()=>void download()}>Export aggregate CSV</button></>}
 </main>
}
createRoot(document.getElementById("root")!).render(<App/>);
