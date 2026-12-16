"""Every sentence the assistant can say, written by hand in English, French, Tunisian Arabic (script)
and Tunisian Arabizi. Nothing is generated or transliterated at runtime — safety messages in particular
are fixed, reviewed text."""
from __future__ import annotations

from app.core.i18n import norm_lang

T: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------------ safety
    "emergency": {
        "en": "🚨 Call SAMU 190 now.\nThis chat cannot handle emergencies. If someone may be in danger, call 190 immediately or go to the nearest emergency department. Do not wait for a reply here.\n(The clinic team has also been notified.)",
        "fr": "🚨 Appelez le SAMU au 190 maintenant.\nCe chat ne peut pas gérer les urgences. Si une vie peut être en danger, appelez le 190 immédiatement ou allez aux urgences les plus proches. N'attendez pas de réponse ici.\n(L'équipe du centre a aussi été prévenue.)",
        "ar": "🚨 عيّط للسامو على 190 توّا.\nالشات هذا ما ينجمش يتعامل مع الحالات المستعجلة. إذا فما خطر على حياة حد، عيّط على 190 فيسع ولا امشي لأقرب استعجالي. ما تستناش جواب هوني.\n(فريق المركز زادة تعلم.)",
        "arabizi": "🚨 3ayet lel SAMU 3al 190 tawa.\nel chat hedha ma ynajemch yetsarref fel 7alet el mosta3jla. Ken famma 5atar 3la 7yet 7ad, 3ayet 3al 190 fissa7 wala emchi l a9rab urgences. Ma tostannech jweb houni.\n(Fari9 el centre zeda t3lem.)",
    },
    "medical_escalated": {
        "en": "I'm not allowed to give medical advice, so I've passed your question to our medical team. You'll get a reply in your Messages, usually within one working day. If it gets worse or feels urgent, call SAMU 190.",
        "fr": "Je n'ai pas le droit de donner d'avis médical : j'ai transmis votre question à notre équipe médicale. Vous recevrez une réponse dans vos Messages, en général sous un jour ouvré. Si ça s'aggrave ou si c'est urgent, appelez le SAMU au 190.",
        "ar": "ما نجمش نعطي نصايح طبية، أما بعثت سؤالك للفريق الطبي متاعنا. باش يجيك الجواب في «الرسائل» عادة في ظرف نهار خدمة. إذا الحالة تخيب ولا تحس روحك مستعجل، عيّط للسامو على 190.",
        "arabizi": "ma najemch na3ti nasa2e7 tebbiya, ama ba3atht so2alek lel fari9 el tebbi mte3na. Bech yjik el jweb fel «Messages» 3adatan fi dharf nhar 5edma. Ken el 7ala t5ib wala t7es rou7ek mosta3jel, 3ayet lel SAMU 3al 190.",
    },
    "offer_booking_after_medical": {
        "en": "Would you like me to book a consultation with a doctor?",
        "fr": "Voulez-vous que je vous réserve une consultation avec un médecin ?",
        "ar": "تحب نحجزلك موعد مع طبيب؟",
        "arabizi": "t7eb n7jezlek rdv m3a tbib?",
    },
    # ------------------------------------------------------------------ general
    "greet": {
        "en": "Hello! I'm the virtual secretary of Centre Médical Les Oliviers. I can answer your questions (hours, address, doctors, prices, documents) and book, move or cancel appointments. How can I help?",
        "fr": "Bonjour ! Je suis la secrétaire virtuelle du Centre Médical Les Oliviers. Je peux répondre à vos questions (horaires, adresse, médecins, tarifs, documents) et prendre, déplacer ou annuler un rendez-vous. Comment puis-je vous aider ?",
        "ar": "عسلامة! أنا السكريتيرة الافتراضية متاع المركز الطبي الزياتين. نجم نجاوبك على الأسئلة (الأوقات، العنوان، الأطباء، الأسوام، الوثائق) ونحجز، نبدّل ولا نبطّل موعد. كيفاش نجم نعاونك؟",
        "arabizi": "Aslema! Ena el secrétaire virtuelle mta3 Centre Médical Les Oliviers. Najem njewbek 3al as2ila (el aw9at, l'adresse, el tboba, el as3ar, el watha2e9) w n7jez, nbadel wala nbatel rdv. Kifech najem n3awnek?",
    },
    "anything_else": {
        "en": "Anything else I can help you with?",
        "fr": "Puis-je vous aider pour autre chose ?",
        "ar": "تحب حاجة أخرى؟",
        "arabizi": "t7eb 7aja o5ra?",
    },
    "goodbye": {
        "en": "You're welcome! Take care, and see you at the clinic.",
        "fr": "Avec plaisir ! Prenez soin de vous, à bientôt au centre.",
        "ar": "بكل فرحة! ربي يعطيك الصحة، نتلاقاو في المركز.",
        "arabizi": "Bkol far7a! Rabbi ya3tik sa7a, netla9aw fel centre.",
    },
    "clarify": {
        "en": "Sorry, I didn't quite understand. You can ask me about opening hours, address, doctors, prices or documents, or say for example: \"appointment with a GP tomorrow morning\" or \"cancel my appointment\".",
        "fr": "Désolée, je n'ai pas bien compris. Vous pouvez me demander les horaires, l'adresse, les médecins, les tarifs ou les documents, ou écrire par exemple : « rendez-vous avec un généraliste demain matin » ou « annuler mon rendez-vous ».",
        "ar": "سامحني، ما فهمتش مليح. تنجم تسألني على الأوقات، العنوان، الأطباء، الأسوام ولا الوثائق، ولا تكتب مثلا: «نحب موعد مع طبيب عام غدوة الصباح» ولا «نحب نبطّل الموعد».",
        "arabizi": "Sam7ni, ma fhemtech mli7. Tnajem tes2elni 3al aw9at, l'adresse, el tboba, el as3ar wala el watha2e9, wala tekteb mathalan: \"n7eb rdv m3a tbib 3am ghodwa sbe7\" wala \"n7eb nbatel rdv\".",
    },
    "offer_human": {
        "en": "I'm having trouble understanding. Would you like me to pass your request to our reception team? (yes / no)",
        "fr": "J'ai du mal à comprendre. Voulez-vous que je transmette votre demande à l'accueil ? (oui / non)",
        "ar": "ما فهمتكش مليح. تحب نبعث طلبك للاستقبال؟ (إيه / لا)",
        "arabizi": "ma fhemtekch mli7. T7eb nab3ath talbek lel accueil? (ey / le)",
    },
    "out_of_scope": {
        "en": "I can only help with the clinic: information, and booking, moving or cancelling appointments.",
        "fr": "Je ne peux vous aider que pour le centre médical : informations, prise, modification ou annulation de rendez-vous.",
        "ar": "نجم نعاونك كان في حاجات المركز: المعلومات، وحجز ولا تبديل ولا تبطيل المواعيد.",
        "arabizi": "Najem n3awnek ken fi 7ajet el centre: el ma3loumet, w 7jez wala tabdil wala tabtil el rdv.",
    },
    "more_times": {
        "en": "Sure, here are other free times:\n{options}\nReply with the number, or tell me a day or time that suits you.",
        "fr": "Bien sûr, voici d'autres créneaux libres :\n{options}\nRépondez par le numéro, ou dites-moi le jour ou l'heure qui vous convient.",
        "ar": "باهي، هاذم أوقات أخرى فارغين:\n{options}\nجاوبني بالرقم، ولا قلي النهار ولا الوقت اللي يناسبك.",
        "arabizi": "Behi, hedhom aw9at o5rin far8in:\n{options}\nJewebni bel numéro, wala 9olli el nhar wala el wa9t eli ynasbek.",
    },
    "no_more_times": {
        "en": "There are no other free times for that request. Which day or time would suit you? You can also ask for another doctor.",
        "fr": "Il n'y a pas d'autre créneau libre pour cette demande. Quel jour ou quelle heure vous conviendrait ? Vous pouvez aussi demander un autre médecin.",
        "ar": "ما فماش أوقات أخرى فارغين للطلب هذا. أنهو نهار ولا وقت يناسبك؟ تنجم زادة تطلب طبيب آخر.",
        "arabizi": "Ma famech aw9at o5rin far8in lel talab hedha. Anehou nhar wala wa9t ynasbek? Tnajem zeda tetlob tbib ekher.",
    },
    "hello_again": {
        "en": "Hello! We were choosing your appointment.",
        "fr": "Bonjour ! Nous étions en train de choisir votre rendez-vous.",
        "ar": "عسلامة! كنا قاعدين نختارو الموعد متاعك.",
        "arabizi": "Aslema! Konna 9a3din nekhtarou el rdv mte3ek.",
    },
    "which_one": {
        "en": "Gladly! Which of these times would you like?",
        "fr": "Avec plaisir ! Lequel de ces créneaux voulez-vous ?",
        "ar": "بكل فرحة! أنهو وقت فيهم تحب؟",
        "arabizi": "B kol far7a! Anehou wa9t fihom t7eb?",
    },
    "which_time_suits": {
        "en": "No problem. Which day or time would suit you better?",
        "fr": "Pas de souci. Quel jour ou quelle heure vous conviendrait mieux ?",
        "ar": "ما فماش مشكل. أنهو نهار ولا وقت يناسبك خير؟",
        "arabizi": "Ma famma mochkla. Anehou nhar wala wa9t ynasbek 5ir?",
    },
    "medical_invite": {
        "en": "Of course. Please write your question here: I'll send it to our doctors, and you'll get their answer in your Messages, usually within one working day. If it's urgent, call SAMU 190.",
        "fr": "Bien sûr. Écrivez votre question ici : je la transmets à nos médecins, et vous recevrez leur réponse dans vos Messages, en général sous un jour ouvré. Si c'est urgent, appelez le SAMU au 190.",
        "ar": "أكيد. اكتب سؤالك هنا: نبعثو للأطباء متاعنا، وتوصلك الإجابة في الرسائل، عادة في نهار خدمة. كان الحالة مستعجلة، اطلب السامو 190.",
        "arabizi": "Akid. Ekteb so2lek houni: nab3athou lel atebba mte3na, w twaslek el ijeba fel Messages, 3adatan f nhar 5edma. Ken el 7ala mesta3jla, otlob el SAMU 190.",
    },
    "go_ahead": {
        "en": "Of course, go ahead. What would you like to know?",
        "fr": "Bien sûr, je vous écoute. Que voulez-vous savoir ?",
        "ar": "أكيد، تفضل. شنوة تحب تعرف؟",
        "arabizi": "Akid, tfadhel. Chnowa t7eb ta3ref?",
    },
    "about_me": {
        "en": "Yes, I understand you. I'm the virtual secretary of Centre Médical Les Oliviers, and I speak English, "
              "French and Tunisian Arabic (in Arabic letters or in Arabizi). I can answer questions about the clinic "
              "and book, move or cancel your appointments. I can't give medical advice: those questions go to our "
              "doctors.",
        "fr": "Oui, je vous comprends. Je suis la secrétaire virtuelle du Centre Médical Les Oliviers, et je parle "
              "français, anglais et arabe tunisien (en lettres arabes ou en arabizi). Je réponds aux questions sur le "
              "centre et je peux prendre, déplacer ou annuler vos rendez-vous. Je ne donne pas d'avis médical : ces "
              "questions sont transmises à nos médecins.",
        "ar": "إيه، نفهمك. أنا السكرتيرة الافتراضية متاع مركز الزيتون الطبي، ونحكي بالتونسي (بالحروف العربية ولا "
              "بالأرابيزي) وبالفرنسي وبالإنجليزي. نجاوب على أسئلتك على المركز ونجم نحجزلك، نبدلك ولا نبطللك موعد. "
              "ما نجمش نعطي نصائح طبية: الأسئلة هاذي نبعثها للأطباء.",
        "arabizi": "Ey, nefhmek. Ana el secrétaire virtuelle mta3 Centre Médical Les Oliviers, w na7ki tounsi "
                   "(bel 7rouf el 3arbi wala bel arabizi), français w anglais. Njaweb 3la as2eltek 3al centre w najem "
                   "n7jezlek, nbadellek wala nbatellek rdv. Ma najemch na3ti nase2e7 tebbiya: el as2la hedhi "
                   "nab3athha lel atebba.",
    },
    "handoff": {
        "en": "I've passed your request to our reception team. They'll reply in your Messages or call you during opening hours.",
        "fr": "J'ai transmis votre demande à l'accueil. On vous répondra dans vos Messages ou par téléphone pendant les heures d'ouverture.",
        "ar": "بعثت طلبك للاستقبال. باش يجاوبوك في «الرسائل» ولا يعيطولك في أوقات الخدمة.",
        "arabizi": "Ba3atht talbek lel accueil. Bech yjewbouk fel «Messages» wala y3aytoulek fi aw9at el 5edma.",
    },
    "not_changed": {
        "en": "OK, nothing has been changed.",
        "fr": "D'accord, rien n'a été modifié.",
        "ar": "باهي، ما تبدّل شي.",
        "arabizi": "Behi, ma tbaddel chay.",
    },
    "yes_or_no": {
        "en": "Please answer yes or no.",
        "fr": "Répondez simplement oui ou non, s'il vous plaît.",
        "ar": "جاوبني بـ «إيه» ولا «لا» من فضلك.",
        "arabizi": "Jewebni b \"ey\" wala \"le\" brabi.",
    },
    "login_required": {
        "en": "To book, move or cancel an appointment, please log in to your patient account first.",
        "fr": "Pour prendre, déplacer ou annuler un rendez-vous, connectez-vous d'abord à votre espace patient.",
        "ar": "باش تحجز ولا تبدّل ولا تبطّل موعد، أدخل لحسابك متاع المريض قبل.",
        "arabizi": "Bech t7jez wala tbadel wala tbatel rdv, od5ol l compte mte3ek 9bal.",
    },
    # ------------------------------------------------------------------ booking
    "ask_specialty": {
        "en": "Sure. What kind of appointment do you need?\n1. General medicine\n2. Paediatrics (children)\n3. Cardiology\n4. Dermatology\n5. Blood test",
        "fr": "Bien sûr. Quel type de rendez-vous souhaitez-vous ?\n1. Médecine générale\n2. Pédiatrie (enfants)\n3. Cardiologie\n4. Dermatologie\n5. Prise de sang",
        "ar": "باهي. شنوة نوع الموعد اللي تحب عليه؟\n1. طب عام\n2. طب الأطفال\n3. أمراض القلب\n4. أمراض الجلد\n5. تحليل دم",
        "arabizi": "Behi. Chnowa naw3 el rdv eli t7eb 3lih?\n1. Tbib 3am\n2. Tbib sghar (pédiatrie)\n3. Tbib 9alb (cardiologie)\n4. Tbib jeld (dermatologie)\n5. Ta7lil dem",
    },
    "ask_patient": {
        "en": "Who is the appointment for?\n{options}",
        "fr": "Pour qui est le rendez-vous ?\n{options}",
        "ar": "الموعد لشكون؟\n{options}",
        "arabizi": "El rdv l chkoun?\n{options}",
    },
    "need_child": {
        "en": "To book for a child, please first add them under \"Family\" in your patient space, then come back here.",
        "fr": "Pour réserver pour un enfant, ajoutez-le d'abord dans « Famille » de votre espace patient, puis revenez ici.",
        "ar": "باش تحجز لصغير، زيدو قبل في «العائلة» في الحساب متاعك، ومن بعد ارجع هوني.",
        "arabizi": "Bech t7jez l sghir, zidou 9bal fi «Famille» fel compte mte3ek, w ba3d arja3 houni.",
    },
    "proposals": {
        "en": "Here are the next available times{qualifier}:\n{options}\nReply with the number (1, 2, 3), or tell me another day or time.",
        "fr": "Voici les prochains créneaux disponibles{qualifier} :\n{options}\nRépondez par le numéro (1, 2, 3), ou proposez-moi un autre jour ou une autre heure.",
        "ar": "هاذم أقرب الأوقات الفارغة{qualifier}:\n{options}\nجاوبني بالنومرو (1، 2، 3)، ولا قلي نهار ولا وقت آخر.",
        "arabizi": "Hedhom a9rab el aw9at el far8in{qualifier}:\n{options}\nJewebni bel numéro (1, 2, 3), wala 9olli nhar wala wa9t ekher.",
    },
    "requested_unavailable": {
        "en": "{when} is not available.",
        "fr": "{when} n'est pas disponible.",
        "ar": "{when} موش متوفر.",
        "arabizi": "{when} mouch disponible.",
    },
    "closed_day": {
        "en": "The clinic is closed on {day}{holiday}.",
        "fr": "Le centre est fermé le {day}{holiday}.",
        "ar": "المركز مسكّر نهار {day}{holiday}.",
        "arabizi": "El centre msaker nhar {day}{holiday}.",
    },
    "no_slots": {
        "en": "Sorry, I couldn't find any free time in the next 60 days for this request. Would you like to try another doctor, or shall I pass your request to reception?",
        "fr": "Désolée, je n'ai trouvé aucun créneau libre dans les 60 prochains jours pour cette demande. Voulez-vous essayer un autre médecin, ou que je transmette votre demande à l'accueil ?",
        "ar": "سامحني، ما لقيت حتى وقت فارغ في الـ60 يوم الجايين. تحب تجرب طبيب آخر، ولا نبعث طلبك للاستقبال؟",
        "arabizi": "Sam7ni, ma l9it 7atta wa9t far8 fel 60 nhar el jeyin. T7eb tjarreb tbib ekher, wala nab3ath talbek lel accueil?",
    },
    "confirm_book": {
        "en": "Please confirm:\n• {service} with {doctor}\n• {when}\n• For: {patient}\n• Fee: {fee} TND\nShall I book it? (yes / no)",
        "fr": "Merci de confirmer :\n• {service} avec {doctor}\n• {when}\n• Pour : {patient}\n• Tarif : {fee} TND\nJe réserve ? (oui / non)",
        "ar": "أكّدلي من فضلك:\n• {service} مع {doctor}\n• {when}\n• لـ: {patient}\n• السوم: {fee} دينار\nنحجز؟ (إيه / لا)",
        "arabizi": "Akkedli brabi:\n• {service} m3a {doctor}\n• {when}\n• l: {patient}\n• Soum: {fee} TND\nN7jez? (ey / le)",
    },
    "booked": {
        "en": "✅ Booked! Reference {ref}\n{service} with {doctor}, {when}.\nPlease arrive 10 minutes early and bring your ID card (CIN) and, if insured, your CNAM / insurance documents.{extra}\nAn SMS confirmation has been sent.",
        "fr": "✅ C'est réservé ! Référence {ref}\n{service} avec {doctor}, {when}.\nMerci d'arriver 10 minutes en avance avec votre carte d'identité (CIN) et, si vous êtes assuré, vos documents CNAM / assurance.{extra}\nUn SMS de confirmation vous a été envoyé.",
        "ar": "✅ تحجز! المرجع {ref}\n{service} مع {doctor}، {when}.\nإيجا 10 دقايق قبل وجيب بطاقة التعريف، وإذا عندك تأمين جيب وثائق الكنام ولا التأمين.{extra}\nبعثنالك SMS فيه التأكيد.",
        "arabizi": "✅ T7jez! Référence {ref}\n{service} m3a {doctor}, {when}.\nIji 10 d9aye9 9bal w jib la carte d'identité, w ken 3andek assurance jib watha2e9 el CNAM wala l assurance.{extra}\nBa3athnalek SMS fih el confirmation.",
    },
    "slot_taken": {
        "en": "Sorry, that time was just taken by someone else.",
        "fr": "Désolée, ce créneau vient d'être pris par quelqu'un d'autre.",
        "ar": "سامحني، الوقت هذا تحجز توّا من عند حد آخر.",
        "arabizi": "Sam7ni, el wa9t hedha t7jez tawa men 3and 7ad ekher.",
    },
    "too_many": {
        "en": "You already have 3 upcoming appointments for this person, which is the maximum online. Please cancel one first, or contact reception.",
        "fr": "Vous avez déjà 3 rendez-vous à venir pour cette personne, le maximum en ligne. Annulez-en un d'abord, ou contactez l'accueil.",
        "ar": "عندك ديجا 3 مواعيد جايين للشخص هذا، وهذا الماكسيموم على الأنترنات. بطّل واحد قبل ولا كلّم الاستقبال.",
        "arabizi": "3andek déjà 3 rdv jeyin lel chakhs hedha, w hedha el maximum en ligne. Batel wa7ed 9bal wala kallem l accueil.",
    },
    "booking_failed": {
        "en": "Sorry, I couldn't complete that ({reason}). Let's try another time.",
        "fr": "Désolée, je n'ai pas pu le faire ({reason}). Essayons un autre créneau.",
        "ar": "سامحني، ما نجمتش نكمّلها ({reason}). نجربو وقت آخر.",
        "arabizi": "Sam7ni, ma najjamtech nkammelha ({reason}). Njarrbou wa9t ekher.",
    },
    # ------------------------------------------------------------------ existing appointments
    "no_appointments": {
        "en": "You have no upcoming appointments.",
        "fr": "Vous n'avez aucun rendez-vous à venir.",
        "ar": "ما عندكش حتى موعد جاي.",
        "arabizi": "Ma 3andekch 7atta rdv jey.",
    },
    "list_appointments": {
        "en": "Your upcoming appointments:\n{items}",
        "fr": "Vos prochains rendez-vous :\n{items}",
        "ar": "المواعيد الجايين متاعك:\n{items}",
        "arabizi": "Les rdv el jeyin mte3ek:\n{items}",
    },
    "choose_appointment": {
        "en": "Which appointment?\n{items}\nReply with the number.",
        "fr": "Quel rendez-vous ?\n{items}\nRépondez par le numéro.",
        "ar": "أنهو موعد؟\n{items}\nجاوبني بالنومرو.",
        "arabizi": "Anehou rdv?\n{items}\nJewebni bel numéro.",
    },
    "ref_not_found": {
        "en": "I couldn't find an upcoming appointment with that reference in your account.",
        "fr": "Je ne trouve aucun rendez-vous à venir avec cette référence dans votre compte.",
        "ar": "ما لقيتش موعد جاي بالمرجع هذا في الحساب متاعك.",
        "arabizi": "Ma l9itech rdv jey bel référence hedhi fel compte mte3ek.",
    },
    "confirm_cancel": {
        "en": "Cancel this appointment?\n• {ref} — {service} with {doctor}\n• {when} — for {patient}\n(yes / no)",
        "fr": "Annuler ce rendez-vous ?\n• {ref} — {service} avec {doctor}\n• {when} — pour {patient}\n(oui / non)",
        "ar": "نبطّل الموعد هذا؟\n• {ref} — {service} مع {doctor}\n• {when} — لـ {patient}\n(إيه / لا)",
        "arabizi": "Nbatel el rdv hedha?\n• {ref} — {service} m3a {doctor}\n• {when} — l {patient}\n(ey / le)",
    },
    "cancelled": {
        "en": "Your appointment {ref} is cancelled. An SMS confirmation has been sent. Would you like to book another time?",
        "fr": "Votre rendez-vous {ref} est annulé. Un SMS de confirmation a été envoyé. Voulez-vous reprendre un autre créneau ?",
        "ar": "الموعد {ref} تبطّل. بعثنالك SMS. تحب تحجز وقت آخر؟",
        "arabizi": "El rdv {ref} tbatel. Ba3athnalek SMS. T7eb t7jez wa9t ekher?",
    },
    "ask_new_time": {
        "en": "Your appointment: {item}\nWhen would you like to come instead? (e.g. \"Thursday morning\", \"tomorrow at 3pm\")",
        "fr": "Votre rendez-vous : {item}\nQuand préférez-vous venir ? (ex. « jeudi matin », « demain à 15h »)",
        "ar": "الموعد متاعك: {item}\nوقتاش تحب تجي في بلاصتو؟ (مثلا «الخميس الصباح»، «غدوة على 3»)",
        "arabizi": "El rdv mte3ek: {item}\nWa9tech t7eb tji fi blastou? (mathalan \"el khmis sbe7\", \"ghodwa 3al 3\")",
    },
    "confirm_move": {
        "en": "Move {ref} ({service} with {doctor})\n• from: {old}\n• to: {new}\nConfirm? (yes / no)",
        "fr": "Déplacer {ref} ({service} avec {doctor})\n• de : {old}\n• à : {new}\nJe confirme ? (oui / non)",
        "ar": "نبدّل {ref} ({service} مع {doctor})\n• من: {old}\n• لـ: {new}\nنأكد؟ (إيه / لا)",
        "arabizi": "Nbadel {ref} ({service} m3a {doctor})\n• men: {old}\n• l: {new}\nN2akked? (ey / le)",
    },
    "moved": {
        "en": "✅ Done — {ref} is now on {when} with {doctor}. An SMS confirmation has been sent.",
        "fr": "✅ C'est fait — {ref} est maintenant le {when} avec {doctor}. Un SMS de confirmation a été envoyé.",
        "ar": "✅ تمّ — {ref} ولّى نهار {when} مع {doctor}. بعثنالك SMS.",
        "arabizi": "✅ Tamm — {ref} wala nhar {when} m3a {doctor}. Ba3athnalek SMS.",
    },
    "too_late_to_change": {
        "en": "This appointment is less than 2 hours away, so it can't be changed online. Please call reception on +216 71 000 100.",
        "fr": "Ce rendez-vous a lieu dans moins de 2 heures : il ne peut plus être modifié en ligne. Appelez l'accueil au +216 71 000 100.",
        "ar": "الموعد هذا في أقل من ساعتين، ما عادش ينجم يتبدّل على الأنترنات. عيّط للاستقبال على 100 000 71 216+.",
        "arabizi": "El rdv hedha fi a9al men sa3tin, ma3adech ynajem yetbaddel en ligne. 3ayet lel accueil 3al +216 71 000 100.",
    },
}

SERVICE_SHORT = {
    "en": {"general": "General medicine", "paediatrics": "Paediatrics", "cardiology": "Cardiology",
           "dermatology": "Dermatology", "nursing": "Blood test"},
}


def t(key: str, lang: str | None, **kw) -> str:
    lang = norm_lang(lang)
    text = T[key].get(lang) or T[key]["fr"]
    return text.format(**kw) if kw else text
