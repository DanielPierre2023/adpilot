// Temporary, staging-only form for one signed packet. No access to provider credentials.
const verifyKey = "0485a923997d035dee5cb998a79febb2c10c2238cf9f7402a40ac182b93a59828fefd6b480143f8b24da8f90c58f363559d43552d5ae84543cebdc304319d6b573";
const bytes = hex => Uint8Array.from(hex.match(/../g), x => parseInt(x, 16));
const plain = (status=404, text="Unavailable") => new Response(text,{status,headers:{"Cache-Control":"no-store"}});
const encode = s => new TextEncoder().encode(s);
export class StagingInbox {
  constructor() {this.packet = null;}
  async fetch(req) {
    if(req.method === "PUT"){
      if(this.packet) return plain(409);
      this.packet=await req.arrayBuffer();
      return plain(200,"Signed input accepted. The staging job will verify it before any render.");
    }
    if(req.method === "GET" && this.packet) return new Response(this.packet,{headers:{"Cache-Control":"no-store"}});
    return new Response(null,{status:204});
  }
}
export default {
  async fetch(req,env) {
    if(Date.now()>Number(env.EXPIRES))return plain(410);
    const url=new URL(req.url);
    if(req.method==="GET" && url.pathname==="/"){
      return new Response('<!doctype html><meta charset="utf-8"><title>AdPilot · Private staging</title><h1>AdPilot Romanian staging</h1><p>Run '+env.RUN+' · Signed, encrypted input only</p><form method="post" action="/input" enctype="multipart/form-data"><input required type="file" name="packet" accept=".sealed"><button>Send to staging</button></form>',{headers:{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; form-action 'self'; frame-ancestors 'none'"}});
    }
    if(url.pathname!=="/input")return plain();
    const inbox=()=>env.INBOX.get(env.INBOX.idFromName("paired"));
    if(req.method==="GET"){
      const token=req.headers.get("Authorization");
      if(!token || token.length>120)return plain();
      const digest=new Uint8Array(await crypto.subtle.digest("SHA-256",encode(token)));
      if(!digest.every((x,i)=>x===bytes(env.POLL)[i]))return plain();
      return inbox().fetch("https://inbox.local/");
    }
    if(req.method!=="POST"||req.headers.get("Origin")!==url.origin ||
       !(Number(req.headers.get("Content-Length"))>0 && Number(req.headers.get("Content-Length"))<1100000))return plain();
    try {
      const file=(await req.formData()).get("packet");
      if(!file || file.size<900000 || file.size>1000000)return plain(400);
      const data=new Uint8Array(await file.arrayBuffer());
      const prefix=encode(env.RUN+"\n");
      if(!prefix.every((b,i)=>data[64+i]===b))return plain(400);
      const key=await crypto.subtle.importKey("raw",bytes(verifyKey),{name:"ECDSA",namedCurve:"P-256"},false,["verify"]);
      if(!await crypto.subtle.verify({name:"ECDSA",hash:"SHA-256"},key,data.slice(0,64),data.slice(64)))return plain(403);
      return inbox().fetch("https://inbox.local/",{method:"PUT",body:data.slice(64+prefix.length)});
    } catch {return plain(400);}
  }
};
