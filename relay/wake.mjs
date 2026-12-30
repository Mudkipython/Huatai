// Only the fixed private probe can be contacted. No client-supplied URLs.
export function session(date) {
  const local=new Date(date.getTime()+8*3600000);
  const m=local.getUTCHours()*60+local.getUTCMinutes();
  return ![0,6].includes(local.getUTCDay()) &&
    ((m>=540&&m<694)||(m>=770&&m<907));
}

async function probe(){
  try {
    const url=new URL(process.env.WAKE_URL);
    const options={redirect:'manual',signal:AbortSignal.timeout(20000)};
    let r=await fetch(url,options);
    if(r.status===303){
      const cookie=r.headers.get('set-cookie')?.split(';')[0];
      if(!cookie)return 'unavailable';
      r=await fetch(url.origin,{...options,headers:{cookie}});
    }
    if(r.ok){
      const status=await r.text();
      if(['ready','warming'].includes(status))return status;
    }
    return 'unavailable';
  } catch {return 'unavailable'}
}

let next=0, result;
export function wake(){
  if(!session(new Date()))return 'closed';
  if(Date.now()>=next){
    next=Date.now()+60000;
    result=probe();
  }
  return result;
}
