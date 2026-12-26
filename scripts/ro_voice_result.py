"""Recover one completed speech request from the preceding staging run only."""
from datetime import datetime, timezone
import hashlib
import io
import re
import subprocess
import wave
import numpy as np
from adpilot.providers import video_router as vr
from adpilot.video.fetch import fetch_media
from adpilot.video.assemble import ffmpeg_exe


def stamp(value):
    if isinstance(value, (float, int)):
        return value/1000 if value > 1e12 else value
    return datetime.fromisoformat(str(value).replace("Z","+00:00")).timestamp()


def prior(provider,key,model,report):
    start=datetime(2026,12,26,10,1,3,tzinfo=timezone.utc).timestamp()
    end=start+19
    def request(method,path,body=None):
        code,data=vr._http(method,provider.BASE+path,headers=provider._hdr(key),json_body=body,timeout=18)
        return provider._data(code,data,"wavespeed")
    listing=request('POST','/predictions',{'page':1,'page_size':100,'model_uuid':model,
              'status':'completed','start_time':'2026-12-26','end_time':'2026-12-27'})
    rows=[r for r in listing['items'] if r.get('model')==model and r.get('status')=='completed'
          and start<=stamp(r['created_at'])<end]
    report['matches']=len(rows)
    if len(rows)!=1 or listing.get("has_more"):
        return
    ref=rows[0]['id']
    if not re.fullmatch(r'[A-Za-z0-9-]{8,64}',ref):
        raise ValueError
    res=request('GET','/predictions/'+ref+'/result')
    if (res.get('id')!=ref or res.get('model')!=model or res.get('status')!='completed' or res.get('error')
            or (res.get('created_at') and not start<=stamp(res['created_at'])<end)):
        raise ValueError
    if not isinstance(res.get('outputs'),list) or len(res['outputs'])!=1:
        raise ValueError
    data=fetch_media(res['outputs'][0],timeout=20,deadline=36,max_bytes=3000000)
    report['received_bytes']=len(data)
    return data


def pcm(data,report):
    if not (data[:4]==b'RIFF' and data[8:12]==b'WAVE' or data[:3]==b'ID3' or data[:1]==b'\xff'):
        raise ValueError
    try:
        with wave.open(io.BytesIO(data),'rb') as src:
            report.update(channels=src.getnchannels(),rate=src.getframerate(),sample_bytes=src.getsampwidth(),
                          header_frames=src.getnframes())
    except (wave.Error,EOFError):
        report.update(other_header=True)
    proc=subprocess.run([ffmpeg_exe(),'-nostdin','-v','error','-protocol_whitelist','pipe',
                       '-i','pipe:0','-vn','-t','14','-ac','1','-ar','24000','-f','s16le','pipe:1'],
                       input=data,capture_output=True,timeout=16,check=True)
    x=np.frombuffer(proc.stdout,dtype='<i2')
    if not 24000<len(x)<14*24000:
        raise ValueError
    report['decoded_s']=len(x)/24000
    n=len(x)//240
    energy=np.sqrt(np.mean(np.square(x[:240*n].reshape(-1,240).astype(float)),axis=1))
    active=np.flatnonzero(energy>max(50,energy.max()*.015))
    if len(active)<85:
        raise ValueError
    # Preserve word timing. Trim only surplus silence outside the complete utterance.
    beg=max(0,(int(active[0])-24)*240)
    end=min(len(x),(int(active[-1])+27)*240)
    report['edge_silence_removed_s']=[beg/24000,(len(x)-end)/24000]
    out=io.BytesIO()
    with wave.open(out,'wb') as dst:
        dst.setparams((1,2,24000,0,'NONE','NONE'))
        dst.writeframes(x[beg:end].tobytes())
    return out.getvalue()


def find(root,key,report):
    from scripts.ro_fresh import VOICE
    status=report['recovery']={}
    try:
        src=prior(vr.WaveSpeedProvider(),key,VOICE,status)
        if src:
            data=pcm(src,status)
            if hashlib.sha256(src).hexdigest()=='68fa1962d25233fdb8a49b744f0748fe18b9cb1cb11a64828da6079a22536614':
                status['identical_reference']=True
                return
            (root/'recovered.wav').write_bytes(data)
            status['loaded']=True
    except Exception as e:
        status['error']=type(e).__name__
