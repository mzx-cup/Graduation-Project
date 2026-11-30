export async function api<T>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(path,{...init,headers:{'Accept':'application/json',...init?.headers}});
  if(!response.ok){let detail=`HTTP ${response.status}`;try{const body=await response.json();if(typeof body.detail==='string')detail=body.detail;}catch{}throw new Error(detail);}
  return response.json() as Promise<T>;
}
