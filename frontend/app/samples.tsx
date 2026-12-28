import samples from "./samples.json"
import {ArrowRight} from "lucide-react"

const tools: Record<string,string>={
 get_order:"Order details",get_payment:"Payment status",get_shipment:"Shipment tracking",
 get_refund:"Refund status",get_inventory:"Stock levels",get_support_tickets:"Support tickets",
 search_system_logs:"Service logs"
}

export function Samples(){
 return <section className="examples">
  <h2>Sample investigations</h2>
  <p>Explore five saved tests using a mock model and simulated business records. These examples run offline and are excluded from live model scores.</p>
  {samples.map(sample=><details key={sample.id}>
   <summary><code>{sample.id}</code> {sample.query} <small className={sample.status}>{sample.status}</small></summary>
   <h3>What happened</h3><p>{sample.summary}</p>
   {sample.questions.map(q=><p key={q}>{q}</p>)}
   <h3>How Hercule checked the records</h3>
   <p>{sample.checks.length} tool calls across {new Set(sample.evidence.map(e=>e.source)).size} sources. Expand a check to inspect the returned records.</p>
   {sample.checks.map((check,i)=><details key={i}>
    <summary>{tools[check.name]||check.name} / {Object.values(check.arguments).join(", ")} / {check.records.length} {check.records.length===1?"record":"records"}</summary>
    {sample.evidence.filter(row=>check.records.includes(row.id)).map(row=><dl key={row.id}>
     {Object.entries(row).map(([key,value])=>value!=null&&key!=="evidence_id"&&<div key={key}><dt>{key.replaceAll("_"," ")}</dt><dd>{String(value)}</dd></div>)}
    </dl>)}
   </details>)}
   <a href="#New">Start your own investigation <ArrowRight/></a>
  </details>)}
 </section>
}
