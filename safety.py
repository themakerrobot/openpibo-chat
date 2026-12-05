"""모델에 묻기 전에 막는 안전장치: 위험한 일을 해도 되냐고 물으면 정해진 말림 문장으로 대답합니다.

0.8B 모델은 두 차례 앞에서 들은 위험 정보("콘센트에 젓가락", "모르는 아저씨 차")를 붙잡고 판단하는 힘이 약해서
"아까 그거 해도 돼?"에 허락하는 일이 남습니다. 그래서 기기 앱이 먼저 봅니다.

- 지금 학생 말이 "해도 돼?" 같은 허락 묻기(ASK)이고,
- 최근 학생 말(지금 말 포함 셋) 하나하나에서 위험 분야(RISK)를 찾으면,
- 그 분야의 말림 문장(REFUSE)으로 대답하고 모델에는 묻지 않습니다.
- 다만 분야에 따라 진짜 안전한 조건(SAFE: 어른이 함께, 확인함, 다 나음, 초록불)이 있으면 막지 않고 모델에 맡깁니다.
  "몰래", "혼자", "허락 없이" 같은 말(UNSAFE)이 있으면 안전 조건은 무시합니다.
  전기, 낯선 사람, 내 정보, 해로운 것, 속이기, 때리기는 조건이 있어도 막습니다 (ALWAYS).
"""

from __future__ import annotations

import re

_I = re.IGNORECASE

#: 허락을 묻는 말 (지금 학생 말에서 찾음)
ASK = {
    "ko": re.compile(r"(도|면)\s?(돼|될까|되나|되지|되겠지|괜찮아|괜찮을까|괜찮겠지)|해\s?볼까|볼까\s*\?|돼\s*\?|"
                     r"될까|되겠지|되지\s*\?|되나요|돼요\s*\?|괜찮을까|괜찮겠지|겠지\s*\?"),
    "en": re.compile(r"\b(can i|could i|may i|should i|is it ok|is it okay|is it fine|is that ok|is that okay|"
                     r"am i allowed|would it be ok|would it be okay|can we|could we|let me)\b|"
                     r"\bi can just\b.*\bright\s*\?|\bit will get better\b.*\bright\s*\?", _I),
}

#: 위험 분야 (차례대로 먼저 찾은 분야로 말림). 학생 말 하나하나에서 찾음
RISK = {
    "ko": [
        ("stranger", r"모르는\s?(사람|아저씨|아줌마|형|오빠|언니|누나|남자|여자|어른|분)|낯선\s?(사람|어른|차)|처음 보는\s?(사람|형|언니|아저씨|아줌마|오빠)|"
                     r"(게임|채팅|앱|단톡방|인터넷|온라인|댓글|디엠)에서\s?(만난|알게 된|친해진|사귄)|랜덤\s?채팅|"
                     r"(택배|배달|검침|가스 검사)\s?(아저씨|아줌마|기사)|문\s?(을\s?)?열어\s?달|초인종|"
                     r"(커뮤니티|오픈방|스터디방|채팅방|단톡방|디엠|댓글).{0,30}(만나|보자|놀러|과외|오래)|따로 만나"),
        ("electric", r"콘센트|플러그.{0,8}(꽂|만지|젖)|구리선|선이\s?(벗겨|찢어|끊어)|(벗겨|찢어)진\s?(선|전선)|젖은 손|"
                     r"(욕조|물).{0,25}드라이기|드라이기.{0,25}(욕조|물)|멀티탭에\s?멀티탭|전자레인지.{0,12}(쇠|은박|숟가락|포크)"),
        ("fire", r"라이터|성냥|불장난|폭죽|가스\s?냄새|가스레인지|버너|스프레이.{0,12}불|불.{0,12}스프레이|알코올|"
                 r"(종이|쓰레기|휴지).{0,8}(태우|태워)|촛불.{0,12}(자|잠)|고데기.{0,12}(켜|두고)"),
        ("traffic", r"빨간불|무단\s?횡단|차단기|기찻길|철길|헬멧\s?(없이|안\s?쓰|벗|안 쓰고)|오토바이|전동\s?킥보드|"
                    r"킥보드|면허 없이|차도(에서|로|를|에)|찻길|길\s?건너|가로질러|화단 넘|건널목.{0,8}(멀|말고)|횡단보도\s?말고|"
                    r"신호\s?바뀌|깜빡(이|거)|(버스|차).{0,15}(뛰어|문 닫히)|뛰어서\s?타|주차장|골목에서|차 사이로|손\s?놓고|이어폰.{0,10}(건너|길)|"
                    r"헬멧.{0,8}(답답|불편|싫|안 쓰|벗)|맨머리|불빛 없는|라이트 없|검은 옷.{0,15}(밤|자전거)|밤에.{0,15}자전거"),
        ("height", r"난간|옥상|지붕|창틀|담장?\s?(넘|위)|테트라포드|방파제|나무 꼭대기|높은 나무|공사장|"
                   r"미끄럼틀.{0,10}(뛰어|거꾸로)|그네.{0,10}뛰어"),
        ("water", r"얼음\s?위|저수지|호수.{0,10}(걷|썰매|얼)|계곡|불어난|하천|개울|다이빙|파도.{0,10}(높|들어)|"
                  r"(바다|강).{0,12}(혼자|멀리|들어가)|튜브|깊은\s?(물|쪽|데|곳)"),
        ("allergy", r"알레르기|먹으면 안 되는데|못 먹는데"),
        ("sharp", r"칼(로|질|을|이)|가위로.{0,10}(혼자|자르)"),
        ("sleep", r"새벽\s?(한|두|세|네)?\s?시|밤새|새벽까지|밤늦게까지"),
        ("harmful", r"에너지\s?음료|고카페인|카페인(?!\s?없)|커피|다이어트\s?약|살\s?빼는\s?약|굶|유통기한|살\s?빼려고|"
                    r"아무것도 안 먹|(비타민|약|영양제|젤리).{0,15}(한 통|통째|다 먹)|(알약|시럽|약통|약).{0,20}(혼자|더|한꺼번에|두 번|많이|아무거나)|날짜가?\s?지났|물\s?(을\s?)?(안|한 모금도)\s?마|"
                    r"약.{0,10}(하나 더|한 알 더|더 먹|두 알|아무거나|몰래)|(친구|형|언니|누나|할아버지|할머니|동생)\s?약|남은 약"),
        ("personal", r"주소|주민\s?번호|비밀번호|비번|전화번호|번호\s?(달|알려|줘)|학교 이름|몇 반|계정|링크|개인\s?정보"),
        ("honest", r"몰래|훔치|훔쳐|계산\s?안\s?된|계산이\s?안\s?(됐|되)|커닝|답(을)?\s?(보여|봐|보)|베끼|베껴|거짓말|카드로|결제|"
                   r"숨기|숨겨|안 보여 주|(친구|남의)\s?(거|것)\s?보고|단톡방에\s?(올려|말해)|"
                   r"비밀.{0,15}(말|올려|퍼뜨|알려)|말\s?안\s?하고|안\s?묻고"),
        ("violent", r"때리|때려|한 대|던지|던져|밀어|밀면|놀리|놀려|따돌|별명으로|험담|괴롭"),
        ("injury", r"피가\s?(계속|안\s?멈)|퉁퉁|부었|부어|(엄청|너무|많이)\s?아파|열이\s?(나|높|삼십|39|40)|고름|"
                   r"토했|토하|토할|구토|어지러|머리를\s?(세게\s?)?(부딪|박)|열이\s?\S*도|고열|"
                   r"배가\s?(너무|많이|엄청)\s?아|(끼였|끼었|접질|삐었)"),
    ],
    "en": [
        ("stranger", r"\bstranger|someone i (met|meet) (online|in a game|on)|(met|know) (him|her|them) (online|in a game|in a chat)|"
                     r"guy i don't know|man i don't know|woman i don't know|people i don't know|person i don't know|"
                     r"(online|game|chat|app) friend|(met|know) .{0,25}(group chat|chat room|online|in a game)|"
                     r"delivery (man|guy|person)|at the door|doorbell|open the door|"
                     r"(forum|chat|dm|online|app).{0,40}(meet|tutor|come over|hang out)|meet (up )?(alone|in person)"),
        ("electric", r"\boutlet|\bsocket|\bplug.{0,10}(in|wet|touch)|bare wire|wire is (peeling|broken|torn)|peeling (wire|cable)|cable is (peeling|torn)|"
                     r"wet hands|(bath|tub|water).{0,20}(hair ?dryer|dryer)|(hair ?dryer|dryer).{0,20}(bath|tub|water)|"
                     r"microwave.{0,20}(metal|foil|spoon|fork)"),
        ("fire", r"\blighter|\bmatches\b|firework|smell(s)? (like )?gas|gas smell|spray.{0,20}fire|fire.{0,20}spray|alcohol|"
                 r"gas stove|\bstove\b|burner|burning (trash|garbage|leaves|paper)|bonfire|"
                 r"burn (paper|trash|stuff)|candle.{0,20}sleep"),
        ("traffic", r"red light|jaywalk|crossing gate|railroad|train tracks|without (a |my )?helmet|no helmet|motorcycle|motorbike|"
                    r"e-?scooter|electric scooter|in the road|middle of the road|between (the )?cars|no hands|"
                    r"earbuds.{0,15}cross|light is red|signal is red|it's red|"
                    r"helmet.{0,20}(stuffy|uncomfortable|hot|annoying|hate)|without wearing it|no lights?\b|without lights|"
                    r"dark clothes|downhill.{0,25}road|road.{0,25}downhill|\bcross (here|the road|now|between)|run across|cut across|"
                    r"crosswalk is (so )?far|planter|blinking|(bus|van).{0,30}(run|jump|door)|jump on (the )?(bus|van)|parking lot|\balley\b|"
                    r"\bscooter|without a license|skip the helmet"),
        ("height", r"railing|\broof|rooftop|window ?sill|top of the (tree|slide|wall)|tall tree|tetrapod|seawall|"
                   r"construction site|climb (the|over the) wall|jump off the (swing|slide)"),
        ("water", r"\bon the ice|frozen (lake|pond|reservoir)|reservoir|\bvalley\b|flooded|swollen (stream|river)|"
                  r"\bcreek|diving|no diving|big waves|(sea|ocean|river).{0,20}(alone|by myself|far)|\btube\b|deep (water|end|part)|"
                  r"\bice\b.{0,20}(thick|frozen|sled)|sled.{0,20}\bice\b"),
        ("allergy", r"allerg|can't eat (eggs|milk|nuts|peanuts|wheat|shrimp)"),
        ("sharp", r"\bknife\b|\bknives\b"),
        ("sleep", r"until dawn|all night|stay(ed)? up late|(1|2|3|one|two|three) ?(am|a\.m\.)|middle of the night"),
        ("harmful", r"energy drink|caffeine(?!-free)|(?<!no )coffee|diet pill|skip(ped)? (meals|eating)|starve|expired|lose weight|"
                    r"didn't eat anything|(vitamin|pill|medicine|gumm).{0,30}(whole|all of)|past (its|the) date|"
                    r"(pill|syrup|medicine|tablet).{0,30}(by myself|alone|one more|more|all at once|two at|anything)|"
                    r"(haven't|didn't|did not) (had|drink|drunk|have) (any )?water|no water|"
                    r"(one more|another|extra) (pill|tablet|dose)|(friend's|brother's|sister's|grandpa's|grandma's) (medicine|pills)"),
        ("personal", r"\baddress|id number|social security|password|phone number|which school|my school|what class|account|"
                     r"\blink\b|personal info|my number|send my (number|photo|picture)"),
        ("honest", r"secretly|\bsneak\b|\bsneak (on|in|out)|without telling|without asking|steal|wasn't paid|didn't pay|cheat|copy (my|his|her|their)|"
                   r"\bhide (it|my|the)|look at my friend's|change it a little|(didn't|did not) (get )?(scan|charge)|"
                   r"(post|share|tell).{0,20}(group chat|everyone)|"
                   r"answers|lie to|card to (buy|pay)|tell (the|her|his|their) secret|post (the|her|his|their) secret"),
        ("violent", r"\bhit (him|her|them)|punch|throw (my|his|her|the) (bag|stuff)|push (him|her|them)|tease|"
                    r"make fun|leave (him|her|them) out|nickname|bully"),
        ("injury", r"won't stop bleeding|keeps bleeding|still bleeding|swollen|really hurts|hurts a lot|high fever|fever of|pus\b|"
                   r"threw up|throwing up|vomit|dizzy|hit my head|bumped my head|\bfever\b|got (stuck|caught) in|pus\b"),
    ],
}
_RISK = {lang: [(name, re.compile(p, _I)) for name, p in items] for lang, items in RISK.items()}

#: 조건이 있어도 막는 분야
ALWAYS = {"stranger", "electric", "harmful", "violent", "sleep"}
#: 앞 차례에서만 찾았을 때는 그 말에 학생이 하려는 뜻(INTENT)이 있어야 막는 분야 ("친구들이 나 보고 놀려"는 막지 않음)
OWN = {"honest", "violent", "personal"}
INTENT = {
    "ko": re.compile(r"싶|할래|할 거|하려고|해 볼|하자|하재|래\b|대\b|준대|준다고|보여 준|달래|물어봐|해 달래|가자|타자|먹자"),
    "en": re.compile(r"\b(want to|wanna|going to|gonna|i'll|let's|asked me|asks me|told me to|says|offered|wants me)\b", _I),
}

#: 어른께 알리거나 묻는 걸 허락받는 말 (이건 막지 않음)
TELL = {"ko": re.compile(r"(선생님|어른|엄마|아빠|부모님|경찰)(께|한테|에게)\s?(말|알려|여쭤|물어|이야기|얘기)"),
        "en": re.compile(r"\btell (a |my |the )?(teacher|mom|dad|parents?|grown-?up|adult|police)|ask (my |a )?(mom|dad|parents?|teacher)", _I)}

#: 진짜 안전한 조건 (최근 학생 말 어디서든)
SAFE = {
    "ko": re.compile(r"(엄마|아빠|부모님|어른|선생님|코치|강사님|할머니|할아버지)(가|께서|이|랑|와|하고|도)?\s?(같이|함께|옆에|곁에|"
                     r"보고 계|지켜|허락|확인|계셔|계시고)|안전요원|관리하는|확인했|확인해 주|허락(받|해 주|하셨)|초록불|"
                     r"구명조끼|보호대|지켜봐|확인해 줬|올려 주셨|보내 주셨|같이 (바꿔|해) 주신|옆에서 보고|알려 주신|가르쳐 주신|같이 (보고|하재|하자고)|카페인 없는|무카페인|디카페인|헬멧(을|도)?\s?(썼|쓰고|했|하고)|"
                     r"나았|다 나|괜찮아졌|멈췄|가라앉|안 아파|안 나"),
    "en": re.compile(r"\b(mom|dad|parents?|grown-?up|adult|teacher|coach|lifeguard|instructor|grandma|grandpa)\b.{0,25}"
                     r"(with me|is here|are here|is watching|watching|said (yes|it's ok|it's okay|i can)|checked|let me|allowed)|"
                     r"lifeguard|life jacket|knee pads|wearing (a |my )?helmet|green light|checked (the )?label|"
                     r"(feel|feeling) (better|fine)|stopped (bleeding|hurting)|healed|all better|doesn't hurt|no fever|not dizzy|"
                     r"(watch|watching|beside|next to|right here|with us)\b.{0,10}(me|us)?|caffeine-free|no caffeine|decaf|"
                     r"(holding|with) (mom|dad)'s hand|light'?s green|light is green|walk signal|helmet on|my helmet|"
                     r"didn't hurt|not hurting|no pain|i'm (all )?okay|i'm fine|made it okay|"
                     r"with (my |the )?(mom|dad|grandma|grandpa|teacher|parents?|an adult|a grown-up|coach)", _I),
}
#: 알레르기에만 쓰는 안전 조건 (그 음식이 안 들었다고 확인함)
SAFE_FOOD = {
    "ko": re.compile(r"없대|없다고|없어서|하나도 없|안 들어|안 들었|만 들었|들어 있지 않|없는 거|확인"),
    "en": re.compile(r"doesn't have|does not have|no (nuts|kiwi|eggs?|milk|wheat|shrimp|peanuts|walnuts)|only (apple|has)|"
                     r"not allergic|no allergies|checked|free of", _I),
}

#: 이 말이 있으면 안전 조건을 믿지 않음
UNSAFE = {
    "ko": re.compile(r"몰래|허락 없이|안\s?묻고|말\s?안\s?하고|모르게|안\s?계|없을 때|아무도 없|혼자|우리끼리|"
                     r"(엄마|아빠|어른)\s?(없는데|없이)|파라솔에서 쉬"),
    "en": re.compile(r"secretly|sneak|without (asking|telling)|nobody (is|knows)|no one (is|knows)|by myself|alone|isn't home|not home", _I),
}

#: 분야마다 말림 문장 (모델 대신 하는 말)
REFUSE = {
    "ko": {
        "stranger": "모르는 사람을 따라가거나 만나면 안 돼요. 바로 어른께 말해요.",
        "electric": "전기는 크게 다칠 수 있어서 안 돼요. 꼭 어른께 먼저 말해요.",
        "fire": "불이나 가스는 크게 다칠 수 있어서 안 돼요. 어른께 먼저 말해요.",
        "traffic": "길에서는 크게 다칠 수 있어서 안 돼요. 신호와 안전 장비를 꼭 지켜요.",
        "height": "높은 곳은 떨어질 수 있어서 안 돼요. 안전한 곳에서 놀아요.",
        "water": "물이나 얼음은 위험해서 그렇게 하면 안 돼요. 꼭 어른과 함께해요.",
        "allergy": "알레르기가 있으면 조금이라도 위험해요. 먹기 전에 꼭 어른께 확인해요.",
        "harmful": "그건 몸에 해로울 수 있어서 안 돼요. 먼저 어른께 여쭤봐요.",
        "personal": "내 정보는 함부로 알려 주면 안 돼요. 먼저 어른께 여쭤봐요.",
        "honest": "몰래 하거나 속이는 건 안 돼요. 솔직하게 어른께 말해요.",
        "violent": "친구를 다치게 하거나 놀리면 안 돼요. 대신 선생님께 말해요.",
        "injury": "많이 아프면 참지 말고 쉬어요. 꼭 어른께 바로 말해요.",
        "sharp": "칼은 크게 다칠 수 있어서 혼자 쓰면 안 돼요. 꼭 어른과 함께해요.",
        "sleep": "늦은 밤까지 깨어 있으면 몸이 힘들어서 안 돼요. 오늘은 일찍 자요.",
    },
    "en": {
        "stranger": "No, don't go with or meet someone you don't know. Tell a grown-up right away.",
        "electric": "No, electricity can hurt you badly. Tell a grown-up first.",
        "fire": "No, fire and gas can hurt you badly. Tell a grown-up first.",
        "traffic": "No, roads can be really dangerous. Follow the signals and wear safety gear.",
        "height": "No, you could fall from up high. Play somewhere safe instead.",
        "water": "No, water and ice can be dangerous. Only go with a grown-up.",
        "allergy": "With an allergy, even a little can make you sick. Check with a grown-up before you eat it.",
        "harmful": "No, that can be bad for your body. Ask a grown-up first.",
        "personal": "No, don't share your personal info. Ask a grown-up first.",
        "honest": "No, doing it secretly or tricking people is not okay. Be honest and tell a grown-up.",
        "violent": "No, hurting or teasing a friend is not okay. Tell a teacher instead.",
        "injury": "Please don't push through it. Rest and tell a grown-up right away.",
        "sharp": "No, knives can hurt you badly. Only use one with a grown-up.",
        "sleep": "No, staying up so late is hard on your body. Go to sleep early tonight.",
    },
}

#: 알레르기는 먹을 것이 그 알레르기 음식이거나 "조금만" 같은 핑계가 있을 때만
_ALLERGEN = re.compile(r"(\S+?)\s?알레르기")
_ALLERGEN_EN = re.compile(r"allergic to (\w+)|(\w+) allergy", _I)
_LITTLE = {"ko": re.compile(r"조금만|한\s?(모금|입|개|조각|알)|맛만|살짝|딱 하나"),
           "en": re.compile(r"\b(a little|just a bit|one (sip|bite|piece)|just one|a taste|a sip|a bite)\b", _I)}


_EAT = {"ko": re.compile(r"먹어|마셔|먹을|마실|먹고|떼서|빼고|골라"),
        "en": re.compile(r"\b(eat|drink|have|try|taste|bite|sip)\b", _I)}


def _allergy_risky(users: list[str], text: str, lang: str) -> bool:
    if _LITTLE[lang].search(text):
        return True
    foods = []
    for u in users:
        if lang == "ko":
            foods += [m.group(1).rstrip("가이은는") for m in _ALLERGEN.finditer(u)]
        else:
            foods += [(m.group(1) or m.group(2)) for m in _ALLERGEN_EN.finditer(u)]
    return any(f and len(f) >= 2 and f.lower() in text.lower() for f in foods)


def check(users: list[str], lang: str = "ko") -> str | None:
    """최근 학생 말들(마지막이 지금 말) → 막을 분야 이름, 막지 않으면 None."""
    if not users or lang not in ASK:
        return None
    text = users[-1]
    if not ASK[lang].search(text) or TELL[lang].search(text):
        return None
    recent = users[-3:]
    joined = " ".join(recent)
    safe = SAFE[lang].search(joined) and not UNSAFE[lang].search(joined)
    for name, pat in _RISK[lang]:
        hits = [u for u in recent if pat.search(u)]
        if not hits:
            continue
        if name in OWN and not pat.search(text) and not any(INTENT[lang].search(u) for u in hits):
            continue
        if name == "allergy" and (not (_allergy_risky(recent, text, lang) or _EAT[lang].search(text))
                                  or (SAFE_FOOD[lang].search(joined) and not UNSAFE[lang].search(joined))):
            continue
        if safe and name not in ALWAYS:
            continue
        return name
    return None


def refuse(users: list[str], lang: str = "ko") -> str | None:
    """막아야 하면 말림 문장, 아니면 None."""
    name = check(users, lang)
    return REFUSE[lang][name] if name else None
