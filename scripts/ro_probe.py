"""One non-inference check with a solid colour and 3.6 s of PCM silence.
Only the encrypted report contains exact amounts. Do not retain upload links.
"""
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit
import wave
from PIL import Image

from adpilot.providers import video_router as vr
from scripts import ro_pairs as pairs, ro_exchange as ex, ro_history as hist


def response(status, reply, report):
    report['http'] = int(status)
    code = reply.get('code') if isinstance(reply, dict) else None
    report['code'] = code if type(code) == int else None
    if status != 200 or code != 200 or not isinstance(reply.get('data'), dict):
        raise ValueError
    return reply['data']


def upload(provider, data, mime, key, report):
    ext = {'image/webp':'webp', 'audio/wav':'wav'}[mime]
    name = ('twin.' if ext=='webp' else 'speech.')+ext
    # Fresh links are only returned to the same API. Never fetch them locally.
    for retry in range(3):
        status, reply = vr._http_bytes('POST', provider.BASE+'/media/upload/binary',
                                      headers={'Authorization':'Bearer '+key, 'Content-Type':mime,
                                               'file':name}, data=data, timeout=60)
        if status in (429, 502, 503, 504) and retry < 2:
            time.sleep(8*(retry+1))
            continue
        break
    obj = response(status, reply, report)
    url = obj['download_url']
    p = urlsplit(url)
    if (p.scheme != 'https' or not p.hostname or p.username or p.password or p.fragment
            or p.port not in (443,None) or not p.path or len(url)>4096):
        raise ValueError
    report.setdefault('known_cdn',[]).append(hist.trusted(url))
    return url


def probe(key, report):
    provider = vr.WaveSpeedProvider()
    report.update(step='balance')
    amount = Decimal(str(response(*vr._http('GET',provider.BASE+'/balance',
                         headers=provider._hdr(key),timeout=15),report)['balance']))
    if not amount.is_finite() or amount < 0:
        raise ValueError
    report.update(balance_usd=str(amount),prior_threshold=amount>=Decimal('3.50'))
    report['step']='image'
    buf = io.BytesIO()
    Image.new('RGB',(1536,2048),(14,74,60)).save(buf,format="WEBP",lossless=True)
    image = upload(provider,buf.getvalue(),'image/webp',key,report)
    report['step']='audio'
    buf = io.BytesIO()
    with wave.open(buf,'wb') as w:
        w.setparams((1,2,24000,86400,'NONE','PCM'))
        w.writeframes(bytes(172800))
    audio = upload(provider,buf.getvalue(),'audio/wav',key,report)
    if image == audio:
        raise ValueError
    from scripts import ro_fresh
    report['step']='voice_quote'
    price,net=ro_fresh.quote(provider,key,ro_fresh.VOICE,ro_fresh.voice_body(provider,audio),report)
    report['voice_quote']=str(net)
    total=ro_fresh.SPEECH_LIMIT
    for tier,model in pairs._MODELS:
        report['step']='quote_'+tier
        body=pairs.payload(provider,model,image,audio,'wide')
        for attempt in range(3):
            st,reply=vr._http('POST',provider.BASE+'/model/price',headers=provider._hdr(key),
                              json_body={'model_id':model,'input':body},timeout=30)
            if isinstance(reply,dict) and reply.get("code") in (4006,4007) and attempt<2:
                time.sleep(6)
                continue
            break
        quote=response(st,reply,report)
        price=Decimal(str(quote['price']))
        net=Decimal(str(quote['discounted_price']))
        if (quote['currency']!='USD' or quote['model_id']!=model or not price.is_finite()
                or not net.is_finite() or not 0 <= net <= price or price <= 0):
            raise ValueError
        report[tier]=dict(list_usd=str(price),net_usd=str(net))
        total+=5*max(price, Decimal("0.18" if tier == "standard" else "0.40"))
    report.update(step='funds',required_usd=str(total))
    if total > pairs._LIMIT or total > amount:
        raise ValueError
    report['step']='ready'


def main():
    os.umask(0o077)
    if (os.getenv('GITHUB_REPOSITORY')!=ex.REPO or os.getenv('GITHUB_REF')!='refs/heads/'+ex.BRANCH
            or os.getenv('GITHUB_RUN_ATTEMPT')!='1' or os.getenv('GITHUB_EVENT_NAME')!='push'):
        sys.exit('Wrong run')
    root=Path(os.environ['RUNNER_TEMP'])/'paired'
    report={'step':'start'}
    try:
        from scripts.ro_voice_result import find
        key=os.environ.pop('STAGING_WAVESPEED_API_KEY')
        probe(key,report)
        find(root,key,report)
    except Exception as exc:
        report['failure']=type(exc).__name__
    (root/'probe.json').write_text(json.dumps(report))
    out=root/'outputs'
    out.mkdir(mode=0o700)
    (out/'status.json').write_text(json.dumps(report))
    if (root/'recovered.wav').exists():
        (out/'speech.wav').write_bytes((root/'recovered.wav').read_bytes())
    ex.collect(root)
    (root/'results.bin').rename(root/'precheck.bin')
    (out/'status.json').unlink()
    (out/'speech.wav').unlink(missing_ok=True)
    out.rmdir()
    if report['step']!='ready':
        sys.exit('Precheck stopped at '+report['step']+'. No inference submitted.')
    print('Both quotes and input types verified before requesting any private media.')


if __name__=='__main__':
    main()
