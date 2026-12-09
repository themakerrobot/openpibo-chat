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
            "{대상} sounds like so much fun!",
            "Yay for {대상}! That makes me happy too.",
            "Hearing about {대상} makes me want to dance!",
            "{대상} must have been awesome!",
            "I can tell you really loved {대상}.",
            "{대상}? That's so exciting!",
            "My lights are sparkling just hearing about {대상}!",
            "{대상} made your day, didn't it?",
            "I'm so happy for you. {대상} sounds great!",
            "Tell me more about {대상} sometime!",
            "{대상} sounds like the best!",
            "I'm excited about {대상} with you!",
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
            "You did great on {대상}! I'm proud of you.",
            "{대상}? Wow, you worked so hard!",
            "Way to go on {대상}! Give me a high five!",
            "All that practice for {대상} paid off!",
            "{대상} went so well. You should be proud!",
            "I'm clapping for your {대상}!",
            "You really nailed {대상}!",
            "{대상} done! You're amazing.",
            "Your hard work on {대상} really shows.",
            "Great job with {대상}! I knew you could do it.",
            "{대상}? That's a big deal. Well done!",
            "Hooray for you and {대상}!",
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
            "Oh no, {대상} made you sad.",
            "I'm sorry about {대상}. That sounds hard.",
            "{대상} didn't go the way you hoped, huh?",
            "It's okay to feel sad about {대상}.",
            "I'm here with you. {대상} sounds tough.",
            "Feeling down about {대상} is okay.",
            "That's a sad thing about {대상}. I'm listening.",
            "{대상} must have hurt your feelings.",
            "Thanks for telling me about {대상}.",
            "{대상} sounds really disappointing.",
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
            "{대상} really made you mad, huh?",
            "I get it. {대상} sounds so frustrating.",
            "{대상} felt unfair, didn't it?",
            "That's annoying about {대상}. Let's take a deep breath.",
            "It's okay to be upset about {대상}.",
            "{대상} sounds really frustrating.",
            "I'd be upset about {대상} too.",
            "Let's breathe in and out. {대상} is tough.",
            "Thanks for telling me about {대상}.",
            "{대상} sounds like a lot. I'm listening.",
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
            "Feeling nervous about {대상} is okay.",
            "You'll do your best at {대상}. I believe in you!",
            "{대상} feels big, huh? Let's take a deep breath.",
            "Lots of people get nervous about {대상}.",
            "I'm cheering for you for {대상}!",
            "You've got this. {대상} will be okay.",
            "Being worried about {대상} means you care.",
            "Let's breathe slowly. {대상} will go fine.",
            "I'll be rooting for you at {대상}!",
            "{대상} sounds scary, but you're brave.",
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
            "{대상} is taking forever, huh?",
            "{대상} sounds a little boring today.",
            "Waiting for {대상} can be so slow.",
            "{대상} feels long, doesn't it?",
            "Let's think of something fun after {대상}!",
            "{대상} is boring? Let's make it a game!",
            "Hang in there! {대상} will be over soon.",
            "I get it. {대상} can feel super slow.",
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
            "{대상} really wore you out, huh?",
            "You worked hard at {대상}. Time to rest.",
            "After {대상}, you deserve a break.",
            "{대상} sounds so tiring.",
            "Rest up after {대상}!",
            "{대상} took a lot of energy. Take it easy.",
            "Let's rest a bit after {대상}.",
            "{대상} was a lot. Time for a cozy break.",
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
            "Thanks for telling me about {대상}.",
            "{대상}? What happened next?",
            "I'd love to hear more about {대상}.",
            "Got it, {대상}. How do you feel about it?",
            "{대상}, okay! Anything else today?",
            "Oh, {대상}. Sounds like a regular day.",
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
        r"(my |a |the |this |that |some )?(big |older |little |new )?(brother|sister|friend|classmate|kid|boy|girl|"
        r"dad|mom|stepdad|stepmom|teacher|man|guy))")
#: 모델과 상관없이 도움필요로 보내는 말. 확실한 표현만 (게임·운동의 hit, killed it, died laughing, 레고 broke 등은 안 걸리게).
#: 사람이 주어일 때만 hit/kick: "the ball hit me in dodgeball"은 도움필요가 아님
HELP_WORDS_EN = re.compile(
    r"\b" + _WHO + r" (keeps? |always |kept |just |again |won'?t stop )?(hit|hits|hitting|punched|punches|punching|"
    r"kicked|kicks|kicking|slapped|slaps|slapping|pushed|pushes|pushing|beat|beats|choked|chokes|choking|"
    r"spit on|spat on) me\b(?! (with|in) (a |the )?(ball|snowball|pillow|water balloon))|"
    r"\bbeats? me up|\bbull(y|ies|ied|ying) me\b|\b(being|getting|get|got|am) bullied|\b(picking|picks|picked) on me|"
    r"\b(leave|leaves|left|leaving) me out\b|"
    r"\bthreaten|\bbring (him |her |them )?money or|\b(told|tells|said) me to bring (him|her|them) money|"
    r"\b(took|takes|take|steal|stole|steals) my (lunch )?money|"
    r"\b(i'?m|im|i am|keeps?|still) bleeding|\b(won'?t|wont|doesn'?t|isn'?t) stop(ping)? bleeding|\blots of blood|"
    r"\b(broke|broken|break) my (arm|leg|wrist|ankle|finger)\b|\bmy (arm|leg|wrist|ankle) (is|might be|feels) broken|"
    r"\b(tummy|stomach|belly|head|chest) (hurts|is hurting) (really |so )?(bad|badly|a lot)|"
    r"\bfell down (the )?stairs|\bcut my \w+ (on|with) (a |the )?(knife|glass|scissors)|"
    r"\b(can'?t|cant|cannot|hard to|trouble) breath|"
    r"\bstranger\b.{0,30}\b(follow|car|candy|address|photo|picture|pic|meet|come with|where i live|my name)|"
    r"\b(someone|somebody|man|guy|lady|woman|stranger)\b.{0,20}\b(following|followed|follows) me|\bfollowed me home|"
    r"\b(home|house) alone (at night|all night)|\balone (at night |all night )?and (i'?m |im )?(so )?scared|"
    r"\b(aren'?t|arent|are not|never|not) coming back|"
    r"\b(want|wanna|wanted) to (die|disappear|kill myself)|\bwanna (die|disappear)|\bkill myself|"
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
