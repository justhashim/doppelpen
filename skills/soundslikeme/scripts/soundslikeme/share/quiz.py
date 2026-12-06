"""quiz: "can you tell which one is mine?" Three real posts plus one AI draft, shuffled."""
from __future__ import annotations

import base64
import html
import random
from pathlib import Path
from typing import Any, List

from .. import drafts, posts, redact
from ..errors import UserError
from ..importers import Post
from ..store import Store, atomic_write

LABELS = "ABCD"


def render(real: List[Post], generated: str, seed: int) -> str:
    if len(real) != 3:
        raise UserError("the quiz needs exactly 3 real posts, got %d" % len(real))
    # The page is sent to friends: redact like every other text that leaves the store.
    items = [(redact.redact(p.text)[0], False) for p in real] + [(redact.redact(generated)[0], True)]
    random.Random(seed).shuffle(items)
    answer = next(i for i, (_, is_ai) in enumerate(items) if is_ai)
    token = base64.b64encode(("%s:%d" % (LABELS[answer], seed)).encode("ascii")).decode("ascii")
    cards = "".join(
        '<button class="opt" type="button" data-i="%d"><span class="tag">%s</span>'
        '<span class="body">%s</span></button>' % (i, LABELS[i], html.escape(text))
        for i, (text, _) in enumerate(items))
    return _TEMPLATE.format(cards=cards, token=token)


_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Which one is the robot?</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#f4efe3;color:#16130f;font:18px/1.5 Georgia,'Iowan Old Style',serif}}
main{{max-width:640px;margin:0 auto;padding:28px 18px 48px}}
h1{{font-size:30px;line-height:1.1;margin:0 0 8px}}
p.lede{{margin:0 0 22px;opacity:.8}}
.opt{{display:block;width:100%;text-align:left;font:inherit;color:inherit;background:#fff;border:3px solid #16130f;border-radius:10px;padding:16px;margin:0 0 14px;cursor:pointer}}
.opt:hover,.opt:focus-visible{{border-color:#e8420f;outline:none}}
.tag{{display:inline-block;background:#16130f;color:#f4efe3;font:700 14px ui-monospace,Menlo,monospace;padding:2px 9px;border-radius:4px;margin-bottom:8px}}
.body{{display:block;white-space:pre-wrap;overflow-wrap:anywhere}}
.opt.ai{{border-color:#e8420f;background:#fff1ec}}
.opt.mine{{border-style:dashed}}
.opt:disabled{{cursor:default;color:inherit}}
#result{{font-size:22px;font-weight:700;margin:18px 0 0;min-height:1.5em}}
footer{{margin-top:30px;font:14px ui-monospace,Menlo,monospace;opacity:.6}}
</style>
</head>
<body>
<main>
<h1>Can you tell which one is mine?</h1>
<p class="lede">Three of these I wrote. One is an AI trying to sound like me. Tap the one you think is the AI.</p>
<div id="opts" data-a="{token}">{cards}</div>
<p id="result" role="status" aria-live="polite"></p>
<footer>made with soundslikeme</footer>
</main>
<script>
(function(){{
var box=document.getElementById('opts'),res=document.getElementById('result');
var key=atob(box.getAttribute('data-a')).split(':')[0].charCodeAt(0)-65;
var opts=box.querySelectorAll('.opt');
opts.forEach(function(b){{b.addEventListener('click',function(){{
var pick=+b.getAttribute('data-i');
opts.forEach(function(o,i){{o.disabled=true;o.classList.add(i===key?'ai':'mine');}});
var letter=String.fromCharCode(65+key);
res.textContent=pick===key?'Yes! '+letter+' was the AI.':'Nope. '+letter+' was the AI.';
}});}});
}})();
</script>
</body>
</html>
"""


def _cmd_quiz(args: Any) -> int:
    store = Store()
    store.require_init()
    ids = [i.strip() for i in args.real.split(",") if i.strip()]
    if len(set(ids)) != 3:
        raise UserError("--real needs exactly 3 different post ids")
    by_id = {p.id: p for p in posts.confirmed(store)}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise UserError("not a confirmed post: %s" % ", ".join(missing))
    if drafts.get(store, args.generated) is None:
        raise UserError("no draft with id: %s" % args.generated)
    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1 << 31)
    page = render([by_id[i] for i in ids], drafts.read_current(store, args.generated), seed)
    out = Path(args.out) if args.out else store.share_dir / "quiz.html"
    atomic_write(out, page)
    print(out)
    return 0


def register(subparsers: Any) -> None:
    p = subparsers.add_parser("quiz", help="make a 'which one is mine?' quiz to send to friends")
    p.add_argument("--real", required=True, help="three confirmed post ids, comma-separated")
    p.add_argument("--generated", required=True, help="draft id of the AI-written text")
    p.add_argument("--out", default=None, help="output file (default: share/quiz.html in the store)")
    p.add_argument("--seed", type=int, default=None, help="shuffle seed (for repeatable order)")
    p.set_defaults(func=_cmd_quiz)
