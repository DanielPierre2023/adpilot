(function(AP){
  if (!AP || !AP.registerView || !AP.on || typeof document==='undefined') return;
  const labels='title docs design skills assistant code run promote restore query reviewer product source draft headline preview off brand'.split(' ');
  const strings={
    en:'Tool workspace|Official sources|Brand design|Marketing drafts|Action planner|Code map|Run|Activate design|Restore version|Search|Reviewer ID|Product|Source for claim audit|Create draft|Headline|Preview|No tools enabled for this account|Select a brand first',
    de:'Werkzeuge|Offizielle Quellen|Markendesign|Marketingentwürfe|Aktionsplaner|Codekarte|Starten|Design aktivieren|Version wiederherstellen|Suche|Prüfer-ID|Produkt|Quelle für Aussagen|Entwurf erstellen|Titel|Vorschau|Keine Werkzeuge aktiviert|Marke auswählen',
    fr:'Outils|Sources officielles|Design de marque|Brouillons marketing|Planificateur|Carte du code|Exécuter|Activer le design|Restaurer la version|Recherche|Identifiant du réviseur|Produit|Source à vérifier|Créer un brouillon|Titre|Aperçu|Aucun outil activé|Sélectionnez une marque',
    ro:'Instrumente|Surse oficiale|Design de brand|Schițe de marketing|Plan de acțiuni|Harta codului|Rulează|Activează designul|Restabilește versiunea|Caută|ID evaluator|Produs|Sursă de verificat|Creează schița|Titlu|Previzualizare|Nu există instrumente active|Selectează un brand',
    el:'Εργαλεία|Επίσημες πηγές|Σχεδιασμός|Προσχέδια|Πλάνο ενεργειών|Χάρτης κώδικα|Εκτέλεση|Ενεργοποίηση|Επαναφορά έκδοσης|Αναζήτηση|ID ελεγκτή|Προϊόν|Πηγή για έλεγχο|Νέο προσχέδιο|Τίτλος|Προεπισκόπηση|Δεν υπάρχουν ενεργά εργαλεία|Επιλέξτε επωνυμία'
  };
  Object.entries(strings).forEach(([lang,line])=>{
    const d={}; line.split('|').forEach((v,i)=>{d['ws.'+labels[i]]=v;}); AP.i18n.add(lang,d);
  });
  const t=k=>AP.t('ws.'+k);
  const css=document.createElement('link'); css.rel='stylesheet';
  css.href=AP.cssHref?AP.cssHref('/static/ext/55-workspace.css'):'/static/ext/55-workspace.css';
  document.head.appendChild(css);
  let brand,host;
  AP.on('brand:changed',b=>{brand=b;if(host)render(host);});
  function add(p,tag,value){
    const n=document.createElement(tag); if(value!==undefined)n.textContent=value;p.appendChild(n);return n;
  }
  function field(p,label,kind,value){
    const w=add(p,'label',label);
    const n=add(w,Array.isArray(kind)?'select':kind==='textarea'?'textarea':'input');
    if(Array.isArray(kind))kind.forEach(x=>{add(n,'option',x||'—').value=x;});
    else if(kind!=='textarea')n.type=kind||'text';
    if(value!==undefined)n.value=value;return n;
  }
  function section(root,k){
    const panel=add(root,'details');add(panel,'summary',t(k));
    const note=add(panel,'p'),fields=add(panel,'div'),actions=add(panel,'div'),out=add(panel,'div');
    fields.className='fields';out.setAttribute('role','status');
    function button(key,handler){
      const b=add(actions,'button',t(key));b.type='button';
      b.onclick=async()=>{
        if(panel.hasAttribute('aria-busy'))return;
        panel.setAttribute('aria-busy','true');out.textContent='…';
        try{await handler();}catch(e){out.textContent=e.message;}finally{panel.removeAttribute('aria-busy');}
      };return b;
    }
    return {note,fields,out,button};
  }
  const post=(path,body,method='POST')=>AP.api(path,{method,body,quiet:true});
  function link(p,label,url){
    if(!/^https:\/\//.test(url))return;
    const a=add(p,'a',label);a.href=AP.safeUrl(url);a.target='_blank';a.rel='noopener noreferrer';
  }
  async function render(root){
    host=root;root.replaceChildren();const box=add(root,'div');box.className='ap-work';
    const slug=brand&&brand.slug,brandName=brand&&brand.name;
    add(box,'h2',t('title')+(slug?' · '+slug:''));
    try{
      const cap=await AP.api('/intelligence/capabilities',{quiet:true});
      const has=k=>cap.tools.includes(k);
      if(!cap.engineering&&!cap.tools.length){add(box,'p',t('off'));return;}
      if(has('docs')){
        const {fields,out,button}=section(box,'docs');
        const provider=field(fields,'Provider',cap.providers),q=field(fields,t('query'));
        button('run',async()=>{
          const d=await post('/docs/search',{provider:provider.value,query:q.value});
          out.textContent=[d.provider_version,d.status,d.freshness,d.retrieved_at,d.warning].filter(Boolean).join(' · ');
          d.results.forEach(x=>{link(add(out,'p'),x.section,x.section_url);add(out,'blockquote',x.excerpt);});
        });
      }
      if(cap.engineering){
        const {fields,out,button}=section(box,'code');
        const q=field(fields,t('query')),rev=field(fields,'Git SHA');
        button('run',async()=>{
          const d=await AP.api('/internal/code-map?q='+encodeURIComponent(q.value)+(rev.value?'&revision='+encodeURIComponent(rev.value):''));
          out.textContent=d.commit+' · '+d.freshness+' · '+d.total;
          d.results.forEach(x=>{
            link(add(out,'p'),x.symbol+' · '+x.path+' L'+x.start+'–'+x.end,x.url);
            for(const k of ['callers','calls'])x[k].forEach(y=>link(add(out,'div'),k+' · '+y.symbol,y.url));
          });
        });
      }
      if(!slug){add(box,'p',t('brand'));return;}
      const path='/brands/'+encodeURIComponent(slug)+'/design-tokens';
      if(has('design')){
        const {note,fields,out,button}=section(box,'design');
        AP.api(path).then(d=>{
          const f={};const heading=field(fields,t('headline'),'text',brandName||slug),cta=field(fields,'CTA','text','Learn more');
          for(const k of Object.keys(d.tokens))f[k]=field(fields,k,k==='family'?['Inter','Poppins','Noto Sans']:k==='margin_percent'?'number':'color',d.tokens[k]);
          const sample=()=>({tokens:Object.fromEntries(Object.entries(f).map(([k,v])=>[k,v.type==='number'?Number(v.value):v.value])),headline:heading.value,cta:cta.value});
          let version=d.version,accepted;
          function update(data){
            version=data.version;note.textContent='v'+version+' · '+data.license+' · '+data.license_file;
            Object.entries(data.tokens).forEach(([k,v])=>{f[k].value=v;});
          }
          update(d);
          if(cap.role==='viewer')return;
          let activate;
          button('preview',async()=>{
            const s=sample();const r=await post(path+'/preview',s);
            out.textContent='Aa '+r.contrast+' · Accent '+r.accent_contrast+' · '+(r.issues.join(', ')||'✓');
            const pics=add(out,'div');pics.className='ap-proofs';
            r.previews.forEach(x=>{const img=add(pics,'img');img.alt=x.placement+' · '+s.headline;img.src=AP.safeUrl(x.url,'img');});
            accepted=JSON.stringify(s);
            if(activate)activate.disabled=!r.can_promote||accepted!==JSON.stringify(sample());
          });
          if(cap.role==='owner'){
            activate=button('promote',async()=>{
              if(accepted!==JSON.stringify(sample()))throw Error(t('preview'));
              update(await post(path,{...sample(),expected_version:version},'PUT'));activate.disabled=true;out.textContent='✓ v'+version;
            });
            activate.disabled=true;
            fields.oninput=()=>{activate.disabled=true;};
            const from=field(fields,t('restore'),'number',Math.max(1,version-1));from.min=1;
            button('restore',async()=>{
              update(await post(path+'/restore',{from_version:Number(from.value),expected_version:version}));
              activate.disabled=true;out.textContent='✓ v'+version;
            });
          }
        }).catch(e=>{out.textContent=e.message;});
      }
      if(has('skills')&&cap.role!=='viewer'){
        const {fields,note,out,button}=section(box,'skills');
        AP.api('/marketing-skills?brand='+encodeURIComponent(slug)).then(d=>{
          const task=field(fields,t('skills'),d.skills.map(s=>s.id));
          task.onchange=()=>{note.textContent=d.skills[task.selectedIndex].instruction;};task.onchange();
          const product=field(fields,t('product'),['',...d.products]),locale=field(fields,'Locale',d.locales),market=field(fields,'Market',d.markets);
          const reviewer=field(fields,t('reviewer'),'text',cap.role==='owner'?cap.actor:''),source=field(fields,t('source'),'textarea');
          let last,id;
          button('draft',async()=>{
            const body={brand:slug,product:product.value,market:market.value,locale:locale.value,reviewer:reviewer.value,source_text:source.value};
            const key=JSON.stringify([task.value,body]);
            if(key!==last){id=crypto.randomUUID();last=key;}
            const r=await post('/marketing-skills/'+task.value+'/draft',{...body,request_id:id});
            out.textContent=r.id+' · v'+r.version+' · '+r.status;
            add(out,'pre',r.output);add(out,'pre',JSON.stringify(r.evidence,null,2));
          });
        }).catch(e=>{out.textContent=e.message;});
      }
      if(has('assistant')){
        const {fields,out,button,note}=section(box,'assistant');
        const intent=field(fields,'Intent',['find','creatives','job','campaign','review','publish']);
        const args=field(fields,'JSON','textarea','{}');
        intent.onchange=()=>{args.value=JSON.stringify(({job:{job_id:''},campaign:{n_variants:2},review:{items:[]},publish:{caption:''}})[intent.value]||{});};
        note.textContent='Preview only · API review → /api/v1/assistant/preview';
        button('preview',async()=>{
          const body={brand:slug,request_id:crypto.randomUUID(),steps:[{intent:intent.value,arguments:JSON.parse(args.value)}]};
          const r=await post('/assistant/preview',body);out.textContent='';add(out,'pre',JSON.stringify(r,null,2));
        });
      }
    }catch(e){add(box,'p',e.message);}
  }
  AP.registerView({id:'workspace',label:'ws.title',icon:'spark',order:55,render});
})(window.AdPilot);
