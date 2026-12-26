// Temporary, staging-only form for one signed packet. No access to provider credentials.
const verifyKey = "04800bf168c518504d26ff1932e3781c662adc0b3049f8d1f694c78c4a8541f02f38940c47a96881becdb0abf015fed692945f7878561346148acadeeb006a72c9";
const bytes = hex => Uint8Array.from(hex.match(/../g), x => parseInt(x, 16));
const plain = (status=404, text="Unavailable") => new Response(text,{status,headers:{"Cache-Control":"no-store"}});
const encode = s => new TextEncoder().encode(s);
export class StagingInbox {
  constructor() {this.packet = null;}
  async fetch(req) {
    if(req.method === "PUT"){
      if(this.packet) return plain(409,"This file has already been received. You can close this tab.");
      this.packet=await req.arrayBuffer();
      return plain(200,"Upload accepted. You can close this tab and return to the chat. AdPilot will verify the files before rendering.");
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
      const form = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>AdPilot · Romanian staging</title>
<style>body{background:#eef5f7;color:#102637;font:17px/1.5 system-ui,sans-serif;margin:0}main{max-width:560px;margin:6vh auto;padding:32px;background:white;border-radius:20px;box-shadow:0 12px 40px #173a4d10}h1{font-size:30px;line-height:1.15}b{color:#05655a}code{display:block;padding:14px;border-radius:8px;background:#edfaf6;overflow-wrap:anywhere}input{display:block;max-width:100%;margin:24px 0;font:inherit}button{background:#086a5f;color:white;font:inherit;font-weight:600;border:0;border-radius:8px;padding:12px 24px;cursor:pointer}small{display:block;color:#486172;margin-top:22px}</style>
<main><b>AdPilot · Private staging</b><h1>Romanian avatar tests</h1>
<p>Choose this encrypted file from your Downloads folder.</p><code>AdPilot-RO-${env.RUN}.sealed</code>
<p>Leave the file unopened. The MP4 review and the ZIP will not work here.</p>
<form method="post" action="/input" enctype="multipart/form-data">
<input required type="file" name="packet" accept=".sealed" aria-label="Encrypted staging file">
<button>Send to staging</button></form>
<small>Run ${env.RUN} · One upload only</small>
<p>This private, signed packet authorizes four InfiniteTalk Fast renders using the reviewed speech recording. The runner will quote all four requests before spending up to $0.40 on video. No new speech request.</p></main></html>`;
      return new Response(form,{headers:{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store","X-Robots-Tag":"noindex, nofollow","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"}});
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
      if(!file || file.size<720000 || file.size>760000)return plain(400,"Please go back and choose the .sealed file for this run.");
      const data=new Uint8Array(await file.arrayBuffer());
      const prefix=encode(env.RUN+"\n");
      if(!prefix.every((b,i)=>data[64+i]===b))return plain(400,"Please go back and choose the .sealed file for this run.");
      const key=await crypto.subtle.importKey("raw",bytes(verifyKey),{name:"ECDSA",namedCurve:"P-256"},false,["verify"]);
      if(!await crypto.subtle.verify({name:"ECDSA",hash:"SHA-256"},key,data.slice(0,64),data.slice(64)))return plain(403);
      return inbox().fetch("https://inbox.local/",{method:"PUT",body:data.slice(64+prefix.length)});
    } catch {return plain(400,"Please go back and choose the .sealed file for this run.");}
  }
};
