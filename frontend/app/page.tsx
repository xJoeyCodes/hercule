"use client"
import {useEffect,useState} from "react"
import {api,base,Case,Job} from "./api"
import {Samples} from "./samples"
import {Navigation,links,sources} from "./navigation"
import {ArrowRight,ArrowUpRight,Search,CalendarDays,Package,CreditCard,Boxes,Undo2,Truck,ChevronRight,Plus,FolderOpen,CheckCircle2,CircleDashed,Clock3,Menu,X} from "lucide-react"

const scenarios=[
 ["Delivery delay","Orders, Payments, Shipping, Logs",Package],
 ["Payment discrepancy","Orders, Payments, Logs",CreditCard],
 ["Inventory mismatch","Orders, Inventory, Logs",Boxes],
 ["Failed refund","Orders, Payments, Logs",Undo2],
 ["Missing tracking update","Orders, Shipping, Logs",Truck]
] as const
type Example={query:string,id:string}
type Score={outcome:string,claim:string,tool_calls:number,seconds:number,required_retrieval:number}
type Pair={id:string,model:string,hercule:Score,baseline:Score}
const date=(iso:string)=>new Date(iso).toLocaleString("en-GB",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit",year:"numeric"})

export default function Home(){
 const [route,set]=useState("Overview")
 const [open,toggle]=useState(false)
 useEffect(()=>{
  const change=()=>{
   set(decodeURIComponent(location.hash.slice(1))||"Overview")
   toggle(false)
   window.scrollTo(0,0)
  }
  change()
  window.addEventListener("hashchange",change)
  return ()=>window.removeEventListener("hashchange",change)
 },[])
 const page=links.find(p=>p.label===route)?.label||"Investigations"
 return <div className={open?"open":""}>
 <Navigation page={page}/>
 {open&&<button className="shade" onClick={()=>toggle(false)} aria-label="Close navigation"/>}
 <main><header><button className="mobile" aria-label="Menu" onClick={()=>toggle(!open)}>{open?<X/>:<Menu/>}</button>
 <a href="#Overview">Workspace</a><ChevronRight/>{page}
 <a className="demo" href="#Data%20sources"><i/>Simulated data</a></header>
 <article><View key={route} route={route}/></article></main></div>
}

function View({route}:{route:string}){
 const [jobs,list]=useState<Job[]>([])
 const [examples,examplesSet]=useState<Example[]>([])
 const [data,update]=useState<Case>()
 const [query,input]=useState("")
 const [error,fail]=useState("")
 const [busy,wait]=useState(true)
 const [sending,send]=useState(false)
 const [scores,results]=useState<Pair[]>([])
 const [id,tab]=route.split("/")
 const overview=route==="Overview"
 const history=["Investigations","History","Reports"].includes(route)
 const scenarioPage=["Scenarios","New"].includes(route)
 const detail=!links.some(l=>l.label===route)&&!history&&!scenarioPage
 useEffect(()=>{
 let closed=false
 let stream:EventSource|undefined
 let timer:ReturnType<typeof setTimeout>
 async function load(){
 try{
 if(route==="Evaluations") results(await api<Pair[]>("/evaluations"))
 if(overview||scenarioPage) examplesSet(await api<Example[]>("/scenarios"))
 if(overview||history){
 let all:Job[]=[]
 for(;;){
 const batch=await api<Job[]>("/investigations?limit=100&offset="+all.length)
 all=all.concat(batch)
 if(batch.length<100)break
 }
 list(all)
 }else if(detail){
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
 }catch(e){fail(String(e)+" - Check the Hercule API connection.")
 if(detail&&!closed)timer=setTimeout(load,4000)
 }finally{wait(false)}
 }
 load()
 return ()=>{closed=true;clearTimeout(timer);stream?.close()}
 },[id,route,overview,history,scenarioPage,detail])
 const report=data?.final_report
 const refs=(ids:string[])=>data?.evidence.filter(r=>ids.includes(r.id)).map(r=>{
 const record=JSON.parse(r.observation)
 return <details key={r.id}><summary><code>{r.record_id}</code> {r.source} / {record.message||record.status||record.sku}</summary>
 <dl>{Object.entries(record).map(([field,value])=>value!==null&&<div key={field}><dt>{field.replaceAll("_"," ")}</dt><dd>{String(value)}</dd></div>)}</dl></details>})
 const filtered=jobs.filter(j=>(route!=="Reports"||["completed","inconclusive"].includes(j.status))&&j.query.toLowerCase().includes(history?query.toLowerCase():""))
 const counts=[FolderOpen,Clock3,CheckCircle2,CircleDashed]
 return <>
 {error&&<p role="alert">{error} <button onClick={()=>location.reload()}>Retry</button></p>}
 <div className="heading"><h1>{detail?tab?"Investigation report":"Investigation":route==="New"?"New investigation":route}</h1>
 {overview?<time><CalendarDays/>{new Date().toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric",year:"numeric"})}</time>:!scenarioPage&&<a className="primary" href="#New"><Plus/>New investigation</a>}</div>
 {(overview||scenarioPage)&&<form onSubmit={async e=>{
 e.preventDefault()
 send(true)
 try{const job=await api<Job>("/investigations",query);location.hash=job.investigation_id}
 catch(err){fail(String(err));send(false)}
 }}>
 <svg className="wave" viewBox="0 0 640 240" preserveAspectRatio="none" aria-hidden="true">
 <defs><linearGradient id="fire"><stop stopColor="#ff5800" stopOpacity="0"/><stop offset=".42" stopColor="#ff5400"/><stop offset=".76" stopColor="#ffbc39"/><stop offset="1" stopColor="#ff6512"/></linearGradient></defs>
 {Array.from({length:88},(_,n)=><path key={n} d={`M0 ${115+n*1.4} C210 ${145+n*2} 230 ${-65+n*2.2} 420 ${69+n*.42} S560 ${175-n*2} 680 ${20+n*1.6}`} stroke="url(#fire)" strokeWidth=".85" fill="none"/>)}</svg>
 <h2>What would you like to investigate?</h2>
 <p>Trace an issue across orders, payments, inventory and more.</p>
 <div className="ask"><Search/><input aria-label="Investigation question" maxLength={2000} required value={query} onChange={e=>input(e.target.value)} placeholder="Ask a question or enter an order ID..."/>
 <button className="primary" disabled={sending}>{sending?"Starting...":"Start investigation"}<ArrowRight/></button></div>
 </form>}
 {busy?<p>Loading workspace...</p>:<>
 {overview&&<div className="metrics">{["Total investigations","In progress","Completed","Inconclusive"].map((label,i)=>{
 const Symbol=counts[i]
 return <a key={label} href="#Investigations"><span><Symbol/>{label}</span><b>{jobs.filter(j=>[true,["pending","verifying","investigating"].includes(j.status),j.status==="completed",j.status==="inconclusive"][i]).length}</b></a>})}</div>}
 {(overview||scenarioPage)&&<>
 <div className="heading sub"><h2>{overview?"Try a scenario":"Example scenarios"}</h2>{overview&&<a href="#Scenarios">View all scenarios <ArrowRight/></a>}</div>
 <div className="cards">{examples.slice(0,overview?3:5).map((s,i)=>{
 const [title,systems,Icon]=scenarios[i]
 return <button className="card" key={s.id} onClick={()=>{input(s.query);document.querySelector("input")?.focus();window.scrollTo({top:0,behavior:"smooth"})}}>
 <span><Icon/><code>{s.id}</code><ArrowUpRight/></span><h3>{title}</h3><p>{s.query}</p>
 {scenarioPage&&<small>Suggested checks: {systems}</small>}</button>})}</div>
 </>}
 {(overview||history)&&<>
 <div className="heading sub"><h2>{overview?"Recent investigations":"Case history"}</h2>{overview?<a href="#Investigations">View history <ArrowRight/></a>:<input placeholder="Search investigations" value={query} onChange={e=>input(e.target.value)}/>}</div>
 <section>{filtered.length===0?<p>{error?"History unavailable.":query?"No matching investigations.":"No investigations yet. Choose a scenario to get started."}</p>:filtered.slice(0,overview?5:undefined).map(j=><a className="row" key={j.investigation_id} href={"#"+j.investigation_id+(["completed","inconclusive"].includes(j.status)?"/report":"")}><span>{j.query}</span><small className={j.status}>{j.status}</small><time>{date(j.created_at)}</time><ChevronRight/></a>)}</section></>}
 {route==="Data sources"&&<section><h2>Simulated business systems</h2><p>Hercule reads linked sample records. Open Evidence in an investigation to see which records it actually retrieved.</p>{sources.map(([name,info])=><div key={name} className="row"><b>{name}</b>{info}</div>)}</section>}
 {route==="Guide"&&<section><h2>Investigating a business issue</h2><p>Choose a <a href="#Scenarios">sample order</a> or ask a question with its ID. All business records are simulated. Live investigations require Gemini configuration on the server.</p><h3>Follow the checks</h3><p>Activity lists the tools requested and records found. Expand evidence to inspect the original fields. Hypotheses are possible explanations that can change as records arrive.</p><h3>Read the outcome</h3><p>Completed cases have a supported explanation. Inconclusive cases need more evidence. A failed run means execution stopped before the review finished. Open <a href="#Investigations">investigations</a> to revisit a case.</p></section>}
 {(route==="Evaluations"||scenarioPage)&&<Samples/>}
 {route==="Evaluations"&&<section><h2>Model evaluations</h2><p>Compare Hercule with a single answer from the same model without access to business records.</p>{!scores.length&&!error&&<p>No live evaluations recorded yet. Run the evaluation harness on the server to populate this view.</p>}{scores.map((r,i)=><details key={i}><summary>{r.id} / {r.model}</summary>{[r.hercule,r.baseline].map((arm,k)=>arm&&<div key={k}><h3>{k?"Single answer":"Hercule"}</h3>{arm.outcome} / {arm.tool_calls} tool calls / {arm.seconds.toFixed(2)}s / {Math.round(arm.required_retrieval*100)}% of required records retrieved<p>{arm.claim}</p></div>)}</details>)}</section>}
 {data&&<><section><small className={data.status}>{data.status}</small><h2>{data.query}</h2>
 <a href={"#"+id}>Activity</a> / {report&&<a href={"#"+id+"/report"}>Report</a>}</section>
 {data.status==="failed"&&<p role="alert">{data.events.find(e=>e.status==="failed")?.message||"Investigation failed."} Check the server model settings and try again.</p>}
 {tab&&report?<section><h2>Executive summary</h2>{report.summary}
 {report.root_cause&&<><h2>Root cause</h2>{report.root_cause.claim}{refs(report.root_cause.evidence_ids)}</>}
 <h2>Source records</h2>{refs(data.evidence.map(e=>e.id))}
 {Object.entries({"Recommended actions":report.actions,"Open questions":report.questions,Limitations:report.limitations}).map(([k,v])=>v.length>0&&<div key={k}><h2>{k}</h2>{v.map((s,i)=><p key={i}>{s}</p>)}</div>)}</section>:<>
 <section><h2>Investigation activity</h2>{data.events.map((e,i)=><p className={e.status} key={i}><code>{new Date(e.timestamp).toLocaleTimeString()}</code> {e.message}</p>)}</section>
 <section><h2>Tool executions ({data.tool_history.length})</h2>{data.tool_history.map((t,i)=><p key={i}>{t.name.replaceAll("_"," ")} / {Object.values(t.arguments).join(", ")} {t.error}</p>)}</section>
 <section><h2>Evidence ({data.evidence.length})</h2>{refs(data.evidence.map(e=>e.id))}</section></>}
 <section><h2>Hypotheses</h2>{data.hypotheses.length===0&&<p>No hypotheses recorded.</p>}{data.hypotheses.map(h=><div key={h.claim}><p>{h.status} / {h.claim}</p>{refs(h.evidence_ids)}</div>)}</section></>}
 </>}
 </>
}
