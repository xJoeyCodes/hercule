"use client"
import {useEffect,useState} from "react"
import {api,base,Case,Job} from "./api"

const pages=["Overview","History","Evaluations"]
const paths=["M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z","M3 12a9 9 0 1 0 2-6L3 9 M3 4v5h5 M12 7v6l4 2","M4 3v17h17 M9 15v-4 M14 15V5 M19 15V8"]
function Icon({i}:{i:number}){
 return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round"><path d={paths[i]}/></svg>
}
export default function Home(){
 const [route,set]=useState("Overview")
 useEffect(()=>{
  const change=()=>set(location.hash.slice(1)||"Overview")
  change()
  window.addEventListener("hashchange",change)
  return ()=>window.removeEventListener("hashchange",change)
 },[])
 return <><aside><strong><svg width="31" height="31" viewBox="0 0 32 32"><path fill="#3269ef" d="M0 29L15 2h5L6 29zm10 0 12-21 10 21h-7l-4-9-5 9z"/></svg>Atlas</strong>
 {pages.map((p,i)=><a key={p} className={route===p?"active":""} href={"#"+p}><Icon i={i}/>{p}</a>)}</aside>
 <main><View key={route} route={route}/></main></>
}

function View({route}:{route:string}){
 const [jobs,list]=useState<Job[]>([])
 const [examples,examplesSet]=useState<{query:string,id:string}[]>([])
 const [data,update]=useState<Case>()
 const [query,input]=useState("")
 const [error,fail]=useState("")
 const [busy,wait]=useState(true)
 const [scores,results]=useState<Record<string,string>[]>([])
 const [id,tab]=route.split("/")
 useEffect(()=>{
 let closed=false
 let stream:EventSource|undefined
 let timer:ReturnType<typeof setTimeout>
 async function load(){
 try{
 if(route==="New") examplesSet(await api<typeof examples>("/scenarios"))
 else if(route==="Evaluations") results(await api<typeof scores>("/evaluations"))
 else if(pages.includes(route)){
 let all:Job[]=[]
 for(;;){
 const batch=await api<Job[]>("/investigations?limit=100&offset="+all.length)
 all=all.concat(batch)
 if(batch.length<100)break
 }
 list(all)
 }else{
 const current=await api<Case>("/investigations/"+encodeURIComponent(id))
 if(closed)return
 update(current)
 if(!current.final_report && !["failed","completed","inconclusive"].includes(current.status)){
 stream=new EventSource(base+"/investigations/"+id+"/events?after="+current.events.length)
 stream.onmessage=()=>{if(closed)return;stream?.close();timer=setTimeout(load,200)}
 stream.onerror=()=>{if(closed)return;stream?.close();fail("Connection interrupted. Reconnecting...");timer=setTimeout(load,2000)}
 }
 }
 fail("")
 }catch(e){fail(String(e)+" - Check the Atlas API connection.")}finally{wait(false)}
 }
 load()
 return ()=>{closed=true;clearTimeout(timer);stream?.close()}
 },[id,route])
 const report=data?.final_report
 const refs=(ids:string[])=>data?.evidence.filter(r=>ids.includes(r.id)).map(r=><details key={r.id}><summary>{r.record_id} &middot; {r.source}</summary><pre>{JSON.stringify(JSON.parse(r.observation),null,2)}</pre></details>)
 const overview=route==="Overview"
 return <>
 <header><h1>{route==="New"?"New investigation":pages.includes(route)?route:tab?"Investigation report":"Investigation"}</h1>
 {route!=="New"&&<a className="button" href="#New">+ New investigation</a>}</header>
 {error&&<p role="alert">{error} <button onClick={()=>location.reload()}>Retry</button></p>}
 {busy?<p>Loading...</p>:route==="New"?<><form onSubmit={async e=>{
 e.preventDefault();wait(true)
 try{const job=await api<Job>("/investigations",query);location.hash=job.investigation_id}
 catch(err){fail(String(err));wait(false)}
 }}><label htmlFor="objective">Investigation objective</label>
 <textarea id="objective" required maxLength={2000} value={query} onChange={e=>input(e.target.value)} placeholder="What happened? Include an order or transaction ID."/>
 <button disabled={!query.trim()}>Start investigation</button></form>
 <h2>Example scenarios</h2>{examples.map(s=><button className="row" key={s.id} onClick={()=>input(s.query)}>{s.query} <span>&nearr;</span></button>)}</>:route==="Evaluations"?
 <section><h2>Live model evaluations</h2>{scores.length?scores.map((r,i)=><details key={i}><summary>{r.id} &middot; {r.model}</summary><pre>{JSON.stringify(r,null,2)}</pre></details>):!error&&"No live evaluation results recorded."}</section>
 :pages.includes(route)?<>
 {overview&&<div className="metrics">{["Total investigations","Completed","Inconclusive","In progress"].map((label,i)=><section key={label}><Icon i={[1,2,1,0][i]}/>{label}<b>{jobs.filter(j=>[true,j.status==="completed",j.status==="inconclusive",["pending","verifying","investigating"].includes(j.status)][i]).length}</b></section>)}</div>}
 <section><header><h2>{overview?"Recent investigations":"Investigation history"}</h2>{overview&&<a href="#History">View all &rarr;</a>}</header>
 {!jobs.length&&!error&&<center><svg width="76" height="76" viewBox="0 0 76 76"><circle cx="38" cy="38" r="38" fill="#eff5ff"/><g stroke="#3568db" strokeWidth="2.5" fill="none"><path d="M17 24h15l5 5h20v22H17z"/><circle cx="48" cy="46" r="9" fill="white"/><path d="M55 53l8 8"/></g></svg><h2>No investigations yet</h2><p>Start an investigation to trace a problem across your business systems.</p><a href="#New">Start investigation &rarr;</a></center>}
 {jobs.slice(0,overview?6:undefined).map(j=><a className="row" key={j.investigation_id} href={"#"+j.investigation_id+(["completed","inconclusive"].includes(j.status)?"/report":"")}><span>{j.query}</span><small className={j.status}>{j.status}</small>{new Date(j.created_at).toLocaleDateString()} &rarr;</a>)}</section></>
 :data&&<><section><small className={data.status}>{data.status}</small><h2>{data.query}</h2>
 <a href={"#"+id}>Activity</a> &nbsp; {report&&<a href={"#"+id+"/report"}>Report &rarr;</a>}</section>
 {tab&&report?<section><h2>Executive summary</h2>{report.summary}
 {report.root_cause&&<><h2>Root cause</h2>{report.root_cause.claim}{refs(report.root_cause.evidence_ids)}</>}
 <h2>Confirmed records</h2>{refs(data.evidence.map(e=>e.id))}
 {Object.entries({"Recommended actions":report.actions,"Open questions":report.questions,Limitations:report.limitations}).map(([k,v])=>v.length>0&&<div key={k}><h2>{k}</h2>{v.map((s,i)=><p key={i}>{s}</p>)}</div>)}</section>:<>
 <section><h2>Investigation activity</h2>{data.events.map((e,i)=><p className={e.status} key={i}>{new Date(e.timestamp).toLocaleTimeString()} &middot; {e.message}</p>)}</section>
 <section><h2>Tool executions ({data.tool_history.length})</h2>{data.tool_history.map((t,i)=><p key={i}>{t.name} {JSON.stringify(t.arguments)} {t.error}</p>)}</section>
 <section><h2>Evidence ({data.evidence.length})</h2>{refs(data.evidence.map(e=>e.id))}</section></>}
 <section><h2>Hypotheses</h2>{data.hypotheses.map(h=><div key={h.claim}><p>{h.status} &middot; {h.claim}</p>{refs(h.evidence_ids)}</div>)}</section></>}
 </>
}

