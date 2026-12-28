export type Job={investigation_id:string,query:string,status:string,created_at:string}
type RecordItem={id:string,record_id:string,source:string,observation:string}
type Theory={claim:string,status:string,evidence_ids:string[]}
export type Case=Job & {
 events:{status:string,kind:string,message:string,timestamp:string}[]
 evidence:RecordItem[]
 hypotheses:Theory[]
 tool_history:{name:string,arguments:object,error?:string}[]
 final_report?:{summary:string,root_cause?:Theory,questions:string[],actions:string[],limitations:string[]}
}
export const base=process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api"
export async function api<T>(path:string,query?:string):Promise<T>{
 const response=await fetch(base+path,query?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({query})}:{cache:"no-store"})
 const body=await response.json()
 if(!response.ok) throw Error(typeof body.detail==="string"?body.detail:"Request failed "+response.status)
 return body
}
