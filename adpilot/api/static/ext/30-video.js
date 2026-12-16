// Video editor: list spots, direct a new one (quality tiers incl. the 2-credit motion
// graphic), and edit a spot on a timeline — drag to reorder scenes, trim, per-scene
// text / voice-over / shot prompt, captions, music, voice, end card, output formats —
// then re-render (only changed shots are generated and billed). Job progress is polled
// from GET /jobs/{id}. Also adds render progress + "Open in editor" to the studio's
// Video spot modal. DOM is built with textContent / properties only (no innerHTML with
// data, no inline handlers); URLs pass AdPilot.safeUrl.
(function (AP) {
  if (!AP || typeof AP.registerView !== 'function' || typeof document === 'undefined') return;

  var STR = {
    en: {
      'vx.brand.h': 'The brand the spot is for. Its kit (colours, fonts, logo, voice, banned words) directs every shot and the end card.',
      'vx.focus.h': 'One product or page to centre the spot on. Leave it empty for a brand spot; name a section for a product spot (“Winter collection”, “Pricing”).',
      'vx.platform.h': 'Where the spot will run. It sets the safe zones, the pace and the caption style: TikTok and Reels are vertical and fast, YouTube is horizontal and calmer.',
      'vx.length.h': 'Total length in seconds. 6 to 10 s for a feed or story ad, 15 s for a product spot, 30 s for a story. Credits are counted per 15-second block.',
      'vx.aspect.h': 'The frame: 9:16 for Reels, TikTok and Stories, 1:1 for feeds, 16:9 for YouTube and websites. Pictures that do not fit are placed whole on a blurred, darkened copy of themselves, never cropped.',
      'vx.quality.h': 'Draft is a fast, cheap preview; standard is a clean 720p spot for social; premium is 1080p with the most cinematic footage; 4K is for screens and TV. Motion graphic uses only your brand stills and text: no AI footage, 2 credits per 15 s.',
      'vx.engine.h': 'Which footage engine renders the shots. “Account default” lets the studio pick the best engine for the quality tier; choose one only if you have a reason (an own key, a look you prefer).',
      'vx.voice.h': 'The voice that reads the voice-over lines. Pick one that fits the brand (warm, energetic, calm); the language follows the campaign. “None” keeps music only.',
      'vx.music.h': 'The music bed under the spot. “Match the brief” picks a track by mood; or choose a specific mood. Music is ducked under the voice automatically.',
      'vx.outputs.h': 'Extra frames rendered from the same storyboard, for example 1:1 next to 9:16. Each extra format is a second render of the footage, so it costs the same credits again.',
      'vx.brief.h': 'Tell the director what matters: the offer, a line that must be said, the mood, what to avoid. One or two sentences are enough; the storyboard shows how it was understood before anything is billed.',
      'vx.text.h': 'The words shown on screen during this scene: a short headline, 2 to 6 words, set in the brand font with a plate behind it. Leave it empty for pure footage.',
      'vx.vo.h': 'What the voice says over this scene. About 2.5 words per second: a 4-second scene fits ten words. Captions are made from this line.',
      'vx.prompt.h': 'What the camera sees: subject, action, setting, light, camera move. Example: “Close-up of hands pouring coffee, morning window light, slow push-in.” Avoid text in the picture; it is added by the studio.',
      'vx.dur.h': 'How long this scene stays on screen, in seconds. Footage is generated at this length; a still is held for it.',
      'vx.trim.h': 'Seconds to cut from the start of the generated footage, when the first moment is weak. The scene keeps its length by using the next seconds.',
      'vx.source.h': 'Where this scene’s picture comes from: AI footage from the prompt, a still from your gallery, or a plain brand colour (free, good for text cards).',
      'vx.color.h': 'The background colour of a colour scene. Pick from the brand palette so the spot stays on brand.',
      'vx.transition.h': 'How this scene joins the next: a cut is fastest and most modern; a dissolve is softer; a wipe is for a change of chapter.',
      'vx.capStyle.h': 'How captions look: box is a dark plate, highlight marks each word as it is spoken, one-word shows a word at a time, slam pops phrases, top line keeps the lower third free.',
      'vx.capAccent.h': 'The colour used to mark the spoken word or phrase. The brand accent by default; choose a palette colour that stays readable on footage.',
      'vx.capPos.h': 'Where captions sit. The middle is safest on TikTok and Reels (the interface covers the bottom); the lower third suits YouTube.',
      'vx.volume.h': 'Music level under the voice, from 0 to 1. 0.2 is a quiet bed; 0.5 is a music-led spot.',
      'vx.pr.photo.h': 'A sharp, front-facing photo of the presenter with the face clearly visible and a plain background. The engine animates this exact face, so lighting and expression carry into the clip.',
      'vx.pr.script.h': 'What the presenter says, as spoken language: short sentences, a hook in the first line, the offer, one call to action. About 2.5 words per second; 40 words make a 15-second clip.',
      'vx.pr.voice.h': 'The voice the presenter speaks with. Match age and energy to the photo; the language follows the campaign.',
      'vx.pr.direction.h': 'Optional notes for the performance: “friendly, slightly amused”, “serious, eye contact”, “excited, fast”. One line.',
      'vx.pr.headline.h': 'The on-screen title under the presenter, in the brand font. Three to six words; it stays for the whole clip.',
      'vx.cast.brief.h': 'Describe the presenter you want cast: age, look, style, setting. Example: “A woman in her thirties, warm smile, denim shirt, bright kitchen.” Four portraits are made; pick one.',
      'vx.cast.name.h': 'A name to find this presenter again in the cast list. Not shown in the video.',
      'vx.cast.tier.h': 'Standard is a natural talking head at 1080p; premium adds body motion and gestures for a more lively take. Credits per second differ.',
      'vx.brief.ex.1.t': 'Product launch',
      'vx.brief.ex.1.b': 'Launch of [product]: show it in use in the first two seconds, say the one thing it does better ([claim]), end on the price and “Shop now”. Mood: bright, confident, fast.',
      'vx.brief.ex.2.t': 'Limited offer',
      'vx.brief.ex.2.b': '[Offer, e.g. 20 % off until Sunday] on [product]. Open with the offer on screen, show three quick uses, close with the deadline and the button. Mood: urgent but friendly, no shouting.',
      'vx.brief.ex.3.t': 'Brand story',
      'vx.brief.ex.3.b': 'Why [brand] exists: the problem our customers had, how we solve it, one real result. Calm pace, natural light, people over product; the tagline on the end card.',
      'vx.pr.script.ex.1.t': 'Product demo',
      'vx.pr.script.ex.1.b': 'Okay, this is the one thing I wish I had found earlier. [Product] does [benefit] in about [time], and I use it every single day. Look at this. [One sentence about the result.] If you want to try it, the link is right here, and [offer] is on this week.',
      'vx.pr.script.ex.2.t': 'Offer',
      'vx.pr.script.ex.2.b': 'Quick one, because this ends on [day]. [Brand] is doing [offer] on [product]. I have used it for [time], and honestly the difference is [benefit]. Tap the link, use code [code], and thank me later.',
      'vx.pr.script.ex.3.t': 'Three reasons',
      'vx.pr.script.ex.3.b': 'Three reasons people switch to [product]. One: [benefit 1]. Two: [benefit 2]. Three: [benefit 3]. That’s it, that’s the whole pitch. Link below if you want to see it for yourself.',
      'vx.pr.direction.ex.1.t': 'Friendly',
      'vx.pr.direction.ex.1.b': 'friendly, slightly amused, like telling a friend',
      'vx.pr.direction.ex.2.t': 'Confident',
      'vx.pr.direction.ex.2.b': 'calm and confident, steady eye contact, no rush',
      'vx.pr.direction.ex.3.t': 'Excited',
      'vx.pr.direction.ex.3.b': 'excited, fast, big smile on the offer',
      'vx.pr.headline.ex.1.t': 'Benefit',
      'vx.pr.headline.ex.1.b': '[Benefit] in [time]',
      'vx.pr.headline.ex.2.t': 'Offer',
      'vx.pr.headline.ex.2.b': '[X %] off until [day]',
      'vx.pr.headline.ex.3.t': 'Proof',
      'vx.pr.headline.ex.3.b': '[Number] customers can’t be wrong',
      'vx.cast.brief.ex.1.t': 'Warm expert',
      'vx.cast.brief.ex.1.b': 'A woman in her late thirties, warm smile, natural make-up, linen shirt, bright home office with plants, soft daylight.',
      'vx.cast.brief.ex.2.t': 'Young and energetic',
      'vx.cast.brief.ex.2.b': 'A man in his mid twenties, athletic, hoodie, modern kitchen, phone-camera look, morning light.',
      'vx.cast.brief.ex.3.t': 'Trusted professional',
      'vx.cast.brief.ex.3.b': 'A man in his fifties, grey beard, navy blazer over a t-shirt, clean studio background in the brand colour, even light.',
      'vx.prompt.ex.1.t': 'Product close-up',
      'vx.prompt.ex.1.b': 'Close-up of [product] on a wooden table, hands entering the frame to pick it up, soft window light, slow push-in.',
      'vx.prompt.ex.2.t': 'Lifestyle',
      'vx.prompt.ex.2.b': 'A woman walks through a sunlit kitchen holding [product], camera follows at waist height, shallow depth of field, warm tones.',
      'vx.prompt.ex.3.t': 'Hero shot',
      'vx.prompt.ex.3.b': '[Product] on a dark reflective surface, a single beam of light sweeping across it, slow orbit, dramatic, no text.',
'vx.nav': 'Videos', 'vx.title': 'Video spots', 'vx.new': 'New video', 'vx.create': 'Direct & render',
      'vx.brand': 'Brand', 'vx.focus': 'Section (optional)', 'vx.platform': 'Platform', 'vx.length': 'Length (s)',
      'vx.aspect': 'Format', 'vx.quality': 'Quality', 'vx.engine': 'Engine', 'vx.engineAuto': 'Account default',
      'vx.voice': 'Voice-over', 'vx.music': 'Music', 'vx.musicAuto': 'Match the brief', 'vx.outputs': 'Also render',
      'vx.brief': 'Your brief (optional) — offer, must-say line, mood', 'vx.back': 'All videos',
      'vx.empty': 'No videos yet — direct your first spot.', 'vx.save': 'Save', 'vx.saveRender': 'Save & render',
      'vx.render': 'Render', 'vx.saved': 'Saved', 'vx.st.rendering': 'Rendering', 'vx.st.ready': 'Ready',
      'vx.st.failed': 'Failed', 'vx.st.queued': 'Queued',
      'vx.err.render_failed': 'The video could not be rendered. The reserved credits were returned; please try again.', 'vx.err.render_timeout': 'The video engine took too long to answer. The reserved credits were returned; please try again.', 'vx.timeline': 'Timeline', 'vx.scene': 'Scene',
      'vx.endCard': 'End card', 'vx.text': 'On-screen text', 'vx.vo': 'Voice-over line', 'vx.prompt': 'Shot prompt',
      'vx.dur': 'Length (s)', 'vx.trim': 'Trim start (s)', 'vx.source': 'Picture', 'vx.src.generated': 'AI footage',
      'vx.src.image': 'Still image', 'vx.src.color': 'Brand colour', 'vx.color': 'Colour', 'vx.transition': 'Transition',
      'vx.regen': 'Re-generate this shot on the next render', 'vx.left': 'Move left', 'vx.right': 'Move right',
      'vx.del': 'Remove scene', 'vx.add': 'Add scene', 'vx.captions': 'Captions', 'vx.capAdd': 'Add caption',
      'vx.capVo': 'From voice-over', 'vx.capOn': 'Burn in captions', 'vx.capPos': 'Position', 'vx.pos.top': 'Top',
      'vx.pos.center': 'Centre', 'vx.pos.bottom': 'Bottom',
      'vx.capStyle': 'Caption style', 'vx.capAccent': 'Accent', 'vx.cs.box': 'Box', 'vx.cs.highlight': 'Highlight', 'vx.cs.oneword': 'One word', 'vx.cs.slam': 'Slam', 'vx.cs.topline': 'Top line', 'vx.cs.box.d': 'Whole phrases on a dark box: the classic, easy-to-read subtitle.', 'vx.cs.highlight.d': 'Short phrases; the word being spoken lights up in the accent colour.', 'vx.cs.oneword.d': 'One big word at a time, in step with the voice-over.', 'vx.cs.slam.d': 'Two words at most, huge, in capitals, centred: punchy hooks.', 'vx.cs.topline.d': 'One quiet line near the top with the key word in the accent colour.', 'vx.capGate': 'Before the final pass every caption is checked: it stays inside the platform’s safe zone, keeps a readable size and contrast, never covers the logo, headline or watermark and never runs over the end card.', 'vx.capReport': '{n} captions · {style}', 'vx.capTimed': 'timed to the voice-over', 'vx.capMoved': '{n} moved into a clear spot', 'vx.capFixed': 'size or contrast corrected', 'vx.sound': 'Sound & format', 'vx.volume': 'Music volume',
      'vx.headline': 'Headline', 'vx.cta': 'Button text', 'vx.url': 'Link shown', 'vx.cost': 'Re-render: {n} credits ({s} s of new footage)',
      'vx.costFree': 'Re-render: free — no new footage', 'vx.unsaved': 'Unsaved changes',
      'vx.conflict': 'This video changed elsewhere — reloaded the latest version.', 'vx.download': 'Download', 'vx.adlink.h': 'How the link shows under the video in the feed: your domain, the closing line and the button. Posts also get the link as a first comment.',
      'vx.motion': 'Motion graphic: brand stills and text, no AI footage — 2 credits per 15 s.',
      'vx.perBlock': '{n} credits / 15 s', 'vx.degraded': '{n} scene(s) used brand colour instead of AI footage (not billed).',
      'vx.animate': 'Animate', 'vx.animate.noImage': 'This creative has no saved picture to animate yet.', 'vx.animate.started': 'Animating your creative — headline, brand end card and music included. The clip is rendering under Videos.',
      'vx.pr': 'Presenter', 'vx.pr.title': 'Presenter video', 'vx.pr.sub': 'A person from your photo says your script — a UGC-style spot, filmed by AdPilot\'s engines and billed in credits.', 'vx.pr.photo': 'Presenter photo', 'vx.pr.pick': 'Choose a photo (PNG, JPEG or WebP, up to 10 MB)', 'vx.pr.replace': 'Replace photo', 'vx.pr.script': 'Script', 'vx.pr.scriptPh': 'What the presenter says — 2 to 4 sentences work best.', 'vx.pr.voice': 'Voice', 'vx.pr.direction': 'Delivery (optional)', 'vx.pr.directionPh': 'Warm and confident, light smile, natural hand gestures', 'vx.pr.headline': 'Title (optional)', 'vx.pr.est': '≈ {s} s of speech · {n} credits', 'vx.pr.make': 'Film the presenter', 'vx.pr.needPhoto': 'Add a presenter photo first.', 'vx.pr.needScript': 'Write a script of at least 10 characters.', 'vx.pr.badFile': 'That file is not a PNG, JPEG or WebP picture.', 'vx.pr.tooBig': 'That picture is over 10 MB.', 'vx.pr.unavailable': 'Presenter videos are not available right now.', 'vx.pr.house': 'Presenter spots render on AdPilot credits ({n} credits per 15 s of speech), never on your own keys.', 'vx.pr.started': 'Filming your presenter — the spot is rendering under Videos.', 'vx.pr.ai': 'A presenter spot shows a realistic person saying words they never said: a deep fake under the EU AI Act. AdPilot marks the video file as AI-generated. As the publisher you must disclose it visibly when you publish it (Art. 50(4)); the AI label in Brand kit adds that disclosure to every caption published for this brand.', 'vx.pr.labelOn': 'The AI label is on for this brand: captions published for it carry the disclosure.', 'vx.pr.labelOff': 'The AI label is off for this brand. Switch it on in Brand kit before you publish this spot.',
      'vx.cast.tab': 'Cast presenter', 'vx.cast.own': 'Your photo', 'vx.cast.pick': 'Presenter', 'vx.cast.none': 'No cast presenter for this brand yet — cast one below.', 'vx.cast.new': 'New presenter', 'vx.cast.name': 'Name', 'vx.cast.namePh': 'Mara', 'vx.cast.brief': 'Who is the presenter?', 'vx.cast.briefPh': 'A woman in her thirties, warm smile, short dark hair, linen shirt — 12 to 400 characters.', 'vx.cast.go': 'Cast for {n} credits', 'vx.cast.started': 'Casting — four portraits are on the way.', 'vx.cast.limit': 'Your plan keeps up to {n} cast presenters per brand; the casting fee is {c} credits, one time.', 'vx.cast.limitAll': 'Your plan keeps cast presenters per brand without a fixed limit (fair use); the casting fee is {c} credits, one time.', 'vx.cast.full': 'This brand keeps the plan\'s number of presenters. Forget one to cast another, or upgrade.', 'vx.cast.needPick': 'Choose a presenter first.', 'vx.cast.notReady': 'This presenter is not ready yet.', 'vx.cast.needBrief': 'Describe the presenter in at least 12 characters.', 'vx.cast.forget': 'Forget presenter', 'vx.cast.unavailable': 'Casting is not available right now — use your own photo.', 'vx.cast.ai': 'A cast presenter is a synthetic person: no real person is shown. The spot is still marked as AI-generated and must be disclosed when published.', 'vx.cast.tier': 'Tier', 'vx.cast.tierStd': 'Standard · {n} credits per 15 s', 'vx.cast.tierPro': 'Premium · {n} credits per 15 s', 'vx.cast.tierLocked': 'Premium — not in your plan', 'vx.cast.house': 'Included presenters: six synthetic people every account can film, no casting fee. Cast your own for a face only your brand uses.', 'vx.cast.houseTag': 'Included', 'vx.cast.houseTag.h': 'A default presenter: included with your plan, shared by every account. It cannot be renamed or forgotten.',
      'vx.cmp.title': 'What 15 s of video costs', 'vx.cmp.quality': 'Quality', 'vx.cmp.house': 'AdPilot engines', 'vx.cmp.own': 'Your fal.ai key', 'vx.cmp.credits': '{n} credits (≈ €{eur})', 'vx.cmp.usd': '≈ ${n} on your fal.ai bill', 'vx.cmp.na': 'not available',
      'vx.cmp.runsOwn': 'This video renders on your own fal.ai key — {n} own-key render credits left this period.', 'vx.cmp.runsOwnUnlimited': 'This video renders on your own fal.ai key.', 'vx.cmp.runsHouse': 'This video renders on AdPilot credits.', 'vx.cmp.note': 'Own-key prices are the vendors\' list prices for clean footage, billed by fal.ai to your account; AdPilot credits include direction, voice-over, music and mixing. Add or remove your fal.ai key under Settings.',
      'vx.vskip': 'Voice-over skipped: no voice engine is configured.', 'vx.drag': 'Drag scenes to reorder; tap to edit.',
      'vx.delete': 'Delete video', 'vx.deleteConfirm': 'Delete “{name}”? The video file, its poster and every saved version go; this cannot be undone.', 'vx.deleted': 'Video deleted.', 'vx.deleteRendering': 'This video is still rendering — delete it when it has finished.', 'vx.name': 'Title', 'vx.open': 'Open in video editor', 'vx.queuedMsg': 'Queued — rendering starts shortly.',
      'vx.noPreview': 'The preview appears here after the first render.', 'vx.unavailable': 'not configured',
      'vx.direct': 'Direct the storyboard', 'vx.st.storyboard': 'Storyboard', 'vx.sb.ready': 'Storyboard ready — review the scenes, then press Render.',
      'vx.sb.title': 'Storyboard review', 'vx.sb.note': 'Nothing has been rendered or billed yet. Edit the on-screen text, the voice-over and the shot prompts below, reorder or remove scenes, then press Render.',
      'vx.sb.cost': 'First render: {n} credits ({s} s of footage)', 'vx.sb.costMotion': 'First render: {n} credits — motion graphic, no AI footage',
      'vx.sb.hint': 'Tap a scene in the timeline for its colour, picture source, transition and length.',
      'vx.clip': 'footage', 'vx.newShot': 'new shot'
    },
    ro: {
      'vx.brand.h': 'Brandul pentru care e spotul. Kitul lui (culori, fonturi, logo, voce, cuvinte interzise) dirijează fiecare cadru și cardul final.',
      'vx.focus.h': 'Un produs sau o pagină în centrul spotului. Lasă gol pentru un spot de brand; numește o secțiune pentru un spot de produs („Colecția de iarnă”, „Prețuri”).',
      'vx.platform.h': 'Unde va rula spotul. Stabilește zonele sigure, ritmul și stilul subtitrărilor: TikTok și Reels sunt verticale și rapide, YouTube e orizontal și mai calm.',
      'vx.length.h': 'Lungimea totală în secunde. 6–10 s pentru o reclamă în feed sau story, 15 s pentru un spot de produs, 30 s pentru o poveste. Creditele se numără pe blocuri de 15 secunde.',
      'vx.aspect.h': 'Cadrul: 9:16 pentru Reels, TikTok și Stories, 1:1 pentru feed, 16:9 pentru YouTube și site-uri. Imaginile care nu se potrivesc sunt puse întregi pe o copie estompată și întunecată a lor, niciodată decupate.',
      'vx.quality.h': 'Schița e o previzualizare rapidă și ieftină; standard e un spot curat la 720p pentru social; premium e 1080p cu cel mai cinematic material; 4K e pentru ecrane și TV. Grafica în mișcare folosește doar imaginile și textul brandului: fără filmări AI, 2 credite la 15 s.',
      'vx.engine.h': 'Ce motor de filmare randează cadrele. „Implicit pe cont” lasă studioul să aleagă cel mai bun motor pentru nivelul de calitate; alege unul doar dacă ai un motiv (o cheie proprie, un stil preferat).',
      'vx.voice.h': 'Vocea care citește replicile de voice-over. Alege una potrivită brandului (caldă, energică, calmă); limba urmează campania. „Fără” păstrează doar muzica.',
      'vx.music.h': 'Muzica de fundal a spotului. „Potrivește briefului” alege o piesă după atmosferă; sau alege o anumită stare. Muzica e coborâtă automat sub voce.',
      'vx.outputs.h': 'Formate suplimentare randate din același storyboard, de exemplu 1:1 lângă 9:16. Fiecare format în plus e o a doua randare a filmării, deci costă aceleași credite încă o dată.',
      'vx.brief.h': 'Spune regizorului ce contează: oferta, o replică obligatorie, atmosfera, ce să evite. Ajung una sau două propoziții; storyboard-ul arată cum a fost înțeles înainte să se factureze ceva.',
      'vx.text.h': 'Cuvintele afișate pe ecran în această scenă: un titlu scurt, 2–6 cuvinte, în fontul brandului, cu o plachetă în spate. Lasă gol pentru imagine pură.',
      'vx.vo.h': 'Ce spune vocea peste această scenă. Cam 2,5 cuvinte pe secundă: o scenă de 4 secunde încape zece cuvinte. Subtitrările se fac din această replică.',
      'vx.prompt.h': 'Ce vede camera: subiect, acțiune, decor, lumină, mișcare de cameră. Exemplu: „Prim-plan cu mâini turnând cafea, lumină de dimineață de la fereastră, apropiere lentă.” Evită textul în imagine; îl adaugă studioul.',
      'vx.dur.h': 'Cât rămâne scena pe ecran, în secunde. Filmarea e generată la această lungime; o imagine statică e ținută atât.',
      'vx.trim.h': 'Secunde tăiate de la începutul filmării generate, când primul moment e slab. Scena își păstrează lungimea folosind secundele următoare.',
      'vx.source.h': 'De unde vine imaginea scenei: filmare AI din prompt, o imagine din galeria ta sau o culoare simplă a brandului (gratuit, bun pentru carduri de text).',
      'vx.color.h': 'Culoarea de fundal a unei scene de culoare. Alege din paleta brandului ca spotul să rămână pe brand.',
      'vx.transition.h': 'Cum se leagă scena de următoarea: tăietura e cea mai rapidă și modernă; fondu-ul e mai blând; wipe-ul e pentru schimbare de capitol.',
      'vx.capStyle.h': 'Cum arată subtitrările: cutie e o plachetă închisă, evidențiere marchează fiecare cuvânt rostit, un cuvânt arată câte un cuvânt, slam face frazele să sară, linie sus lasă treimea de jos liberă.',
      'vx.capAccent.h': 'Culoarea cu care e marcat cuvântul sau fraza rostită. Implicit accentul brandului; alege o culoare din paletă care rămâne lizibilă pe filmare.',
      'vx.capPos.h': 'Unde stau subtitrările. Mijlocul e cel mai sigur pe TikTok și Reels (interfața acoperă partea de jos); treimea de jos se potrivește pe YouTube.',
      'vx.volume.h': 'Nivelul muzicii sub voce, de la 0 la 1. 0,2 e un fundal discret; 0,5 e un spot condus de muzică.',
      'vx.pr.photo.h': 'O fotografie clară, din față, a prezentatorului, cu fața vizibilă și un fundal simplu. Motorul animează exact această față, deci lumina și expresia trec în clip.',
      'vx.pr.script.h': 'Ce spune prezentatorul, ca limbă vorbită: propoziții scurte, un cârlig în prima replică, oferta, un îndemn la acțiune. Cam 2,5 cuvinte pe secundă; 40 de cuvinte fac un clip de 15 secunde.',
      'vx.pr.voice.h': 'Vocea cu care vorbește prezentatorul. Potrivește vârsta și energia cu fotografia; limba urmează campania.',
      'vx.pr.direction.h': 'Indicații opționale pentru interpretare: „prietenos, ușor amuzat”, „serios, contact vizual”, „entuziasmat, rapid”. O linie.',
      'vx.pr.headline.h': 'Titlul de pe ecran sub prezentator, în fontul brandului. Trei până la șase cuvinte; rămâne pe tot clipul.',
      'vx.cast.brief.h': 'Descrie prezentatorul pe care vrei să-l distribui: vârstă, aspect, stil, decor. Exemplu: „O femeie de treizeci și ceva de ani, zâmbet cald, cămașă din denim, bucătărie luminoasă.” Se fac patru portrete; alegi unul.',
      'vx.cast.name.h': 'Un nume ca să regăsești acest prezentator în listă. Nu apare în video.',
      'vx.cast.tier.h': 'Standard e un cap vorbitor natural la 1080p; premium adaugă mișcare a corpului și gesturi pentru o interpretare mai vie. Creditele pe secundă diferă.',
      'vx.brief.ex.1.t': 'Lansare de produs',
      'vx.brief.ex.1.b': 'Lansarea [produs]: arată-l în folosire în primele două secunde, spune singurul lucru pe care îl face mai bine ([afirmație]), încheie cu prețul și „Cumpără acum”. Atmosferă: luminoasă, sigură, rapidă.',
      'vx.brief.ex.2.t': 'Ofertă limitată',
      'vx.brief.ex.2.b': '[Oferta, ex. 20 % reducere până duminică] la [produs]. Deschide cu oferta pe ecran, arată trei utilizări rapide, închide cu termenul și butonul. Atmosferă: urgentă dar prietenoasă, fără strigăte.',
      'vx.brief.ex.3.t': 'Povestea brandului',
      'vx.brief.ex.3.b': 'De ce există [brand]: problema pe care o aveau clienții noștri, cum o rezolvăm, un rezultat real. Ritm calm, lumină naturală, oameni înaintea produsului; sloganul pe cardul final.',
      'vx.pr.script.ex.1.t': 'Demo de produs',
      'vx.pr.script.ex.1.b': 'Bun, ăsta e lucrul pe care aș fi vrut să-l descopăr mai devreme. [Produs] face [beneficiu] în cam [timp] și îl folosesc în fiecare zi. Uită-te aici. [O propoziție despre rezultat.] Dacă vrei să-l încerci, linkul e chiar aici, iar [oferta] e valabilă săptămâna asta.',
      'vx.pr.script.ex.2.t': 'Ofertă',
      'vx.pr.script.ex.2.b': 'Pe scurt, pentru că se termină [zi]. [Brand] are [oferta] la [produs]. Îl folosesc de [timp] și, sincer, diferența e [beneficiu]. Apasă pe link, folosește codul [cod] și o să-mi mulțumești mai târziu.',
      'vx.pr.script.ex.3.t': 'Trei motive',
      'vx.pr.script.ex.3.b': 'Trei motive pentru care oamenii trec la [produs]. Unu: [beneficiu 1]. Doi: [beneficiu 2]. Trei: [beneficiu 3]. Atât, ăsta e tot discursul. Linkul e mai jos dacă vrei să vezi cu ochii tăi.',
      'vx.pr.direction.ex.1.t': 'Prietenos',
      'vx.pr.direction.ex.1.b': 'prietenos, ușor amuzat, ca și cum ai povesti unui prieten',
      'vx.pr.direction.ex.2.t': 'Sigur pe el',
      'vx.pr.direction.ex.2.b': 'calm și sigur, contact vizual constant, fără grabă',
      'vx.pr.direction.ex.3.t': 'Entuziasmat',
      'vx.pr.direction.ex.3.b': 'entuziasmat, rapid, zâmbet mare la ofertă',
      'vx.pr.headline.ex.1.t': 'Beneficiu',
      'vx.pr.headline.ex.1.b': '[Beneficiu] în [timp]',
      'vx.pr.headline.ex.2.t': 'Ofertă',
      'vx.pr.headline.ex.2.b': '[X %] reducere până [zi]',
      'vx.pr.headline.ex.3.t': 'Dovadă',
      'vx.pr.headline.ex.3.b': '[Număr] clienți nu se pot înșela',
      'vx.cast.brief.ex.1.t': 'Expertă caldă',
      'vx.cast.brief.ex.1.b': 'O femeie spre patruzeci de ani, zâmbet cald, machiaj natural, cămașă din in, birou de acasă luminos cu plante, lumină blândă de zi.',
      'vx.cast.brief.ex.2.t': 'Tânăr și energic',
      'vx.cast.brief.ex.2.b': 'Un bărbat de douăzeci și ceva de ani, atletic, hanorac, bucătărie modernă, aspect de cameră de telefon, lumină de dimineață.',
      'vx.cast.brief.ex.3.t': 'Profesionist de încredere',
      'vx.cast.brief.ex.3.b': 'Un bărbat de cincizeci și ceva de ani, barbă căruntă, sacou bleumarin peste tricou, fundal de studio curat în culoarea brandului, lumină uniformă.',
      'vx.prompt.ex.1.t': 'Prim-plan produs',
      'vx.prompt.ex.1.b': 'Prim-plan cu [produs] pe o masă de lemn, mâini care intră în cadru și îl ridică, lumină blândă de la fereastră, apropiere lentă.',
      'vx.prompt.ex.2.t': 'Lifestyle',
      'vx.prompt.ex.2.b': 'O femeie traversează o bucătărie însorită ținând [produs], camera o urmărește la înălțimea taliei, profunzime mică, tonuri calde.',
      'vx.prompt.ex.3.t': 'Cadru hero',
      'vx.prompt.ex.3.b': '[Produs] pe o suprafață întunecată reflectorizantă, un singur fascicul de lumină care trece peste el, rotire lentă, dramatic, fără text.',
'vx.nav': 'Videoclipuri', 'vx.title': 'Spoturi video', 'vx.new': 'Video nou', 'vx.create': 'Regizează și randează',
      'vx.brand': 'Brand', 'vx.focus': 'Secțiune (opțional)', 'vx.platform': 'Platformă', 'vx.length': 'Durată (s)',
      'vx.aspect': 'Format', 'vx.quality': 'Calitate', 'vx.engine': 'Motor', 'vx.engineAuto': 'Implicit cont',
      'vx.voice': 'Voce', 'vx.music': 'Muzică', 'vx.musicAuto': 'Potrivit cu brief-ul', 'vx.outputs': 'Randează și',
      'vx.brief': 'Brief-ul tău (opțional) — ofertă, mesaj obligatoriu, atmosferă', 'vx.back': 'Toate videoclipurile',
      'vx.empty': 'Niciun video încă — regizează primul spot.', 'vx.save': 'Salvează', 'vx.saveRender': 'Salvează și randează',
      'vx.render': 'Randează', 'vx.saved': 'Salvat', 'vx.st.rendering': 'Se randează', 'vx.st.ready': 'Gata',
      'vx.st.failed': 'Eșuat', 'vx.st.queued': 'În coadă',
      'vx.err.render_failed': 'Videoclipul nu a putut fi randat. Creditele rezervate au fost returnate; încearcă din nou.', 'vx.err.render_timeout': 'Motorul video a răspuns prea târziu. Creditele rezervate au fost returnate; încearcă din nou.', 'vx.timeline': 'Cronologie', 'vx.scene': 'Scenă',
      'vx.endCard': 'Card final', 'vx.text': 'Text pe ecran', 'vx.vo': 'Replică voce', 'vx.prompt': 'Prompt cadru',
      'vx.dur': 'Durată (s)', 'vx.trim': 'Taie începutul (s)', 'vx.source': 'Imagine', 'vx.src.generated': 'Filmare AI',
      'vx.src.image': 'Imagine statică', 'vx.src.color': 'Culoare brand', 'vx.color': 'Culoare', 'vx.transition': 'Tranziție',
      'vx.regen': 'Regenerează cadrul la următoarea randare', 'vx.left': 'Mută la stânga', 'vx.right': 'Mută la dreapta',
      'vx.del': 'Șterge scena', 'vx.add': 'Adaugă scenă', 'vx.captions': 'Subtitrări', 'vx.capAdd': 'Adaugă subtitrare',
      'vx.capVo': 'Din voce', 'vx.capOn': 'Arde subtitrările', 'vx.capPos': 'Poziție', 'vx.pos.top': 'Sus',
      'vx.pos.center': 'Centru', 'vx.pos.bottom': 'Jos',
      'vx.capStyle': 'Stil subtitrări', 'vx.capAccent': 'Accent', 'vx.cs.box': 'Casetă', 'vx.cs.highlight': 'Evidențiat', 'vx.cs.oneword': 'Un cuvânt', 'vx.cs.slam': 'Slam', 'vx.cs.topline': 'Linie sus', 'vx.cs.box.d': 'Fraze întregi pe o casetă închisă: subtitrarea clasică, ușor de citit.', 'vx.cs.highlight.d': 'Fraze scurte; cuvântul rostit se aprinde în culoarea de accent.', 'vx.cs.oneword.d': 'Un singur cuvânt mare pe rând, în ritmul vocii.', 'vx.cs.slam.d': 'Cel mult două cuvinte, uriașe, cu majuscule, centrate: hook-uri cu impact.', 'vx.cs.topline.d': 'O linie discretă în partea de sus, cu cuvântul-cheie în culoarea de accent.', 'vx.capGate': 'Înainte de pasul final, fiecare subtitrare e verificată: rămâne în zona sigură a platformei, păstrează o mărime și un contrast lizibile, nu acoperă logoul, titlul sau filigranul și nu trece peste cadrul final.', 'vx.capReport': '{n} subtitrări · {style}', 'vx.capTimed': 'sincronizate cu vocea', 'vx.capMoved': '{n} mutate într-un loc liber', 'vx.capFixed': 'mărime sau contrast corectate', 'vx.sound': 'Sunet și format', 'vx.volume': 'Volum muzică',
      'vx.headline': 'Titlu', 'vx.cta': 'Text buton', 'vx.url': 'Link afișat', 'vx.cost': 'Re-randare: {n} credite ({s} s filmare nouă)',
      'vx.costFree': 'Re-randare: gratuită — fără filmare nouă', 'vx.unsaved': 'Modificări nesalvate',
      'vx.conflict': 'Videoclipul a fost modificat în altă parte — am reîncărcat ultima versiune.', 'vx.download': 'Descarcă', 'vx.adlink.h': 'Așa apare linkul sub videoclip în feed: domeniul tău, replica de final și butonul. Postările primesc linkul și ca prim comentariu.',
      'vx.motion': 'Grafică animată: imagini și text de brand, fără filmare AI — 2 credite / 15 s.',
      'vx.perBlock': '{n} credite / 15 s', 'vx.degraded': '{n} scenă(e) au folosit culoarea brandului în loc de filmare AI (nefacturat).',
      'vx.animate': 'Animează', 'vx.animate.noImage': 'Această reclamă nu are încă o imagine salvată de animat.', 'vx.animate.started': 'Reclama se animează — cu titlu, cadru final de brand și muzică. Clipul se randează în Videoclipuri.',
      'vx.pr': 'Prezentator', 'vx.pr.title': 'Video cu prezentator', 'vx.pr.sub': 'O persoană din fotografia ta rostește scenariul — un spot în stil UGC, filmat de motoarele AdPilot și facturat în credite.', 'vx.pr.photo': 'Fotografia prezentatorului', 'vx.pr.pick': 'Alege o fotografie (PNG, JPEG sau WebP, până la 10 MB)', 'vx.pr.replace': 'Înlocuiește fotografia', 'vx.pr.script': 'Scenariu', 'vx.pr.scriptPh': 'Ce spune prezentatorul — 2 până la 4 propoziții merg cel mai bine.', 'vx.pr.voice': 'Voce', 'vx.pr.direction': 'Interpretare (opțional)', 'vx.pr.directionPh': 'Caldă și sigură, zâmbet discret, gesturi naturale', 'vx.pr.headline': 'Titlu (opțional)', 'vx.pr.est': '≈ {s} s de vorbire · {n} credite', 'vx.pr.make': 'Filmează prezentatorul', 'vx.pr.needPhoto': 'Adaugă mai întâi o fotografie a prezentatorului.', 'vx.pr.needScript': 'Scrie un scenariu de cel puțin 10 caractere.', 'vx.pr.badFile': 'Fișierul nu este o imagine PNG, JPEG sau WebP.', 'vx.pr.tooBig': 'Imaginea depășește 10 MB.', 'vx.pr.unavailable': 'Videoclipurile cu prezentator nu sunt disponibile momentan.', 'vx.pr.house': 'Spoturile cu prezentator se randează pe credite AdPilot ({n} credite la 15 s de vorbire), niciodată pe cheile tale.', 'vx.pr.started': 'Prezentatorul se filmează — spotul se randează la Videoclipuri.', 'vx.pr.ai': 'Un spot cu prezentator arată o persoană realistă care rostește cuvinte pe care nu le-a spus niciodată: un deepfake conform Regulamentului UE privind IA. AdPilot marchează fișierul video ca generat cu AI. Ca publicator, trebuie să dezvălui acest lucru în mod vizibil când îl publici (art. 50 alin. (4)); eticheta AI din Kitul de brand adaugă această dezvăluire la fiecare text publicat pentru acest brand.', 'vx.pr.labelOn': 'Eticheta AI este activată pentru acest brand: textele publicate pentru el conțin dezvăluirea.', 'vx.pr.labelOff': 'Eticheta AI este dezactivată pentru acest brand. Activeaz-o din Kitul de brand înainte să publici acest spot.',
      'vx.cast.tab': 'Prezentator distribuit', 'vx.cast.own': 'Fotografia ta', 'vx.cast.pick': 'Prezentator', 'vx.cast.none': 'Niciun prezentator distribuit pentru acest brand încă — creează unul mai jos.', 'vx.cast.new': 'Prezentator nou', 'vx.cast.name': 'Nume', 'vx.cast.namePh': 'Mara', 'vx.cast.brief': 'Cine este prezentatorul?', 'vx.cast.briefPh': 'O femeie de treizeci și ceva de ani, zâmbet cald, păr scurt și închis, cămașă de in — 12 până la 400 de caractere.', 'vx.cast.go': 'Distribuie pentru {n} credite', 'vx.cast.started': 'Casting în curs — patru portrete sunt pe drum.', 'vx.cast.limit': 'Planul tău păstrează până la {n} prezentatori distribuiți pe brand; taxa de casting este de {c} credite, o singură dată.', 'vx.cast.limitAll': 'Planul tău păstrează prezentatori distribuiți pe brand fără limită fixă (utilizare rezonabilă); taxa de casting este de {c} credite, o singură dată.', 'vx.cast.full': 'Acest brand păstrează numărul de prezentatori din plan. Uită unul pentru a distribui altul sau fă upgrade.', 'vx.cast.needPick': 'Alege mai întâi un prezentator.', 'vx.cast.notReady': 'Acest prezentator nu este gata încă.', 'vx.cast.needBrief': 'Descrie prezentatorul în cel puțin 12 caractere.', 'vx.cast.forget': 'Uită prezentatorul', 'vx.cast.unavailable': 'Castingul nu este disponibil momentan — folosește propria fotografie.', 'vx.cast.ai': 'Un prezentator distribuit este o persoană sintetică: nu este arătată nicio persoană reală. Spotul este totuși marcat ca generat cu AI și trebuie dezvăluit la publicare.', 'vx.cast.tier': 'Nivel', 'vx.cast.tierStd': 'Standard · {n} credite la 15 s', 'vx.cast.tierPro': 'Premium · {n} credite la 15 s', 'vx.cast.tierLocked': 'Premium — nu este inclus în planul tău', 'vx.cast.house': 'Prezentatori incluși: șase persoane sintetice pe care le poate filma orice cont, fără taxă de casting. Distribuie-ți propriul prezentator pentru un chip folosit doar de brandul tău.', 'vx.cast.houseTag': 'Inclus', 'vx.cast.houseTag.h': 'Un prezentator implicit: inclus în planul tău, comun tuturor conturilor. Nu poate fi redenumit sau uitat.',
      'vx.cmp.title': 'Cât costă 15 s de video', 'vx.cmp.quality': 'Calitate', 'vx.cmp.house': 'Motoarele AdPilot', 'vx.cmp.own': 'Cheia ta fal.ai', 'vx.cmp.credits': '{n} credite (≈ {eur} €)', 'vx.cmp.usd': '≈ {n} $ pe factura ta fal.ai', 'vx.cmp.na': 'indisponibil',
      'vx.cmp.runsOwn': 'Acest video se randează pe cheia ta fal.ai — {n} credite de randare pe cheie proprie rămase în această perioadă.', 'vx.cmp.runsOwnUnlimited': 'Acest video se randează pe cheia ta fal.ai.', 'vx.cmp.runsHouse': 'Acest video se randează pe creditele AdPilot.', 'vx.cmp.note': 'Prețurile pe cheie proprie sunt prețurile de listă ale furnizorilor pentru filmare brută, facturate de fal.ai contului tău; creditele AdPilot includ regia, vocea, muzica și mixajul. Adaugă sau șterge cheia fal.ai din Setări.',
      'vx.vskip': 'Vocea a fost omisă: niciun motor de voce configurat.', 'vx.drag': 'Trage scenele pentru reordonare; atinge pentru editare.',
      'vx.delete': 'Șterge videoclipul', 'vx.deleteConfirm': 'Ștergi „{name}”? Fișierul video, afișul și toate versiunile salvate dispar; acțiunea nu poate fi anulată.', 'vx.deleted': 'Videoclipul a fost șters.', 'vx.deleteRendering': 'Acest videoclip încă se randează — șterge-l după ce s-a terminat.', 'vx.name': 'Titlu', 'vx.open': 'Deschide în editorul video', 'vx.queuedMsg': 'În coadă — randarea începe în curând.',
      'vx.noPreview': 'Previzualizarea apare aici după prima randare.', 'vx.unavailable': 'neconfigurat',
      'vx.direct': 'Regizează storyboard-ul', 'vx.st.storyboard': 'Storyboard', 'vx.sb.ready': 'Storyboard gata — verifică scenele, apoi apasă Randează.',
      'vx.sb.title': 'Verificarea storyboard-ului', 'vx.sb.note': 'Nimic nu a fost randat sau facturat încă. Modifică textul de pe ecran, vocea și prompturile cadrelor de mai jos, reordonează sau șterge scene, apoi apasă Randează.',
      'vx.sb.cost': 'Prima randare: {n} credite ({s} s de filmare)', 'vx.sb.costMotion': 'Prima randare: {n} credite — grafică animată, fără filmare AI',
      'vx.sb.hint': 'Atinge o scenă din cronologie pentru culoare, sursa imaginii, tranziție și durată.',
      'vx.clip': 'filmare', 'vx.newShot': 'cadru nou'
    },
    el: {
      'vx.brand.h': 'Η μάρκα για την οποία είναι το σποτ. Το κιτ της (χρώματα, γραμματοσειρές, λογότυπο, φωνή, απαγορευμένες λέξεις) κατευθύνει κάθε πλάνο και την τελική κάρτα.',
      'vx.focus.h': 'Ένα προϊόν ή μια σελίδα στο κέντρο του σποτ. Αφήστε το κενό για σποτ μάρκας· ονομάστε μια ενότητα για σποτ προϊόντος («Χειμερινή συλλογή», «Τιμές»).',
      'vx.platform.h': 'Πού θα τρέξει το σποτ. Ορίζει τις ασφαλείς ζώνες, τον ρυθμό και το στιλ υποτίτλων: TikTok και Reels είναι κάθετα και γρήγορα, το YouTube οριζόντιο και πιο ήρεμο.',
      'vx.length.h': 'Συνολική διάρκεια σε δευτερόλεπτα. 6–10 δ. για διαφήμιση feed ή story, 15 δ. για σποτ προϊόντος, 30 δ. για ιστορία. Οι μονάδες μετρώνται ανά μπλοκ 15 δευτερολέπτων.',
      'vx.aspect.h': 'Το κάδρο: 9:16 για Reels, TikTok και Stories, 1:1 για feed, 16:9 για YouTube και ιστότοπους. Οι εικόνες που δεν χωρούν τοποθετούνται ολόκληρες πάνω σε θολό, σκοτεινό αντίγραφό τους, ποτέ κομμένες.',
      'vx.quality.h': 'Το πρόχειρο είναι γρήγορη, φθηνή προεπισκόπηση· το κανονικό ένα καθαρό σποτ 720p για τα κοινωνικά δίκτυα· το premium 1080p με το πιο κινηματογραφικό υλικό· το 4K για οθόνες και TV. Τα motion graphics χρησιμοποιούν μόνο εικόνες και κείμενο της μάρκας: χωρίς πλάνα AI, 2 μονάδες ανά 15 δ.',
      'vx.engine.h': 'Ποια μηχανή πλάνων αποδίδει τις σκηνές. Η «Προεπιλογή λογαριασμού» αφήνει το στούντιο να διαλέξει την καλύτερη για το επίπεδο ποιότητας· επιλέξτε μία μόνο αν έχετε λόγο (δικό σας κλειδί, προτιμώμενο ύφος).',
      'vx.voice.h': 'Η φωνή που διαβάζει τις ατάκες αφήγησης. Διαλέξτε μία που ταιριάζει στη μάρκα (ζεστή, ενεργητική, ήρεμη)· η γλώσσα ακολουθεί την καμπάνια. Το «Καμία» κρατά μόνο μουσική.',
      'vx.music.h': 'Η μουσική κάτω από το σποτ. Το «Ταίριασμα με το brief» διαλέγει κομμάτι κατά διάθεση· ή επιλέξτε συγκεκριμένη διάθεση. Η μουσική χαμηλώνει αυτόματα κάτω από τη φωνή.',
      'vx.outputs.h': 'Επιπλέον κάδρα από το ίδιο storyboard, π.χ. 1:1 δίπλα στο 9:16. Κάθε επιπλέον μορφή είναι δεύτερη απόδοση των πλάνων, οπότε κοστίζει τις ίδιες μονάδες ξανά.',
      'vx.brief.h': 'Πείτε στον σκηνοθέτη τι μετράει: την προσφορά, μια ατάκα που πρέπει να ειπωθεί, τη διάθεση, τι να αποφύγει. Μία ή δύο προτάσεις αρκούν· το storyboard δείχνει πώς έγινε κατανοητό πριν χρεωθεί οτιδήποτε.',
      'vx.text.h': 'Οι λέξεις στην οθόνη σε αυτή τη σκηνή: σύντομος τίτλος, 2–6 λέξεις, στη γραμματοσειρά της μάρκας με πλακέτα από πίσω. Αφήστε το κενό για καθαρό πλάνο.',
      'vx.vo.h': 'Τι λέει η φωνή πάνω από αυτή τη σκηνή. Περίπου 2,5 λέξεις ανά δευτερόλεπτο: σκηνή 4 δευτερολέπτων χωρά δέκα λέξεις. Οι υπότιτλοι βγαίνουν από αυτή τη γραμμή.',
      'vx.prompt.h': 'Τι βλέπει η κάμερα: θέμα, δράση, χώρος, φως, κίνηση κάμερας. Παράδειγμα: «Κοντινό σε χέρια που σερβίρουν καφέ, πρωινό φως παραθύρου, αργό push-in.» Αποφύγετε κείμενο στην εικόνα· το προσθέτει το στούντιο.',
      'vx.dur.h': 'Πόσο μένει η σκηνή στην οθόνη, σε δευτερόλεπτα. Τα πλάνα δημιουργούνται σε αυτή τη διάρκεια· μια στατική εικόνα κρατιέται τόσο.',
      'vx.trim.h': 'Δευτερόλεπτα που κόβονται από την αρχή των παραγόμενων πλάνων, όταν η πρώτη στιγμή είναι αδύναμη. Η σκηνή κρατά τη διάρκειά της χρησιμοποιώντας τα επόμενα δευτερόλεπτα.',
      'vx.source.h': 'Από πού έρχεται η εικόνα της σκηνής: πλάνα AI από το prompt, στατική εικόνα από τη συλλογή σας ή απλό χρώμα της μάρκας (δωρεάν, καλό για κάρτες κειμένου).',
      'vx.color.h': 'Το χρώμα φόντου μιας σκηνής χρώματος. Διαλέξτε από την παλέτα της μάρκας ώστε το σποτ να μένει εντός μάρκας.',
      'vx.transition.h': 'Πώς ενώνεται η σκηνή με την επόμενη: το κόψιμο είναι το πιο γρήγορο και μοντέρνο· το dissolve πιο απαλό· το wipe για αλλαγή κεφαλαίου.',
      'vx.capStyle.h': 'Πώς δείχνουν οι υπότιτλοι: κουτί είναι σκούρα πλακέτα, επισήμανση μαρκάρει κάθε λέξη καθώς λέγεται, μία λέξη δείχνει μία λέξη τη φορά, slam πετά φράσεις, πάνω γραμμή αφήνει το κάτω τρίτο ελεύθερο.',
      'vx.capAccent.h': 'Το χρώμα με το οποίο μαρκάρεται η λέξη ή η φράση που λέγεται. Από προεπιλογή το χρώμα έμφασης της μάρκας· διαλέξτε χρώμα παλέτας που διαβάζεται πάνω στα πλάνα.',
      'vx.capPos.h': 'Πού κάθονται οι υπότιτλοι. Η μέση είναι το ασφαλέστερο σε TikTok και Reels (η διεπαφή καλύπτει το κάτω μέρος)· το κάτω τρίτο ταιριάζει στο YouTube.',
      'vx.volume.h': 'Στάθμη μουσικής κάτω από τη φωνή, από 0 έως 1. Το 0,2 είναι διακριτικό υπόστρωμα· το 0,5 σποτ με οδηγό τη μουσική.',
      'vx.pr.photo.h': 'Μια καθαρή, μετωπική φωτογραφία του παρουσιαστή με το πρόσωπο ευδιάκριτο και απλό φόντο. Η μηχανή κινεί ακριβώς αυτό το πρόσωπο, οπότε φως και έκφραση περνούν στο κλιπ.',
      'vx.pr.script.h': 'Τι λέει ο παρουσιαστής, σε προφορικό λόγο: σύντομες προτάσεις, ένα άγκιστρο στην πρώτη γραμμή, η προσφορά, μία πρόσκληση σε δράση. Περίπου 2,5 λέξεις ανά δευτερόλεπτο· 40 λέξεις κάνουν κλιπ 15 δευτερολέπτων.',
      'vx.pr.voice.h': 'Η φωνή με την οποία μιλά ο παρουσιαστής. Ταιριάξτε ηλικία και ενέργεια με τη φωτογραφία· η γλώσσα ακολουθεί την καμπάνια.',
      'vx.pr.direction.h': 'Προαιρετικές σημειώσεις για την ερμηνεία: «φιλικός, ελαφρώς διασκεδασμένος», «σοβαρός, βλεμματική επαφή», «ενθουσιασμένος, γρήγορος». Μία γραμμή.',
      'vx.pr.headline.h': 'Ο τίτλος στην οθόνη κάτω από τον παρουσιαστή, στη γραμματοσειρά της μάρκας. Τρεις έως έξι λέξεις· μένει σε όλο το κλιπ.',
      'vx.cast.brief.h': 'Περιγράψτε τον παρουσιαστή που θέλετε: ηλικία, εμφάνιση, στιλ, χώρο. Παράδειγμα: «Γυναίκα στα τριάντα της, ζεστό χαμόγελο, τζιν πουκάμισο, φωτεινή κουζίνα.» Δημιουργούνται τέσσερα πορτρέτα· επιλέγετε ένα.',
      'vx.cast.name.h': 'Ένα όνομα για να ξαναβρίσκετε αυτόν τον παρουσιαστή στη λίστα. Δεν εμφανίζεται στο βίντεο.',
      'vx.cast.tier.h': 'Το κανονικό είναι φυσικό talking head στα 1080p· το premium προσθέτει κίνηση σώματος και χειρονομίες για πιο ζωντανή ερμηνεία. Οι μονάδες ανά δευτερόλεπτο διαφέρουν.',
      'vx.brief.ex.1.t': 'Λανσάρισμα προϊόντος',
      'vx.brief.ex.1.b': 'Λανσάρισμα του [προϊόν]: δείξτε το σε χρήση στα πρώτα δύο δευτερόλεπτα, πείτε το ένα πράγμα που κάνει καλύτερα ([ισχυρισμός]), κλείστε με την τιμή και «Αγοράστε τώρα». Διάθεση: φωτεινή, σίγουρη, γρήγορη.',
      'vx.brief.ex.2.t': 'Περιορισμένη προσφορά',
      'vx.brief.ex.2.b': '[Προσφορά, π.χ. 20 % έκπτωση έως την Κυριακή] στο [προϊόν]. Ανοίξτε με την προσφορά στην οθόνη, δείξτε τρεις γρήγορες χρήσεις, κλείστε με την προθεσμία και το κουμπί. Διάθεση: επείγουσα αλλά φιλική, χωρίς φωνές.',
      'vx.brief.ex.3.t': 'Ιστορία της μάρκας',
      'vx.brief.ex.3.b': 'Γιατί υπάρχει η [μάρκα]: το πρόβλημα που είχαν οι πελάτες μας, πώς το λύνουμε, ένα πραγματικό αποτέλεσμα. Ήρεμος ρυθμός, φυσικό φως, άνθρωποι πριν από το προϊόν· το σλόγκαν στην τελική κάρτα.',
      'vx.pr.script.ex.1.t': 'Παρουσίαση προϊόντος',
      'vx.pr.script.ex.1.b': 'Λοιπόν, αυτό είναι το ένα πράγμα που θα ήθελα να είχα βρει νωρίτερα. Το [προϊόν] κάνει [όφελος] σε περίπου [χρόνος] και το χρησιμοποιώ κάθε μέρα. Δείτε εδώ. [Μία πρόταση για το αποτέλεσμα.] Αν θέλετε να το δοκιμάσετε, ο σύνδεσμος είναι εδώ και η [προσφορά] ισχύει αυτή την εβδομάδα.',
      'vx.pr.script.ex.2.t': 'Προσφορά',
      'vx.pr.script.ex.2.b': 'Σύντομα, γιατί λήγει [ημέρα]. Η [μάρκα] έχει [προσφορά] στο [προϊόν]. Το χρησιμοποιώ εδώ και [χρόνος] και, ειλικρινά, η διαφορά είναι [όφελος]. Πατήστε τον σύνδεσμο, βάλτε τον κωδικό [κωδικός] και θα με ευχαριστήσετε αργότερα.',
      'vx.pr.script.ex.3.t': 'Τρεις λόγοι',
      'vx.pr.script.ex.3.b': 'Τρεις λόγοι που οι άνθρωποι περνούν στο [προϊόν]. Ένα: [όφελος 1]. Δύο: [όφελος 2]. Τρία: [όφελος 3]. Αυτό ήταν, όλη η παρουσίαση. Ο σύνδεσμος είναι από κάτω αν θέλετε να το δείτε μόνοι σας.',
      'vx.pr.direction.ex.1.t': 'Φιλικός',
      'vx.pr.direction.ex.1.b': 'φιλικός, ελαφρώς διασκεδασμένος, σαν να μιλά σε φίλο',
      'vx.pr.direction.ex.2.t': 'Σίγουρος',
      'vx.pr.direction.ex.2.b': 'ήρεμος και σίγουρος, σταθερή βλεμματική επαφή, χωρίς βιασύνη',
      'vx.pr.direction.ex.3.t': 'Ενθουσιασμένος',
      'vx.pr.direction.ex.3.b': 'ενθουσιασμένος, γρήγορος, μεγάλο χαμόγελο στην προσφορά',
      'vx.pr.headline.ex.1.t': 'Όφελος',
      'vx.pr.headline.ex.1.b': '[Όφελος] σε [χρόνος]',
      'vx.pr.headline.ex.2.t': 'Προσφορά',
      'vx.pr.headline.ex.2.b': '[X %] έκπτωση έως [ημέρα]',
      'vx.pr.headline.ex.3.t': 'Απόδειξη',
      'vx.pr.headline.ex.3.b': '[Αριθμός] πελάτες δεν κάνουν λάθος',
      'vx.cast.brief.ex.1.t': 'Ζεστή ειδικός',
      'vx.cast.brief.ex.1.b': 'Γυναίκα στα τέλη των τριάντα, ζεστό χαμόγελο, φυσικό μακιγιάζ, λινό πουκάμισο, φωτεινό γραφείο στο σπίτι με φυτά, απαλό φως ημέρας.',
      'vx.cast.brief.ex.2.t': 'Νέος και ενεργητικός',
      'vx.cast.brief.ex.2.b': 'Άντρας στα μέσα των είκοσι, αθλητικός, φούτερ με κουκούλα, μοντέρνα κουζίνα, εικόνα κάμερας κινητού, πρωινό φως.',
      'vx.cast.brief.ex.3.t': 'Αξιόπιστος επαγγελματίας',
      'vx.cast.brief.ex.3.b': 'Άντρας στα πενήντα, γκρίζα γενειάδα, σκούρο μπλε σακάκι πάνω από μπλουζάκι, καθαρό φόντο στούντιο στο χρώμα της μάρκας, ομοιόμορφο φως.',
      'vx.prompt.ex.1.t': 'Κοντινό προϊόντος',
      'vx.prompt.ex.1.b': 'Κοντινό του [προϊόν] σε ξύλινο τραπέζι, χέρια μπαίνουν στο κάδρο και το σηκώνουν, απαλό φως παραθύρου, αργό push-in.',
      'vx.prompt.ex.2.t': 'Lifestyle',
      'vx.prompt.ex.2.b': 'Μια γυναίκα περπατά σε ηλιόλουστη κουζίνα κρατώντας το [προϊόν], η κάμερα ακολουθεί στο ύψος της μέσης, ρηχό βάθος πεδίου, ζεστοί τόνοι.',
      'vx.prompt.ex.3.t': 'Πλάνο hero',
      'vx.prompt.ex.3.b': 'Το [προϊόν] σε σκούρα ανακλαστική επιφάνεια, μία δέσμη φωτός το διατρέχει, αργή περιστροφή, δραματικό, χωρίς κείμενο.',
'vx.nav': 'Βίντεο', 'vx.title': 'Διαφημιστικά βίντεο', 'vx.new': 'Νέο βίντεο', 'vx.create': 'Σκηνοθεσία & απόδοση',
      'vx.brand': 'Μάρκα', 'vx.focus': 'Ενότητα (προαιρετικό)', 'vx.platform': 'Πλατφόρμα', 'vx.length': 'Διάρκεια (s)',
      'vx.aspect': 'Μορφή', 'vx.quality': 'Ποιότητα', 'vx.engine': 'Μηχανή', 'vx.engineAuto': 'Προεπιλογή λογαριασμού',
      'vx.voice': 'Αφήγηση', 'vx.music': 'Μουσική', 'vx.musicAuto': 'Σύμφωνα με το brief', 'vx.outputs': 'Απόδοση και σε',
      'vx.brief': 'Το brief σας (προαιρετικό) — προσφορά, απαραίτητη φράση, ατμόσφαιρα', 'vx.back': 'Όλα τα βίντεο',
      'vx.empty': 'Κανένα βίντεο ακόμη — σκηνοθετήστε το πρώτο σας.', 'vx.save': 'Αποθήκευση', 'vx.saveRender': 'Αποθήκευση & απόδοση',
      'vx.render': 'Απόδοση', 'vx.saved': 'Αποθηκεύτηκε', 'vx.st.rendering': 'Σε απόδοση', 'vx.st.ready': 'Έτοιμο',
      'vx.st.failed': 'Απέτυχε', 'vx.st.queued': 'Σε αναμονή',
      'vx.err.render_failed': 'Δεν ήταν δυνατή η απόδοση του βίντεο. Οι δεσμευμένες μονάδες επιστράφηκαν· δοκιμάστε ξανά.', 'vx.err.render_timeout': 'Η μηχανή βίντεο άργησε πολύ να απαντήσει. Οι δεσμευμένες μονάδες επιστράφηκαν· δοκιμάστε ξανά.', 'vx.timeline': 'Χρονολόγιο', 'vx.scene': 'Σκηνή',
      'vx.endCard': 'Τελική κάρτα', 'vx.text': 'Κείμενο οθόνης', 'vx.vo': 'Φράση αφήγησης', 'vx.prompt': 'Περιγραφή λήψης',
      'vx.dur': 'Διάρκεια (s)', 'vx.trim': 'Περικοπή αρχής (s)', 'vx.source': 'Εικόνα', 'vx.src.generated': 'Λήψη AI',
      'vx.src.image': 'Στατική εικόνα', 'vx.src.color': 'Χρώμα μάρκας', 'vx.color': 'Χρώμα', 'vx.transition': 'Μετάβαση',
      'vx.regen': 'Νέα λήψη στην επόμενη απόδοση', 'vx.left': 'Μετακίνηση αριστερά', 'vx.right': 'Μετακίνηση δεξιά',
      'vx.del': 'Αφαίρεση σκηνής', 'vx.add': 'Προσθήκη σκηνής', 'vx.captions': 'Υπότιτλοι', 'vx.capAdd': 'Προσθήκη υπότιτλου',
      'vx.capVo': 'Από την αφήγηση', 'vx.capOn': 'Ενσωμάτωση υποτίτλων', 'vx.capPos': 'Θέση', 'vx.pos.top': 'Πάνω',
      'vx.pos.center': 'Κέντρο', 'vx.pos.bottom': 'Κάτω',
      'vx.capStyle': 'Στυλ υποτίτλων', 'vx.capAccent': 'Χρώμα έμφασης', 'vx.cs.box': 'Πλαίσιο', 'vx.cs.highlight': 'Επισήμανση', 'vx.cs.oneword': 'Μία λέξη', 'vx.cs.slam': 'Slam', 'vx.cs.topline': 'Γραμμή επάνω', 'vx.cs.box.d': 'Ολόκληρες φράσεις σε σκούρο πλαίσιο: ο κλασικός, ευανάγνωστος υπότιτλος.', 'vx.cs.highlight.d': 'Σύντομες φράσεις· η λέξη που εκφωνείται φωτίζεται στο χρώμα έμφασης.', 'vx.cs.oneword.d': 'Μία μεγάλη λέξη κάθε φορά, στον ρυθμό της αφήγησης.', 'vx.cs.slam.d': 'Το πολύ δύο λέξεις, τεράστιες, με κεφαλαία, στο κέντρο: δυνατά hooks.', 'vx.cs.topline.d': 'Μία διακριτική γραμμή κοντά στην κορυφή με τη λέξη-κλειδί στο χρώμα έμφασης.', 'vx.capGate': 'Πριν από το τελικό πέρασμα κάθε υπότιτλος ελέγχεται: μένει μέσα στην ασφαλή ζώνη της πλατφόρμας, διατηρεί ευανάγνωστο μέγεθος και αντίθεση, δεν καλύπτει ποτέ το λογότυπο, τον τίτλο ή το υδατογράφημα και δεν περνά ποτέ πάνω από την τελική κάρτα.', 'vx.capReport': '{n} υπότιτλοι · {style}', 'vx.capTimed': 'συγχρονισμένοι με την αφήγηση', 'vx.capMoved': '{n} μετακινήθηκαν σε ελεύθερο σημείο', 'vx.capFixed': 'διορθώθηκε μέγεθος ή αντίθεση', 'vx.sound': 'Ήχος & μορφή', 'vx.volume': 'Ένταση μουσικής',
      'vx.headline': 'Τίτλος', 'vx.cta': 'Κείμενο κουμπιού', 'vx.url': 'Σύνδεσμος', 'vx.cost': 'Νέα απόδοση: {n} μονάδες ({s} s νέας λήψης)',
      'vx.costFree': 'Νέα απόδοση: δωρεάν — χωρίς νέα λήψη', 'vx.unsaved': 'Μη αποθηκευμένες αλλαγές',
      'vx.conflict': 'Το βίντεο άλλαξε αλλού — φορτώθηκε η τελευταία έκδοση.', 'vx.download': 'Λήψη αρχείου', 'vx.adlink.h': 'Έτσι εμφανίζεται ο σύνδεσμος κάτω από το βίντεο στη ροή: η διεύθυνση του ιστότοπού σας, η τελική φράση και το κουμπί. Οι αναρτήσεις παίρνουν τον σύνδεσμο και ως πρώτο σχόλιο.',
      'vx.motion': 'Κινούμενα γραφικά: εικόνες και κείμενο της μάρκας, χωρίς λήψη AI — 2 μονάδες / 15 s.',
      'vx.perBlock': '{n} μονάδες / 15 s', 'vx.degraded': '{n} σκηνή(ές) χρησιμοποίησαν χρώμα μάρκας αντί για λήψη AI (χωρίς χρέωση).',
      'vx.animate': 'Κίνηση', 'vx.animate.noImage': 'Αυτό το δημιουργικό δεν έχει ακόμη αποθηκευμένη εικόνα για κίνηση.', 'vx.animate.started': 'Το δημιουργικό αποκτά κίνηση — με τίτλο, τελική κάρτα επωνυμίας και μουσική. Το κλιπ αποδίδεται στα Βίντεο.',
      'vx.pr': 'Παρουσιαστής', 'vx.pr.title': 'Βίντεο με παρουσιαστή', 'vx.pr.sub': 'Ένα πρόσωπο από τη φωτογραφία σας λέει το κείμενό σας — σποτ σε στιλ UGC, γυρισμένο από τις μηχανές AdPilot και χρεωμένο σε μονάδες.', 'vx.pr.photo': 'Φωτογραφία παρουσιαστή', 'vx.pr.pick': 'Επιλέξτε φωτογραφία (PNG, JPEG ή WebP, έως 10 MB)', 'vx.pr.replace': 'Αλλαγή φωτογραφίας', 'vx.pr.script': 'Κείμενο', 'vx.pr.scriptPh': 'Τι λέει ο παρουσιαστής — 2 έως 4 προτάσεις λειτουργούν καλύτερα.', 'vx.pr.voice': 'Φωνή', 'vx.pr.direction': 'Ερμηνεία (προαιρετικό)', 'vx.pr.directionPh': 'Ζεστή και σίγουρη, ελαφρύ χαμόγελο, φυσικές χειρονομίες', 'vx.pr.headline': 'Τίτλος (προαιρετικό)', 'vx.pr.est': '≈ {s} s ομιλίας · {n} μονάδες', 'vx.pr.make': 'Γύρισμα παρουσιαστή', 'vx.pr.needPhoto': 'Προσθέστε πρώτα μια φωτογραφία παρουσιαστή.', 'vx.pr.needScript': 'Γράψτε κείμενο τουλάχιστον 10 χαρακτήρων.', 'vx.pr.badFile': 'Το αρχείο δεν είναι εικόνα PNG, JPEG ή WebP.', 'vx.pr.tooBig': 'Η εικόνα ξεπερνά τα 10 MB.', 'vx.pr.unavailable': 'Τα βίντεο με παρουσιαστή δεν είναι διαθέσιμα αυτή τη στιγμή.', 'vx.pr.house': 'Τα σποτ με παρουσιαστή αποδίδονται με μονάδες AdPilot ({n} μονάδες ανά 15 s ομιλίας), ποτέ με τα δικά σας κλειδιά.', 'vx.pr.started': 'Ο παρουσιαστής γυρίζεται — το σποτ αποδίδεται στα Βίντεο.', 'vx.pr.ai': 'Ένα σποτ με παρουσιαστή δείχνει ένα ρεαλιστικό πρόσωπο να λέει λόγια που δεν είπε ποτέ: πρόκειται για deepfake κατά τον Κανονισμό της ΕΕ για την τεχνητή νοημοσύνη. Το AdPilot επισημαίνει το αρχείο βίντεο ως παραγόμενο από τεχνητή νοημοσύνη. Ως εκδότης, πρέπει να το γνωστοποιείτε με ορατό τρόπο όταν το δημοσιεύετε (άρθρο 50 παρ. 4)· η ένδειξη AI στην Ταυτότητα μάρκας προσθέτει αυτή τη γνωστοποίηση σε κάθε λεζάντα που δημοσιεύεται για αυτή τη μάρκα.', 'vx.pr.labelOn': 'Η ένδειξη AI είναι ενεργή για αυτή τη μάρκα: οι λεζάντες που δημοσιεύονται για αυτήν περιέχουν τη γνωστοποίηση.', 'vx.pr.labelOff': 'Η ένδειξη AI είναι ανενεργή για αυτή τη μάρκα. Ενεργοποιήστε την στην Ταυτότητα μάρκας πριν δημοσιεύσετε αυτό το σποτ.',
      'vx.cast.tab': 'Παρουσιαστής από casting', 'vx.cast.own': 'Η φωτογραφία σας', 'vx.cast.pick': 'Παρουσιαστής', 'vx.cast.none': 'Δεν υπάρχει ακόμη παρουσιαστής από casting για αυτή τη μάρκα — δημιουργήστε έναν παρακάτω.', 'vx.cast.new': 'Νέος παρουσιαστής', 'vx.cast.name': 'Όνομα', 'vx.cast.namePh': 'Μάρα', 'vx.cast.brief': 'Ποιος είναι ο παρουσιαστής;', 'vx.cast.briefPh': 'Μια γυναίκα γύρω στα τριάντα, ζεστό χαμόγελο, κοντά σκούρα μαλλιά, λινό πουκάμισο — 12 έως 400 χαρακτήρες.', 'vx.cast.go': 'Casting για {n} μονάδες', 'vx.cast.started': 'Το casting ξεκίνησε — τέσσερα πορτρέτα είναι καθ\' οδόν.', 'vx.cast.limit': 'Το πλάνο σας κρατά έως {n} παρουσιαστές από casting ανά μάρκα· το τέλος casting είναι {c} μονάδες, εφάπαξ.', 'vx.cast.limitAll': 'Το πλάνο σας κρατά παρουσιαστές από casting ανά μάρκα χωρίς σταθερό όριο (εύλογη χρήση)· το τέλος casting είναι {c} μονάδες, εφάπαξ.', 'vx.cast.full': 'Αυτή η μάρκα κρατά τον αριθμό παρουσιαστών του πλάνου. Διαγράψτε έναν για να κάνετε νέο casting ή αναβαθμίστε.', 'vx.cast.needPick': 'Επιλέξτε πρώτα έναν παρουσιαστή.', 'vx.cast.notReady': 'Αυτός ο παρουσιαστής δεν είναι ακόμη έτοιμος.', 'vx.cast.needBrief': 'Περιγράψτε τον παρουσιαστή με τουλάχιστον 12 χαρακτήρες.', 'vx.cast.forget': 'Διαγραφή παρουσιαστή', 'vx.cast.unavailable': 'Το casting δεν είναι διαθέσιμο αυτή τη στιγμή — χρησιμοποιήστε τη δική σας φωτογραφία.', 'vx.cast.ai': 'Ένας παρουσιαστής από casting είναι συνθετικό πρόσωπο: δεν εμφανίζεται κανένα πραγματικό πρόσωπο. Το σποτ επισημαίνεται ωστόσο ως παραγόμενο από τεχνητή νοημοσύνη και πρέπει να γνωστοποιείται κατά τη δημοσίευση.', 'vx.cast.tier': 'Επίπεδο', 'vx.cast.tierStd': 'Standard · {n} μονάδες ανά 15 s', 'vx.cast.tierPro': 'Premium · {n} μονάδες ανά 15 s', 'vx.cast.tierLocked': 'Premium — δεν περιλαμβάνεται στο πλάνο σας', 'vx.cast.house': 'Συμπεριλαμβανόμενοι παρουσιαστές: έξι συνθετικά πρόσωπα που μπορεί να κινηματογραφήσει κάθε λογαριασμός, χωρίς τέλος casting. Κάντε δικό σας casting για ένα πρόσωπο που χρησιμοποιεί μόνο η μάρκα σας.', 'vx.cast.houseTag': 'Περιλαμβάνεται', 'vx.cast.houseTag.h': 'Προεπιλεγμένος παρουσιαστής: περιλαμβάνεται στο πλάνο σας, κοινός για όλους τους λογαριασμούς. Δεν μετονομάζεται ούτε διαγράφεται.',
      'vx.cmp.title': 'Τι κοστίζουν 15 s βίντεο', 'vx.cmp.quality': 'Ποιότητα', 'vx.cmp.house': 'Μηχανές AdPilot', 'vx.cmp.own': 'Το κλειδί fal.ai σας', 'vx.cmp.credits': '{n} μονάδες (≈ {eur} €)', 'vx.cmp.usd': '≈ {n} $ στον λογαριασμό fal.ai σας', 'vx.cmp.na': 'μη διαθέσιμο',
      'vx.cmp.runsOwn': 'Αυτό το βίντεο αποδίδεται στο δικό σας κλειδί fal.ai — απομένουν {n} μονάδες απόδοσης με δικό κλειδί αυτή την περίοδο.', 'vx.cmp.runsOwnUnlimited': 'Αυτό το βίντεο αποδίδεται στο δικό σας κλειδί fal.ai.', 'vx.cmp.runsHouse': 'Αυτό το βίντεο αποδίδεται με μονάδες AdPilot.', 'vx.cmp.note': 'Οι τιμές με δικό κλειδί είναι οι τιμές καταλόγου των προμηθευτών για καθαρό υλικό, που χρεώνει το fal.ai στον λογαριασμό σας· οι μονάδες AdPilot περιλαμβάνουν σκηνοθεσία, εκφώνηση, μουσική και μίξη. Προσθέστε ή αφαιρέστε το κλειδί fal.ai στις Ρυθμίσεις.',
      'vx.vskip': 'Η αφήγηση παραλείφθηκε: δεν έχει ρυθμιστεί μηχανή φωνής.', 'vx.drag': 'Σύρετε τις σκηνές για αναδιάταξη· πατήστε για επεξεργασία.',
      'vx.delete': 'Διαγραφή βίντεο', 'vx.deleteConfirm': 'Να διαγραφεί το «{name}»; Το αρχείο βίντεο, η αφίσα του και κάθε αποθηκευμένη έκδοση χάνονται· η ενέργεια δεν αναιρείται.', 'vx.deleted': 'Το βίντεο διαγράφηκε.', 'vx.deleteRendering': 'Αυτό το βίντεο ακόμη αποδίδεται — διαγράψτε το όταν ολοκληρωθεί.', 'vx.name': 'Τίτλος', 'vx.open': 'Άνοιγμα στον επεξεργαστή', 'vx.queuedMsg': 'Σε αναμονή — η απόδοση ξεκινά σύντομα.',
      'vx.noPreview': 'Η προεπισκόπηση εμφανίζεται μετά την πρώτη απόδοση.', 'vx.unavailable': 'μη ρυθμισμένο',
      'vx.direct': 'Σκηνοθέτησε το storyboard', 'vx.st.storyboard': 'Storyboard', 'vx.sb.ready': 'Το storyboard είναι έτοιμο — ελέγξτε τις σκηνές και πατήστε Απόδοση.',
      'vx.sb.title': 'Έλεγχος storyboard', 'vx.sb.note': 'Δεν έχει αποδοθεί ούτε χρεωθεί τίποτα ακόμη. Αλλάξτε το κείμενο οθόνης, την αφήγηση και τις οδηγίες κάθε λήψης παρακάτω, αλλάξτε σειρά ή αφαιρέστε σκηνές και μετά πατήστε Απόδοση.',
      'vx.sb.cost': 'Πρώτη απόδοση: {n} μονάδες ({s} s λήψεων)', 'vx.sb.costMotion': 'Πρώτη απόδοση: {n} μονάδες — κινούμενα γραφικά, χωρίς λήψεις AI',
      'vx.sb.hint': 'Πατήστε μια σκηνή στο χρονολόγιο για χρώμα, πηγή εικόνας, μετάβαση και διάρκεια.',
      'vx.clip': 'λήψη', 'vx.newShot': 'νέα λήψη'
    },
    fr: {
      'vx.brand.h': 'La marque du spot. Son kit (couleurs, polices, logo, voix, mots interdits) dirige chaque plan et la carte finale.',
      'vx.focus.h': 'Un produit ou une page au centre du spot. Laissez vide pour un spot de marque ; nommez une section pour un spot produit (« Collection hiver », « Tarifs »).',
      'vx.platform.h': 'Où le spot sera diffusé. Cela fixe les zones sûres, le rythme et le style des sous-titres : TikTok et Reels sont verticaux et rapides, YouTube horizontal et plus posé.',
      'vx.length.h': 'Durée totale en secondes. 6 à 10 s pour une publicité de fil ou de story, 15 s pour un spot produit, 30 s pour une histoire. Les crédits se comptent par bloc de 15 secondes.',
      'vx.aspect.h': 'Le cadre : 9:16 pour Reels, TikTok et Stories, 1:1 pour les fils, 16:9 pour YouTube et les sites. Les images qui ne rentrent pas sont posées entières sur une copie floutée et assombrie d’elles-mêmes, jamais recadrées.',
      'vx.quality.h': 'Brouillon : aperçu rapide et peu coûteux ; standard : spot propre en 720p pour les réseaux ; premium : 1080p avec les plans les plus cinématographiques ; 4K : pour écrans et TV. Le motion design n’utilise que vos visuels et textes de marque : pas de plans IA, 2 crédits par 15 s.',
      'vx.engine.h': 'Quel moteur de plans rend les scènes. « Défaut du compte » laisse le studio choisir le meilleur moteur pour le niveau de qualité ; n’en choisissez un que si vous avez une raison (une clé à vous, un rendu que vous préférez).',
      'vx.voice.h': 'La voix qui lit les répliques de la voix off. Choisissez-en une qui convient à la marque (chaleureuse, énergique, calme) ; la langue suit la campagne. « Aucune » garde seulement la musique.',
      'vx.music.h': 'Le fond musical du spot. « Selon le brief » choisit un morceau d’après l’ambiance ; ou choisissez une ambiance précise. La musique est automatiquement baissée sous la voix.',
      'vx.outputs.h': 'Cadres supplémentaires rendus depuis le même storyboard, par exemple 1:1 à côté de 9:16. Chaque format en plus est un second rendu des plans, il coûte donc les mêmes crédits à nouveau.',
      'vx.brief.h': 'Dites au réalisateur ce qui compte : l’offre, une phrase à dire absolument, l’ambiance, ce qu’il faut éviter. Une ou deux phrases suffisent ; le storyboard montre comment c’est compris avant toute facturation.',
      'vx.text.h': 'Les mots affichés à l’écran pendant cette scène : un titre court, 2 à 6 mots, dans la police de la marque avec un cartouche derrière. Laissez vide pour un plan pur.',
      'vx.vo.h': 'Ce que dit la voix sur cette scène. Environ 2,5 mots par seconde : une scène de 4 secondes tient dix mots. Les sous-titres sont faits à partir de cette ligne.',
      'vx.prompt.h': 'Ce que voit la caméra : sujet, action, décor, lumière, mouvement. Exemple : « Gros plan sur des mains qui versent un café, lumière de fenêtre le matin, lent travelling avant. » Évitez le texte dans l’image ; le studio l’ajoute.',
      'vx.dur.h': 'Combien de temps la scène reste à l’écran, en secondes. Les plans sont générés à cette durée ; une image fixe est tenue aussi longtemps.',
      'vx.trim.h': 'Secondes coupées au début des plans générés, quand le premier instant est faible. La scène garde sa durée en utilisant les secondes suivantes.',
      'vx.source.h': 'D’où vient l’image de la scène : plans IA d’après le prompt, image fixe de votre galerie, ou couleur unie de la marque (gratuit, idéal pour les cartons de texte).',
      'vx.color.h': 'La couleur de fond d’une scène de couleur. Choisissez dans la palette de la marque pour que le spot reste fidèle.',
      'vx.transition.h': 'Comment cette scène rejoint la suivante : la coupe est la plus rapide et la plus moderne ; le fondu est plus doux ; le volet marque un changement de chapitre.',
      'vx.capStyle.h': 'L’aspect des sous-titres : boîte est un cartouche sombre, surlignage marque chaque mot prononcé, un mot affiche un mot à la fois, slam fait surgir les phrases, ligne haute laisse le tiers inférieur libre.',
      'vx.capAccent.h': 'La couleur qui marque le mot ou la phrase prononcée. Par défaut l’accent de la marque ; choisissez une couleur de la palette qui reste lisible sur les plans.',
      'vx.capPos.h': 'Où se placent les sous-titres. Le milieu est le plus sûr sur TikTok et Reels (l’interface couvre le bas) ; le tiers inférieur convient à YouTube.',
      'vx.volume.h': 'Niveau de la musique sous la voix, de 0 à 1. 0,2 est un fond discret ; 0,5 un spot porté par la musique.',
      'vx.pr.photo.h': 'Une photo nette et de face du présentateur, visage bien visible, fond uni. Le moteur anime exactement ce visage : lumière et expression passent dans le clip.',
      'vx.pr.script.h': 'Ce que dit le présentateur, en langue parlée : phrases courtes, une accroche dès la première ligne, l’offre, un appel à l’action. Environ 2,5 mots par seconde ; 40 mots font un clip de 15 secondes.',
      'vx.pr.voice.h': 'La voix du présentateur. Accordez l’âge et l’énergie à la photo ; la langue suit la campagne.',
      'vx.pr.direction.h': 'Indications facultatives pour le jeu : « amical, légèrement amusé », « sérieux, regard caméra », « enthousiaste, rapide ». Une ligne.',
      'vx.pr.headline.h': 'Le titre à l’écran sous le présentateur, dans la police de la marque. Trois à six mots ; il reste pendant tout le clip.',
      'vx.cast.brief.h': 'Décrivez le présentateur à caster : âge, allure, style, décor. Exemple : « Une femme d’une trentaine d’années, sourire chaleureux, chemise en jean, cuisine lumineuse. » Quatre portraits sont créés ; choisissez-en un.',
      'vx.cast.name.h': 'Un nom pour retrouver ce présentateur dans la liste. Il n’apparaît pas dans la vidéo.',
      'vx.cast.tier.h': 'Standard : un buste parlant naturel en 1080p ; premium : ajoute le mouvement du corps et les gestes pour une prise plus vivante. Les crédits par seconde diffèrent.',
      'vx.brief.ex.1.t': 'Lancement de produit',
      'vx.brief.ex.1.b': 'Lancement de [produit] : le montrer en usage dans les deux premières secondes, dire la seule chose qu’il fait mieux ([promesse]), finir sur le prix et « Acheter ». Ambiance : lumineuse, assurée, rapide.',
      'vx.brief.ex.2.t': 'Offre limitée',
      'vx.brief.ex.2.b': '[Offre, ex. 20 % jusqu’à dimanche] sur [produit]. Ouvrir avec l’offre à l’écran, montrer trois usages rapides, fermer sur la date limite et le bouton. Ambiance : pressante mais amicale, sans crier.',
      'vx.brief.ex.3.t': 'Histoire de la marque',
      'vx.brief.ex.3.b': 'Pourquoi [marque] existe : le problème de nos clients, comment nous le résolvons, un résultat réel. Rythme calme, lumière naturelle, les gens avant le produit ; le slogan sur la carte finale.',
      'vx.pr.script.ex.1.t': 'Démo produit',
      'vx.pr.script.ex.1.b': 'Bon, voilà la chose que j’aurais aimé découvrir plus tôt. [Produit] fait [bénéfice] en à peu près [durée], et je m’en sers tous les jours. Regardez ça. [Une phrase sur le résultat.] Si vous voulez l’essayer, le lien est juste ici, et [offre] est valable cette semaine.',
      'vx.pr.script.ex.2.t': 'Offre',
      'vx.pr.script.ex.2.b': 'Vite fait, parce que ça se termine [jour]. [Marque] propose [offre] sur [produit]. Je l’utilise depuis [durée] et franchement, la différence, c’est [bénéfice]. Touchez le lien, utilisez le code [code], et vous me remercierez plus tard.',
      'vx.pr.script.ex.3.t': 'Trois raisons',
      'vx.pr.script.ex.3.b': 'Trois raisons pour lesquelles les gens passent à [produit]. Un : [bénéfice 1]. Deux : [bénéfice 2]. Trois : [bénéfice 3]. C’est tout, c’est tout l’argumentaire. Le lien est en dessous si vous voulez voir par vous-même.',
      'vx.pr.direction.ex.1.t': 'Amical',
      'vx.pr.direction.ex.1.b': 'amical, légèrement amusé, comme pour le dire à un ami',
      'vx.pr.direction.ex.2.t': 'Assuré',
      'vx.pr.direction.ex.2.b': 'calme et assuré, regard caméra stable, sans précipitation',
      'vx.pr.direction.ex.3.t': 'Enthousiaste',
      'vx.pr.direction.ex.3.b': 'enthousiaste, rapide, grand sourire sur l’offre',
      'vx.pr.headline.ex.1.t': 'Bénéfice',
      'vx.pr.headline.ex.1.b': '[Bénéfice] en [durée]',
      'vx.pr.headline.ex.2.t': 'Offre',
      'vx.pr.headline.ex.2.b': '[X %] de réduction jusqu’à [jour]',
      'vx.pr.headline.ex.3.t': 'Preuve',
      'vx.pr.headline.ex.3.b': '[Nombre] clients ne peuvent pas se tromper',
      'vx.cast.brief.ex.1.t': 'Experte chaleureuse',
      'vx.cast.brief.ex.1.b': 'Une femme à la fin de la trentaine, sourire chaleureux, maquillage naturel, chemise en lin, bureau à domicile lumineux avec des plantes, douce lumière du jour.',
      'vx.cast.brief.ex.2.t': 'Jeune et énergique',
      'vx.cast.brief.ex.2.b': 'Un homme d’environ vingt-cinq ans, sportif, sweat à capuche, cuisine moderne, rendu caméra de téléphone, lumière du matin.',
      'vx.cast.brief.ex.3.t': 'Professionnel de confiance',
      'vx.cast.brief.ex.3.b': 'Un homme d’une cinquantaine d’années, barbe grise, blazer marine sur un t-shirt, fond studio épuré dans la couleur de la marque, lumière uniforme.',
      'vx.prompt.ex.1.t': 'Gros plan produit',
      'vx.prompt.ex.1.b': 'Gros plan sur [produit] posé sur une table en bois, des mains entrent dans le cadre pour le prendre, douce lumière de fenêtre, lent travelling avant.',
      'vx.prompt.ex.2.t': 'Lifestyle',
      'vx.prompt.ex.2.b': 'Une femme traverse une cuisine ensoleillée en tenant [produit], la caméra suit à hauteur de taille, faible profondeur de champ, tons chauds.',
      'vx.prompt.ex.3.t': 'Plan hero',
      'vx.prompt.ex.3.b': '[Produit] sur une surface sombre réfléchissante, un seul faisceau de lumière le balaie, lente rotation, dramatique, sans texte.',
'vx.nav': 'Vidéos', 'vx.title': 'Spots vidéo', 'vx.new': 'Nouvelle vidéo', 'vx.create': 'Réaliser et rendre',
      'vx.brand': 'Marque', 'vx.focus': 'Section (facultatif)', 'vx.platform': 'Plateforme', 'vx.length': 'Durée (s)',
      'vx.aspect': 'Format', 'vx.quality': 'Qualité', 'vx.engine': 'Moteur', 'vx.engineAuto': 'Par défaut du compte',
      'vx.voice': 'Voix off', 'vx.music': 'Musique', 'vx.musicAuto': 'Selon le brief', 'vx.outputs': 'Rendre aussi en',
      'vx.brief': 'Votre brief (facultatif) — offre, phrase obligatoire, ambiance', 'vx.back': 'Toutes les vidéos',
      'vx.empty': 'Aucune vidéo — réalisez votre premier spot.', 'vx.save': 'Enregistrer', 'vx.saveRender': 'Enregistrer et rendre',
      'vx.render': 'Rendre', 'vx.saved': 'Enregistré', 'vx.st.rendering': 'Rendu en cours', 'vx.st.ready': 'Prêt',
      'vx.st.failed': 'Échec', 'vx.st.queued': 'En file',
      'vx.err.render_failed': 'La vidéo n’a pas pu être rendue. Les crédits réservés ont été restitués ; veuillez réessayer.', 'vx.err.render_timeout': 'Le moteur vidéo a mis trop de temps à répondre. Les crédits réservés ont été restitués ; veuillez réessayer.', 'vx.timeline': 'Timeline', 'vx.scene': 'Scène',
      'vx.endCard': 'Carton final', 'vx.text': 'Texte à l’écran', 'vx.vo': 'Réplique voix off', 'vx.prompt': 'Prompt du plan',
      'vx.dur': 'Durée (s)', 'vx.trim': 'Couper le début (s)', 'vx.source': 'Image', 'vx.src.generated': 'Plan IA',
      'vx.src.image': 'Image fixe', 'vx.src.color': 'Couleur de marque', 'vx.color': 'Couleur', 'vx.transition': 'Transition',
      'vx.regen': 'Régénérer ce plan au prochain rendu', 'vx.left': 'Vers la gauche', 'vx.right': 'Vers la droite',
      'vx.del': 'Supprimer la scène', 'vx.add': 'Ajouter une scène', 'vx.captions': 'Sous-titres', 'vx.capAdd': 'Ajouter un sous-titre',
      'vx.capVo': 'Depuis la voix off', 'vx.capOn': 'Incruster les sous-titres', 'vx.capPos': 'Position', 'vx.pos.top': 'Haut',
      'vx.pos.center': 'Centre', 'vx.pos.bottom': 'Bas',
      'vx.capStyle': 'Style des sous-titres', 'vx.capAccent': 'Accent', 'vx.cs.box': 'Cartouche', 'vx.cs.highlight': 'Surbrillance', 'vx.cs.oneword': 'Un mot', 'vx.cs.slam': 'Slam', 'vx.cs.topline': 'Ligne haute', 'vx.cs.box.d': 'Des phrases entières sur un cartouche sombre : le sous-titre classique, facile à lire.', 'vx.cs.highlight.d': 'Des phrases courtes ; le mot prononcé s’allume dans la couleur d’accent.', 'vx.cs.oneword.d': 'Un grand mot à la fois, au rythme de la voix off.', 'vx.cs.slam.d': 'Deux mots au plus, immenses, en capitales, centrés : des accroches percutantes.', 'vx.cs.topline.d': 'Une ligne discrète près du haut, avec le mot clé dans la couleur d’accent.', 'vx.capGate': 'Avant la passe finale, chaque sous-titre est vérifié : il reste dans la zone sûre de la plateforme, garde une taille et un contraste lisibles, ne couvre jamais le logo, le titre ou le filigrane et ne déborde jamais sur la carte de fin.', 'vx.capReport': '{n} sous-titres · {style}', 'vx.capTimed': 'calés sur la voix off', 'vx.capMoved': '{n} déplacés vers un endroit libre', 'vx.capFixed': 'taille ou contraste corrigés', 'vx.sound': 'Son et format', 'vx.volume': 'Volume musique',
      'vx.headline': 'Titre', 'vx.cta': 'Texte du bouton', 'vx.url': 'Lien affiché', 'vx.cost': 'Nouveau rendu : {n} crédits ({s} s de nouveaux plans)',
      'vx.costFree': 'Nouveau rendu : gratuit — aucun nouveau plan', 'vx.unsaved': 'Modifications non enregistrées',
      'vx.conflict': 'Cette vidéo a changé ailleurs — dernière version rechargée.', 'vx.download': 'Télécharger', 'vx.adlink.h': 'Ainsi s’affiche le lien sous la vidéo dans le fil : votre domaine, la phrase finale et le bouton. Les publications reçoivent aussi le lien en premier commentaire.',
      'vx.motion': 'Motion design : images et texte de marque, sans plans IA — 2 crédits / 15 s.',
      'vx.perBlock': '{n} crédits / 15 s', 'vx.degraded': '{n} scène(s) en couleur de marque au lieu d’un plan IA (non facturé).',
      'vx.animate': 'Animer', 'vx.animate.noImage': 'Cette création n’a pas encore d’image enregistrée à animer.', 'vx.animate.started': 'Votre création s’anime — titre, carton final de marque et musique compris. Le clip est en cours de rendu dans Vidéos.',
      'vx.pr': 'Présentateur', 'vx.pr.title': 'Vidéo avec présentateur', 'vx.pr.sub': 'Une personne de votre photo dit votre texte — un spot façon UGC, filmé par les moteurs AdPilot et facturé en crédits.', 'vx.pr.photo': 'Photo du présentateur', 'vx.pr.pick': 'Choisir une photo (PNG, JPEG ou WebP, 10 Mo max.)', 'vx.pr.replace': 'Remplacer la photo', 'vx.pr.script': 'Texte', 'vx.pr.scriptPh': 'Ce que dit le présentateur — 2 à 4 phrases fonctionnent le mieux.', 'vx.pr.voice': 'Voix', 'vx.pr.direction': 'Interprétation (facultatif)', 'vx.pr.directionPh': 'Chaleureux et assuré, léger sourire, gestes naturels', 'vx.pr.headline': 'Titre (facultatif)', 'vx.pr.est': '≈ {s} s de parole · {n} crédits', 'vx.pr.make': 'Filmer le présentateur', 'vx.pr.needPhoto': 'Ajoutez d’abord une photo du présentateur.', 'vx.pr.needScript': 'Écrivez un texte d’au moins 10 caractères.', 'vx.pr.badFile': 'Ce fichier n’est pas une image PNG, JPEG ou WebP.', 'vx.pr.tooBig': 'Cette image dépasse 10 Mo.', 'vx.pr.unavailable': 'Les vidéos avec présentateur ne sont pas disponibles pour le moment.', 'vx.pr.house': 'Les spots avec présentateur sont rendus en crédits AdPilot ({n} crédits par 15 s de parole), jamais sur vos propres clés.', 'vx.pr.started': 'Tournage du présentateur — le spot est en rendu dans Vidéos.', 'vx.pr.ai': 'Un spot avec présentateur montre une personne réaliste prononçant des paroles qu’elle n’a jamais dites : un hypertrucage au sens du règlement européen sur l’IA. AdPilot marque le fichier vidéo comme généré par IA. En tant qu’éditeur, vous devez le signaler de manière visible lorsque vous le publiez (art. 50, par. 4) ; la mention IA du Kit de marque ajoute ce signalement à chaque texte publié pour cette marque.', 'vx.pr.labelOn': 'La mention IA est activée pour cette marque : les textes publiés pour elle portent le signalement.', 'vx.pr.labelOff': 'La mention IA est désactivée pour cette marque. Activez-la dans le Kit de marque avant de publier ce spot.',
      'vx.cast.tab': 'Présentateur casté', 'vx.cast.own': 'Votre photo', 'vx.cast.pick': 'Présentateur', 'vx.cast.none': 'Aucun présentateur casté pour cette marque pour l’instant — créez-en un ci-dessous.', 'vx.cast.new': 'Nouveau présentateur', 'vx.cast.name': 'Nom', 'vx.cast.namePh': 'Mara', 'vx.cast.brief': 'Qui est le présentateur ?', 'vx.cast.briefPh': 'Une femme d’une trentaine d’années, sourire chaleureux, cheveux courts et foncés, chemise en lin — 12 à 400 caractères.', 'vx.cast.go': 'Caster pour {n} crédits', 'vx.cast.started': 'Casting en cours — quatre portraits arrivent.', 'vx.cast.limit': 'Votre offre conserve jusqu’à {n} présentateurs castés par marque ; les frais de casting sont de {c} crédits, une seule fois.', 'vx.cast.limitAll': 'Votre offre conserve des présentateurs castés par marque sans limite fixe (usage raisonnable) ; les frais de casting sont de {c} crédits, une seule fois.', 'vx.cast.full': 'Cette marque conserve le nombre de présentateurs de l’offre. Oubliez-en un pour caster un autre, ou passez à l’offre supérieure.', 'vx.cast.needPick': 'Choisissez d’abord un présentateur.', 'vx.cast.notReady': 'Ce présentateur n’est pas encore prêt.', 'vx.cast.needBrief': 'Décrivez le présentateur en au moins 12 caractères.', 'vx.cast.forget': 'Oublier le présentateur', 'vx.cast.unavailable': 'Le casting n’est pas disponible pour le moment — utilisez votre propre photo.', 'vx.cast.ai': 'Un présentateur casté est une personne synthétique : aucune personne réelle n’est montrée. Le spot est tout de même marqué comme généré par IA et doit être signalé lors de la publication.', 'vx.cast.tier': 'Niveau', 'vx.cast.tierStd': 'Standard · {n} crédits par 15 s', 'vx.cast.tierPro': 'Premium · {n} crédits par 15 s', 'vx.cast.tierLocked': 'Premium — non inclus dans votre offre', 'vx.cast.house': 'Présentateurs inclus : six personnes synthétiques que chaque compte peut filmer, sans frais de casting. Castez le vôtre pour un visage réservé à votre marque.', 'vx.cast.houseTag': 'Inclus', 'vx.cast.houseTag.h': 'Un présentateur par défaut : inclus dans votre offre, partagé par tous les comptes. Il ne peut être ni renommé ni oublié.',
      'vx.cmp.title': 'Ce que coûtent 15 s de vidéo', 'vx.cmp.quality': 'Qualité', 'vx.cmp.house': 'Moteurs AdPilot', 'vx.cmp.own': 'Votre clé fal.ai', 'vx.cmp.credits': '{n} crédits (≈ {eur} €)', 'vx.cmp.usd': '≈ {n} $ sur votre facture fal.ai', 'vx.cmp.na': 'indisponible',
      'vx.cmp.runsOwn': 'Cette vidéo est rendue sur votre propre clé fal.ai — {n} crédits de rendu sur clé personnelle restants cette période.', 'vx.cmp.runsOwnUnlimited': 'Cette vidéo est rendue sur votre propre clé fal.ai.', 'vx.cmp.runsHouse': 'Cette vidéo est rendue avec des crédits AdPilot.', 'vx.cmp.note': 'Les prix sur clé personnelle sont les tarifs publics des fournisseurs pour des plans bruts, facturés par fal.ai à votre compte ; les crédits AdPilot incluent la direction, la voix off, la musique et le mixage. Ajoutez ou retirez votre clé fal.ai dans Réglages.',
      'vx.vskip': 'Voix off ignorée : aucun moteur de voix configuré.', 'vx.drag': 'Glissez les scènes pour les réordonner ; touchez pour modifier.',
      'vx.delete': 'Supprimer la vidéo', 'vx.deleteConfirm': 'Supprimer « {name} » ? Le fichier vidéo, son affiche et toutes les versions enregistrées disparaissent ; cette action est irréversible.', 'vx.deleted': 'Vidéo supprimée.', 'vx.deleteRendering': 'Cette vidéo est encore en cours de rendu — supprimez-la une fois terminée.', 'vx.name': 'Titre', 'vx.open': 'Ouvrir dans l’éditeur vidéo', 'vx.queuedMsg': 'En file — le rendu commence bientôt.',
      'vx.noPreview': 'L’aperçu apparaît ici après le premier rendu.', 'vx.unavailable': 'non configuré',
      'vx.direct': 'Mettre en scène le storyboard', 'vx.st.storyboard': 'Storyboard', 'vx.sb.ready': 'Storyboard prêt — relisez les scènes, puis cliquez sur Rendre.',
      'vx.sb.title': 'Relecture du storyboard', 'vx.sb.note': 'Rien n\'a encore été rendu ni facturé. Modifiez le texte à l\'écran, la voix off et les prompts des plans ci-dessous, réordonnez ou supprimez des scènes, puis cliquez sur Rendre.',
      'vx.sb.cost': 'Premier rendu : {n} crédits ({s} s de plans)', 'vx.sb.costMotion': 'Premier rendu : {n} crédits — motion design, sans plans IA',
      'vx.sb.hint': 'Touchez une scène de la timeline pour sa couleur, sa source d\'image, sa transition et sa durée.',
      'vx.clip': 'plan', 'vx.newShot': 'nouveau plan'
    },
    de: {
      'vx.brand.h': 'Die Marke des Spots. Ihr Kit (Farben, Schriften, Logo, Stimme, verbotene Wörter) führt jede Einstellung und die Schlusskarte.',
      'vx.focus.h': 'Ein Produkt oder eine Seite im Mittelpunkt des Spots. Leer lassen für einen Markenspot; eine Rubrik nennen für einen Produktspot („Winterkollektion“, „Preise“).',
      'vx.platform.h': 'Wo der Spot läuft. Das bestimmt die sicheren Zonen, das Tempo und den Untertitelstil: TikTok und Reels sind hochkant und schnell, YouTube quer und ruhiger.',
      'vx.length.h': 'Gesamtlänge in Sekunden. 6 bis 10 s für eine Feed- oder Story-Anzeige, 15 s für einen Produktspot, 30 s für eine Geschichte. Credits werden je 15-Sekunden-Block gezählt.',
      'vx.aspect.h': 'Das Format: 9:16 für Reels, TikTok und Stories, 1:1 für Feeds, 16:9 für YouTube und Websites. Bilder, die nicht passen, werden ganz auf eine unscharfe, abgedunkelte Kopie ihrer selbst gelegt, nie beschnitten.',
      'vx.quality.h': 'Entwurf ist eine schnelle, günstige Vorschau; Standard ein sauberer 720p-Spot für Social; Premium 1080p mit dem filmischsten Material; 4K für Bildschirme und TV. Motion Graphic nutzt nur Ihre Markenbilder und Texte: kein KI-Footage, 2 Credits je 15 s.',
      'vx.engine.h': 'Welche Footage-Engine die Einstellungen rendert. „Kontostandard“ lässt das Studio die beste Engine für die Qualitätsstufe wählen; wählen Sie nur mit Grund selbst (eigener Schlüssel, bevorzugter Look).',
      'vx.voice.h': 'Die Stimme, die den Sprechertext liest. Wählen Sie eine, die zur Marke passt (warm, energisch, ruhig); die Sprache folgt der Kampagne. „Keine“ behält nur Musik.',
      'vx.music.h': 'Das Musikbett unter dem Spot. „Zum Briefing passend“ wählt einen Titel nach Stimmung; oder wählen Sie eine bestimmte Stimmung. Die Musik wird unter der Stimme automatisch abgesenkt.',
      'vx.outputs.h': 'Zusätzliche Formate aus demselben Storyboard, etwa 1:1 neben 9:16. Jedes weitere Format ist ein zweiter Render des Footage und kostet dieselben Credits noch einmal.',
      'vx.brief.h': 'Sagen Sie der Regie, was zählt: das Angebot, ein Satz, der fallen muss, die Stimmung, was zu vermeiden ist. Ein oder zwei Sätze genügen; das Storyboard zeigt, wie es verstanden wurde, bevor etwas berechnet wird.',
      'vx.text.h': 'Die Wörter auf dem Bildschirm in dieser Szene: eine kurze Headline, 2 bis 6 Wörter, in der Markenschrift mit Fläche dahinter. Leer lassen für reines Footage.',
      'vx.vo.h': 'Was die Stimme über dieser Szene sagt. Etwa 2,5 Wörter pro Sekunde: in eine 4-Sekunden-Szene passen zehn Wörter. Die Untertitel entstehen aus dieser Zeile.',
      'vx.prompt.h': 'Was die Kamera sieht: Motiv, Handlung, Ort, Licht, Kamerabewegung. Beispiel: „Nahaufnahme von Händen, die Kaffee eingießen, morgendliches Fensterlicht, langsame Fahrt nach vorn.“ Keinen Text im Bild beschreiben; den setzt das Studio.',
      'vx.dur.h': 'Wie lange die Szene auf dem Bildschirm bleibt, in Sekunden. Footage wird in dieser Länge erzeugt; ein Standbild wird so lange gehalten.',
      'vx.trim.h': 'Sekunden, die am Anfang des erzeugten Footage abgeschnitten werden, wenn der erste Moment schwach ist. Die Szene behält ihre Länge über die folgenden Sekunden.',
      'vx.source.h': 'Woher das Bild der Szene kommt: KI-Footage aus dem Prompt, ein Standbild aus Ihrer Galerie oder eine einfarbige Markenfläche (kostenlos, gut für Textkarten).',
      'vx.color.h': 'Die Hintergrundfarbe einer Farbszene. Aus der Markenpalette wählen, damit der Spot markentreu bleibt.',
      'vx.transition.h': 'Wie diese Szene an die nächste anschließt: der Schnitt ist am schnellsten und modernsten; die Überblendung weicher; die Wischblende steht für einen Kapitelwechsel.',
      'vx.capStyle.h': 'Wie Untertitel aussehen: Box ist eine dunkle Fläche, Hervorhebung markiert jedes gesprochene Wort, Einzelwort zeigt ein Wort nach dem anderen, Slam lässt Phrasen aufploppen, obere Zeile hält das untere Drittel frei.',
      'vx.capAccent.h': 'Die Farbe, die das gesprochene Wort oder die Phrase markiert. Standardmäßig der Markenakzent; wählen Sie eine Palettenfarbe, die auf Footage lesbar bleibt.',
      'vx.capPos.h': 'Wo die Untertitel sitzen. Die Mitte ist auf TikTok und Reels am sichersten (die Oberfläche verdeckt den unteren Rand); das untere Drittel passt zu YouTube.',
      'vx.volume.h': 'Musikpegel unter der Stimme, von 0 bis 1. 0,2 ist ein leises Bett; 0,5 ein musikgetragener Spot.',
      'vx.pr.photo.h': 'Ein scharfes, frontales Foto der präsentierenden Person mit gut sichtbarem Gesicht und ruhigem Hintergrund. Die Engine animiert genau dieses Gesicht; Licht und Ausdruck gehen in den Clip über.',
      'vx.pr.script.h': 'Was die präsentierende Person sagt, als gesprochene Sprache: kurze Sätze, ein Aufhänger in der ersten Zeile, das Angebot, eine Handlungsaufforderung. Etwa 2,5 Wörter pro Sekunde; 40 Wörter ergeben einen 15-Sekunden-Clip.',
      'vx.pr.voice.h': 'Die Stimme, mit der die Person spricht. Alter und Energie zum Foto passen; die Sprache folgt der Kampagne.',
      'vx.pr.direction.h': 'Optionale Hinweise zur Darbietung: „freundlich, leicht amüsiert“, „ernst, Blickkontakt“, „begeistert, schnell“. Eine Zeile.',
      'vx.pr.headline.h': 'Der Titel auf dem Bildschirm unter der Person, in der Markenschrift. Drei bis sechs Wörter; er bleibt den ganzen Clip über.',
      'vx.cast.brief.h': 'Beschreiben Sie die gewünschte Person: Alter, Aussehen, Stil, Umgebung. Beispiel: „Eine Frau Anfang dreißig, warmes Lächeln, Jeanshemd, helle Küche.“ Vier Porträts entstehen; Sie wählen eines.',
      'vx.cast.name.h': 'Ein Name, um diese Person in der Besetzungsliste wiederzufinden. Erscheint nicht im Video.',
      'vx.cast.tier.h': 'Standard ist ein natürlicher sprechender Kopf in 1080p; Premium ergänzt Körperbewegung und Gesten für eine lebendigere Aufnahme. Die Credits pro Sekunde unterscheiden sich.',
      'vx.brief.ex.1.t': 'Produktlaunch',
      'vx.brief.ex.1.b': 'Launch von [Produkt]: in den ersten zwei Sekunden in Benutzung zeigen, das eine sagen, was es besser kann ([Aussage]), mit Preis und „Jetzt kaufen“ enden. Stimmung: hell, selbstbewusst, schnell.',
      'vx.brief.ex.2.t': 'Befristetes Angebot',
      'vx.brief.ex.2.b': '[Angebot, z. B. 20 % bis Sonntag] auf [Produkt]. Mit dem Angebot auf dem Bildschirm beginnen, drei schnelle Anwendungen zeigen, mit Frist und Button schließen. Stimmung: dringlich, aber freundlich, kein Geschrei.',
      'vx.brief.ex.3.t': 'Markengeschichte',
      'vx.brief.ex.3.b': 'Warum es [Marke] gibt: das Problem unserer Kunden, wie wir es lösen, ein echtes Ergebnis. Ruhiges Tempo, natürliches Licht, Menschen vor Produkt; der Claim auf der Schlusskarte.',
      'vx.pr.script.ex.1.t': 'Produktdemo',
      'vx.pr.script.ex.1.b': 'Okay, das ist das eine Ding, das ich gern früher entdeckt hätte. [Produkt] schafft [Nutzen] in etwa [Zeit], und ich benutze es jeden Tag. Schauen Sie mal. [Ein Satz zum Ergebnis.] Wenn Sie es ausprobieren wollen: Der Link ist hier, und [Angebot] gilt diese Woche.',
      'vx.pr.script.ex.2.t': 'Angebot',
      'vx.pr.script.ex.2.b': 'Ganz kurz, weil es am [Tag] endet. [Marke] hat [Angebot] auf [Produkt]. Ich benutze es seit [Zeit], und ehrlich, der Unterschied ist [Nutzen]. Auf den Link tippen, Code [Code] eingeben, und später danken Sie mir.',
      'vx.pr.script.ex.3.t': 'Drei Gründe',
      'vx.pr.script.ex.3.b': 'Drei Gründe, warum Menschen zu [Produkt] wechseln. Eins: [Nutzen 1]. Zwei: [Nutzen 2]. Drei: [Nutzen 3]. Das war’s, das ist der ganze Pitch. Link unten, wenn Sie es selbst sehen wollen.',
      'vx.pr.direction.ex.1.t': 'Freundlich',
      'vx.pr.direction.ex.1.b': 'freundlich, leicht amüsiert, wie unter Freunden erzählt',
      'vx.pr.direction.ex.2.t': 'Souverän',
      'vx.pr.direction.ex.2.b': 'ruhig und souverän, fester Blickkontakt, keine Eile',
      'vx.pr.direction.ex.3.t': 'Begeistert',
      'vx.pr.direction.ex.3.b': 'begeistert, schnell, großes Lächeln beim Angebot',
      'vx.pr.headline.ex.1.t': 'Nutzen',
      'vx.pr.headline.ex.1.b': '[Nutzen] in [Zeit]',
      'vx.pr.headline.ex.2.t': 'Angebot',
      'vx.pr.headline.ex.2.b': '[X %] Rabatt bis [Tag]',
      'vx.pr.headline.ex.3.t': 'Beweis',
      'vx.pr.headline.ex.3.b': '[Zahl] Kunden können sich nicht irren',
      'vx.cast.brief.ex.1.t': 'Warme Expertin',
      'vx.cast.brief.ex.1.b': 'Eine Frau Ende dreißig, warmes Lächeln, natürliches Make-up, Leinenhemd, helles Homeoffice mit Pflanzen, weiches Tageslicht.',
      'vx.cast.brief.ex.2.t': 'Jung und energisch',
      'vx.cast.brief.ex.2.b': 'Ein Mann Mitte zwanzig, sportlich, Hoodie, moderne Küche, Handykamera-Look, Morgenlicht.',
      'vx.cast.brief.ex.3.t': 'Vertrauenswürdiger Profi',
      'vx.cast.brief.ex.3.b': 'Ein Mann Anfang fünfzig, grauer Bart, dunkelblauer Blazer über T-Shirt, sauberer Studiohintergrund in der Markenfarbe, gleichmäßiges Licht.',
      'vx.prompt.ex.1.t': 'Produkt-Nahaufnahme',
      'vx.prompt.ex.1.b': 'Nahaufnahme von [Produkt] auf einem Holztisch, Hände kommen ins Bild und heben es auf, weiches Fensterlicht, langsame Fahrt nach vorn.',
      'vx.prompt.ex.2.t': 'Lifestyle',
      'vx.prompt.ex.2.b': 'Eine Frau geht mit [Produkt] in der Hand durch eine sonnige Küche, die Kamera folgt auf Hüfthöhe, geringe Tiefenschärfe, warme Töne.',
      'vx.prompt.ex.3.t': 'Hero-Shot',
      'vx.prompt.ex.3.b': '[Produkt] auf dunkler, spiegelnder Fläche, ein einzelner Lichtstrahl streicht darüber, langsame Umkreisung, dramatisch, kein Text.',
'vx.nav': 'Videos', 'vx.title': 'Videospots', 'vx.new': 'Neues Video', 'vx.create': 'Inszenieren & rendern',
      'vx.brand': 'Marke', 'vx.focus': 'Bereich (optional)', 'vx.platform': 'Plattform', 'vx.length': 'Länge (s)',
      'vx.aspect': 'Format', 'vx.quality': 'Qualität', 'vx.engine': 'Engine', 'vx.engineAuto': 'Kontostandard',
      'vx.voice': 'Sprecher', 'vx.music': 'Musik', 'vx.musicAuto': 'Passend zum Briefing', 'vx.outputs': 'Auch rendern als',
      'vx.brief': 'Ihr Briefing (optional) — Angebot, Pflichtsatz, Stimmung', 'vx.back': 'Alle Videos',
      'vx.empty': 'Noch keine Videos — inszenieren Sie Ihren ersten Spot.', 'vx.save': 'Speichern', 'vx.saveRender': 'Speichern & rendern',
      'vx.render': 'Rendern', 'vx.saved': 'Gespeichert', 'vx.st.rendering': 'Wird gerendert', 'vx.st.ready': 'Fertig',
      'vx.st.failed': 'Fehlgeschlagen', 'vx.st.queued': 'In der Warteschlange',
      'vx.err.render_failed': 'Das Video konnte nicht gerendert werden. Die reservierten Credits wurden zurückgebucht; bitte versuchen Sie es erneut.', 'vx.err.render_timeout': 'Die Video-Engine hat zu lange nicht geantwortet. Die reservierten Credits wurden zurückgebucht; bitte versuchen Sie es erneut.', 'vx.timeline': 'Zeitleiste', 'vx.scene': 'Szene',
      'vx.endCard': 'Endkarte', 'vx.text': 'Bildschirmtext', 'vx.vo': 'Sprechertext', 'vx.prompt': 'Shot-Prompt',
      'vx.dur': 'Länge (s)', 'vx.trim': 'Anfang kürzen (s)', 'vx.source': 'Bild', 'vx.src.generated': 'KI-Footage',
      'vx.src.image': 'Standbild', 'vx.src.color': 'Markenfarbe', 'vx.color': 'Farbe', 'vx.transition': 'Übergang',
      'vx.regen': 'Diesen Shot beim nächsten Rendern neu erzeugen', 'vx.left': 'Nach links', 'vx.right': 'Nach rechts',
      'vx.del': 'Szene entfernen', 'vx.add': 'Szene hinzufügen', 'vx.captions': 'Untertitel', 'vx.capAdd': 'Untertitel hinzufügen',
      'vx.capVo': 'Aus dem Sprechertext', 'vx.capOn': 'Untertitel einbrennen', 'vx.capPos': 'Position', 'vx.pos.top': 'Oben',
      'vx.pos.center': 'Mitte', 'vx.pos.bottom': 'Unten',
      'vx.capStyle': 'Untertitel-Stil', 'vx.capAccent': 'Akzent', 'vx.cs.box': 'Box', 'vx.cs.highlight': 'Hervorhebung', 'vx.cs.oneword': 'Ein Wort', 'vx.cs.slam': 'Slam', 'vx.cs.topline': 'Kopfzeile', 'vx.cs.box.d': 'Ganze Sätze auf dunkler Box: der klassische, gut lesbare Untertitel.', 'vx.cs.highlight.d': 'Kurze Phrasen; das gerade gesprochene Wort leuchtet in der Akzentfarbe.', 'vx.cs.oneword.d': 'Ein großes Wort nach dem anderen, im Takt des Sprechers.', 'vx.cs.slam.d': 'Höchstens zwei Wörter, riesig, in Großbuchstaben, zentriert: Hooks mit Wucht.', 'vx.cs.topline.d': 'Eine dezente Zeile nahe dem oberen Rand, das Schlüsselwort in der Akzentfarbe.', 'vx.capGate': 'Vor dem letzten Durchgang wird jeder Untertitel geprüft: Er bleibt in der sicheren Zone der Plattform, behält lesbare Größe und Kontrast, verdeckt nie Logo, Überschrift oder Wasserzeichen und läuft nie über die Abschlusskarte.', 'vx.capReport': '{n} Untertitel · {style}', 'vx.capTimed': 'auf den Sprecher getaktet', 'vx.capMoved': '{n} an eine freie Stelle verschoben', 'vx.capFixed': 'Größe oder Kontrast korrigiert', 'vx.sound': 'Ton & Format', 'vx.volume': 'Musiklautstärke',
      'vx.headline': 'Überschrift', 'vx.cta': 'Button-Text', 'vx.url': 'Angezeigter Link', 'vx.cost': 'Neu rendern: {n} Credits ({s} s neues Footage)',
      'vx.costFree': 'Neu rendern: kostenlos — kein neues Footage', 'vx.unsaved': 'Ungespeicherte Änderungen',
      'vx.conflict': 'Dieses Video wurde anderswo geändert — neueste Version geladen.', 'vx.download': 'Herunterladen', 'vx.adlink.h': 'So erscheint der Link unter dem Video im Feed: Ihre Domain, die Schlusszeile und der Button. Beiträge erhalten den Link zusätzlich als ersten Kommentar.',
      'vx.motion': 'Motion Graphic: Markenbilder und Text, kein KI-Footage — 2 Credits / 15 s.',
      'vx.perBlock': '{n} Credits / 15 s', 'vx.degraded': '{n} Szene(n) mit Markenfarbe statt KI-Footage (nicht berechnet).',
      'vx.animate': 'Animieren', 'vx.animate.noImage': 'Dieses Creative hat noch kein gespeichertes Bild zum Animieren.', 'vx.animate.started': 'Ihr Creative wird animiert — mit Headline, Marken-Endkarte und Musik. Der Clip rendert unter Videos.',
      'vx.pr': 'Presenter', 'vx.pr.title': 'Presenter-Video', 'vx.pr.sub': 'Eine Person aus Ihrem Foto spricht Ihren Text — ein Spot im UGC-Stil, gedreht von den AdPilot-Engines und in Credits abgerechnet.', 'vx.pr.photo': 'Presenter-Foto', 'vx.pr.pick': 'Foto wählen (PNG, JPEG oder WebP, bis 10 MB)', 'vx.pr.replace': 'Foto ersetzen', 'vx.pr.script': 'Text', 'vx.pr.scriptPh': 'Was der Presenter sagt — 2 bis 4 Sätze funktionieren am besten.', 'vx.pr.voice': 'Stimme', 'vx.pr.direction': 'Vortrag (optional)', 'vx.pr.directionPh': 'Warm und sicher, leichtes Lächeln, natürliche Gesten', 'vx.pr.headline': 'Titel (optional)', 'vx.pr.est': '≈ {s} s Sprache · {n} Credits', 'vx.pr.make': 'Presenter drehen', 'vx.pr.needPhoto': 'Fügen Sie zuerst ein Presenter-Foto hinzu.', 'vx.pr.needScript': 'Schreiben Sie einen Text mit mindestens 10 Zeichen.', 'vx.pr.badFile': 'Die Datei ist kein PNG-, JPEG- oder WebP-Bild.', 'vx.pr.tooBig': 'Das Bild ist größer als 10 MB.', 'vx.pr.unavailable': 'Presenter-Videos sind derzeit nicht verfügbar.', 'vx.pr.house': 'Presenter-Spots werden mit AdPilot-Credits gerendert ({n} Credits je 15 s Sprache), nie mit Ihren eigenen Schlüsseln.', 'vx.pr.started': 'Ihr Presenter wird gedreht — der Spot rendert unter Videos.', 'vx.pr.ai': 'Ein Presenter-Spot zeigt eine realistische Person, die Worte sagt, die sie nie gesagt hat: ein Deepfake im Sinne der KI-Verordnung der EU. AdPilot kennzeichnet die Videodatei als KI-generiert. Als Veröffentlicher müssen Sie dies bei der Veröffentlichung sichtbar offenlegen (Art. 50 Abs. 4); der KI-Hinweis im Markenkit fügt diese Offenlegung jedem für diese Marke veröffentlichten Beitragstext hinzu.', 'vx.pr.labelOn': 'Der KI-Hinweis ist für diese Marke eingeschaltet: Für sie veröffentlichte Beitragstexte enthalten die Offenlegung.', 'vx.pr.labelOff': 'Der KI-Hinweis ist für diese Marke ausgeschaltet. Schalten Sie ihn im Markenkit ein, bevor Sie diesen Spot veröffentlichen.',
      'vx.cast.tab': 'Gecasteter Presenter', 'vx.cast.own': 'Ihr Foto', 'vx.cast.pick': 'Presenter', 'vx.cast.none': 'Für diese Marke gibt es noch keinen gecasteten Presenter — casten Sie unten einen.', 'vx.cast.new': 'Neuer Presenter', 'vx.cast.name': 'Name', 'vx.cast.namePh': 'Mara', 'vx.cast.brief': 'Wer ist der Presenter?', 'vx.cast.briefPh': 'Eine Frau in ihren Dreißigern, warmes Lächeln, kurzes dunkles Haar, Leinenhemd — 12 bis 400 Zeichen.', 'vx.cast.go': 'Für {n} Credits casten', 'vx.cast.started': 'Casting läuft — vier Porträts sind unterwegs.', 'vx.cast.limit': 'Ihr Plan hält bis zu {n} gecastete Presenter je Marke; die Casting-Gebühr beträgt einmalig {c} Credits.', 'vx.cast.limitAll': 'Ihr Plan hält gecastete Presenter je Marke ohne feste Grenze (Fair Use); die Casting-Gebühr beträgt einmalig {c} Credits.', 'vx.cast.full': 'Diese Marke hält bereits die Anzahl an Presentern Ihres Plans. Vergessen Sie einen, um einen weiteren zu casten, oder wechseln Sie den Plan.', 'vx.cast.needPick': 'Wählen Sie zuerst einen Presenter.', 'vx.cast.notReady': 'Dieser Presenter ist noch nicht bereit.', 'vx.cast.needBrief': 'Beschreiben Sie den Presenter mit mindestens 12 Zeichen.', 'vx.cast.forget': 'Presenter vergessen', 'vx.cast.unavailable': 'Casting ist derzeit nicht verfügbar — verwenden Sie Ihr eigenes Foto.', 'vx.cast.ai': 'Ein gecasteter Presenter ist eine synthetische Person: Es wird keine reale Person gezeigt. Der Spot wird trotzdem als KI-generiert gekennzeichnet und muss bei der Veröffentlichung offengelegt werden.', 'vx.cast.tier': 'Stufe', 'vx.cast.tierStd': 'Standard · {n} Credits je 15 s', 'vx.cast.tierPro': 'Premium · {n} Credits je 15 s', 'vx.cast.tierLocked': 'Premium — nicht in Ihrem Plan enthalten', 'vx.cast.house': 'Enthaltene Presenter: sechs synthetische Personen, die jedes Konto filmen kann, ohne Casting-Gebühr. Casten Sie Ihren eigenen für ein Gesicht, das nur Ihre Marke nutzt.', 'vx.cast.houseTag': 'Enthalten', 'vx.cast.houseTag.h': 'Ein Standard-Presenter: in Ihrem Plan enthalten, von allen Konten geteilt. Er kann weder umbenannt noch vergessen werden.',
      'vx.cmp.title': 'Was 15 s Video kosten', 'vx.cmp.quality': 'Qualität', 'vx.cmp.house': 'AdPilot-Engines', 'vx.cmp.own': 'Ihr fal.ai-Schlüssel', 'vx.cmp.credits': '{n} Credits (≈ {eur} €)', 'vx.cmp.usd': '≈ {n} $ auf Ihrer fal.ai-Rechnung', 'vx.cmp.na': 'nicht verfügbar',
      'vx.cmp.runsOwn': 'Dieses Video wird über Ihren eigenen fal.ai-Schlüssel gerendert — {n} Render-Credits auf eigenem Schlüssel in diesem Zeitraum übrig.', 'vx.cmp.runsOwnUnlimited': 'Dieses Video wird über Ihren eigenen fal.ai-Schlüssel gerendert.', 'vx.cmp.runsHouse': 'Dieses Video wird mit AdPilot-Credits gerendert.', 'vx.cmp.note': 'Preise auf eigenem Schlüssel sind die Listenpreise der Anbieter für reines Footage, von fal.ai Ihrem Konto berechnet; AdPilot-Credits enthalten Regie, Sprecherstimme, Musik und Mischung. Fügen Sie Ihren fal.ai-Schlüssel unter Einstellungen hinzu oder entfernen Sie ihn.',
      'vx.vskip': 'Sprecher übersprungen: keine Sprach-Engine konfiguriert.', 'vx.drag': 'Szenen zum Umordnen ziehen; antippen zum Bearbeiten.',
      'vx.delete': 'Video löschen', 'vx.deleteConfirm': '„{name}“ löschen? Die Videodatei, ihr Poster und jede gespeicherte Version gehen verloren; das lässt sich nicht rückgängig machen.', 'vx.deleted': 'Video gelöscht.', 'vx.deleteRendering': 'Dieses Video wird noch gerendert — löschen Sie es, wenn es fertig ist.', 'vx.name': 'Titel', 'vx.open': 'Im Video-Editor öffnen', 'vx.queuedMsg': 'In der Warteschlange — das Rendern beginnt gleich.',
      'vx.noPreview': 'Die Vorschau erscheint hier nach dem ersten Rendern.', 'vx.unavailable': 'nicht konfiguriert',
      'vx.direct': 'Storyboard entwerfen', 'vx.st.storyboard': 'Storyboard', 'vx.sb.ready': 'Storyboard fertig – prüfen Sie die Szenen und klicken Sie dann auf Rendern.',
      'vx.sb.title': 'Storyboard prüfen', 'vx.sb.note': 'Noch nichts wurde gerendert oder abgerechnet. Ändern Sie unten Bildschirmtext, Sprechertext und Shot-Prompts, ordnen Sie Szenen neu oder entfernen Sie sie, und klicken Sie dann auf Rendern.',
      'vx.sb.cost': 'Erstes Rendern: {n} Credits ({s} s Footage)', 'vx.sb.costMotion': 'Erstes Rendern: {n} Credits – Motion Graphic, kein KI-Footage',
      'vx.sb.hint': 'Tippen Sie eine Szene in der Zeitleiste an für Farbe, Bildquelle, Übergang und Länge.',
      'vx.clip': 'Footage', 'vx.newShot': 'neuer Shot'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });

  function T(k, vars) {
    var s = AP.t(k);
    Object.keys(vars || {}).forEach(function (v) { s = s.split('{' + v + '}').join(String(vars[v])); });
    return s;
  }

  // A failed render's message in the studio's language: the API's error_code (render_failed,
  // render_timeout) picks the translation; a job (no code) is matched by its English text;
  // any other message (authored on the server) is shown as sent.
  var ERR_CODES = ['render_failed', 'render_timeout'];
  var RUNNER_FAILED = ['The job could not be completed. Please try again.',
    'The last attempt did not finish; the job will be tried again shortly.'];
  function failText(code, text) {
    if (!code && text) {
      ERR_CODES.forEach(function (c) { if (STR.en['vx.err.' + c] === text) code = c; });
      if (RUNNER_FAILED.indexOf(text) >= 0) code = 'render_failed';
    }
    return ERR_CODES.indexOf(code) >= 0 ? T('vx.err.' + code) : String(text || '');
  }

  if (!document.getElementById('vx-css')) {
    var css = document.createElement('link');
    css.id = 'vx-css'; css.rel = 'stylesheet'; css.href = typeof AP.cssHref === 'function' ? AP.cssHref('/static/video-editor.css') : '/static/video-editor.css';  // versioned URL
    document.head.appendChild(css);
  }

  // ---- tiny DOM helpers (textContent / properties only) ----
  function h(tag, props, kids) {
    var e = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      var v = props[k];
      if (v == null || v === false) return;
      if (k === 'text') e.textContent = v;
      else if (k === 'cls') e.className = v;
      else if (k.slice(0, 2) === 'on' && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else if (k === 'value') e.value = v;
      else if (k === 'checked') e.checked = !!v;
      else e.setAttribute(k, v === true ? '' : String(v));
    });
    (kids || []).forEach(function (c) {
      if (c == null || c === false) return;
      e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    });
    return e;
  }
  // label + the field's "?" explanation (studio strings <key>.h), then the input
  function lbl(key, input) {
    var lab = h('label', { cls: 'vx-lbl', text: T(key) });
    var q = (typeof AP.hint === 'function') ? AP.hint(key + '.h', T(key)) : null;
    var ex = (typeof AP.examples === 'function') ? AP.examples(key, input) : null;
    return h('div', {}, [q ? h('div', { cls: 'kh' }, [lab, q]) : lab, input, ex]);
  }
  function select(opts, value, onchange) {
    var s = h('select', { cls: 'inp', onchange: onchange });
    opts.forEach(function (o) {
      var op = h('option', { value: o.id, text: o.label });
      if (o.disabled) op.disabled = true;
      s.appendChild(op);
    });
    s.value = value == null ? '' : value;
    return s;
  }
  function clear(el) { while (el && el.firstChild) el.removeChild(el.firstChild); }
  function num(v, d) { var n = parseFloat(v); return isFinite(n) ? n : d; }
  function round2(n) { return Math.round(n * 100) / 100; }
  function hex(c) { return /^#[0-9a-fA-F]{6}$/.test(String(c || '')) ? c : '#0f172a'; }
  function statusTag(st) {
    var m = { rendering: 'run', ready: 'ok', failed: 'bad', queued: 'run', storyboard: 'sb' };
    return h('span', { cls: 'vx-tag ' + (m[st] || ''), text: T('vx.st.' + (m[st] ? st : 'queued')) });
  }
  function progressBox() {
    var bar = h('i', {}); bar.style.width = '4%';
    var msg = h('div', { cls: 'vx-sub', text: T('vx.queuedMsg') });
    return { el: h('div', {}, [h('div', { cls: 'vx-bar' }, [bar]), msg]), bar: bar, msg: msg };
  }

  // ---- state ----
  var S = { root: null, mode: 'list', cat: null, doc: null, meta: null, render: null, est: null,
            sel: 0, dirty: false, poll: null, out: null, ui: {} };

  async function catalog() {
    if (!S.cat) S.cat = await AP.api('/video/catalog', { quiet: true });
    return S.cat;
  }
  function stopPoll() { if (S.poll) { clearInterval(S.poll); S.poll = null; } }

  function pollJob(jobId, box, onDone) {
    var busy = false;
    var timer = setInterval(async function () {
      if (busy) return;
      if (!document.body.contains(box.el)) { clearInterval(timer); return; }
      busy = true;
      try {
        var j = await AP.api('/jobs/' + encodeURIComponent(jobId), { quiet: true });
        var p = j.progress || {};
        box.bar.style.width = Math.max(4, Math.min(100, num(p.pct, 4))) + '%';
        if (p.message) box.msg.textContent = p.message;
        else if (j.status === 'queued') box.msg.textContent = T('vx.queuedMsg');
        if (j.status === 'succeeded' || j.status === 'failed') {
          clearInterval(timer);
          if (j.status === 'failed') { box.msg.textContent = T('vx.st.failed') + ': ' + failText(j.error_code || j.errorCode, j.error); AP.toast(T('vx.st.failed'), true); }
          if (onDone) onDone(j);
        }
      } catch (e) { /* transient: try again next tick */ }
      busy = false;
    }, 3000);
    return timer;
  }

  // ---- delete (list tile + editor) ----
  async function deleteVideo(v, after) {
    if (!v || !v.docId) return false;
    if (v.status === 'rendering' || v.status === 'queued') { AP.toast(T('vx.deleteRendering'), true); return false; }
    var ok = await AP.confirm(T('vx.deleteConfirm', { name: v.title || v.docId }), T('vx.delete'));
    if (!ok) return false;
    try {
      await AP.api('/videos/' + encodeURIComponent(v.docId), { method: 'DELETE' });
      AP.toast(T('vx.deleted'));
      if (after) after();
      return true;
    } catch (e) { return false; /* toasted by api() */ }
  }

  // ---- list + new video ----
  async function drawList() {
    stopPoll();
    var root = S.root; clear(root);
    var wrap = h('div', { cls: 'vx' }); root.appendChild(wrap);
    var head = h('div', { cls: 'vx-head' }, [
      h('h1', { text: T('vx.title') }),
      h('button', { cls: 'btn pri', type: 'button', text: T('vx.new'),
        onclick: function () { S.mode = S.mode === 'new' ? 'list' : 'new'; drawList(); } }),
      h('button', { cls: 'btn ghost', type: 'button', text: T('vx.pr'),
        onclick: function () { S.mode = S.mode === 'presenter' ? 'list' : 'presenter'; drawList(); } })]);
    wrap.appendChild(head);
    if (S.mode === 'new') wrap.appendChild(await newForm());
    if (S.mode === 'presenter') wrap.appendChild(await presenterForm());
    var list = h('div', { cls: 'vx-list' }); wrap.appendChild(list);
    var data;
    try { data = await AP.api('/videos', { quiet: true }); } catch (e) { data = { videos: [] }; }
    var vids = data.videos || [];
    if (!vids.length) { list.appendChild(h('div', { cls: 'vx-empty', text: T('vx.empty') })); return; }
    vids.forEach(function (v) {
      var thumb = h('div', { cls: 'vx-thumb' });
      var poster = AP.safeUrl(v.posterUrl, 'img');
      if (poster) { var im = h('img', { alt: '' }); im.src = poster; thumb.appendChild(im); }
      var cell = h('div', { cls: 'vx-cell' });
      cell.appendChild(h('button', { cls: 'vx-item', type: 'button',
        onclick: function () { openDoc(v.docId); } }, [
        thumb,
        h('div', { cls: 'vx-meta' }, [
          h('b', { text: v.title || v.docId }),
          h('div', { cls: 'vx-row' }, [statusTag(v.status),
            h('span', { cls: 'vx-tag', text: (v.quality === 'motion' ? 'motion' : (v.quality || '')) }),
            h('span', { cls: 'vx-tag', text: v.aspect || '' })])])]));
      var del = h('button', { cls: 'vx-del', type: 'button', 'aria-label': T('vx.delete'), title: T('vx.delete') });
      del.textContent = '\u00d7';
      del.addEventListener('click', function (ev) { ev.stopPropagation(); deleteVideo(v, function () { cell.remove(); if (!list.querySelector('.vx-cell')) list.appendChild(h('div', { cls: 'vx-empty', text: T('vx.empty') })); }); });
      cell.appendChild(del);
      list.appendChild(cell);
    });
  }

  function qualityOpts(cat) {
    return (cat.qualities || []).map(function (q) {
      var name = q.id === 'motion' ? 'Motion graphic' : (q.id === '4k' ? '4K' : q.id.charAt(0).toUpperCase() + q.id.slice(1));
      return { id: q.id, label: name + ' · ' + T('vx.perBlock', { n: q.credits_per_15s }) +
        (q.available ? '' : ' (' + T('vx.unavailable') + ')'), disabled: !q.available };
    });
  }
  function engineOpts(cat, quality) {
    var q = (cat.qualities || []).filter(function (x) { return x.id === quality; })[0] || {};
    var seen = {}, out = [{ id: '', label: T('vx.engineAuto') }];
    (q.engines || []).concat(q.byo_engines || []).forEach(function (e) {
      if (seen[e]) return; seen[e] = 1;
      out.push({ id: e, label: { v1: 'Engine 1', v2: 'Engine 2', v3: 'Engine 3 (cinematic)', v4: 'Engine 4', v5: 'Engine 5 (fast)' }[e] || e });
    });
    return out;
  }

  // Cost comparison for the New video form: per quality, 15 s on AdPilot's engines (credits
  // and their EUR value) beside the vendor list price on the account's own fal.ai key. Only
  // shown once a fal.ai key is stored (the catalog then carries byo prices).
  function money(n) { return (Math.round(Number(n) * 100) / 100).toFixed(2); }
  function cmpTable(cat) {
    var rows = (cat.qualities || []).filter(function (q) { return q.id !== 'motion' && q.available; });
    if (!cat.byo_video_key || !rows.length) return null;
    var table = h('table', { cls: 'vx-cmp' }, [
      h('thead', {}, [h('tr', {}, [h('th', { text: T('vx.cmp.quality') }), h('th', { text: T('vx.cmp.house') }),
        h('th', { text: T('vx.cmp.own') })])]),
      h('tbody', {}, rows.map(function (q) {
        return h('tr', { 'data-q': q.id }, [
          h('td', { text: q.label }),
          h('td', { text: T('vx.cmp.credits', { n: q.credits_per_15s, eur: money(q.eur_per_15s) }) }),
          h('td', { text: q.byo_usd_per_15s == null ? T('vx.cmp.na') : T('vx.cmp.usd', { n: money(q.byo_usd_per_15s) }) })]);
      }))]);
    return h('div', { cls: 'vx-cmpbox' }, [h('div', { cls: 'vx-lbl', text: T('vx.cmp.title') }), table,
      h('div', { cls: 'vx-note', text: T('vx.cmp.note') })]);
  }
  function runsOn(cat, quality) {
    var q = (cat.qualities || []).filter(function (x) { return x.id === quality; })[0] || {};
    if (quality === 'motion' || !q.available) return '';
    if (q.runs_on !== 'byo') return cat.byo_video_key ? T('vx.cmp.runsHouse') : '';
    return cat.byo_remaining == null ? T('vx.cmp.runsOwnUnlimited') : T('vx.cmp.runsOwn', { n: cat.byo_remaining });
  }

  async function newForm() {
    var cat, brands;
    try { cat = await catalog(); brands = await AP.api('/brands', { quiet: true }); }
    catch (e) { return h('div', { cls: 'vx-card', text: e.message }); }
    var f = {};
    f.brand = select((brands || []).map(function (b) { return { id: b.slug, label: b.name || b.slug }; }), (brands[0] || {}).slug);
    f.focus = h('input', { cls: 'inp', maxlength: 120 });
    f.platform = select([{ id: 'meta', label: 'Instagram / Facebook' }, { id: 'tiktok', label: 'TikTok' },
      { id: 'linkedin', label: 'LinkedIn' }, { id: 'google', label: 'Google / YouTube' }], 'meta');
    f.duration = select([6, 10, 15, 20, 30].map(function (n) { return { id: String(n), label: n + ' s' }; }), '15');
    f.aspect = select([{ id: '9:16', label: '9:16' }, { id: '1:1', label: '1:1' }, { id: '4:5', label: '4:5' },
      { id: '16:9', label: '16:9' }], '9:16');
    var firstQ = (cat.qualities || []).filter(function (q) { return q.available && q.id !== 'motion'; })[0];
    var note = h('div', { cls: 'vx-note' });
    var side = h('div', { cls: 'vx-note vx-runs' });
    function sync() {
      note.textContent = f.quality.value === 'motion' ? T('vx.motion') : '';
      side.textContent = runsOn(cat, f.quality.value);
      var rows = cmp ? cmp.querySelectorAll('tr[data-q]') : [];
      for (var i = 0; i < rows.length; i++) rows[i].className = rows[i].getAttribute('data-q') === f.quality.value ? 'on' : '';
    }
    f.engine = select(engineOpts(cat, firstQ ? firstQ.id : 'motion'), '');
    f.quality = select(qualityOpts(cat), firstQ ? firstQ.id : 'motion', function () {
      var e = select(engineOpts(cat, f.quality.value), ''); f.engine.replaceWith(e); f.engine = e;
      sync();
    });
    var cmp = cmpTable(cat);
    sync();
    f.voice = select((cat.voices || []).map(function (v) { return { id: v.id, label: v.label }; }),
      cat.voiceover_available ? 'warm' : '');
    f.music = select([{ id: '*', label: T('vx.musicAuto') }].concat(cat.music || []), '*');
    var outs = h('div', {});
    ['9:16', '1:1', '4:5', '16:9'].forEach(function (a) {
      outs.appendChild(h('label', { cls: 'vx-chk' }, [h('input', { type: 'checkbox', value: a, 'data-out': a }), a]));
    });
    f.brief = h('textarea', { cls: 'inp', maxlength: 2000 });
    // two ways in: direct the storyboard and review it before anything is billed (default),
    // or direct and render in one go
    var go = h('button', { cls: 'btn pri', type: 'button', text: T('vx.direct') });
    var now = h('button', { cls: 'btn ghost', type: 'button', text: T('vx.create') });
    async function submit(renderNow) {
      var outputs = [f.aspect.value];
      outs.querySelectorAll('input:checked').forEach(function (c) { if (outputs.indexOf(c.value) < 0) outputs.push(c.value); });
      var body = { brand: f.brand.value, focus: f.focus.value.trim() || null, platform: f.platform.value,
        duration: parseInt(f.duration.value, 10), aspect: f.aspect.value, quality: f.quality.value,
        engine: f.engine.value || null, voice: f.voice.value, outputs: outputs.slice(0, 4),
        user_brief: f.brief.value.trim() ? { message: f.brief.value.trim() } : null, render: !!renderNow };
      if (f.music.value !== '*') body.music = f.music.value;
      go.disabled = now.disabled = true;
      try {
        var r = await AP.api('/video', { method: 'POST', body: body });
        S.mode = 'edit';
        if (!r.job_id) AP.toast(T('vx.sb.ready'));
        await openDoc(r.video_doc_id, r.job_id || null);
      } catch (e) { /* toasted */ } finally { go.disabled = now.disabled = false; }
    }
    go.addEventListener('click', function () { submit(false); });
    now.addEventListener('click', function () { submit(true); });
    return h('div', { cls: 'vx-card' }, [
      h('h2', { text: T('vx.new') }),
      h('div', { cls: 'vx-grid' }, [lbl('vx.brand', f.brand), lbl('vx.focus', f.focus), lbl('vx.platform', f.platform),
        lbl('vx.length', f.duration), lbl('vx.aspect', f.aspect), lbl('vx.quality', f.quality), lbl('vx.engine', f.engine),
        lbl('vx.voice', f.voice), lbl('vx.music', f.music)]),
      note, side, cmp, lbl('vx.outputs', outs), lbl('vx.brief', f.brief),
      h('div', { cls: 'vx-row', style: 'margin-top:12px' }, [go, now])]);
  }

  // ---- presenter spot: a photo + a script -> a talking presenter (house engines, credits) ----
  var PR_MAX_BYTES = 10 * 1024 * 1024;
  function readPhoto(file) {
    return new Promise(function (resolve, reject) {
      if (!file) { reject(new Error(T('vx.pr.needPhoto'))); return; }
      if (['image/png', 'image/jpeg', 'image/webp'].indexOf(file.type) < 0) { reject(new Error(T('vx.pr.badFile'))); return; }
      if (file.size > PR_MAX_BYTES) { reject(new Error(T('vx.pr.tooBig'))); return; }
      var r = new FileReader();
      r.onload = function () { resolve(String(r.result || '')); };
      r.onerror = function () { reject(new Error(T('vx.pr.badFile'))); };
      r.readAsDataURL(file);
    });
  }
  function castTag(st) {
    var m = { queued: 'queued', running: 'rendering', ready: 'ready', failed: 'failed' };
    return statusTag(m[st] || 'queued');
  }
  async function presenterForm() {
    var cat, brands;
    try { cat = await catalog(); brands = await AP.api('/brands', { quiet: true }); }
    catch (e) { return h('div', { cls: 'vx-card', text: e.message }); }
    var pr = cat.presenter || {};
    var card = h('div', { cls: 'vx-card' }, [h('h2', { text: T('vx.pr.title') }), h('div', { cls: 'vx-note', text: T('vx.pr.sub') })]);
    if (!pr.available) { card.appendChild(h('div', { cls: 'vx-note vx-runs', text: T('vx.pr.unavailable') })); return card; }
    var f = {}, photo = { dataUrl: '', name: '' };
    // source: a cast presenter the brand keeps (synthetic person) or an own photo
    var src = { kind: pr.cast_available ? 'cast' : 'own', picked: null, list: [], house: [], limit: num(pr.cast_limit_per_brand, 0) };
    f.brand = select((brands || []).map(function (b) { return { id: b.slug, label: b.name || b.slug }; }), (brands[0] || {}).slug);
    f.file = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp', style: 'display:none' });
    var preview = h('img', { alt: '' }); preview.style.display = 'none';
    var pick = h('button', { cls: 'btn ghost sm', type: 'button', text: T('vx.pr.pick'), onclick: function () { f.file.click(); } });
    var drop = h('div', { cls: 'vx-drop' }, [preview, pick, f.file]);
    f.file.addEventListener('change', async function () {
      try {
        photo.dataUrl = await readPhoto(f.file.files && f.file.files[0]);
        photo.name = (f.file.files[0] || {}).name || '';
        preview.src = photo.dataUrl; preview.style.display = 'block'; pick.textContent = T('vx.pr.replace');
      } catch (e) { AP.toast(e.message, true); }
    });
    f.script = h('textarea', { cls: 'inp', maxlength: pr.max_script_chars || 1200, placeholder: T('vx.pr.scriptPh') });
    f.voice = select((cat.voices || []).filter(function (v) { return v.id; }).map(function (v) { return { id: v.id, label: v.label }; }), 'warm');
    f.aspect = select([{ id: '9:16', label: '9:16' }, { id: '1:1', label: '1:1' }, { id: '4:5', label: '4:5' }, { id: '16:9', label: '16:9' }], '9:16');
    f.headline = h('input', { cls: 'inp', maxlength: 120 });
    f.direction = h('input', { cls: 'inp', maxlength: 600, placeholder: T('vx.pr.directionPh') });
    // tier: the premium engine when the house has it; locked when the plan does not include it
    var tiers = [{ id: 'standard', label: T('vx.cast.tierStd', { n: pr.credits_per_15s || 0 }) }];
    if (pr.premium_available) {
      tiers.push(pr.premium_in_plan ? { id: 'premium', label: T('vx.cast.tierPro', { n: pr.premium_credits_per_15s || 0 }) }
                                    : { id: 'premium', label: T('vx.cast.tierLocked'), disabled: true });
    }
    f.tier = select(tiers, 'standard');
    function rate() { return f.tier.value === 'premium' ? (pr.premium_credits_per_15s || 0) : (pr.credits_per_15s || 0); }
    var est = h('div', { cls: 'vx-note' });
    function syncEst() {
      var words = (f.script.value.match(/\S+/g) || []).length;
      var secs = Math.min(pr.max_seconds || 120, Math.max(pr.min_seconds || 4, Math.round(words / (pr.words_per_second || 2.5))));
      var blocks = Math.max(1, Math.ceil(secs / 15));
      est.textContent = T('vx.pr.est', { s: secs, n: blocks * rate() });
    }
    f.script.addEventListener('input', syncEst); f.tier.addEventListener('change', syncEst); syncEst();

    // ---- the cast pane: the brand's presenters as tiles + a mini form to cast a new one ----
    var tabs = h('div', { cls: 'vx-tabs', role: 'tablist' });
    var tabCast = h('button', { type: 'button', role: 'tab', text: T('vx.cast.tab') });
    var tabOwn = h('button', { type: 'button', role: 'tab', text: T('vx.cast.own') });
    var paneCast = h('div', {}), paneOwn = lbl('vx.pr.photo', drop);
    function showSrc(kind) {
      src.kind = kind;
      tabCast.className = kind === 'cast' ? 'on' : ''; tabOwn.className = kind === 'own' ? 'on' : '';
      tabCast.setAttribute('aria-selected', kind === 'cast' ? 'true' : 'false'); tabOwn.setAttribute('aria-selected', kind === 'own' ? 'true' : 'false');
      paneCast.style.display = kind === 'cast' ? '' : 'none'; paneOwn.style.display = kind === 'own' ? '' : 'none';
    }
    tabCast.addEventListener('click', function () { showSrc('cast'); });
    tabOwn.addEventListener('click', function () { showSrc('own'); });
    tabs.appendChild(tabCast); tabs.appendChild(tabOwn);
    var tiles = h('div', { cls: 'vx-tiles' });
    var houseNote = h('div', { cls: 'vx-note' });
    var castNote = h('div', { cls: 'vx-note' });
    var newBtn = h('button', { cls: 'btn ghost sm', type: 'button', text: T('vx.cast.new') });
    var mini = h('div', { cls: 'vx-modal-note' }); mini.style.display = 'none';
    var castSeq = 0;
    function pickedRec() { return src.list.concat(src.house).filter(function (x) { return x.id === src.picked; })[0] || null; }
    function drawTiles() {
      clear(tiles);
      if (!src.list.length && !src.house.length) { tiles.appendChild(h('div', { cls: 'vx-note', text: T('vx.cast.none') })); }
      // the account's own presenters first, then the default cast every account may film
      src.list.concat(src.house).forEach(function (p) {
        var face = (p.portraits || []).filter(function (x) { return x.image_id === p.chosen_image_id; })[0] || (p.portraits || [])[0];
        var img = h('img', { alt: '' });
        if (face && face.url) img.src = face.url; else img.style.display = 'none';
        var tile = h('button', { type: 'button', cls: 'vx-tile' + (src.picked === p.id ? ' on' : '') + (p.house ? ' house' : ''),
          'aria-pressed': src.picked === p.id ? 'true' : 'false', title: p.house ? T('vx.cast.houseTag.h') : '' },
          [img, h('div', { cls: 'nm', text: p.name || T('vx.pr') }), p.house && p.status === 'ready' ? h('span', { cls: 'vx-tag', text: T('vx.cast.houseTag') }) : castTag(p.status)]);
        tile.addEventListener('click', function () {
          src.picked = p.id;
          if (p.voice) f.voice.value = p.voice;
          drawTiles();
        });
        tiles.appendChild(tile);
      });
      var cur = pickedRec();
      forget.disabled = !cur || !!cur.house;          // the default cast cannot be forgotten
      if (src.house.length) houseNote.textContent = T('vx.cast.house'); else houseNote.textContent = '';
      var full = src.limit >= 0 && src.list.length >= src.limit;
      newBtn.style.display = full ? 'none' : '';
      castNote.textContent = full ? T('vx.cast.full')
        : (src.limit < 0 ? T('vx.cast.limitAll', { c: pr.cast_credits || 0 }) : T('vx.cast.limit', { n: src.limit, c: pr.cast_credits || 0 }));
    }
    async function loadCast() {
      var seq = ++castSeq, slug = f.brand.value;
      if (!slug || !pr.cast_available) return;
      try {
        var r = await AP.api('/presenters?brand=' + encodeURIComponent(slug), { quiet: true });
        if (seq !== castSeq) return;
        src.list = r.presenters || []; src.house = r.house || []; src.limit = num(r.limit_per_brand, src.limit);
        if (src.picked && !pickedRec()) src.picked = null;
        if (!src.picked) {                               // the brand's own ready presenter first, else a default one
          var ready = src.list.filter(function (p) { return p.status === 'ready'; })[0] || src.house.filter(function (p) { return p.status === 'ready'; })[0];
          if (ready) { src.picked = ready.id; if (ready.voice) f.voice.value = ready.voice; }
        }
        drawTiles();
      } catch (e) { /* the note stays */ }
    }
    var m = {};
    m.name = h('input', { cls: 'inp', maxlength: 60, placeholder: T('vx.cast.namePh') });
    m.brief = h('textarea', { cls: 'inp', maxlength: 400, placeholder: T('vx.cast.briefPh') });
    m.voice = select((cat.voices || []).filter(function (v) { return v.id; }).map(function (v) { return { id: v.id, label: v.label }; }), 'warm');
    var castGo = h('button', { cls: 'btn pri sm', type: 'button', text: T('vx.cast.go', { n: pr.cast_credits || 0 }) });
    var castBox = progressBox(); castBox.el.style.display = 'none';
    castGo.addEventListener('click', async function () {
      if (m.brief.value.trim().length < 12) { AP.toast(T('vx.cast.needBrief'), true); return; }
      castGo.disabled = true;
      try {
        var r = await AP.api('/presenters/cast', { method: 'POST', body: { brand: f.brand.value, brief: m.brief.value.trim(),
          name: m.name.value.trim() || null, voice: m.voice.value } });
        AP.toast(T('vx.cast.started'));
        src.picked = r.id; m.brief.value = ''; m.name.value = '';
        castBox.el.style.display = ''; castBox.bar.style.width = '4%'; castBox.msg.textContent = T('vx.queuedMsg');
        await loadCast();
        pollJob(r.job_id, castBox, function () { castBox.el.style.display = 'none'; loadCast(); });
      } catch (e) { /* toasted */ } finally { castGo.disabled = false; }
    });
    mini.appendChild(h('div', { cls: 'vx-grid' }, [lbl('vx.cast.name', m.name), lbl('vx.pr.voice', m.voice)]));
    mini.appendChild(lbl('vx.cast.brief', m.brief));
    mini.appendChild(h('div', { cls: 'vx-row', style: 'margin-top:8px' }, [castGo]));
    newBtn.addEventListener('click', function () { mini.style.display = mini.style.display === 'none' ? '' : 'none'; });
    var forget = h('button', { cls: 'btn ghost sm', type: 'button', text: T('vx.cast.forget') });
    forget.addEventListener('click', async function () {
      if (!src.picked) { AP.toast(T('vx.cast.needPick'), true); return; }
      forget.disabled = true;
      try { await AP.api('/presenters/' + encodeURIComponent(src.picked), { method: 'DELETE' }); src.picked = null; await loadCast(); }
      catch (e) { /* toasted */ } finally { forget.disabled = false; }
    });
    if (pr.cast_available) {
      paneCast.appendChild(h('label', { cls: 'vx-lbl', text: T('vx.cast.pick') }));
      paneCast.appendChild(tiles);
      paneCast.appendChild(houseNote);
      paneCast.appendChild(castNote);
      paneCast.appendChild(h('div', { cls: 'vx-row', style: 'margin-top:8px' }, [newBtn, forget]));
      paneCast.appendChild(mini);
      paneCast.appendChild(castBox.el);
      paneCast.appendChild(h('div', { cls: 'vx-note', text: T('vx.cast.ai') }));
    } else {
      paneCast.appendChild(h('div', { cls: 'vx-note', text: T('vx.cast.unavailable') }));
    }

    var go = h('button', { cls: 'btn pri', type: 'button', text: T('vx.pr.make') });
    go.addEventListener('click', async function () {
      if (f.script.value.trim().length < 10) { AP.toast(T('vx.pr.needScript'), true); return; }
      var body = { brand: f.brand.value, script: f.script.value.trim(), voice: f.voice.value, tier: f.tier.value,
        aspect: f.aspect.value, headline: f.headline.value.trim() || null, prompt: f.direction.value.trim() || null };
      if (src.kind === 'cast') {
        var p = pickedRec();
        if (!p) { AP.toast(T('vx.cast.needPick'), true); return; }
        if (p.status !== 'ready') { AP.toast(T('vx.cast.notReady'), true); return; }
        body.presenter_id = p.id;
      } else if (!photo.dataUrl) { AP.toast(T('vx.pr.needPhoto'), true); return; }
      go.disabled = true;
      try {
        if (!body.presenter_id) {
          var up = await AP.api('/media/upload', { method: 'POST', body: { image: photo.dataUrl } });
          body.image_id = up.id;
        }
        var r = await AP.api('/videos/presenter', { method: 'POST', body: body });
        AP.toast(T('vx.pr.started'));
        S.mode = 'edit';
        await openDoc(r.video_doc_id, r.job_id);
      } catch (e) { /* toasted */ } finally { go.disabled = false; }
    });
    var grid = [lbl('vx.brand', f.brand), lbl('vx.pr.voice', f.voice), lbl('vx.aspect', f.aspect), lbl('vx.pr.headline', f.headline)];
    if (tiers.length > 1) grid.push(lbl('vx.cast.tier', f.tier));
    card.appendChild(h('div', { cls: 'vx-grid' }, grid));
    card.appendChild(tabs);
    card.appendChild(paneCast);
    card.appendChild(paneOwn);
    showSrc(src.kind);
    card.appendChild(lbl('vx.pr.script', f.script));
    card.appendChild(lbl('vx.pr.direction', f.direction));
    card.appendChild(est);
    card.appendChild(h('div', { cls: 'vx-note vx-runs', text: T('vx.pr.house', { n: pr.credits_per_15s || 0 }) }));
    // EU AI Act: a presenter spot is a deep fake. The file is always marked (Art. 50(2));
    // the visible disclosure (Art. 50(4)) is the brand's opt-in caption label, so show
    // whether the chosen brand has it switched on.
    var label = h('div', { cls: 'vx-note vx-ai-state' });
    var labelSeq = 0;
    async function syncLabel() {
      var seq = ++labelSeq, slug = f.brand.value;
      label.textContent = '';
      if (!slug) return;
      try {
        var b = await AP.api('/brands/' + encodeURIComponent(slug), { quiet: true });
        if (seq === labelSeq) label.textContent = T(b && b.ai_label ? 'vx.pr.labelOn' : 'vx.pr.labelOff');
      } catch (e) { /* the note above still explains the duty */ }
    }
    f.brand.addEventListener('change', function () { syncLabel(); src.picked = null; loadCast(); });
    syncLabel(); loadCast();
    card.appendChild(h('div', { cls: 'vx-note vx-ai', role: 'note', text: T('vx.pr.ai') }));
    card.appendChild(label);
    card.appendChild(h('div', { cls: 'vx-row', style: 'margin-top:12px' }, [go]));
    return card;
  }

  // ---- editor ----
  async function openDoc(id, jobId) {
    var d = await AP.api('/videos/' + encodeURIComponent(id));
    S.mode = 'edit'; S.doc = d.doc; S.meta = d.meta || {}; S.render = d.render; S.est = d.estimate;
    S.dirty = false; S.sel = Math.min(S.sel, Math.max(0, (S.doc.scenes || []).length - 1));
    var outs = S.meta.outputs || {};
    if (!S.out || !outs[S.out]) S.out = Object.keys(outs)[0] || null;
    drawEditor();
    var j = jobId || (S.meta.status === 'rendering' ? S.meta.jobId : null);
    if (j) watch(j);
  }

  function watch(jobId) {
    stopPoll();
    var host = S.ui.progress; if (!host) return;
    clear(host);
    var box = progressBox(); host.appendChild(box.el);
    S.poll = pollJob(jobId, box, function (j) {
      S.poll = null;
      if (j.status === 'succeeded') AP.toast(T('vx.st.ready'));
      if (S.mode === 'edit' && S.doc && !S.dirty) openDoc(S.doc.id);
      else clear(host);
    });
  }

  function changed(redrawStrip) {
    S.dirty = true;
    if (redrawStrip) drawStrip();
    footer();
  }

  function footer() {
    var f = S.ui.cost; if (!f) return;
    var est = S.est || {};
    if (S.dirty) f.textContent = T('vx.unsaved');
    else if (S.meta.status === 'storyboard') {
      f.textContent = S.doc.quality === 'motion' ? T('vx.sb.costMotion', { n: est.credits || 0 })
        : T('vx.sb.cost', { n: est.credits || 0, s: est.generate_seconds || 0 });
    } else if (est.credits) f.textContent = T('vx.cost', { n: est.credits, s: est.generate_seconds });
    else f.textContent = T('vx.costFree');
  }

  function drawEditor() {
    var root = S.root; clear(root); S.ui = {};
    var doc = S.doc;
    var wrap = h('div', { cls: 'vx' }); root.appendChild(wrap);
    var title = h('input', { cls: 'inp', value: doc.title || '', maxlength: 120, 'aria-label': T('vx.name') });
    title.addEventListener('input', function () { doc.title = title.value; changed(false); });
    wrap.appendChild(h('div', { cls: 'vx-head' }, [
      h('button', { cls: 'btn ghost sm', type: 'button', text: '← ' + T('vx.back'),
        onclick: function () { S.mode = 'list'; S.doc = null; drawList(); } }),
      h('div', { style: 'flex:1;min-width:180px' }, [title]),
      statusTag(S.meta.status || 'queued'),
      h('span', { cls: 'vx-mode', text: doc.quality === 'motion' ? 'motion graphic' : 'ai video · ' + doc.quality }),
      h('button', { cls: 'btn ghost sm danger-text', type: 'button', text: T('vx.delete'),
        onclick: function () {
          deleteVideo({ docId: doc.id, title: doc.title, status: S.meta.status }, function () { stopPoll(); S.mode = 'list'; S.doc = null; drawList(); });
        } })]));

    var left = h('div', {}), right = h('div', {});
    wrap.appendChild(h('div', { cls: 'vx-ed' }, [left, right]));

    // preview
    var prev = h('div', { cls: 'vx-card vx-prev' });
    var outs = S.meta.outputs || {};
    var keys = Object.keys(outs);
    if (keys.length) {
      if (keys.length > 1) {
        var tabs = h('div', { cls: 'vx-tabs' });
        keys.forEach(function (k) {
          tabs.appendChild(h('button', { type: 'button', cls: k === S.out ? 'on' : '', text: k,
            onclick: function () { S.out = k; drawEditor(); } }));
        });
        prev.appendChild(tabs);
      }
      var o = outs[S.out] || outs[keys[0]];
      var src = AP.safeUrl(o.url);
      if (src) {
        var v = h('video', { controls: true, playsinline: true, preload: 'metadata' });
        v.src = src;
        var pu = AP.safeUrl(o.poster_url, 'img'); if (pu) v.poster = pu;
        prev.appendChild(v);
        var dl = h('a', { cls: 'btn ghost sm', download: (doc.title || 'video') + '.mp4', text: T('vx.download') });
        dl.href = src;
        prev.appendChild(h('div', { cls: 'vx-row', style: 'margin-top:8px' }, [dl,
          h('span', { cls: 'vx-sub', text: (o.width || '') + '×' + (o.height || '') + ' · ' + round2(num(o.duration, 0)) + ' s' })]));
        // the link as the feed shows it under the video: domain, closing line, button
        var ec = doc.end_card || {};
        var hostTxt = '';
        try { hostTxt = ec.url ? new URL(ec.url).hostname.replace(/^www\./, '').toUpperCase() : ''; } catch (_) { hostTxt = ''; }
        if (hostTxt || ec.headline || ec.cta) {
          prev.appendChild(h('div', { cls: 'vx-adlink', title: T('vx.adlink.h') }, [
            hostTxt ? h('div', { cls: 'dom', text: hostTxt }) : null,
            h('div', { cls: 'row' }, [h('div', { cls: 'txt', text: ec.headline || doc.title || '' }),
              ec.cta ? h('span', { cls: 'ctab', text: ec.cta }) : null])]));
        }
        var cr = o.captions;
        if (cr && cr.segments) {
          var parts = [T('vx.capReport', { n: cr.segments, style: T('vx.cs.' + (CAP_STYLES.indexOf(cr.style) < 0 ? 'box' : cr.style)) })];
          if (cr.timed) parts.push(T('vx.capTimed'));
          if (cr.moved) parts.push(T('vx.capMoved', { n: cr.moved }));
          if (cr.enlarged || cr.contrast_fixed) parts.push(T('vx.capFixed'));
          prev.appendChild(h('div', { cls: 'vx-sub', style: 'margin-top:6px', text: parts.join(' · ') }));
        }
      }
    } else if (S.meta.status === 'storyboard') {
      prev.appendChild(h('div', { cls: 'vx-note vx-ai vx-sb-note', role: 'note', text: T('vx.sb.note') }));
    } else {
      prev.appendChild(h('div', { cls: 'vx-empty', text: T('vx.noPreview') }));
    }
    var res = S.render && S.render.result;
    if (res && (res.degraded_scenes || []).length) prev.appendChild(h('div', { cls: 'vx-note', text: T('vx.degraded', { n: res.degraded_scenes.length }) }));
    if (res && res.voiceover === 'skipped') prev.appendChild(h('div', { cls: 'vx-note', text: T('vx.vskip') }));
    // a presenter spot is a deep fake: say so next to the preview (EU AI Act Art. 50(4))
    if (S.meta.mode === 'presenter' || (res && res.provenance && res.provenance.deep_fake)) {
      prev.appendChild(h('div', { cls: 'vx-note vx-ai', role: 'note', text: T('vx.pr.ai') }));
    }
    if (S.render && S.render.status === 'failed' && S.render.error) prev.appendChild(h('div', { cls: 'vx-note', text: T('vx.st.failed') + ': ' + failText(S.render.error_code, S.render.error) }));
    S.ui.progress = h('div', {}); prev.appendChild(S.ui.progress);
    left.appendChild(prev);

    // storyboard review: every beat's words on one page, before the first render
    if (S.meta.status === 'storyboard') {
      S.ui.sb = h('div', {});
      left.appendChild(h('div', { cls: 'vx-card' }, [h('h2', { text: T('vx.sb.title') }), h('div', { cls: 'vx-sub', text: T('vx.sb.hint') }), S.ui.sb]));
      drawStoryboard();
    }

    // timeline
    var tl = h('div', { cls: 'vx-card' }, [h('h2', { text: T('vx.timeline') }), h('div', { cls: 'vx-sub', text: T('vx.drag') })]);
    S.ui.strip = h('div', { cls: 'vx-strip', role: 'list' }); tl.appendChild(S.ui.strip);
    S.ui.panel = h('div', {}); tl.appendChild(S.ui.panel);
    left.appendChild(tl);
    drawStrip(); drawPanel();

    // captions
    S.ui.caps = h('div', {});
    left.appendChild(h('div', { cls: 'vx-card' }, [h('h2', { text: T('vx.captions') }), captionStyle(), S.ui.caps]));
    drawCaptions();

    // right column: sound & format, end card
    right.appendChild(settingsCard());
    right.appendChild(endCardCard());

    // footer: the last item of the right column (sticky at the bottom of the window while
    // that column scrolls), so it never covers the timeline or the scene being edited
    S.ui.cost = h('span', { cls: 'vx-sub grow' });
    var save = h('button', { cls: 'btn ghost', type: 'button', text: T('vx.save'), onclick: function () { saveDoc(false); } });
    var rnd = h('button', { cls: 'btn pri', type: 'button', text: T(S.meta.status === 'storyboard' ? 'vx.render' : 'vx.saveRender'),
      onclick: function () { saveDoc(true); } });
    right.appendChild(h('div', { cls: 'vx-foot' }, [S.ui.cost, h('div', { cls: 'vx-foot-b' }, [save, rnd])]));
    footer();
  }

  // an edit typed in the storyboard card: the strip and the scene panel follow, the card
  // itself is left alone so the field keeps its focus
  function sbEdit(redrawStrip) {
    S.sbTyping = true;
    try { changed(redrawStrip); drawPanel(); } finally { S.sbTyping = false; }
  }
  function drawStoryboard() {
    var host = S.ui.sb; if (!host) return; clear(host);
    var scenes = S.doc.scenes || [];
    scenes.forEach(function (sc, i) {
      var row = h('div', { cls: 'vx-sb' + (i === S.sel ? ' on' : ''), role: 'group', 'aria-label': T('vx.scene') + ' ' + (i + 1) });
      var sw = h('div', { cls: 'sw' }); sw.style.background = hex(sc.color);
      row.appendChild(h('div', { cls: 'vx-sb-n' }, [sw, h('b', { text: 'S' + (i + 1) }),
        h('span', { cls: 'vx-sub', text: round2(num(sc.duration, 3)) + ' s' })]));
      var text = h('input', { cls: 'inp', value: sc.text || '', maxlength: 300, 'aria-label': T('vx.text'), placeholder: T('vx.text') });
      text.addEventListener('input', function () { sc.text = text.value; S.sel = i; sbEdit(true); });
      var vo = h('textarea', { cls: 'inp', maxlength: 600, 'aria-label': T('vx.vo'), placeholder: T('vx.vo') }); vo.value = sc.voiceover || '';
      vo.addEventListener('input', function () { sc.voiceover = vo.value; S.sel = i; sbEdit(true); });
      var fields = h('div', { cls: 'vx-sb-f' }, [text, vo]);
      if ((sc.source || 'generated') === 'generated' && S.doc.quality !== 'motion') {
        var prompt = h('textarea', { cls: 'inp', maxlength: 4000, 'aria-label': T('vx.prompt'), placeholder: T('vx.prompt') }); prompt.value = sc.prompt || '';
        prompt.addEventListener('input', function () { sc.prompt = prompt.value; S.sel = i; sbEdit(false); });
        fields.appendChild(prompt);
      }
      row.appendChild(fields);
      host.appendChild(row);
    });
    var ec = S.doc.end_card;
    if (ec) host.appendChild(h('div', { cls: 'vx-sb end' }, [h('div', { cls: 'vx-sb-n' }, [h('b', { text: T('vx.endCard') }),
      h('span', { cls: 'vx-sub', text: round2(num(ec.duration, 2)) + ' s' })]),
      h('div', { cls: 'vx-sb-f' }, [h('div', { text: ec.headline || '' }), h('div', { cls: 'vx-sub', text: ec.cta || '' })])]));
  }

  function drawStrip() {
    var strip = S.ui.strip; if (!strip) return; clear(strip);
    if (S.ui.sb && !S.sbTyping) drawStoryboard();   // not while the user types in it
    var scenes = S.doc.scenes || [];
    var total = scenes.reduce(function (a, s) { return a + num(s.duration, 3); }, 0) || 1;
    scenes.forEach(function (sc, i) {
      var tile = h('div', { cls: 'vx-scene' + (i === S.sel ? ' on' : ''), draggable: 'true', tabindex: '0',
        role: 'listitem', 'aria-label': T('vx.scene') + ' ' + (i + 1) });
      tile.style.width = Math.max(96, Math.round(560 * num(sc.duration, 3) / total)) + 'px';
      var sw = h('div', { cls: 'sw' }); sw.style.background = hex(sc.color); tile.appendChild(sw);
      tile.appendChild(h('div', { cls: 'n', text: 'S' + (i + 1) + ' · ' + round2(num(sc.duration, 3)) + ' s' }));
      tile.appendChild(h('div', { cls: 'tx', text: sc.text || sc.voiceover || '—' }));
      var gen = (sc.source || 'generated') === 'generated' && S.doc.quality !== 'motion';
      if (gen) tile.appendChild(h('span', { cls: 'vx-tag ' + (sc.clip_id && !sc.regenerate ? 'ok' : 'run'),
        text: sc.clip_id && !sc.regenerate ? T('vx.clip') : T('vx.newShot') }));
      tile.addEventListener('click', function () { S.sel = i; drawStrip(); drawPanel(); });
      tile.addEventListener('keydown', function (ev) {          // keyboard: Enter selects, Alt+arrows move
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); S.sel = i; drawStrip(); drawPanel(); }
        else if (ev.altKey && ev.key === 'ArrowLeft' && i > 0) { ev.preventDefault(); move(i, i - 1); }
        else if (ev.altKey && ev.key === 'ArrowRight' && i < scenes.length - 1) { ev.preventDefault(); move(i, i + 1); }
      });
      tile.addEventListener('dragstart', function (ev) { ev.dataTransfer.setData('text/plain', String(i)); ev.dataTransfer.effectAllowed = 'move'; tile.classList.add('drag'); });
      tile.addEventListener('dragend', function () { tile.classList.remove('drag'); });
      tile.addEventListener('dragover', function (ev) { ev.preventDefault(); tile.classList.add('over'); });
      tile.addEventListener('dragleave', function () { tile.classList.remove('over'); });
      tile.addEventListener('drop', function (ev) {
        ev.preventDefault(); tile.classList.remove('over');
        var from = parseInt(ev.dataTransfer.getData('text/plain'), 10);
        if (isFinite(from) && from !== i) move(from, i);
      });
      strip.appendChild(tile);
    });
    var ec = S.doc.end_card;
    if (ec) strip.appendChild(h('div', { cls: 'vx-scene end' }, [h('div', { cls: 'n', text: T('vx.endCard') + ' · ' + round2(num(ec.duration, 2)) + ' s' }),
      h('div', { cls: 'tx', text: ec.cta || ec.headline || '' })]));
    if (scenes.length < 60) strip.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: '+ ' + T('vx.add'), onclick: addScene }));
  }

  function move(from, to) {
    var sc = S.doc.scenes;
    var x = sc.splice(from, 1)[0];
    sc.splice(to, 0, x);
    S.sel = to; changed(true); drawPanel();
  }
  function addScene() {
    var sc = S.doc.scenes = S.doc.scenes || [];
    var last = sc[sc.length - 1] || {};
    sc.push({ duration: 3, text: '', voiceover: '', prompt: last.prompt || '', source: S.doc.quality === 'motion' ? 'color' : 'generated',
      color: hex(last.color), transition: 'fade', trim_start: 0 });
    S.sel = sc.length - 1; changed(true); drawPanel();
  }

  function drawPanel() {
    var p = S.ui.panel; if (!p) return; clear(p);
    var sc = (S.doc.scenes || [])[S.sel]; if (!sc) return;
    var i = S.sel;
    function bind(el, field, cast, redraw) {
      el.addEventListener(el.tagName === 'SELECT' || el.type === 'checkbox' || el.type === 'color' ? 'change' : 'input', function () {
        sc[field] = el.type === 'checkbox' ? el.checked : (cast ? cast(el.value) : el.value);
        changed(redraw);
      });
      return el;
    }
    var text = bind(h('input', { cls: 'inp', value: sc.text || '', maxlength: 300 }), 'text', null, true);
    var vo = bind(h('textarea', { cls: 'inp', maxlength: 600 }), 'voiceover', null, true); vo.value = sc.voiceover || '';
    var prompt = bind(h('textarea', { cls: 'inp', maxlength: 4000 }), 'prompt', null, true); prompt.value = sc.prompt || '';
    var srcOpts = ['generated', 'image', 'color'].map(function (s) { return { id: s, label: T('vx.src.' + s) }; });
    var src = select(srcOpts, sc.source || 'generated', function () { sc.source = src.value; changed(true); drawPanel(); });
    var col = bind(h('input', { cls: 'inp', type: 'color', value: hex(sc.color) }), 'color', null, true);
    var tr = bind(select(['cut', 'fade', 'slide', 'zoom'].map(function (x) { return { id: x, label: x }; }), sc.transition || 'cut'), 'transition');

    // trim handles: length + start offset into the source clip (range + exact number)
    var clipLen = num(sc.clip_duration, 0);
    function pair(field, min, max, step) {
      var n = h('input', { cls: 'inp', type: 'number', min: min, max: max, step: step, value: round2(num(sc[field], min)) });
      var r = h('input', { type: 'range', min: min, max: max, step: step, value: num(sc[field], min) });
      function set(v) {
        v = Math.max(min, Math.min(max, num(v, min)));
        sc[field] = round2(v); n.value = sc[field]; r.value = sc[field]; changed(true);
      }
      n.addEventListener('change', function () { set(n.value); });
      r.addEventListener('input', function () { set(r.value); });
      return h('div', {}, [r, n]);
    }
    var maxDur = clipLen ? Math.max(1, clipLen) : 15;
    var trims = h('div', { cls: 'vx-trim' }, [lbl('vx.dur', pair('duration', 0.5, maxDur, 0.1))]);
    if (clipLen > 1 && (sc.source || 'generated') === 'generated') trims.appendChild(lbl('vx.trim', pair('trim_start', 0, Math.max(0, clipLen - 0.5), 0.1)));

    var kids = [h('h2', { text: T('vx.scene') + ' ' + (i + 1) }), lbl('vx.text', text), lbl('vx.vo', vo),
      h('div', { cls: 'vx-grid' }, [lbl('vx.source', src), lbl('vx.color', col), lbl('vx.transition', tr)])];
    if ((sc.source || 'generated') === 'generated' && S.doc.quality !== 'motion') kids.push(lbl('vx.prompt', prompt));
    kids.push(trims);
    if (sc.clip_id) {
      kids.push(h('label', { cls: 'vx-chk' }, [bind(h('input', { type: 'checkbox', checked: !!sc.regenerate }), 'regenerate', null, true), T('vx.regen')]));
    }
    kids.push(h('div', { cls: 'vx-row', style: 'margin-top:10px' }, [
      h('button', { cls: 'btn ghost sm', type: 'button', text: '← ' + T('vx.left'), disabled: i === 0, onclick: function () { move(i, i - 1); } }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('vx.right') + ' →', disabled: i >= S.doc.scenes.length - 1, onclick: function () { move(i, i + 1); } }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('vx.del'), disabled: S.doc.scenes.length <= 1,
        onclick: function () { S.doc.scenes.splice(i, 1); S.sel = Math.max(0, i - 1); changed(true); drawPanel(); } })]));
    kids.forEach(function (k) { p.appendChild(k); });
  }

  var CAP_STYLES = ['box', 'highlight', 'oneword', 'slam', 'topline'];
  function captionStyle() {
    var cs = S.doc.caption_style = S.doc.caption_style || { enabled: true, position: 'bottom' };
    if (CAP_STYLES.indexOf(cs.style) < 0) cs.style = 'highlight';
    var on = h('input', { type: 'checkbox', checked: cs.enabled !== false });
    on.addEventListener('change', function () { cs.enabled = on.checked; changed(false); });
    var pos = select(['top', 'center', 'bottom'].map(function (x) { return { id: x, label: T('vx.pos.' + x) }; }), cs.position || 'bottom',
      function () { cs.position = pos.value; changed(false); });
    var posWrap = h('div', { style: 'min-width:140px' }, [lbl('vx.capPos', pos)]);
    var acc = h('input', { cls: 'inp', type: 'color', value: /^#[0-9a-fA-F]{6}$/.test(cs.accent || '') ? cs.accent : '#ffd60a',
      'aria-label': T('vx.capAccent') });
    acc.addEventListener('input', function () { cs.accent = acc.value; changed(false); });
    var accWrap = h('div', { style: 'min-width:120px' }, [lbl('vx.capAccent', acc)]);
    var chips = h('div', { cls: 'vx-row', role: 'group', 'aria-label': T('vx.capStyle') });
    var desc = h('div', { cls: 'vx-sub', style: 'margin-top:6px' });
    function paint() {
      chips.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-id') === cs.style ? 'true' : 'false'); });
      desc.textContent = T('vx.cs.' + cs.style + '.d');
      // slam is always centred and topline always at the top; the accent only lights a word in two styles
      posWrap.hidden = cs.style === 'slam' || cs.style === 'topline';
      accWrap.hidden = cs.style !== 'highlight' && cs.style !== 'topline';
    }
    CAP_STYLES.forEach(function (id) {
      chips.appendChild(h('button', { type: 'button', cls: 'chip', 'data-id': id, text: T('vx.cs.' + id),
        onclick: function () { cs.style = id; changed(false); paint(); } }));
    });
    paint();
    return h('div', {}, [
      h('div', { cls: 'vx-row' }, [h('label', { cls: 'vx-chk' }, [on, T('vx.capOn')]), posWrap, accWrap]),
      lbl('vx.capStyle', chips), desc,
      h('div', { cls: 'vx-sub', style: 'margin:4px 0 12px', text: T('vx.capGate') })]);
  }

  function drawCaptions() {
    var host = S.ui.caps; if (!host) return; clear(host);
    var caps = S.doc.captions = S.doc.captions || [];
    caps.forEach(function (c, i) {
      var st = h('input', { cls: 'inp', type: 'number', min: 0, step: 0.1, value: c.start, 'aria-label': 'start' });
      var en = h('input', { cls: 'inp', type: 'number', min: 0, step: 0.1, value: c.end, 'aria-label': 'end' });
      var tx = h('input', { cls: 'inp', value: c.text || '', maxlength: 300 });
      st.addEventListener('change', function () { c.start = round2(Math.max(0, num(st.value, 0))); changed(false); });
      en.addEventListener('change', function () { c.end = round2(Math.max(c.start + 0.1, num(en.value, c.start + 1))); en.value = c.end; changed(false); });
      tx.addEventListener('input', function () { c.text = tx.value; changed(false); });
      host.appendChild(h('div', { cls: 'vx-cap' }, [st, en, tx,
        h('button', { cls: 'vx-x', type: 'button', text: '×', 'aria-label': 'remove', onclick: function () { caps.splice(i, 1); changed(false); drawCaptions(); } })]));
    });
    host.appendChild(h('div', { cls: 'vx-row' }, [
      h('button', { cls: 'btn ghost sm', type: 'button', text: '+ ' + T('vx.capAdd'), onclick: function () {
        var s = caps.length ? num(caps[caps.length - 1].end, 0) : 0;
        caps.push({ start: round2(s), end: round2(s + 2), text: '' }); changed(false); drawCaptions();
      } }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('vx.capVo'), onclick: function () {
        var t = 0, out = [];
        (S.doc.scenes || []).forEach(function (sc) {
          var d = num(sc.duration, 3);
          if (sc.voiceover) out.push({ start: round2(t + 0.15), end: round2(t + d - 0.1), text: sc.voiceover.slice(0, 300) });
          t += d;
        });
        S.doc.captions = out; changed(false); drawCaptions();
      } })]));
  }

  function settingsCard() {
    var doc = S.doc, cat = S.cat || {};
    var au = doc.audio = doc.audio || {};
    var q = select(qualityOpts(cat), doc.quality, function () { doc.quality = q.value; changed(true); drawPanel(); });
    var eng = select(engineOpts(cat, doc.quality), doc.engine || '', function () { doc.engine = eng.value; changed(false); });
    var mus = select(cat.music || [{ id: '', label: '—' }], au.music_track || '', function () { au.music_track = mus.value; changed(false); });
    var vol = h('input', { type: 'range', min: 0, max: 1, step: 0.05, value: au.music_volume == null ? 0.22 : au.music_volume });
    vol.addEventListener('input', function () { au.music_volume = num(vol.value, 0.22); changed(false); });
    var voice = select(cat.voices || [{ id: '', label: '—' }], au.voice || '', function () { au.voice = voice.value; changed(false); });
    var outs = h('div', {});
    doc.outputs = doc.outputs && doc.outputs.length ? doc.outputs : [doc.aspect];
    ['9:16', '1:1', '4:5', '16:9'].forEach(function (a) {
      var c = h('input', { type: 'checkbox', checked: doc.outputs.indexOf(a) >= 0 });
      c.addEventListener('change', function () {
        var o = doc.outputs.filter(function (x) { return x !== a; });
        if (c.checked) o.push(a);
        if (!o.length) { o = [a]; c.checked = true; }
        doc.outputs = o.slice(0, 4); changed(false);
      });
      outs.appendChild(h('label', { cls: 'vx-chk' }, [c, a]));
    });
    var note = h('div', { cls: 'vx-note', text: doc.quality === 'motion' ? T('vx.motion') : '' });
    return h('div', { cls: 'vx-card' }, [h('h2', { text: T('vx.sound') }), lbl('vx.quality', q), note,
      lbl('vx.engine', eng), lbl('vx.music', mus), lbl('vx.volume', vol), lbl('vx.voice', voice), lbl('vx.outputs', outs)]);
  }

  function endCardCard() {
    var ec = S.doc.end_card = S.doc.end_card || { headline: '', cta: '', duration: 2 };
    function f(key, field, attrs) {
      var el = h('input', Object.assign({ cls: 'inp', value: ec[field] == null ? '' : ec[field] }, attrs || {}));
      el.addEventListener(attrs && attrs.type === 'number' ? 'change' : 'input', function () {
        ec[field] = attrs && attrs.type === 'number' ? Math.max(0, Math.min(10, num(el.value, 2))) : (el.value || (field === 'url' ? null : ''));
        changed(true);
      });
      return lbl(key, el);
    }
    return h('div', { cls: 'vx-card' }, [h('h2', { text: T('vx.endCard') }),
      f('vx.headline', 'headline', { maxlength: 200 }), f('vx.cta', 'cta', { maxlength: 80 }),
      f('vx.url', 'url', { type: 'url', maxlength: 2000, placeholder: 'https://' }),
      f('vx.dur', 'duration', { type: 'number', min: 0, max: 10, step: 0.5 })]);
  }

  async function saveDoc(thenRender) {
    var doc = S.doc;
    try {
      if (S.dirty) {
        var r = await AP.api('/videos/' + encodeURIComponent(doc.id) + '?expected_version=' + encodeURIComponent(doc.version),
          { method: 'PUT', body: doc, quiet: true });
        S.doc = r.doc; S.est = r.estimate; S.dirty = false;
        AP.toast(T('vx.saved'));
      }
      if (thenRender) {
        var j = await AP.api('/videos/' + encodeURIComponent(S.doc.id) + '/render', { method: 'POST', quiet: true });
        S.meta.status = 'rendering'; S.meta.jobId = j.job_id;
        drawEditor(); watch(j.job_id);
      } else {
        drawEditor();
      }
    } catch (e) {
      if (e.status === 409 && e.data && e.data.detail && e.data.detail.current_version != null) {
        AP.toast(T('vx.conflict'), true); await openDoc(doc.id);
      } else {
        AP.toast(e, true);
      }
    }
  }

  function render(el) {
    S.root = el;
    catalog().catch(function () {}).then(function () {
      if (S.mode === 'edit' && S.doc) openDoc(S.doc.id); else drawList();
    });
  }

  AP.registerView({ id: 'video', label: 'vx.nav', icon: 'video', order: 30, render: render });

  // ---- "Animate" on every creative card: a 6 s image-to-video clip of its picture ----
  function openVideoView(docId) {
    S.mode = 'edit'; S.doc = { id: docId }; S.cat = null;
    var nav = document.querySelector('.nav a[data-view="ext-video"]'); if (nav) nav.click();
  }
  async function animateCreative(v, ctx) {
    var x = ((v || {}).ad_copy || {}).extra || {};
    var imageId = String(x.image_id || '');
    if (!/^[A-Za-z0-9_-]{8,128}$/.test(imageId)) { AP.toast(T('vx.animate.noImage'), true); return; }
    var brand = (ctx && ctx.brand && ctx.brand.slug) || v.brand || '';
    var quality = 'standard';
    try {
      var cat = await catalog();
      var ok = (cat.qualities || []).filter(function (q) { return q.available && q.id !== 'motion'; }).map(function (q) { return q.id; });
      if (ok.length && ok.indexOf(quality) < 0) quality = ok[0];
    } catch (e) { /* the server decides */ }
    var plat = String(v.platform || '');
    var copy = (v || {}).ad_copy || {};
    var bg = String(x.background_id || '');
    var link = String(x.link || '');
    var body = { brand: brand, image_id: imageId, duration: 6, quality: quality,
      aspect: plat === 'linkedin' || plat === 'google' ? '1:1' : '9:16',
      headline: String(copy.headline || '').slice(0, 120) || null,
      background_id: /^[A-Za-z0-9_-]{8,128}$/.test(bg) ? bg : null,
      cta: String(copy.cta || '').slice(0, 80) || null,
      url: /^https:\/\//.test(link) ? link.slice(0, 2000) : null };
    try {
      var r = await AP.api('/videos/animate', { method: 'POST', body: body });
      AP.toast(T('vx.animate.started'));
      openVideoView(r.video_doc_id);
    } catch (e) { /* toasted */ }
  }
  if (typeof AP.registerCardAction === 'function') {
    AP.registerCardAction({ id: 'animate', label: 'vx.animate', order: 30, onClick: animateCreative });
  }

  // ---- the studio's "Video spot" modal: progress + open in editor ----
  function hookModal() {
    var out = document.getElementById('vidOut');
    if (!out || out.__vx) return;
    out.__vx = true;
    new MutationObserver(async function () {
      if (out.querySelector('[data-vx]') || !out.querySelector('h3')) return;
      var slot = h('div', { cls: 'vx-modal-note', 'data-vx': '1' });
      out.insertBefore(slot, out.firstChild);
      var list;
      try { list = await AP.api('/videos?limit=5', { quiet: true }); } catch (e) { return; }
      var v = (list.videos || []).filter(function (x) { return x.status === 'rendering'; })[0];
      if (!v) { slot.remove(); return; }
      var box = progressBox();
      var open = h('button', { cls: 'btn ghost sm', type: 'button', text: T('vx.open'), onclick: function () {
        var m = document.getElementById('videoModal'); if (m) m.classList.remove('open');
        S.mode = 'edit'; S.doc = { id: v.docId };
        var nav = document.querySelector('.nav a[data-view="ext-video"]'); if (nav) nav.click();
      } });
      slot.appendChild(h('div', { cls: 'vx-row' }, [h('b', { text: v.title || T('vx.title') }), statusTag('rendering'), open]));
      slot.appendChild(box.el);
      if (v.jobId) pollJob(v.jobId, box, function (j) {
        var r = j.result || {};
        var src = AP.safeUrl(r.video_url);
        if (j.status === 'succeeded' && src) {
          var vid = h('video', { controls: true, playsinline: true, preload: 'metadata' });
          vid.src = src; vid.style.width = '100%'; vid.style.maxHeight = '440px'; vid.style.borderRadius = '12px'; vid.style.background = '#000';
          var pu = AP.safeUrl(r.poster_url, 'img'); if (pu) vid.poster = pu;
          box.el.replaceWith(vid);
        }
      });
    }).observe(out, { childList: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', hookModal); else hookModal();
})(window.AdPilot);
