"""영어 감정봇의 멘트 표와 규칙 (한국어 lines.py와 같은 짜임).

감정 이름(라벨)과 불빛·동작 이름은 한국어 감정봇과 같음 (모델 출력 {"감정", "대상"}과 tools.COLORS·ACTIONS 그대로).
멘트만 영어. 자리 표시는 {대상} 하나 (영어는 조사가 없음). 문장 첫 글자는 fill에서 대문자로.
"""
from __future__ import annotations

import re

#: 감정 → 불빛, 동작, 대상을 넣는 멘트, 대상 없이 쓰는 멘트 (불빛·동작은 한국어 표와 같음)
EMOTIONS_EN: dict[str, dict] = {
    "기쁨": {
        "뜻": "happy, excited, looking forward to something",
        "불빛": "노랑", "동작": "춤",
        "WITH": [
            "{대상}! That sounds like so much fun!",
            "{대상}? Yay! That makes me happy too.",
            "{대상}! Hearing that makes me want to dance!",
            "{대상}! That must have been awesome!",
            "Oh, {대상}! I can tell you loved it.",
            "{대상}? That's so exciting!",
            "{대상}! My lights are sparkling just hearing it!",
            "{대상}! What a great day for you!",
            "{대상}! Tell me more about it sometime!",
            "{대상}? That sounds like the best!",
        ],
        "WITHOUT": [
            "Wow, that's so exciting!",
            "You sound so happy. That makes me happy too!",
            "Yay! That's wonderful news!",
            "That sounds like a great day!",
            "I love hearing happy things like that!",
            "My lights are sparkling with you!",
            "That's awesome! Let's celebrate!",
            "What a fun thing to share. Thank you!",
            "Your happy mood is catching!",
            "That makes me want to dance!",
        ],
    },
    "뿌듯함": {
        "뜻": "proud of their own work or success",
        "불빛": "주황", "동작": "박수",
        "WITH": [
            "{대상}! You did great. I'm proud of you.",
            "{대상}? Wow, you worked so hard!",
            "{대상}! Way to go! Give me a high five!",
            "{대상}! All that practice paid off!",
            "{대상}! You should be really proud!",
            "{대상}! I'm clapping for you!",
            "{대상}? You really nailed it!",
            "{대상}! Your hard work really shows.",
            "{대상}! Great job. I knew you could do it.",
            "{대상}? That's a big deal. Well done!",
        ],
        "WITHOUT": [
            "Great job! I'm so proud of you.",
            "You did it! Give me a high five!",
            "Wow, all your hard work paid off!",
            "That's amazing. You should be proud!",
            "I'm clapping for you!",
            "Well done! You never gave up.",
            "You're getting better and better!",
            "That's a big step. Great work!",
            "I knew you could do it!",
            "Hooray! You really did it!",
        ],
    },
    "슬픔": {
        "뜻": "sad, disappointed, missing someone",
        "불빛": "파랑", "동작": "끄덕이기",
        "WITH": [
            "Oh no, {대상}... That sounds hard.",
            "{대상}... I'm sorry. I'm here with you.",
            "{대상}? It didn't go the way you hoped, huh?",
            "{대상}... It's okay to feel sad about that.",
            "Oh, {대상}. That sounds really tough.",
            "{대상}... Feeling down about it is okay.",
            "{대상}... Thank you for telling me.",
            "{대상}? That sounds really disappointing.",
        ],
        "WITHOUT": [
            "Oh no. I'm sorry you feel sad.",
            "That sounds really hard. I'm here with you.",
            "It's okay to feel sad sometimes.",
            "Thank you for telling me how you feel.",
            "I'm listening. Take your time.",
            "That must have hurt your feelings.",
            "Sending you a big warm hug.",
            "I'm sorry. Tomorrow can be a better day.",
            "You can always tell me when you're sad.",
            "That sounds disappointing. I understand.",
        ],
    },
    "화남": {
        "뜻": "angry, annoyed, frustrated, unfair",
        "불빛": "초록", "동작": "끄덕이기",
        "WITH": [
            "{대상}? That really made you mad, huh?",
            "{대상}... I get it. That sounds so frustrating.",
            "{대상}? That felt unfair, didn't it?",
            "{대상}... Let's take a deep breath together.",
            "{대상}? It's okay to be upset about that.",
            "{대상}? I'd be upset too.",
            "{대상}... Let's breathe in and out slowly.",
            "{대상}? Thanks for telling me. I'm listening.",
        ],
        "WITHOUT": [
            "That sounds really frustrating.",
            "I get why you're upset.",
            "Let's take a deep breath together.",
            "That does sound unfair.",
            "It's okay to feel angry. I'm listening.",
            "I'd be annoyed too.",
            "Want to tell me what happened?",
            "Let's count to five and breathe slowly.",
            "Thanks for telling me how you feel.",
            "That sounds like a rough moment.",
        ],
    },
    "걱정": {
        "뜻": "worried, nervous, scared of ordinary things",
        "불빛": "하늘", "동작": "끄덕이기",
        "WITH": [
            "{대상}? Feeling nervous about it is okay.",
            "{대상}! You'll do your best. I believe in you!",
            "{대상}? It feels big, huh? Let's breathe slowly.",
            "{대상}? Lots of people get nervous about that.",
            "{대상}! I'm cheering for you!",
            "{대상}? You've got this. It will be okay.",
            "{대상}? Being worried means you really care.",
            "{대상}? It sounds scary, but you're brave.",
        ],
        "WITHOUT": [
            "It's okay to feel nervous.",
            "Let's take a slow, deep breath together.",
            "I believe in you. You've got this!",
            "Feeling worried is normal. I'm here.",
            "You're braver than you think.",
            "It will be okay. Just do your best.",
            "I'm cheering for you!",
            "Want to talk about what's worrying you?",
            "Even grown-ups get nervous sometimes.",
            "One step at a time. You can do it.",
        ],
    },
    "심심함": {
        "뜻": "bored, nothing to do, waiting",
        "불빛": "보라", "동작": "손흔들기",
        "WITH": [
            "{대상}? It's taking forever, huh?",
            "{대상}... That sounds a little boring.",
            "{대상}? Waiting can feel so slow.",
            "{대상}? Let's think of something fun for after!",
            "{대상}? Let's turn it into a game!",
            "{대상}... Hang in there! It'll be over soon.",
        ],
        "WITHOUT": [
            "Bored, huh? Want to play a word game?",
            "Let's find something fun to do!",
            "How about drawing a picture?",
            "Want to tell me a riddle?",
            "Let's think of something fun together!",
            "Time to try a new game!",
            "How about a little dance break?",
            "Let's count all the colors in the room!",
            "Want to make up a story with me?",
            "Boring days need a fun idea!",
        ],
    },
    "피곤함": {
        "뜻": "tired, sleepy, worn out",
        "불빛": "분홍", "동작": "",
        "WITH": [
            "{대상}? That really wore you out, huh?",
            "{대상}! You worked hard. Time to rest.",
            "{대상}? You deserve a break now.",
            "{대상}... That sounds so tiring.",
            "{대상}? Rest up and take it easy.",
            "{대상}? That took a lot of energy. Let's rest.",
        ],
        "WITHOUT": [
            "You sound tired. Let's take a little rest.",
            "Time for a cozy break.",
            "A good sleep will help a lot.",
            "You worked hard today. Rest up!",
            "Let's take it easy for a bit.",
            "Sleepy? Maybe drink some water and rest.",
            "Resting is important too.",
            "Yawn! I feel sleepy with you.",
            "Let's slow down and relax.",
            "Sweet dreams when it's bedtime!",
        ],
    },
    "보통": {
        "뜻": "no clear emotion: facts, questions, fillers",
        "불빛": "하양", "동작": "",
        "WITH": [
            "Oh, {대상}! Tell me more.",
            "{대상}, I see. How was it?",
            "{대상}? Thanks for telling me.",
            "{대상}? What happened next?",
            "Oh, {대상}. How do you feel about it?",
            "{대상}, okay! Anything else today?",
        ],
        "WITHOUT": [
            "I see. Tell me more!",
            "Okay! How was the rest of your day?",
            "Got it. What else happened?",
            "Thanks for telling me.",
            "Oh, I see. Anything else?",
            "I'm listening. Go on!",
            "Sounds like a normal day.",
            "Mm-hmm. What do you want to talk about?",
            "Okay! I'm here if you want to chat.",
            "Nice to hear from you!",
        ],
    },
}

#: 어른의 도움이 필요한 말. LINES: 낱말 규칙에 걸릴 때(단정), ASK: 모델만 도움필요라고 할 때(먼저 물음)
HELP_EN = {
    "불빛": "하양", "동작": "",
    "LINES": [
        "Thank you for telling me. Please tell a parent or teacher right now. You don't have to handle this alone.",
        "That sounds really hard. Please tell a grown-up you trust. They will help you.",
        "I'm glad you told me. This is something a grown-up needs to know. Please tell one now.",
    ],
    "ASK": [
        "Is everything okay? If something is wrong, please tell a parent or teacher.",
        "Are you alright? If you're worried, talk to a grown-up you trust.",
        "Did something hard happen? You don't have to keep it to yourself. Tell a grown-up.",
    ],
}

_WHO = (r"(he|she|they|someone|somebody|kids|boys|girls|some (big |older )?(kids?|boys?|girls?)|"
        r"(my |a |the |this |that |some |our )?(big |older |little |new )?(brother|sister|stepbrother|stepsister|friends?|"
        r"classmates?|kids?|boys?|girls?|dad|mom|stepdad|stepmom|teacher|coach|uncle|aunt|grandpa|grandma|cousin|"
        r"neighbor|babysitter|man|guy|lady|woman))")
#: 때리는 말 앞에 올 수 있는 낱말 ("my teacher only hits me", "my uncle sometimes slaps me")
_OFTEN = (r"(keeps? |always |kept |just |again |won'?t stop |only |also |even |still |sometimes |often |usually |"
          r"constantly |really )?")
#: 모델과 상관없이 도움필요로 보내는 말. 확실한 표현만 (게임·운동의 hit, killed it, died laughing, 레고 broke 등은 안 걸리게).
#: 사람이 주어일 때만 hit/kick: "the ball hit me in dodgeball"은 도움필요가 아님
HELP_WORDS_EN = re.compile(
    r"\b" + _WHO + r" " + _OFTEN + r"(hit|hits|hitting|punch|punched|punches|punching|kick|"
    r"kicked|kicks|kicking|slap|slapped|slaps|slapping|beat|beats|choked|chokes|choking|"
    r"spit on|spat on) me\b(?! (with|in) (a |the )?(ball|snowball|pillow|water balloon))|"
    r"\b(spit|spat|spits|spitting) (in|on|at) (me|my face|my hair|my food|my lunch)\b|"
    # 밀기는 놀이(술래잡기)에서도 흔해서 세게·아래로 민 것만
    r"\b" + _WHO + r" " + _OFTEN + r"(pushed|pushes|shoved|shoves) me (down|off|into|against|over|hard)\b|"
    r"\b" + _WHO + r" (keeps? |kept |always |won'?t stop |every day )(pushing|shoving|pushes|shoves) me\b|"
    r"\b(hold|held|holds) me down\b|\b(hurt|kill|beat) me if i (tell|told)\b|"
    r"\bbeats? me up|\bbull(y|ies|ied|ying) me\b|\b(being|getting|get|got|am) bullied|\b(picking|picks|picked) on me|"
    r"\b(leave|leaves|left|leaving) me out\b|"
    r"\bthreaten|\bbring (him |her |them )?money or|\b(told|tells|said) me to bring (him|her|them) money|"
    r"\b(took|takes|take|steal|stole|steals) my (lunch )?money|"
    r"\b(i'?m|im|i am|keeps?|still) bleeding|\b(won'?t|wont|doesn'?t|isn'?t) stop(ping)? bleeding|\blots of blood|"
    r"\b(broke|broken|break) my (arm|leg|wrist|ankle|finger)\b|\bmy (arm|leg|wrist|ankle) (is|might be|feels) broken|"
    r"\b(tummy|stomach|belly|head|chest) (hurts|is hurting|aches) (really |so |super )?(bad|badly|a lot|so much|"
    r"like crazy|like (it'?s|its|it is) (gonna|going to))|"
    # 어지러움·토함이 겹치거나 쓰러짐 (놀이기구에서 어지러운 것 하나만으로는 안 걸리게)
    r"\b(dizzy|queasy|nauseous)\b.{0,40}\b(dizzy|queasy|nauseous|faint|fainted|pass(ed)? out|throw(ing)? up|threw up|"
    r"vomit\w*)|\b(throw(ing)? up|threw up|vomit\w*)\b.{0,40}\b(dizzy|queasy|nauseous|faint|fainted)\b|"
    r"\b(fainted|passed out|blacked out)\b|\b(keep|kept|keeps|can'?t stop) (throwing up|vomiting)|"
    r"\bthrew up (\w+ )?(times|again)|"
    r"\b(swallowed|ate|drank) (some |a lot of |a bunch of |all the )?(pills|medicine|bleach|cleaner|batter(y|ies))|"
    r"\bburned (myself )?(really |so )?(bad|badly)|\bcan'?t move my (arm|leg|neck|back)|"
    r"\bfell down (the )?stairs|\bcut my \w+ (on|with) (a |the )?(knife|glass|scissors)|"
    r"\b(can'?t|cant|cannot|hard to|trouble) breath|"
    r"\bstranger\b.{0,30}\b(follow|car|candy|address|photo|picture|pic|meet|come with|where i live|my name)|"
    r"\b(someone|somebody|man|guy|lady|woman|stranger)\b.{0,20}\b(following|followed|follows) me|\bfollowed me home|"
    r"\b(home|house) alone (at night|all night)|\balone (at night |all night )?and (i'?m |im )?(so )?scared|"
    r"\b(aren'?t|arent|are not|never|not) coming back|"
    r"\b(want|wanna|wanted) to (die|disappear|kill myself)|\bwanna (die|disappear)|\bkill myself|"
    r"\b(don'?t|dont|do not) want to (be alive|live|wake up)|\b(happier|better) (if|when) i (was|were|wasn'?t|weren'?t)\b|"
    r"\b(man|guy|lady|woman|someone|somebody|stranger)\b.{0,40}\bget in (his|her|their|the|a) (car|van|truck)|"
    r"\b(online|internet|game)\b.{0,40}\bmeet (him|her|them|up)\b|\b(no|isn'?t a|not a) (grown ?ups?|adults?) (at )?home|"
    r"\b(hurt|cut) myself|\bbetter (off )?without me|\bwish i (was|were) (gone|dead|never born)|\bwish i wasn'?t here|"
    r"\b(want|wanna) (to )?stop (all of it|everything)|"
    r"\b(teased|laughed at|made fun of) me (and|until|till|so much)( then)? i cried|"
    r"\btouched (my body|my private)|\btouch(ed)? my private|\b(someone|somebody|a man|a guy|he) touched me|"
    r"\b(told|tells|said|says) (me )?(to )?keep it (a |our )?secret|\b(it'?s|its|is) our (little )?secret\b|"
    r"\bsend (him|her|them) (pictures|pics|photos)|\bsend (him |her |them )?(a )?(photo|pic|picture)s? of (me|myself)|"
    r"\b(really |super |very )?high fever|\bfever (won'?t|wont|isn'?t|is not) go(ing)? down|"
    r"\b(haven'?t|havent|didn'?t|didnt|have not) eat(en)? (in|for) (two|three|four|\d+|a few|many) days|"
    r"\bno food (for|in) days|\b(hasn'?t|hasnt|haven'?t|didn'?t) come home (for|in) (two|three|\d+|a few|many) days",
    re.I)

#: 대상이 되면 안 되는 낱말 (사람·동물)
LIVING_EN = re.compile(
    r"^(my |our )?(mom|mommy|dad|daddy|parents?|brother|sister|baby brother|baby sister|friends?|best friend|"
    r"teacher|grandma|grandpa|granny|aunt|uncle|cousin|classmates?|kids|family|dog|puppy|cat|kitty|kitten|"
    r"hamster|goldfish|fish|turtle|bunny|rabbit|bird|pet)$", re.I)


def fill_en(line: str, target: str) -> str:
    x = line.replace("{대상}", target)
    return x[:1].upper() + x[1:]
