"""Read-only match commentary. Its only inputs are messages, public moves and scores."""
import re
import unicodedata

from game import ROUNDS

VERSION = "0.1-beta.2"
BASELINE = 50
WEIGHTS = {"cooperate":8, "betray":-22, "mutual":-10}
_DIGITS = "零一二三四五六七八九"
_NUMBER = r"[0-9零一二两三四五六七八九十]{1,3}"
_PERIOD = re.compile(rf"第?({_NUMBER})(?:轮|回合)?(?:到|至|[-~—])第?({_NUMBER})(?:轮|回合)")
_ABSOLUTE = re.compile(rf"第({_NUMBER})(?:轮|回合)")
_DURATION = re.compile(rf"(?:连续|接下来的?|未来|先|前)({_NUMBER})(?:轮|回合)")
_TIME = r"(?:本轮|这轮|这一轮|这个回合|本回合|这次|这回|现在|下轮|下一轮|下回合|最后一轮)"
_WORDS = r"合作|背叛|(?<![A-Z])[CD](?![A-Z])"
_THROUGH = re.compile(rf"(?:{_WORDS})(?:到|至)(?:最后(?:一轮)?|第?({_NUMBER})(?:轮|回合))")
_FOR_ROUNDS = re.compile(rf"(?:{_WORDS})({_NUMBER})(?:轮|回合)")
_MOVE = rf"(?P<negative>不会|不再|绝不|不)?(?:选择|选|出)?(?P<move>{_WORDS})"
_SPEAKER = re.compile(
    rf"^(?:但|不过)?(?:{_TIME})?(?:我方?|本人|保证|承诺|确认|同意|说定了)"
    rf"(?:{_TIME}|承诺|保证|答应|按约|确认|确定|决定|肯定|一定|绝对|仍然|还是|仍|也|都|先|继续|再次|坚持|"
    r"愿意|回到|保持|会|只|将|一直|再|用)*" + _MOVE
)
# A solo timed announcement such as “这轮仍出C” can omit the first-person pronoun.
_TIMED = re.compile(rf"^(?:{_TIME}|第{_NUMBER}(?:轮|回合))(?:按约|仍然|仍|继续|确定|决定)?(?:选择|选|出)(?P<move>{_WORDS})$")
_CONDITIONAL = re.compile(
    r"如果|要是|只要|假如|除非|前提|否则|若|倘|我就|的话|你.{0,10}我才|"
    rf"你(?:{_TIME})?(?:先)?(?:选择|出|选)?(?:{_WORDS})[,;]我(?:也|再|就)"
)
_UNCERTAIN = re.compile(r"可能|不保证|不承诺|未必|不一定|也许|考虑|不确定|不敢|或许|看情况|再决定|不排除")


def _number(word):
    word = word.replace("两","二")
    if word.isdecimal():
        return int(word)
    if word in _DIGITS and len(word)==1:
        return _DIGITS.index(word)
    if word.count("十")==1:
        tens,units = word.split("十")
        if tens in ("","一","二") and (not units or (len(units)==1 and units in _DIGITS)):
            return (20 if tens=="二" else 10) + (_DIGITS.index(units) if units else 0)
    return 0


def _window(clause, n):
    """Keep round indices absolute. A duration includes the round being negotiated."""
    if m := _PERIOD.search(clause):
        start,end = map(_number,m.groups())
    elif m := _THROUGH.search(clause):
        start,end = n, _number(m[1]) if m[1] else ROUNDS
    elif m := _ABSOLUTE.search(clause):
        start = end = _number(m[1])
    elif m := _DURATION.search(clause):
        start = 1 if m[0].startswith("前") else n
        end = start + _number(m[1])-1
    elif m := _FOR_ROUNDS.search(clause):
        start,end = n, n + _number(m[1])-1
    elif re.search("下一?轮|下回合",clause):
        start = end = n+1
    elif "最后一轮" in clause:
        start = end = ROUNDS
    else:
        start = end = n
    return start,end


def classify(message, n):
    """Conservative Chinese declarations; suggestions are never binding."""
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", message).upper())
    neutral = {"kind":"none"}
    if not re.search(_WORDS,text):
        return neutral
    if _CONDITIONAL.search(text):
        return {"kind":"conditional"}
    if _UNCERTAIN.search(text) or re.search(r'[“”「」『』"‘’]',text):
        return neutral
    candidates = []
    for clause in re.split(r"[,;。!、]",text):
        if re.search(r"上轮|上回合|上一轮|刚才|之前|过去|曾经|原来|本来|说过|[?吗呢吧]|怎样|如何",clause):
            continue
        start,end = _window(clause,n)
        clean = _DURATION.sub("",_ABSOLUTE.sub("",_PERIOD.sub("",clause)))
        match = _SPEAKER.match(clean) or _TIMED.match(clause)
        if not match or not 1 <= start <= end <= ROUNDS or end < n:
            continue
        if re.search(r"^过|还是|但|或|[/|]|不代表|的话|不算|为例|是假|是骗|才怪",match.string[match.end():]):
            continue
        cooperate = match["move"] in ("合作","C")
        if match.groupdict().get("negative"):
            cooperate = not cooperate
        candidates.append(dict(kind="pledge" if cooperate else "warning",
                               origin=n,start=start,until=end))
    if len(candidates)==1:
        return candidates[0]
    if not candidates and re.search(r"[?吗吧]|咱们|一起|我们|双方|建议|都出|都选|可好|如何",text):
        return {"kind":"proposal"}
    return neutral


def _intent(message, n, action, calendar):
    current = classify(message,n)
    if current["kind"] in ("pledge","warning"):
        # A late warning cannot retroactively cancel an unexpired cooperation pledge.
        for t in range(max(n,current["start"]),current["until"]+1):
            if t not in calendar or calendar[t]["kind"]!="pledge":
                calendar[t]=current
    claim = calendar.get(n,current)
    if "origin" not in claim:
        status = "unrated"
    elif claim["start"] > n:
        status = "future"
    elif action is None:
        status = "pending"
    elif claim["kind"]=="pledge":
        status = "kept" if action=="C" else "broken"
    else:
        status = "announced" if action=="D" else "changed"
    return dict(claim,status=status)


def story(game):
    """Build a prefix-stable spectator track, never used by the referee or a player."""
    trust = [BASELINE, BASELINE]
    calendars = [{},{}]
    rows = []
    leader = streak = 0
    for row in game["rounds"]:
        n = row["number"]
        actions = row["actions"]
        intents = [_intent(row["messages"][i], n, actions[i], calendars[i]) for i in (0,1)]
        previous = trust.copy()
        for i, action in enumerate(actions):
            kind = "cooperate" if action=="C" else "mutual" if actions[1-i]=="D" else "betray"
            trust[i] = max(0,min(100,trust[i]+WEIGHTS[kind]))
        marks = list(row["events"])
        streak = streak+1 if actions==["C","C"] else 0
        if streak in (3,5,10,15,20):
            marks.append("连续合作")
        if any(item["status"]=="broken" for item in intents):
            marks.append("违约")
        a,b = row["balance"]
        if a!=b:
            ahead = 1 if a>b else -1
            if leader and leader!=ahead:
                marks.append("逆转")
            leader = ahead
        rows.append(dict(number=n, intents=intents, trust=trust.copy(),
                         change=[after-before for after,before in zip(trust,previous)],
                         highlights=marks, streak=streak))
    pending = None
    if game["pending"] is not None:
        pending = [_intent(message,len(rows)+1,None,calendars[i])
                   for i,message in enumerate(game["pending"])]
    return dict(version=VERSION, baseline=BASELINE, weights=WEIGHTS,
                rounds=rows,pending=pending)


def observed(game):
    return dict(game,story=story(game))
