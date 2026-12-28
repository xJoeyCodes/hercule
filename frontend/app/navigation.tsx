import {LayoutGrid, FolderSearch, FlaskConical, ChartNoAxesColumn, Database, BookOpen, ChevronRight} from "lucide-react"

export const links=[
 {label:"Overview",icon:LayoutGrid},
 {label:"Investigations",icon:FolderSearch},
 {label:"Scenarios",icon:FlaskConical},
 {label:"Evaluations",icon:ChartNoAxesColumn},
 {label:"Data sources",icon:Database},
 {label:"Guide",icon:BookOpen}
]
export const sources=[
 ["Orders","Order state, product and transaction links"],
 ["Payments","Charges and refund records"],
 ["Inventory","Warehouse and storefront quantities"],
 ["Shipping","Carrier handover and tracking"],
 ["Support","Customer messages and ticket status"],
 ["System logs","Timestamped service events"]
]
export function Navigation({page}:{page:string}){
 return <aside><a className="brand" href="#Overview">Hercule</a>
 <nav>{links.map(({label,icon:Icon},i)=><div key={label}>
 {i===0&&<label>Workspace</label>}{i===3&&<label>Insights</label>}
 <a className={page===label?"active":""} href={"#"+label}><Icon/>{label}</a></div>)}</nav>
 <a className="profile" href="#Guide"><b>DM</b><span>Demo workspace<em>Simulated data</em></span><ChevronRight/></a></aside>
}
