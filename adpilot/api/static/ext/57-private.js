(function(AP){
  if(!AP||!AP.registerView||typeof document==='undefined')return;
  const keys='title desktop voice refresh pair revoke name authorize withdraw send text consent audio history disabled expiry ready'.split(' ');
  const strings={
    en:'Private devices|Private text pad|Private voice|Refresh|Pair device|Revoke device|Device name|Grant consent|Revoke consent|Send task|Text|The speaker authorized this purpose, device and duration|Synthetic voice|Activity|No private tools enabled|Expires|Verify a new English recording in Twin Studio after enabling private voice.',
    ro:'Dispozitive private|Editor privat|Voce privată|Actualizează|Asociază|Revocă dispozitivul|Nume dispozitiv|Acordă consimțământul|Revocă acordul|Trimite sarcina|Text|Vorbitorul a autorizat acest scop, dispozitiv și durată|Voce sintetică|Activitate|Niciun instrument activ|Expiră|Verifică o nouă înregistrare în engleză în Twin Studio după activare.',
    fr:'Appareils privés|Bloc privé|Voix privée|Actualiser|Associer|Révoquer l’appareil|Nom de l’appareil|Autoriser|Retirer le consentement|Envoyer|Texte|La personne a autorisé cet usage, cet appareil et cette durée|Voix synthétique|Activité|Aucun outil actif|Expiration|Vérifiez un nouvel enregistrement anglais dans Twin Studio après activation.',
    de:'Private Geräte|Privater Textblock|Private Stimme|Aktualisieren|Gerät koppeln|Gerät sperren|Gerätename|Einwilligung erteilen|Einwilligung widerrufen|Auftrag senden|Text|Die Person hat Zweck, Gerät und Dauer zugestimmt|Synthetische Stimme|Verlauf|Keine aktiven Werkzeuge|Ablauf|Nach Aktivierung eine neue englische Aufnahme in Twin Studio verifizieren.',
    el:'Ιδιωτικές συσκευές|Ιδιωτικό κείμενο|Ιδιωτική φωνή|Ανανέωση|Σύζευξη|Ανάκληση συσκευής|Όνομα συσκευής|Συναίνεση|Ανάκληση συναίνεσης|Αποστολή|Κείμενο|Ο ομιλητής ενέκρινε τον σκοπό, τη συσκευή και τη διάρκεια|Συνθετική φωνή|Ιστορικό|Κανένα ενεργό εργαλείο|Λήξη|Επαληθεύστε νέα αγγλική εγγραφή στο Twin Studio μετά την ενεργοποίηση.'
  };
  Object.entries(strings).forEach(([lang,line])=>AP.i18n.add(lang,Object.fromEntries(line.split('|').map((v,i)=>['pv.'+keys[i],v]))));
  const css=document.createElement('link');css.rel='stylesheet';
  css.href=AP.cssHref?AP.cssHref('/static/ext/57-private.css'):'/static/ext/57-private.css';
  document.head.appendChild(css);
  const t=k=>AP.t('pv.'+k),when=n=>new Date(n*1000).toLocaleTimeString();
  function add(p,k,v,cls){
    const n=document.createElement(k);if(v!==undefined)n.textContent=v;if(cls)n.className=cls;p.appendChild(n);return n;
  }
  function field(p,label,type='text'){
    const wrap=add(p,'label',label);
    const n=add(wrap,type==='select'||type==='textarea'?type:'input');
    if(n.tagName==='INPUT')n.type=type;
    if(type==='checkbox'){wrap.className='pv-yes';wrap.prepend(n);}
    return n;
  }
  const api=(path,body,method='POST')=>AP.api(path,{method,body,quiet:true});
  async function render(root){
    root.querySelectorAll('audio').forEach(n=>{n.pause();n.removeAttribute('src');n.load();});
    root.replaceChildren();
    const box=add(root,'div','','ap-private');add(box,'h2',t('title'));
    const msg=add(box,'p');msg.setAttribute('role','status');
    function btn(p,key,action,danger){
      const b=add(p,'button',t(key),danger?'pv-danger':'');b.type='button';
      b.onclick=async()=>{
        if(b.disabled)return;
        b.disabled=true;msg.textContent='…';
        try{await action();msg.textContent='';}catch(e){msg.textContent=e.message;}finally{b.disabled=false;}
      };return b;
    }
    btn(box,'refresh',()=>render(root));
    try{
      const data=await AP.api('/devices',{quiet:true});
      if(!data.voice.enabled&&!data.desktop.enabled)add(box,'p',t('disabled'));
      for(const kind of ['desktop','voice']){
        const d=data[kind],voice=kind==='voice';
        if(!d.enabled&&!d.audit)continue;
        const card=add(box,'article');add(card,'h3',t(kind));
        if(d.audit?.length){
          const log=add(card,'details');add(log,'summary',t('history'));
          for(const e of d.audit.slice(-12).reverse())add(log,'p',new Date(e.at*1000).toLocaleString()+' · '+e.action+' · '+e.actor);
        }
        if(!d.enabled)continue;
        if(!d.device){
          const name=field(card,t('name'));name.maxLength=48;
          const slot=add(card,'div');
          btn(card,'pair',async()=>{
            const ticket=await api('/devices/pair',{kind,name:name.value.trim()});
            slot.replaceChildren();
            const p=add(slot,'div');
            add(p,'pre','python -m adpilot.private_tools.device '+kind+' '+location.origin+' '+ticket.account);
            add(p,'strong',t('expiry')+' · '+when(ticket.expires));
            add(p,'pre',ticket.code);
            setTimeout(()=>p.remove(),Math.max(0,ticket.expires*1000-Date.now()));
          });
          continue;
        }
        add(card,'strong',d.name+' · '+d.app+' · '+t('expiry')+' '+when(d.expires));
        add(card,'p',d.device);
        btn(card,'revoke',async()=>{await api('/devices/'+kind+'/'+d.device,undefined,'DELETE');await render(root);},true);
        if(voice&&!d.grant){
          const all=await AP.api('/twins',{quiet:true});
          const twins=all.twins.filter(x=>x.language==='en'&&x.status==='ready'&&x.consent?.encrypted&&x.consent.checks?.code_heard);
          if(!twins.length){add(card,'p',t('ready'));continue;}
          const fields=add(card,'div','','pv-fields');
          const twin=field(fields,'Twin Studio','select'),purpose=field(fields,'Purpose','select'),minutes=field(fields,'Minutes','number');
          minutes.value='15';minutes.min='1';minutes.max='60';
          twins.forEach(x=>{add(twin,'option',x.name).value=x.id;});
          ['internal-review','campaign-narration'].forEach(v=>{add(purpose,'option',v).value=v;});
          const yes=field(card,t('consent'),'checkbox');
          const approve=btn(card,'authorize',async()=>{
            await api('/local-voice/'+d.device+'/consent',{twin_id:twin.value,purpose:purpose.value,minutes:Number(minutes.value),speaker_authorized:yes.checked});
            await render(root);
          });
          approve.disabled=true;yes.onchange=()=>{approve.disabled=!yes.checked;};
          fields.oninput=()=>{yes.checked=false;approve.disabled=true;};
          continue;
        }
        if(d.grant){
          add(card,'p',d.grant.twin_id+' · '+d.grant.purpose+' · '+t('expiry')+' '+when(d.grant.expires));
          btn(card,'withdraw',async()=>{await api('/local-voice/'+d.device+'/consent/'+d.grant.id,undefined,'DELETE');await render(root);},true);
        }
        if(d.job){
          add(card,'p',d.job.status+' · '+t('expiry')+' '+when(d.job.expires));
          if(voice&&d.job.status==='completed'){
            add(card,'strong',t('audio'));
            const player=add(card,'audio');player.controls=true;player.preload='none';
            player.src=AP.safeUrl('/local-voice/'+d.job.id+'/audio');
            setTimeout(()=>{player.pause();player.removeAttribute('src');player.load();},Math.max(0,d.job.expires*1000-Date.now()));
          }
          if(['claimed','queued','approved'].includes(d.job.status))continue;
        }
        const text=field(card,t('text'),'textarea');text.maxLength=voice?110:1000;
        let key;text.oninput=()=>{key=null;};
        btn(card,'send',async()=>{
          key=key||crypto.randomUUID();
          const payload={device:d.device,text:text.value,request_id:key};
          if(voice)Object.assign(payload,{grant:d.grant.id,purpose:d.grant.purpose});
          await api(voice?'/local-voice':'/desktop/jobs',payload);await render(root);
        });
      }
    }catch(e){msg.textContent=e.message;}
  }
  AP.registerView({id:'private-devices',label:'pv.title',icon:'shield',order:57,render});
})(window.AdPilot);
