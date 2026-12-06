"""card: one self-contained 1080x1350 HTML page of writing habits, built only from stats."""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Dict, List

from .. import REPO_URL
from ..errors import UserError
from ..store import Store, atomic_write, read_json

MAX_NEVER = 5
MAX_WORDS = 8


def _e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _num(value: float) -> str:
    return ("%.1f" % value).rstrip("0").rstrip(".") if value else "0"


def _sentence_label(median: float) -> str:
    """A predicate that reads after "you are"."""
    if median <= 8:
        return "short and sharp"
    if median <= 15:
        return "conversational"
    return "long and winding"


def _headline(median: float) -> str:
    if median <= 0:
        return "No sentences yet. Write a few posts first."
    unit = "word" if median == 1 else "words"
    return "%s, and you are <em>%s</em>." % (unit, _e(_sentence_label(median)))


def _humor_copy(humor: Dict[str, Any]) -> Dict[str, str]:
    annotated = int(humor.get("posts_annotated", 0) or 0)
    if not annotated:
        return {"big": "n/a", "line": "No jokes logged yet.", "sub": "Annotate a few posts to fill this in."}
    mean = float(humor.get("jokes_per_post_mean", 0) or 0)
    last = int((humor.get("positions") or {}).get("last", 0) or 0)
    pct = round(100 * last / annotated)
    line = "jokes per post." if mean else "jokes per post. Strictly business."
    if annotated < 3:
        sub = "from %d post%s" % (annotated, "" if annotated == 1 else "s")
    else:
        sub = "%d%% of posts end on one." % pct if pct else "No joke endings."
    return {"big": _num(mean), "line": line, "sub": sub}


def _dash_copy(rate: float) -> str:
    if not rate:
        return "Zero em dashes. Suspiciously human."
    return "em dashes per 1k words."


def _never_lines(phrases: List[str]) -> str:
    if not phrases:
        return '<p class="none">Nothing on the AI-cliche list yet. Keep it that way.</p>'
    rows = "".join(
        '<li><span class="lead">You\'ve never written</span> <b>&ldquo;%s&rdquo;</b><i>Not once.</i></li>'
        % _e(p) for p in phrases[:MAX_NEVER])
    return "<ul>%s</ul>" % rows


def _pet_words(words: List[str]) -> str:
    clean = [w.strip() for w in words if w and w.strip()][:MAX_WORDS]
    if not clean:
        return ""
    return "".join('<span class="w w%d">%s</span>' % (i % 4, _e(w)) for i, w in enumerate(clean))


def render(stats: Dict[str, Any], humor: Dict[str, Any], approved_words: List[str]) -> str:
    chat = stats.get("chat") or {}
    if not chat.get("messages"):
        for block in (stats.get("platforms") or {}).values():
            chat = block
            break
    sl = chat.get("sentence_len") or {}
    p10, p50, p90 = (float(sl.get(k, 0) or 0) for k in ("p10", "p50", "p90"))
    per_1k = chat.get("per_1k_words") or {}
    dash = float(per_1k.get("em_dash", 0) or 0)
    lower = round(100 * float(chat.get("lowercase_start_ratio", 0) or 0))
    hum = _humor_copy(humor or {})
    top = max(p90, 1.0)
    left = 100 * p10 / top
    mid = 100 * p50 / top
    pet_words = _pet_words(approved_words)
    pets = ('<section class="pets"><div class="h">Pet words</div><div class="ws">%s</div></section>'
            % pet_words) if pet_words else ""
    return _TEMPLATE.format(
        css=_CSS, p50=_e(_num(p50)), cap=_headline(p50),
        p10=_e(_num(p10)), p90=_e(_num(p90)),
        left="%.1f" % left, width="%.1f" % max(100 - left, 2), mid="%.1f" % mid,
        pets=pets, never=_never_lines(list(chat.get("never_used") or [])),
        hum_big=_e(hum["big"]), hum_line=_e(hum["line"]), hum_sub=_e(hum["sub"]),
        lower=lower, lower_line="of sentences start in lowercase." if lower else "Capitals every time.",
        dash_big=_e(_num(dash)), dash_line=_e(_dash_copy(dash)), repo=_e(REPO_URL))


_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#d9d2c3}
body{display:flex;justify-content:center;font-family:Georgia,'Iowan Old Style','Palatino Linotype',Palatino,'Times New Roman',serif;color:#16130f}
.card{position:relative;width:1080px;height:1350px;background:#f4efe3;overflow:hidden;padding:72px 80px 64px;display:flex;flex-direction:column}
.mono{font-family:ui-monospace,'SF Mono','JetBrains Mono',Menlo,Consolas,monospace}
.top{display:flex;justify-content:space-between;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:22px;letter-spacing:.18em;text-transform:uppercase}
.top b{background:#16130f;color:#f4efe3;padding:6px 14px;font-weight:700}
.hero{margin-top:34px;border-top:6px solid #16130f;padding-top:20px;position:relative}
.hero .kick{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:24px;letter-spacing:.14em;text-transform:uppercase}
.hero .num{font-size:300px;line-height:.78;font-weight:900;letter-spacing:-.06em;color:#e8420f;margin:14px 0 0 -10px}
.hero .row{display:flex;align-items:flex-end;gap:36px}
.hero .cap{font-size:52px;line-height:1.08;font-style:italic;padding-bottom:34px}
.hero .cap em{font-style:normal;font-weight:700;border-bottom:6px solid #e8420f}
.range{margin-top:22px;height:14px;background:#16130f1f;position:relative}
.range i{position:absolute;top:0;bottom:0;background:#16130f}
.range u{position:absolute;top:-10px;width:8px;height:34px;background:#e8420f}
.rl{display:flex;justify-content:space-between;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:20px;margin-top:14px;opacity:.75}
.pets{margin-top:30px}
.h{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:22px;letter-spacing:.16em;text-transform:uppercase;margin-bottom:16px}
.ws{display:flex;flex-wrap:wrap;gap:12px 16px}
.w{font-size:54px;font-weight:700;line-height:1;padding:8px 20px 12px;border:4px solid #16130f;border-radius:60px;display:inline-block}
.w0{background:#e8420f;color:#f4efe3;border-color:#e8420f;transform:rotate(-2deg)}
.w1{transform:rotate(1.5deg)}
.w2{font-style:italic;transform:rotate(-1deg)}
.w3{background:#16130f;color:#f4efe3;transform:rotate(2deg)}
.none{font-style:italic;font-size:30px;opacity:.7}
.never{margin:30px -80px 0;padding:26px 80px 18px;background:#16130f;color:#f4efe3;flex:1}
.never .h{color:#e8420f}
.never .sub{font-size:24px;font-style:italic;opacity:.7;margin:-8px 0 12px}
.never ul{list-style:none}
.never li{font-size:34px;line-height:1.2;padding:6px 0;border-bottom:1px solid #f4efe333;display:flex;align-items:baseline;gap:12px;white-space:nowrap}
.never li:last-child{border:0}
.never .lead{opacity:.65;font-style:italic}
.never b{font-weight:700;color:#fff}
.never i{margin-left:auto;color:#e8420f;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:20px;letter-spacing:.1em;text-transform:uppercase;font-style:normal}
.never .none{color:#f4efe3}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:0;margin:0 -80px;background:#e8420f;color:#16130f}
.cell{padding:26px 28px 24px 80px;border-right:3px solid #16130f}
.cell:nth-child(2){padding-left:28px}
.cell:last-child{border:0;padding-left:28px}
.cell .v{font-size:84px;font-weight:900;line-height:.9;letter-spacing:-.04em}
.cell .v small{font-size:44px;letter-spacing:0}
.cell .l{font-size:23px;line-height:1.15;margin-top:8px;font-style:italic}
.cell .s{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:16px;margin-top:8px;line-height:1.25}
.foot{margin:auto -80px -64px;padding:20px 80px;background:#16130f;color:#f4efe3;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:20px;display:flex;justify-content:center;letter-spacing:.04em;border-top:3px solid #f4efe3}
"""

_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=1080">
<title>My writing voice - soundslikeme</title>
<style>{css}</style>
</head>
<body>
<main class="card">
  <div class="top"><span>Your writing, wrapped</span><b>soundslikeme</b></div>
  <section class="hero">
    <div class="kick">Typical sentence</div>
    <div class="row"><div class="num">{p50}</div>
    <div class="cap">{cap}</div></div>
    <div class="range"><i style="left:{left}%;width:{width}%"></i><u style="left:{mid}%"></u></div>
    <div class="rl"><span>shortest 10%: {p10}</span><span>longest 10%: {p90}</span></div>
  </section>
  {pets}
  <section class="never"><div class="h">Never written</div><p class="sub">AI favourites you've never used</p>{never}</section>
  <section class="grid">
    <div class="cell"><div class="v">{hum_big}</div><div class="l">{hum_line}</div><div class="s">{hum_sub}</div></div>
    <div class="cell"><div class="v">{lower}<small>%</small></div><div class="l">{lower_line}</div></div>
    <div class="cell"><div class="v">{dash_big}</div><div class="l">{dash_line}</div></div>
  </section>
  <footer class="foot">made with soundslikeme &middot; {repo}</footer>
</main>
</body>
</html>
"""


def _cmd_card(args: Any) -> int:
    store = Store()
    store.require_init()
    stats = read_json(store.stats)
    if stats is None:
        raise UserError("no stats yet. Run: soundslikeme stats")
    words = [w.strip() for w in (args.words or "").split(",") if w.strip()]
    humor = (stats.get("humor") or {}).get("all") or {}
    out = Path(args.out) if args.out else store.share_dir / "card.html"
    atomic_write(out, render(stats, humor, words))
    print(out)
    return 0


def register(subparsers: Any) -> None:
    p = subparsers.add_parser("card", help="make a shareable 1080x1350 card of your writing habits")
    p.add_argument("--words", default="", help="comma-separated pet words you are happy to show")
    p.add_argument("--out", default=None, help="output file (default: share/card.html in the store)")
    p.set_defaults(func=_cmd_card)
