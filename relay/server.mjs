import {wake} from './wake.mjs';
import {createServer} from 'node:http';
import {createHash,timingSafeEqual} from 'node:crypto';
const origin='https://huatai-overnight.onrender.com';
const secrets=[process.env.READ_HASH,process.env.WRITE_HASH];
if(!secrets.every(x=>/^[a-f0-9]{64}$/.test(x))) throw Error('missing credentials');
const cache=new Map();
createServer(async(req,res)=>{
  res.setHeader('Cache-Control','no-store');
  const finish=(status,data='')=>{res.writeHead(status);res.end(data)};
  if(req.url==='/health')return finish(200,'ok');
  // Public scheduled check only returns readiness during market hours.
  if(req.url==='/check'&&req.method==='POST'){
    const status=await wake();
    return finish(status==='unavailable'?503:200,status);
  }
  const prices=req.url==='/quotes';
  if(!prices&&req.url!=='/today'&&req.url!=='/wake')return finish(404);
  if(req.headers.origin===origin){
    res.setHeader('Access-Control-Allow-Origin',origin);
    res.setHeader('Access-Control-Allow-Headers','Authorization');
    res.setHeader('Access-Control-Allow-Methods','GET');
    res.setHeader('Access-Control-Max-Age','600');
  }
  if(req.method==='OPTIONS')return finish(204);
  const write=req.method==='POST';
  if(!write&&req.method!=='GET')return finish(405);
  const token=/^Bearer ([\w-]{24,64})$/.exec(req.headers.authorization||'')?.[1];
  if(!token||!timingSafeEqual(createHash('sha256').update(token).digest(),Buffer.from(secrets[+write],'hex')))return finish(401);
  if(req.url==='/wake')return write?finish(405):finish(200,await wake());
  const item=cache.get(req.url);
  if(!write)return item&&Date.now()-item.time<(prices?345600000:45000)?finish(200,item.body):finish(204);
  try{
    let body='';
    for await(const chunk of req){
      body+=chunk;
      if(body.length>(prices?393216:8192))return finish(413);
    }
    if(!/^[A-Za-z0-9+/]{40,}={0,2}$/.test(body))return finish(400);
    cache.set(req.url,{body,time:Date.now()});
    finish(204);
  }catch{finish(400)}
}).listen(process.env.PORT||10000,'0.0.0.0');
