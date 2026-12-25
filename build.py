"""Publish step for the teach site. It fixes links in the mirrored pages, gives every page the shared
bar, dark theme and tracker, puts each course's notes, drills and end-sem scope on its course map,
and writes the landing page index.html.

The landing page is short on purpose (user, 2026-11-29: the old one listed all 158 pages and was
overwhelming). It holds today's plan items, one row per course and a folded study record. Everything
else about a course lives on its course map, which every page's bar links to."""
import html, os, re, datetime, urllib.parse, glob, json

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
SEM = "Monsoon 2026"
NOTES_RE = re.compile(r'(?:\.\./)+Notes/Monsoon%202026%20-%201/')

def title_of(path, default):
    try:
        t = re.search(r'<title>(.*?)</title>', open(path, encoding='utf8').read(), re.S)
        return html.unescape(t.group(1).strip()) if t else default
    except OSError:
        return default

def write_keep(path, text):
    st = os.stat(path)
    open(path, 'w', encoding='utf8').write(text)
    os.utime(path, (st.st_atime, st.st_mtime))

def esc(s): return html.escape(s, quote=True)
def href(p): return p if p.startswith('#') else urllib.parse.quote(p)
def jsdata(x): return json.dumps(x, ensure_ascii=False).replace('</', '<\\/')

# Semesters. The current site (Monsoon 2026) is the root. Each other semester is a folder named like
# "spring-2027" (publish.sh mirrors its notes into <folder>/notes/<course>/) with its own page,
# <folder>/index.html, written in step 5b. Both kinds of page carry a semester switch.
SEM_DIRS = sorted((d for d in os.listdir('.') if re.fullmatch(r'[a-z]+-\d{4}', d) and os.path.isdir(d)),
                  key=lambda d: (d[-4:], d.split('-')[0] != 'spring'))
def sem_label(d): return d.split('-')[0].title() + ' ' + d[-4:]
SEM_DATES = {'spring-2027': 'Classes 11 Jan · mid-terms 1–8 Mar · end-terms 3–13 May 2027'}
COURSE_NAMES = {'ECO1001': 'Principles of Microeconomics', 'ECO1002': 'Principles of Macroeconomics'}   # semester pages show the name beside the code

courses = sorted(d for d in os.listdir('.') if os.path.isfile(os.path.join(d, 'index.html')) and d not in SEM_DIRS)

# 1. rewrite links to the notes folder (they point outside the repo in the source tree)
for c in courses:
    for f in glob.glob(f'{c}/**/*.html', recursive=True):
        depth = f.count('/')
        s = open(f, encoding='utf8').read()
        n = NOTES_RE.sub('../' * depth + 'notes/', s)
        if n != s:
            write_keep(f, n)

# the day plan sits at the root here, so its notes links lose the "../"
if os.path.exists('plan.html'):
    s = open('plan.html', encoding='utf8').read()
    n = NOTES_RE.sub('notes/', s)
    if n != s:
        write_keep('plan.html', n)

# 1b. each course map links the day plan as "../index.html", which is the plan in the source
# tree but the landing page here (the plan is published as plan.html)
for c in courses:
    f = f'{c}/index.html'
    s = open(f, encoding='utf8').read()
    n = s.replace('href="../index.html"', 'href="../plan.html"')
    if n != s:
        write_keep(f, n)

# 2. The day plan's data: plan.html carries its days, tests, tick key and the end-sem scope as JSON
# (written by plan.py, the one home of exam dates and scope). The browser picks the viewer's local
# date, so a page built on Monday still shows Thursday on Thursday.
plan_json, plan_data = 'null', {}
if os.path.exists('plan.html'):
    m = re.search(r'<script type="application/json" id="plan-data">(.*?)</script>', open('plan.html', encoding='utf8').read(), re.S)
    if m:
        plan_data = json.loads(m.group(1).replace('<\\/', '</'))  # fail the build here, not in the browser
        plan_json = m.group(1)
SCOPE = plan_data.get('scope', {})              # end-sem scope in words, per course
PLAN_COURSES = plan_data.get('courses', [])     # courses on the day plan
OFF = {p for v in plan_data.get('off', {}).values() for p in v}   # lessons not on the end-sem
NOTES_OFF = plan_data.get('notes_off', {})      # note filename prefixes not on the end-sem
NOTES_OFF_LABEL = plan_data.get('notes_off_label', {})   # heading of that fold, where "Not on the end-sem" is not true
EXAMS = plan_data.get('exams', [])
today = datetime.date.today().isoformat()

# 3. Gather each course's pages.
# A lesson is labelled "7 · The use of force" (its card shows the course). A note is labelled from its
# filename, which carries the week and the reading ("W05 Bedjaoui - Expediency in ICJ decisions");
# its <title> is often an invented name ("Chance on Trial") and is used only when the filename has no
# topic ("Slides 1-2"). A reading with both a drill and a read-through page is one row.
REVISION_RE = re.compile(r'cheat sheet|formula sheet|revision|crash course|study guide|course drill|exam guide|viva', re.I)
TAG_RE = re.compile(r'^(W\d+(?:-\d+)?|B\d+[a-z]?|Py\d+(?:-\d+)?|Slides \d+(?:-\d+)?|Tut)(?:\s+(.*))?$')

def strip_course(t, c):
    t = re.sub(rf'^{re.escape(c)}\s*·\s*', '', t)
    return re.sub(rf'\s*\|\s*{re.escape(c)}$', '', t)

def natural(p):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', os.path.basename(p))]

def dash(s): return re.sub(r'(?<=\d)-(?=\d)', '–', s)

def note_rows(c, base='notes'):
    """Rows for the course map: [{tag, label, pages: [(kind, path)], revision, off}], in filename order."""
    rows, by_key = [], {}
    for f in sorted(glob.glob(f'{base}/{c}/*.html'), key=natural):
        stem = os.path.basename(f)[:-5]
        rest = re.sub(rf'^{re.escape(c)}\s+', '', stem)
        m = TAG_RE.match(rest)
        tag, body = (m.group(1), m.group(2) or '') if m else ('', rest)
        title = strip_course(title_of(f, ''), c)
        title = re.sub(r'\s*\((?:FAC|INT|DOM)[^)]*\)$', '', title)
        drill = bool(re.search(r'\bdrill$', stem, re.I) or re.search(r'\bdrill$', title, re.I))
        base = re.sub(r'\s+drill$', '', body, flags=re.I)
        label = base.replace(' - ', ' — ') if base else (title or stem)
        sheet = bool(REVISION_RE.search(stem + ' ' + title))
        kind = 'drill' if drill else 'sheet' if sheet else 'notes'
        key = (tag, base.lower())
        if base and key in by_key:
            by_key[key]['pages'].append((kind, f))
            continue
        row = dict(tag=dash(tag), label=label, pages=[(kind, f)],
                   revision=sheet or bool(re.match(r'W\d+-\d+$', tag)),
                   off=any(stem.startswith(p) for p in NOTES_OFF.get(c, [])))
        rows.append(row)
        if base:
            by_key[key] = row
    for r in rows:  # a drill teaches in rounds; it opens first, its read-through is the second link
        r['pages'].sort(key=lambda kp: kp[0] != 'drill')
    return rows

LI_RE = re.compile(r'<li\b(?:(?!</li>).)*?</li>', re.S)

def parse_map(c):
    """The course map's tick store: its localStorage key and which box (data-k) is which lesson."""
    s = open(f'{c}/index.html', encoding='utf8').read()
    k = re.search(r'const KEY = "([^"]+)"', s)
    items = {}
    for li in LI_RE.finditer(s):
        mk = re.search(r'<input type="checkbox" data-k="([^"]+)"', li.group(0))
        ml = re.search(r'href="(lessons/[^"#]+)"', li.group(0))
        if mk and ml:
            items[mk.group(1)] = f'{c}/' + urllib.parse.unquote(ml.group(1))
    return {'key': k.group(1), 'items': items} if k and items else None

COURSE, TITLES = {}, {'plan.html': 'Day plan'}
for c in courses:
    lessons = []
    for f in sorted(glob.glob(f'{c}/lessons/*.html')):
        num = re.match(r'(\d+)-', os.path.basename(f))
        lessons.append((f, (num.group(1).lstrip('0') or '0') + ' · ' + strip_course(title_of(f, os.path.basename(f)), c)))
    refs = [(f, strip_course(title_of(f, os.path.basename(f)), c)) for f in sorted(glob.glob(f'{c}/reference/*.html'))]
    rows = note_rows(c)
    cmap = parse_map(c)
    COURSE[c] = dict(lessons=lessons, refs=refs, rows=rows, map=cmap)
    TITLES[f'{c}/index.html'] = f'{c} course map'
    TITLES.update(dict(lessons)); TITLES.update(dict(refs))
    for r in rows:
        for kind, f in r['pages']:
            TITLES[f] = (r['tag'] + ' ' if r['tag'] else '') + r['label'] + (f' · {kind}' if len(r['pages']) > 1 else '')
    if cmap:
        missing = [f for f, _ in lessons if f not in cmap['items'].values()]
        for f in missing:
            print('  NOT ON ITS COURSE MAP (add it to the map):', f)
    else:
        print(f'  {c}: no tick store found on the course map; lessons count as done from their quiz only')

SEM_COURSES = {}   # semester folder -> {course: rows}
for d in SEM_DIRS:
    SEM_COURSES[d] = {c: note_rows(c, f'{d}/notes') for c in sorted(os.listdir(f'{d}/notes')) if os.path.isdir(f'{d}/notes/{c}')} if os.path.isdir(f'{d}/notes') else {}
    for c, rows in SEM_COURSES[d].items():
        for r in rows:
            for kind, f in r['pages']:
                TITLES[f] = f'{c} ' + (r['tag'] + ' ' if r['tag'] else '') + r['label'] + (f' · {kind}' if len(r['pages']) > 1 else '')

def sem_switch(cur):
    """Links to every semester's page; cur is '' (the root) or a semester folder."""
    up = '../' if cur else ''
    out = []
    for d, label in [('', SEM)] + [(x, sem_label(x)) for x in SEM_DIRS]:
        if d == cur:
            out.append(f'<b aria-current="page">{esc(label)}</b>')
        else:
            out.append(f'<a href="{href(up + (d + "/" if d else "") + "index.html")}">{esc(label)}</a>')
    return '<p class="sems">Semester: ' + ' · '.join(out) + '</p>'

# 4. Fonts: reuse the @font-face rules (data: URIs) from the day plan so the page works offline
fonts = ''
if os.path.exists('plan.html'):
    fonts = ''.join(re.findall(r'@font-face\s*\{.*?\}', open('plan.html', encoding='utf8').read(), re.S))

# Tracking. Every published page except the landing page records, in this browser only (localStorage
# key teach-track-v1): visits, active minutes per day, and each finished lesson quiz (score and date).
# Active time counts only while the tab is visible and the reader did something in the last 3 minutes.
# A quiz is finished when every question in the page's kit quizzes is answered.
# teachTrack.auto(plan) ticks a day-plan item from these records by the item's "auto" rule (plan.py
# box()). teachTrack.syncMap(map) ticks a lesson's box on its course map once its quiz is finished.
# Both leave alone an item or box that was ever ticked or unticked by hand.
TRACK_JS = r"""(function(){"use strict";
var K="teach-track-v1",P=__PATH__;
function rd(){try{var s=JSON.parse(localStorage.getItem(K)||"{}");return s&&typeof s==="object"?s:{}}catch(e){return{}}}
function wr(s){try{localStorage.setItem(K,JSON.stringify(s));return true}catch(e){return false}}
function pad(x){return String(x).padStart(2,"0")}
function day(t){t=t||new Date();return t.getFullYear()+"-"+pad(t.getMonth()+1)+"-"+pad(t.getDate())}
function upd(fn){var s=rd();s.v=1;s.pages=s.pages||{};s.days=s.days||{};var pg=s.pages[P]=s.pages[P]||{visits:0,secs:0};fn(s,pg);wr(s)}
function quizDays(pages,p){return((pages[p]||{}).quiz||[]).map(function(a){return a.d})}
function auto(plan){
  var T=rd(),st={};try{st=JSON.parse(localStorage.getItem(plan.key)||"{}")||{}}catch(e){st={}}
  var pages=T.pages||{},days=T.days||{},done=T.auto||{},changed=false;
  function ok(a,date){
    if(a.lessons)return a.lessons.length>0&&a.lessons.every(function(p){return quizDays(pages,p).some(function(d){return!a.since||d>=date})});
    if(a.course){
      var lp=a.course+"/lessons/",np="notes/"+a.course+"/",p,d,q,s;
      for(p in pages)if(p.indexOf(lp)===0&&quizDays(pages,p).some(function(d){return d>=date}))return true;
      for(d in days)if(d>=date){s=0;for(q in(days[d].pages||{}))if(q.indexOf(np)===0)s+=days[d].pages[q];if(s>=300)return true}
    }
    return false}
  plan.days.forEach(function(D){D.items.forEach(function(it){
    if(it.auto&&!(it.k in st)&&ok(it.auto,D.date)){st[it.k]=true;done[it.k]=1;changed=true}})});
  if(changed){try{localStorage.setItem(plan.key,JSON.stringify(st))}catch(e){}T.auto=done;wr(T)}
  return done}
function syncMap(m){
  if(!m||!m.key||!m.items)return{};
  var pages=rd().pages||{},st={},ch=false,k;
  try{st=JSON.parse(localStorage.getItem(m.key)||"{}")}catch(e){}
  if(!st||typeof st!=="object")st={};
  for(k in m.items)if(!(k in st)&&quizDays(pages,m.items[k]).length){st[k]=true;ch=true}
  if(ch){try{localStorage.setItem(m.key,JSON.stringify(st))}catch(e){}}
  return st}
window.teachTrack={key:K,read:rd,write:wr,day:day,auto:auto,syncMap:syncMap};
if(!P)return;
upd(function(s,pg){var n=Date.now();pg.visits++;pg.first=pg.first||n;pg.last=n});
var seen=Date.now(),last=Date.now();
["pointerdown","keydown","scroll","wheel","touchstart","input"].forEach(function(e){addEventListener(e,function(){seen=Date.now()},{passive:true,capture:true})});
setInterval(function(){var n=Date.now(),dt=Math.min(n-last,20000);last=n;
  if(document.visibilityState!=="visible"||n-seen>180000)return;
  var sec=Math.round(dt/1000);
  upd(function(s,pg){var d=day(),D=s.days[d]=s.days[d]||{secs:0,pages:{}};pg.secs+=sec;D.secs+=sec;D.pages[P]=(D.pages[P]||0)+sec})},15000);
var finished=false;
document.addEventListener("click",function(e){
  if(finished||!(e.target.closest&&e.target.closest("[data-quiz] .opt")))return;
  setTimeout(function(){
    var qs=[].slice.call(document.querySelectorAll("[data-quiz] .quiz-q"));
    if(!qs.length||qs.some(function(q){return!q.querySelector(".opt:disabled")}))return;
    finished=true;
    var wrong=qs.filter(function(q){return q.querySelector(".opt.wrong")}).length;
    upd(function(s,pg){pg.quiz=(pg.quiz||[]).concat([{t:Date.now(),d:day(),r:qs.length-wrong,n:qs.length}]).slice(-20)})},0)});
})();"""

def track_js(path):
    return TRACK_JS.replace('__PATH__', json.dumps(path))

# 5. The landing page. Rows are pre-rendered; the browser fills in progress and countdowns from the
# records, and orders the courses by their next test.
def date_label(e):
    return f'{datetime.date.fromisoformat(e["date"]):%a %-d %b}' + (f' {e["time"]}' if e.get('time') else '')

exam_by = {}
for e in EXAMS:
    exam_by.setdefault(e['course'], []).append(e)

def next_exam(c):
    return next((e for e in exam_by.get(c, []) if e['date'] >= today), None)

def course_li(c):
    d = COURSE[c]
    x = next_exam(c)
    if exam_by.get(c):
        test = f'<span class="test"{"" if x else " hidden"}>' + (f'{esc(x["what"])} · {esc(date_label(x))}' if x else '') + '</span>'
    else:
        test = '<span class="chip">Not on the day plan</span>' if c not in PLAN_COURSES else ''
    return (f'<li class="card course" data-c="{esc(c)}"><div class="ctop"><h3><a class="code" href="{href(c + "/index.html")}">{esc(c)}</a></h3>{test}</div>'
            '<div class="meter" aria-hidden="true"><i class="d"></i><i class="o"></i></div>'
            f'<p class="tally">{len(d["lessons"])} lessons</p><p class="cont" hidden></p></li>')

order = sorted(courses, key=lambda c: ((next_exam(c) or {}).get('date', '9999-12-31'), c not in PLAN_COURSES, c))
first = next((e for e in sorted(EXAMS, key=lambda e: e['date']) if e['date'] >= today), None)
next_line = (f'Next test: <b>{esc(first["course"])} {esc(first["what"])}</b> · {esc(date_label(first))}' if first else 'No dated test ahead.')
SITE = {'courses': [{'c': c, 'href': f'{c}/index.html', 'map': COURSE[c]['map'], 'inplan': c in PLAN_COURSES,
                     'lessons': [f for f, _ in COURSE[c]['lessons']], 'off': sorted(f for f, _ in COURSE[c]['lessons'] if f in OFF)}
                    for c in courses],
        'titles': TITLES}
total = sum(len(d['lessons']) + len(d['refs']) + sum(len(r['pages']) for r in d['rows']) for d in COURSE.values())

PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Teach · __SEM__</title>
<style>
__FONTS__
:root { --bg:#f8efd9; --surface:#fff; --ink:#111; --muted:#4a443b; --accent:#e23a28; --accent-soft:#ffd9cf;
  --bw:3px; --sh:5px 5px 0 var(--ink); --r:10px;
  --display:"Archivo Black","Arial Black",sans-serif; --body:"Inter","Helvetica Neue",Arial,sans-serif; color-scheme:light; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:16px/1.55 var(--body); }
main { max-width:72rem; margin:0 auto; padding:1.6rem 1rem 3rem; }
h1 { font:2.4rem/1.05 var(--display); margin:0 0 .4rem; text-wrap:balance; }
h2 { font:1.35rem/1.2 var(--display); margin:0; text-wrap:balance; }
h3 { font:700 .78rem/1.2 var(--body); text-transform:uppercase; letter-spacing:.07em; margin:0 0 .7rem; color:var(--muted); }
p { text-wrap:pretty; }
a { color:var(--ink); text-decoration-thickness:2px; text-underline-offset:3px; }
a:hover, a:focus-visible { background:var(--accent-soft); outline:none; }
[hidden] { display:none !important; }
.card { background:var(--surface); border:var(--bw) solid var(--ink); border-radius:var(--r); box-shadow:var(--sh); padding:1rem 1.2rem; min-width:0; }
@supports (corner-shape: squircle) { .card, .btn { corner-shape:squircle; border-radius:18px; } }

/* Head */
.head { display:flex; flex-wrap:wrap; gap:.8rem 1.4rem; align-items:flex-end; justify-content:space-between; margin:0 0 1.4rem; }
.lede { margin:0; color:var(--muted); font-size:1.05rem; font-variant-numeric:tabular-nums; }
.lede b { color:var(--ink); }
.sems { margin:0 0 .5rem; font-weight:600; }
.sems b { color:var(--accent); }
.btn { display:inline-flex; align-items:center; min-height:44px; padding:.45rem 1.1rem; border:var(--bw) solid var(--ink); border-radius:var(--r);
  background:var(--accent); color:var(--surface); font-weight:700; text-decoration:none; box-shadow:3px 3px 0 var(--ink); }
.btn:hover, .btn:focus-visible { background:#c92f1f; }
.btn:focus-visible { outline:3px solid var(--ink); outline-offset:3px; }

/* Today and courses, side by side; one column on a narrow screen */
.grid { display:grid; grid-template-columns:minmax(0, 1.4fr) minmax(0, 1fr); gap:1.4rem; align-items:start; margin-bottom:1.4rem; }
@media (max-width:60rem) { .grid { grid-template-columns:minmax(0, 1fr); } }

/* Today */
.today h2 { display:flex; flex-wrap:wrap; gap:.3rem .8rem; align-items:baseline; margin-bottom:.5rem; }
.today h2 .when { font:500 .95rem var(--body); color:var(--muted); }
.tasks { list-style:none; padding:0; margin:0 -.6rem; display:grid; gap:.2rem; }
.tasks label { display:grid; grid-template-columns:26px 5.2rem 1fr; gap:.6rem; align-items:start; padding:.5rem .6rem; min-height:44px; cursor:pointer; border-radius:8px; }
.tasks input { width:20px; height:20px; margin:.15rem 0 0; accent-color:var(--accent); cursor:pointer; }
.tasks .tag { font:700 .75rem/1.9 var(--body); letter-spacing:.04em; }
.tasks li.extra .tag { color:var(--muted); }
.tasks li.next label { background:var(--accent-soft); }
.tasks li.done .body, .tasks li.done .body a { text-decoration:line-through; color:var(--muted); }
.auto-mark { display:inline-block; margin-left:.4rem; font:700 .68rem/1 var(--body); letter-spacing:.05em; text-transform:uppercase; border:1.5px solid currentColor; border-radius:4px; padding:.15rem .3rem; text-decoration:none; vertical-align:1px; }
.today .foot { margin:.8rem 0 0; font-size:.9rem; color:var(--muted); }
.today .foot a { font-weight:600; }
.today .foot + .foot { margin-top:.3rem; font-size:.82rem; }
@media (max-width:30rem) { .tasks label { grid-template-columns:26px 1fr; } .tasks .body { grid-column:2; } }

/* Courses: the whole card opens the course map */
.side .label { font:700 .78rem/1.2 var(--body); text-transform:uppercase; letter-spacing:.07em; color:var(--muted); margin:.15rem 0 .7rem; }
.clist { list-style:none; margin:0; padding:0; display:grid; gap:1rem; }
.course { position:relative; padding:.8rem 1.1rem .85rem; }
.course:hover { background:color-mix(in srgb, var(--accent-soft) 45%, var(--surface)); }
.course:has(.code:focus-visible) { outline:3px solid var(--accent); outline-offset:3px; }
.ctop { display:flex; flex-wrap:wrap; gap:.35rem .6rem; align-items:center; justify-content:space-between; margin-bottom:.55rem; }
.course h3 { margin:0; font:1.3rem/1.15 var(--display); letter-spacing:0; text-transform:none; color:var(--ink); }
.course .code { text-decoration:none; }
.course .code:hover, .course .code:focus-visible { background:none; }
.course .code::after { content:""; position:absolute; inset:0; }
.chip, .test { font:600 .76rem/1.2 var(--body); border:2px solid var(--ink); border-radius:6px; padding:.28rem .45rem; font-variant-numeric:tabular-nums; }
.test b { font-weight:700; margin-left:.35rem; }
.test.soon { background:var(--ink); color:var(--bg); }
.chip { color:var(--muted); border-color:var(--muted); }
.meter { display:flex; height:12px; border:2px solid var(--ink); border-radius:999px; overflow:hidden; background:var(--bg); }
.meter i { display:block; height:100%; width:0; }
.meter .d { background:var(--ink); }
.meter .o { background:var(--accent); }
.tally { font-size:.85rem; color:var(--muted); margin:.4rem 0 0; font-variant-numeric:tabular-nums; }
.cont { position:relative; z-index:1; width:fit-content; max-width:100%; font-size:.88rem; color:var(--muted); margin:.3rem 0 0; overflow-wrap:anywhere; }
.cont a { font-weight:600; }

/* Study record, folded */
.record { padding:0; margin-bottom:1rem; }
.record summary { list-style:none; cursor:pointer; display:flex; flex-wrap:wrap; align-items:center; gap:.2rem .8rem; min-height:52px; padding:.7rem 1.2rem; border-radius:var(--r); }
.record summary::-webkit-details-marker { display:none; }
.record summary::before { content:""; width:.5rem; height:.5rem; border-right:2.5px solid var(--ink); border-bottom:2.5px solid var(--ink); transform:rotate(-45deg); margin:0 .2rem 0 .1rem; }
.record[open] summary::before { transform:rotate(45deg); }
.record summary:focus-visible { outline:3px solid var(--accent); outline-offset:2px; }
.record .rt { font:1.1rem/1.2 var(--display); }
.record .rs { font-size:.88rem; color:var(--muted); font-variant-numeric:tabular-nums; }
.record .inner { padding:0 1.2rem 1.2rem; display:grid; gap:1.4rem; }
.stats { display:grid; grid-template-columns:repeat(auto-fit, minmax(12rem, 1fr)); gap:1rem; }
.stat { border:2px solid var(--ink); border-radius:var(--r); padding:.7rem .85rem; display:flex; flex-direction:column; gap:.1rem; }
.stat h3 { margin:0; }
.stat .big { font:1.8rem/1.15 var(--display); font-variant-numeric:tabular-nums; }
.stat .big small { font:600 .9rem var(--body); color:var(--muted); margin-left:.25rem; }
.stat .sub { font-size:.82rem; color:var(--muted); }
.bar { height:10px; border:2px solid var(--ink); border-radius:999px; overflow:hidden; margin:.3rem 0 .1rem; background:var(--bg); }
.bar i { display:block; height:100%; width:0; background:var(--accent); }
.rgrid { display:grid; grid-template-columns:minmax(0, 1.3fr) minmax(0, 1fr); gap:1.4rem; align-items:start; }
@media (max-width:52rem) { .rgrid { grid-template-columns:minmax(0, 1fr); } }
.chart { position:relative; }
.cols { display:grid; grid-template-columns:repeat(14, minmax(0, 1fr)); gap:4px; height:130px; align-items:end; border-bottom:2px solid var(--ink); position:relative; }
.cols .gl { position:absolute; left:0; right:0; border-top:1px dashed color-mix(in srgb, var(--ink) 25%, transparent); pointer-events:none; }
.cols .gl span { position:absolute; right:0; top:-1.1rem; font:500 .7rem var(--body); color:var(--muted); }
.col { position:relative; height:100%; display:flex; align-items:flex-end; cursor:default; outline:none; }
.col::after { content:""; position:absolute; inset:-4px -2px; }
.col .b { width:100%; background:var(--ink); border-radius:4px 4px 0 0; min-height:0; }
.col .pl { position:absolute; left:-1px; right:-1px; height:0; border-top:3px solid var(--accent); }
.col.pre .b { background:transparent; }
.col.today .b { background:var(--accent); }
.col:hover .b, .col:focus-visible .b { outline:2px solid var(--accent); outline-offset:1px; }
.xl { display:grid; grid-template-columns:repeat(14, minmax(0, 1fr)); gap:4px; font:500 .68rem/1.4 var(--body); color:var(--muted); text-align:center; margin-top:.25rem; font-variant-numeric:tabular-nums; }
.legend { display:flex; flex-wrap:wrap; gap:.3rem 1rem; font-size:.8rem; color:var(--muted); margin:.6rem 0 0; }
.legend i { display:inline-block; width:12px; height:12px; border-radius:3px; background:var(--ink); vertical-align:-1px; margin-right:.35rem; }
.legend i.pl { height:0; border-top:3px solid var(--accent); border-radius:0; vertical-align:3px; background:none; }
.tip { position:absolute; z-index:5; pointer-events:none; background:var(--ink); color:var(--bg); font:500 .8rem/1.35 var(--body); padding:.4rem .55rem; border-radius:6px; white-space:nowrap; transform:translate(-50%, -100%); display:none; }
.empty { font-size:.88rem; color:var(--muted); margin:.4rem 0 0; }
.recent { list-style:none; margin:0; padding:0; display:grid; gap:.35rem; font-size:.92rem; }
.recent li { display:flex; justify-content:space-between; gap:.8rem; }
.recent li a { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0; }
.recent li span { color:var(--muted); white-space:nowrap; font-size:.82rem; font-variant-numeric:tabular-nums; }
.data { display:flex; flex-wrap:wrap; gap:.6rem 1rem; align-items:center; font-size:.88rem; color:var(--muted); }
.data button, .data label.btn2 { font:600 .85rem var(--body); color:var(--ink); background:var(--surface); border:2px solid var(--ink); border-radius:8px; padding:.45rem .8rem; min-height:44px; cursor:pointer; box-shadow:2px 2px 0 var(--ink); }
.data button:hover, .data label.btn2:hover, .data button:focus-visible, .data label.btn2:focus-within { background:var(--accent-soft); }
.data input[type=file] { position:absolute; opacity:0; width:1px; height:1px; }
.data .msg { color:var(--ink); font-weight:600; }
footer { color:var(--muted); font-size:.85rem; }
@media (max-width:30rem) { h1 { font-size:1.9rem; } .stat .big { font-size:1.6rem; } }
</style>
</head>
<body>
<main>
<header class="head">
  <div><h1>Teach · __SEM__</h1>__SEMS__<p class="lede" id="next">__NEXT__</p></div>
  <a class="btn" href="plan.html">Day plan</a>
</header>

<div class="grid">
  <section class="card today" id="today" aria-live="polite"><h2>Today</h2><p class="foot">Loading the day plan.</p></section>
  <section class="side" aria-labelledby="h-courses">
    <h2 class="label" id="h-courses">Courses · lessons, notes and drills</h2>
    <ul class="clist" id="clist">__COURSES__</ul>
  </section>
</div>

<details class="card record" id="record">
  <summary><span class="rt">Study record</span><span class="rs" id="rec-sum"></span></summary>
  <div class="inner">
    <div class="stats">
      <div class="stat" id="k-time"><h3>Study time, 7 days</h3><div class="big">–</div><div class="sub"></div></div>
      <div class="stat" id="k-plan"><h3>Day plan so far</h3><div class="big">–</div><div class="bar"><i></i></div><div class="sub"></div></div>
      <div class="stat" id="k-streak"><h3>Days fully on plan</h3><div class="big">–</div><div class="sub"></div></div>
    </div>
    <div class="rgrid">
      <section class="chart" aria-labelledby="h-time"><h3 id="h-time">Minutes studied, last 14 days</h3><div id="chart"></div><div class="tip" id="tip" role="status"></div></section>
      <section aria-labelledby="h-recent"><h3 id="h-recent">Recently opened</h3><ul class="recent" id="recent"></ul></section>
    </div>
    <div class="data">
      <span>Progress is saved in this browser only. Keep a copy, or move it to another device:</span>
      <button type="button" id="save">Save a copy</button>
      <label class="btn2">Load a copy<input type="file" id="load" accept="application/json,.json"></label>
      <span class="msg" id="msg" role="status"></span>
    </div>
  </div>
</details>
<footer>Rebuilt __TODAY__. Each course map lists its lessons, notes and drills. Course readings (PDFs) are not published, so links to them do not open here.</footer>
</main>
<script type="application/json" id="plan-data">__PLAN__</script>
<script type="application/json" id="site-data">__SITE__</script>
<script>__TRACK__</script>
<script>
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s).replace(/[&<>"']/g, (ch) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[ch]);
  const T = window.teachTrack;
  const SITE = JSON.parse($("#site-data").textContent);
  let plan = null;
  try { plan = JSON.parse($("#plan-data").textContent); } catch (e) { plan = null; }
  if (plan && !(plan.days && plan.days.length)) plan = null;
  const DAY = 864e5;
  // Local date, never UTC: at 01:00 IST the UTC date is still yesterday.
  const todayISO = () => T.day(new Date());
  const shift = (iso, n) => { const d = new Date(iso + "T00:00"); d.setDate(d.getDate() + n); return T.day(d); };
  const diff = (a, b) => Math.round((new Date(a + "T00:00") - new Date(b + "T00:00")) / DAY);
  const fmt = (iso, o = { weekday: "short", day: "numeric", month: "short" }) => new Date(iso + "T00:00").toLocaleDateString("en-GB", o);
  const dur = (sec) => { const m = Math.round(sec / 60); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`; };
  const ago = (t) => { const m = Math.round((Date.now() - t) / 6e4);
    return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`; };
  const when = (n) => n === 0 ? "today" : n === 1 ? "tomorrow" : `in ${n} days`;
  const readJSON = (k) => { try { const v = JSON.parse(localStorage.getItem(k) || "{}"); return v && typeof v === "object" ? v : {}; } catch (e) { return {}; } };
  const writeJSON = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } };
  const readPlan = () => readJSON(plan.key);
  const writePlan = (s) => writeJSON(plan.key, s);
  const title = (p) => SITE.titles[p] || p.split("/").pop().replace(/\.html$/, "");
  const mapKeys = SITE.courses.map((c) => c.map && c.map.key).filter(Boolean);
  const nextTest = (today, course) => (plan ? plan.exams || [] : []).filter((x) => (!course || x.course === course) && diff(x.date, today) >= 0)[0] || null;
  const testText = (x) => fmt(x.date) + (x.time ? " " + x.time : "");

  // A lesson is done when its box on the course map is ticked, so this count and the map's own
  // "Done" counter are the same number. Finishing a quiz ticks the box (teachTrack.syncMap) unless
  // the box was ticked or unticked by hand. A lesson with no box counts as done once its quiz is finished.
  function courseState(c, pages) {
    const st = c.map ? T.syncMap(c.map) : {}, keyOf = {};
    if (c.map) for (const k in c.map.items) keyOf[c.map.items[k]] = k;
    let done = 0, opened = 0;
    c.lessons.forEach((p) => {
      const k = keyOf[p], pg = pages[p] || {};
      if (k ? st[k] === true : (pg.quiz || []).length > 0) done++; else if (pg.visits) opened++;
    });
    return { done, opened, n: c.lessons.length };
  }

  function render() {
    const today = todayISO();
    const autoK = plan ? T.auto(plan) : {};
    const st = plan ? readPlan() : {};
    const tr = T.read(), pages = tr.pages || {}, days = tr.days || {};
    const x = nextTest(today);
    $("#next").innerHTML = x ? `Next test: <b>${esc(x.course)} ${esc(x.what)}</b> · ${esc(testText(x))} · <b>${when(diff(x.date, today))}</b>` : "No dated test ahead.";
    renderToday(today, st, autoK);
    renderCourses(today, pages);
    renderRecord(today, st, days, pages);
  }

  function renderToday(today, st, autoK) {
    const box = $("#today");
    if (!plan) { box.innerHTML = '<h2>Today</h2><p class="foot">The day plan was not found when this page was built. <a href="plan.html">Open the day plan</a>.</p>'; return; }
    const day = plan.days.find((d) => d.date === today);
    if (!day) {
      const first = plan.days[0], last = plan.days[plan.days.length - 1];
      let msg = today < first.date ? `The day plan starts on ${esc(first.label)}.` : `The day plan ended on ${esc(last.label)}. Nothing is planned for today.`;
      const x = nextTest(today), c = x && SITE.courses.find((y) => y.c === x.course);
      if (x) msg += ` Next test: <b>${esc(x.course)} ${esc(x.what)}</b>, ${esc(testText(x))}, ${when(diff(x.date, today))}.`
        + (c ? ` Its lessons, notes and drills are on the <a href='${esc(encodeURI(c.href))}'>${esc(x.course)} course map</a>.` : "");
      box.innerHTML = `<h2>Today</h2><p class="foot">${msg}</p><p class="foot"><a href="plan.html">Open the day plan</a></p>`;
      return;
    }
    const missed = plan.days.filter((d) => d.date < today).reduce((m, d) => m + d.items.filter((i) => !i.extra && !st[i.k]).length, 0);
    const nextI = day.items.findIndex((i) => !st[i.k]);
    const rows = day.items.map((i, n) => `<li class="${i.extra ? "extra" : ""}${st[i.k] ? " done" : ""}${n === nextI ? " next" : ""}"${n === nextI ? ' aria-current="step"' : ""}><label>`
      + `<input type="checkbox" data-k="${esc(i.k)}"${st[i.k] ? " checked" : ""}>`
      + `<span class="tag">${esc(i.tag)}</span><span class="body">${i.html}${st[i.k] && autoK[i.k] ? '<span class="auto-mark" title="Ticked by itself from your quiz or reading">auto</span>' : ""}</span></label></li>`).join("");
    const back = missed ? `${missed} core item${missed > 1 ? "s" : ""} from earlier days not ticked. ` : (day.date > plan.days[0].date ? "Every core item from earlier days is ticked. " : "");
    box.innerHTML = `<h2>Today <span class="when">${esc(day.label)} · about ${day.mins} min + extra</span></h2><ul class="tasks">${rows}</ul>`
      + `<p class="foot">${back}<a href="plan.html#today">Open the day plan</a></p>`
      + `<p class="foot">The shaded item is the next one. A lesson task ticks itself when you finish its quiz; RECALL ticks when you redo the quiz on or after its day.</p>`;
    $$(".tasks input", box).forEach((b) => b.addEventListener("change", () => {
      const s = readPlan(); s[b.dataset.k] = b.checked; writePlan(s); render();
      const again = $(`.tasks input[data-k="${b.dataset.k}"]`); if (again) again.focus();
    }));
  }

  function renderCourses(today, pages) {
    const list = $("#clist");
    const rows = $$(".course", list).map((li) => {
      const c = SITE.courses.find((y) => y.c === li.dataset.c);
      const s = courseState(c, pages);
      $(".meter .d", li).style.width = s.n ? `${(s.done / s.n) * 100}%` : "0";
      $(".meter .o", li).style.width = s.n ? `${(s.opened / s.n) * 100}%` : "0";
      $(".tally", li).textContent = `${s.done} of ${s.n} lessons done` + (s.opened ? ` · ${s.opened} opened` : "") + (c.off.length ? ` · ${c.off.length} not on the end-sem` : "");
      const x = nextTest(today, c.c), t = $(".test", li);
      if (t) {
        t.hidden = !x;
        if (x) { const k = diff(x.date, today); t.classList.toggle("soon", k <= 3); t.innerHTML = `${esc(x.what)} · ${esc(testText(x))}<b>${when(k)}</b>`; }
      }
      const last = Object.entries(pages).filter(([p, v]) => v.last && p !== c.href && (p.startsWith(c.c + "/") || p.startsWith("notes/" + c.c + "/")))
        .sort((a, b) => b[1].last - a[1].last)[0];
      const cont = $(".cont", li);
      cont.hidden = !last;
      if (last) cont.innerHTML = `Last opened: <a href='${esc(encodeURI(last[0]))}'>${esc(title(last[0]))}</a> · ${ago(last[1].last)}`;
      return { li, date: x ? x.date : "9999-12-31", later: c.inplan ? 0 : 1 };
    });
    // The next test first; courses with no test ahead go last. Move rows only when the order changes,
    // so a focused link keeps its focus.
    const want = rows.slice().sort((a, b) => a.date.localeCompare(b.date) || a.later - b.later).map((r) => r.li);
    if (want.some((li, i) => list.children[i] !== li)) want.forEach((li) => list.appendChild(li));
  }

  function renderRecord(today, st, days, pages) {
    const week = Array.from({ length: 7 }, (_, i) => shift(today, -i));
    const secs = week.reduce((s, d) => s + ((days[d] && days[d].secs) || 0), 0);
    const tracked = Object.keys(days).sort();
    $("#k-time .big").textContent = tracked.length ? dur(secs) : "–";
    $("#k-time .sub").textContent = tracked.length
      ? `today ${dur((days[today] && days[today].secs) || 0)} · counted since ${fmt(tracked[0], { day: "numeric", month: "short" })}`
      : "Counts the time you spend on lesson and note pages, from your next visit.";
    let streak = 0;
    if (plan) {
      const core = plan.days.flatMap((D) => D.items.filter((i) => !i.extra).map((i) => ({ i, date: D.date })));
      const due = core.filter((x) => x.date <= today), dueDone = due.filter((x) => st[x.i.k]).length;
      const kp = $("#k-plan");
      $(".big", kp).innerHTML = `${dueDone}<small>/ ${due.length}</small>`;
      $(".bar i", kp).style.width = due.length ? `${(dueDone / due.length) * 100}%` : "0";
      $(".sub", kp).textContent = due.length ? `core items due by today · ${core.filter((x) => st[x.i.k]).length} of ${core.length} in the whole plan` : `The plan starts ${fmt(plan.days[0].date)}.`;
      const full = (D) => D.items.filter((i) => !i.extra).every((i) => st[i.k]);
      const byDate = Object.fromEntries(plan.days.map((D) => [D.date, D]));
      let d = byDate[today] && full(byDate[today]) ? today : shift(today, -1);
      while (byDate[d] && full(byDate[d])) { streak++; d = shift(d, -1); }
      $("#k-streak .big").innerHTML = `${streak}<small>${streak === 1 ? "day" : "days"}</small>`;
      $("#k-streak .sub").textContent = "in a row with every core item ticked";
    }
    $("#rec-sum").textContent = (tracked.length ? `${dur(secs)} in 7 days` : "No study time counted yet")
      + (plan ? ` · ${streak} ${streak === 1 ? "day" : "days"} in a row on plan` : "") + " · chart, recent pages, save a copy";
    renderChart(today, days, tracked[0]);
    const rec = Object.entries(pages).filter(([, v]) => v.last).sort((a, b) => b[1].last - a[1].last).slice(0, 7);
    $("#recent").innerHTML = rec.length ? rec.map(([p, v]) => `<li><a href='${esc(encodeURI(p))}'>${esc(title(p))}</a><span>${ago(v.last)}</span></li>`).join("")
      : `<li class="empty">Nothing yet. Open a lesson and it shows here.</li>`;
  }

  function renderChart(today, days, first) {
    const host = $("#chart"), tip = $("#tip");
    const list = Array.from({ length: 14 }, (_, i) => shift(today, i - 13));
    const planMin = Object.fromEntries((plan ? plan.days : []).map((D) => [D.date, D.mins]));
    const vals = list.map((d) => ({ d, m: Math.round(((days[d] && days[d].secs) || 0) / 60), p: planMin[d] || 0, pre: !first || d < first }));
    const top = Math.max(60, ...vals.map((v) => Math.max(v.m, v.p)));
    const max = Math.ceil(top / 30) * 30;
    const cols = vals.map((v) => {
      const lab = `${fmt(v.d)}: ` + (v.pre ? "before tracking began" : `${v.m} min studied`) + (v.p ? `, ${v.p} min planned` : "");
      return `<div class="col${v.pre ? " pre" : ""}${v.d === today ? " today" : ""}" tabindex="0" role="img" aria-label="${esc(lab)}" data-tip="${esc(lab)}">`
        + `<div class="b" style="height:${(v.m / max) * 100}%"></div>`
        + (v.p ? `<div class="pl" style="bottom:${(v.p / max) * 100}%"></div>` : "") + `</div>`;
    }).join("");
    const xl = list.map((d, i) => `<span>${i % 2 === 1 || d === today ? new Date(d + "T00:00").getDate() : ""}</span>`).join("");
    host.innerHTML = `<div class="cols"><div class="gl" style="bottom:100%"><span>${max} min</span></div><div class="gl" style="bottom:50%"><span>${max / 2}</span></div>${cols}</div>`
      + `<div class="xl" aria-hidden="true">${xl}</div>`
      + `<div class="legend"><span><i></i>Minutes on lesson and note pages</span><span><i class="pl"></i>Planned for the day</span></div>`
      + (first ? "" : `<p class="empty">No minutes yet: counting starts with your next lesson or note in this browser.</p>`);
    $$(".col", host).forEach((c) => {
      const show = () => { const r = c.getBoundingClientRect(), h = host.parentElement.getBoundingClientRect();
        tip.textContent = c.dataset.tip; tip.style.display = "block";
        const w = tip.offsetWidth / 2, x = Math.min(Math.max(r.left + r.width / 2 - h.left, w + 4), h.width - w - 4);
        tip.style.left = `${x}px`; tip.style.top = `${r.top - h.top + 30}px`; };
      const hide = () => { tip.style.display = "none"; };
      c.addEventListener("pointerenter", show); c.addEventListener("pointerleave", hide);
      c.addEventListener("focus", show); c.addEventListener("blur", hide);
    });
  }

  // The study record stays folded or open as you left it (this browser only).
  const record = $("#record");
  try { record.open = localStorage.getItem("teach-home-record") === "open"; } catch (e) {}
  record.addEventListener("toggle", () => { try { localStorage.setItem("teach-home-record", record.open ? "open" : "closed"); } catch (e) {} });

  // Save and load a copy: the tracker, the day-plan ticks and every course map's ticks. Loading merges:
  // nothing already here is lost or changed, and a re-loaded copy adds nothing twice.
  $("#save").addEventListener("click", () => {
    const out = { kind: "teach-progress", saved: new Date().toISOString(), track: T.read(), plan: plan ? { key: plan.key, state: readPlan() } : null,
      maps: Object.fromEntries(mapKeys.map((k) => [k, readJSON(k)])) };
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: "application/json" })),
      download: `teach-progress-${todayISO()}.json` });
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    $("#msg").textContent = "Copy saved to your downloads.";
  });
  $("#load").addEventListener("change", async (e) => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    let x; try { x = JSON.parse(await f.text()); } catch (err) { x = null; }
    if (!x || x.kind !== "teach-progress") { $("#msg").textContent = "That file is not a teach progress copy. Nothing changed."; return; }
    const cur = T.read(), inc = x.track || {};
    cur.v = 1; cur.pages = cur.pages || {}; cur.days = cur.days || {}; cur.auto = Object.assign({}, inc.auto || {}, cur.auto || {});
    for (const [p, v] of Object.entries(inc.pages || {})) {
      const c = cur.pages[p] || { visits: 0, secs: 0 };
      const seen = new Set((c.quiz || []).map((a) => a.t));
      cur.pages[p] = { visits: Math.max(c.visits || 0, v.visits || 0), secs: Math.max(c.secs || 0, v.secs || 0),
        first: Math.min(c.first || Infinity, v.first || Infinity) === Infinity ? undefined : Math.min(c.first || Infinity, v.first || Infinity),
        last: Math.max(c.last || 0, v.last || 0),
        quiz: (c.quiz || []).concat((v.quiz || []).filter((a) => !seen.has(a.t))).sort((a, b) => a.t - b.t).slice(-20) };
    }
    for (const [d, v] of Object.entries(inc.days || {})) {
      const c = cur.days[d] || { secs: 0, pages: {} }, pg = Object.assign({}, c.pages || {});
      for (const [p, s] of Object.entries(v.pages || {})) pg[p] = Math.max(pg[p] || 0, s);
      cur.days[d] = { secs: Math.max(c.secs || 0, v.secs || 0), pages: pg };
    }
    let added = 0;
    if (plan && x.plan && x.plan.key === plan.key) {
      const s = readPlan(); for (const [k, v] of Object.entries(x.plan.state || {})) if (!(k in s)) { s[k] = v; added++; }
      writePlan(s);
    }
    for (const [key, inSt] of Object.entries(x.maps || {})) {
      if (!mapKeys.includes(key)) continue;
      const s = readJSON(key); for (const [k, v] of Object.entries(inSt || {})) if (!(k in s)) { s[k] = v; added++; }
      writeJSON(key, s);
    }
    $("#msg").textContent = T.write(cur) ? `Copy loaded and merged (${Object.keys(inc.pages || {}).length} pages, ${added} new ticks).` : "This browser would not save the copy. Nothing changed.";
    render();
  });

  render();
  // Another tab finished a quiz or ticked an item: update at once.
  addEventListener("storage", (e) => { if (!e.key || e.key === T.key || (plan && e.key === plan.key) || mapKeys.includes(e.key)) render(); });
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") render(); });
})();
</script>
</body>
</html>
'''
page = (PAGE.replace('__FONTS__', fonts).replace('__SEM__', SEM).replace('__SEMS__', sem_switch('') if SEM_DIRS else '').replace('__NEXT__', next_line)
        .replace('__COURSES__', ''.join(course_li(c) for c in order)).replace('__TODAY__', today)
        .replace('__TRACK__', track_js(None)).replace('__SITE__', jsdata(SITE)).replace('__PLAN__', plan_json))
open('index.html', 'w', encoding='utf8').write(page)

# Notes-list pieces, shared by the semester pages (5b) and the course maps (step 8).
MAP_MARK = re.compile(r'<!--teach-map-->.*?<!--/teach-map-->', re.S)
MAP_CSS = """
.tt-scope{margin:18px 0;padding:12px 16px;border-left:5px solid var(--accent);background:var(--accent-soft);font-size:15px;line-height:1.55}
.tt-scope strong{display:block;font:800 12px/1.6 var(--mono);text-transform:uppercase;letter-spacing:.08em}
.tt-st{font:600 12px/1.4 var(--body);color:var(--muted);white-space:nowrap;font-variant-numeric:tabular-nums}
.what .tt-st{margin-left:8px}
.tt-st.done{color:var(--ink)}
.tt-st.done::before,.tt-st.opened::before{content:"";display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:5px}
.tt-st.done::before{background:var(--ink)}
.tt-st.opened::before{background:var(--accent)}
li.tt-offrow .what>a{color:var(--muted)}
.tt-notes>h3{margin:26px 0 6px}
.tt-intro{color:var(--muted);margin:0 0 4px}
.tt-list{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:minmax(3.2rem,auto) minmax(0,1fr) auto;column-gap:12px}
.tt-list li{grid-column:1/-1;display:grid;grid-template-columns:66px minmax(0,1fr) auto;grid-template-columns:subgrid;row-gap:2px;align-items:baseline;padding:6px 0}
.tt-wk{white-space:nowrap}
.tt-list li.tt-gap{margin-top:12px}
.tt-wk{font:700 12px/1.5 var(--mono);color:var(--muted);font-variant-numeric:tabular-nums}
.tt-main{overflow-wrap:anywhere}
.tt-main>a{font-weight:600}
.tt-kind{font:600 12px/1.5 var(--mono);color:var(--muted);margin-left:8px;white-space:nowrap}
.tt-off{margin-top:24px;border-top:2px solid var(--ink);padding-top:4px}
.tt-off>summary{cursor:pointer;font-weight:700;min-height:44px;display:flex;align-items:center;gap:8px}
.tt-off .tt-n{font:600 13px var(--mono);color:var(--muted)}
@media (max-width:520px){.tt-list{grid-template-columns:minmax(2.6rem,auto) minmax(0,1fr)}.tt-list li{grid-template-columns:54px minmax(0,1fr);grid-template-columns:subgrid}.tt-list li>.tt-st{grid-column:2}}
"""
MAP_JS = r"""(function(){"use strict";
var T=window.teachTrack,D=__DATA__;if(!T)return;
function day(d){return new Date(d+"T00:00").toLocaleDateString("en-GB",{day:"numeric",month:"short"})}
function dur(s){var m=Math.round(s/60);return m<60?m+" min":Math.floor(m/60)+" h "+(m%60)+" min"}
function lesson(pg,off){var q=(pg&&pg.quiz)||[];
  if(q.length){var b=q.reduce(function(x,a){return a.r/a.n>x.r/x.n?a:x},q[0]);
    return["done","Quiz "+b.r+"/"+b.n+(q.length>1?" · "+q.length+"x":"")+" · "+day(q[q.length-1].d)]}
  if(pg&&pg.visits)return["opened","Opened · "+dur(pg.secs||0)];
  return off?["","Not on the end-sem"]:["",""]}
function render(){
  var pages=T.read().pages||{},st=T.syncMap(D.map);
  [].forEach.call(document.querySelectorAll('main li a[href^="lessons/"]'),function(a){
    var li=a.closest("li");if(!li||li.closest(".tt-notes"))return;
    var p=D.c+"/"+decodeURIComponent(a.getAttribute("href").split("#")[0]),off=D.off.indexOf(p)>=0,r=lesson(pages[p],off);
    var s=li.querySelector(".tt-st");if(!s){s=document.createElement("span");a.insertAdjacentElement("afterend",s)}
    s.className="tt-st "+r[0];s.textContent=r[1];li.classList.toggle("tt-offrow",off);
    var b=li.querySelector('input[type="checkbox"][data-k]');
    if(b&&st[b.dataset.k]===true&&!b.checked){b.checked=true;b.dispatchEvent(new Event("change"))}});
  [].forEach.call(document.querySelectorAll(".tt-notes li[data-p]"),function(li){
    var v=0,secs=0;li.getAttribute("data-p").split("|").forEach(function(p){var g=pages[p];if(g){v+=g.visits||0;secs+=g.secs||0}});
    var s=li.querySelector(".tt-st");s.className="tt-st"+(v?" opened":"");s.textContent=v?"Opened · "+dur(secs):""})}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",render);else render();
addEventListener("storage",function(e){if(!e.key||e.key===T.key)render()});
document.addEventListener("visibilitychange",function(){if(document.visibilityState==="visible")render()});
})();"""

def note_li(c, r, gap, up='../'):
    kind, first = r['pages'][0]
    main = f'<a href="{href(up + first)}">{esc(r["label"])}</a>'
    if len(r['pages']) > 1:
        alt = ' · '.join(f'<a href="{href(up + f)}">{esc(k)}</a>' for k, f in r['pages'][1:])
        main += f'<span class="tt-kind">{esc(kind)} · {alt}</span>'
    else:
        main += f'<span class="tt-kind">{esc(kind)}</span>'
    cls = ' class="tt-gap"' if gap else ''
    return (f'<li{cls} data-p="{esc("|".join(f for _, f in r["pages"]))}">'
            f'<span class="tt-wk">{esc(r["tag"])}</span><span class="tt-main">{main}</span><span class="tt-st"></span></li>')

def note_list(c, rows, weekly, rel=None):
    # a gap between weeks groups a week's rows; it is left out when no week has two rows (DOM207's decks)
    tags = [r['tag'] for r in rows]
    weekly = weekly and len(set(tags)) < len(tags)
    out, prev = [], None
    for r in rows:
        if rel:   # a semester page: paths are from the site root, links from the semester folder
            r = dict(r, pages=[(k, os.path.relpath(f, rel)) for k, f in r['pages']])
        out.append(note_li(c, r, weekly and prev is not None and r['tag'] != prev, '' if rel else '../'))
        prev = r['tag']
    return '<ul class="tt-list">' + ''.join(out) + '</ul>'

# 5b. One page per other semester: its dates, then one card per course with its notes and drills
# (revision sheets first, then by week, as on a course map). The look is the landing page's, so step 6
# gives it the same dark theme. It has no tracker and no bar, like the landing page.
SEM_CSS = PAGE[PAGE.index('<style>') + 7:PAGE.index('</style>')].replace('__FONTS__', fonts) + MAP_CSS + '''
:root { --mono:"JetBrains Mono",ui-monospace,monospace; }
.courses { display:grid; gap:1.4rem; }
.courses h2 { display:flex; flex-wrap:wrap; gap:.2rem .7rem; align-items:baseline; margin-bottom:.4rem; }
.courses h2 .cname { font:600 1rem var(--body); color:var(--muted); }
.courses h3 { margin:1rem 0 .2rem; }
'''
SEM_PAGES = []
for d in SEM_DIRS:
    cards = []
    for c, rows in SEM_COURSES[d].items():
        if not rows:
            continue
        rev, weekly = [r for r in rows if r['revision']], [r for r in rows if not r['revision']]
        n = sum(len(r['pages']) for r in rows)
        body = (('<h3>Revision and complete-course</h3>' + note_list(c, rev, False, d) if rev else '')
                + ('<h3>By week</h3>' + note_list(c, weekly, True, d) if weekly else ''))
        name = f'<span class="cname">{esc(COURSE_NAMES[c])}</span>' if c in COURSE_NAMES else ''
        cards.append(f'<section class="card"><h2>{esc(c)}{name}</h2><p class="tt-intro">{n} study page{"s" if n != 1 else ""}. '
                     f'A drill teaches in short rounds, each with a quiz, and keeps its progress in this browser.</p>{body}</section>')
    label = sem_label(d)
    lede = f'<p class="lede">{esc(SEM_DATES[d])}</p>' if d in SEM_DATES else ''
    html_out = (f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
                f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>Teach · {esc(label)}</title>\n'
                f'<style>{SEM_CSS}</style>\n</head>\n<body>\n<main>\n<header class="head"><div><h1>Teach · {esc(label)}</h1>'
                f'{sem_switch(d)}{lede}</div></header>\n<div class="courses">'
                + (''.join(cards) or '<p class="card">No notes yet for this semester.</p>') + '</div>\n</main>\n</body>\n</html>\n')
    open(f'{d}/index.html', 'w', encoding='utf8').write(html_out)
    SEM_PAGES.append(f'{d}/index.html')
    print(f'semester page: {d}/index.html ({len(cards)} courses)')


# 6. dark theme: injected into every published page that is light (the source files stay untouched).
# The palette is "Akira" (user's pick, 2026-12-03; it replaced a brown one): black page, pink-white text
# and frames, red hard shadows, red action. A black shadow vanishes on a black page, so the shadow has
# its own colour, --teach-shadow. Contrast: text 19.0:1, labels 8.0:1, text on the red 5.7:1, shadow 3.6:1.
THEME_CSS = """
html[data-theme="dark"]{color-scheme:dark;--bg:#000000;--surface:#121112;--surface-2:#1b191a;--ink:#fff0f1;--muted:#c9a7ad;
--accent:#ff2d4f;--accent-ink:#000000;--accent-soft:#47101b;--term:#0a0a0a;--term-ink:#fff0f1;--teach-shadow:#c8102e;
--sh:5px 5px 0 var(--teach-shadow);--sh-sm:3px 3px 0 var(--teach-shadow);
--line:#fff0f1;--shadow:#c8102e;--hl:#ff2d4f;--good:#fff0f1;--good-bg:#121112;--bad:#ff2d4f;--bad-bg:#47101b;
--dialog:#121112;--scrim:rgba(0,0,0,.75);--paper:#121112;--soft:#1b191a}
html[data-theme="dark"] :is(.chip.dark,th,.opt.right){color:var(--bg)}
html[data-theme="dark"] body{background:var(--bg);color:var(--ink)}
html[data-theme="dark"] ::selection{background:var(--accent);color:var(--accent-ink)}
html[data-theme="dark"] code{border-color:#5a4a4d}
html[data-theme="dark"] .zone:hover{background:var(--accent-soft)}
#teach-theme-btn{position:fixed;right:12px;bottom:12px;z-index:99999;font:600 13px/1 system-ui,sans-serif;padding:9px 13px;
border-radius:999px;border:2px solid #111;background:#fff;color:#111;cursor:pointer;box-shadow:2px 2px 0 #111;opacity:.9}
#teach-theme-btn:hover,#teach-theme-btn:focus-visible{opacity:1;outline:2px solid #e23a28;outline-offset:2px}
html[data-theme="dark"] .teach-nav a{background:var(--surface);color:var(--ink);border-color:var(--ink);box-shadow:2px 2px 0 var(--teach-shadow)}
html[data-theme="dark"] .teach-nav a:hover{background:var(--accent-soft)}
html[data-theme="dark"] #teach-theme-btn{background:var(--surface);color:var(--ink);border-color:var(--ink);box-shadow:2px 2px 0 var(--teach-shadow)}
@media print{#teach-theme-btn{display:none}}
"""
# Hard shadows that a page or a course's assets/*.css draws straight in the text colour ("8px 8px 0 var(--ink)")
# follow --teach-shadow instead. Only the dark theme sets it, so in light they stay the text colour.
INK_SHADOW = re.compile(r'(\b0\s+)var\(--ink\)')
def shadow_follows_theme(css):
    return INK_SHADOW.sub(r'\1var(--teach-shadow,var(--ink))', css)
STYLE = re.compile(r'(<style[^>]*>)(.*?)(</style>)', re.S)
def theme_js(mode):
    return ("(function(){var d=document.documentElement,K='teach-theme',t=null;"
            "try{t=localStorage.getItem(K)}catch(e){}"
            f"d.setAttribute('data-tmode','{mode}');if(t!=='light')d.setAttribute('data-theme','dark');"
            "var pd;addEventListener('beforeprint',function(){pd=d.getAttribute('data-theme');d.removeAttribute('data-theme')});"
            "addEventListener('afterprint',function(){if(pd)d.setAttribute('data-theme',pd)});"
            "document.addEventListener('DOMContentLoaded',function(){var b=document.createElement('button');b.id='teach-theme-btn';b.type='button';"
            "function lab(){var dk=d.getAttribute('data-theme')==='dark';b.textContent=dk?'Light mode':'Dark mode';b.setAttribute('aria-pressed',dk)}"
            "b.onclick=function(){var dk=d.getAttribute('data-theme')==='dark';if(dk)d.removeAttribute('data-theme');else d.setAttribute('data-theme','dark');"
            "try{localStorage.setItem(K,dk?'light':'dark')}catch(e){}lab()};lab();document.body.appendChild(b)})})();")
MARK = re.compile(r'<!--teach-theme-->.*?<!--/teach-theme-->', re.S)
ANY_MARK = re.compile(r'<!--teach-(\w+)-->.*?<!--/teach-\1-->', re.S)

def classify(src):
    """tokens = pages that take the Akira tokens; owndark = light pages with their own [data-theme=dark] look; skip = the rest."""
    src = ANY_MARK.sub('', src)   # judge the page itself, not what this script added to it
    # Light pages with their own dark look behind [data-theme="dark"] (FAC102 Slides, INT354 W05): turn it on by default
    if re.search(r'data-theme="dark"\]', src) and not re.search(r':root\s*\{[^}]*color-scheme:\s*dark', src):
        return 'owndark'
    if re.search(r'data-theme|prefers-color-scheme|color-scheme:\s*dark', src):
        return 'skip'
    if re.search(r'--bg:\s*#f8efd9', src, re.I) or 'assets/lesson.css' in src:
        return 'tokens'
    # INT354 brutalist drill skin (white, black, red) and the INT301 study-guide palette: same token names
    if re.search(r'--bg:\s*#ffffff;\s*--surface:\s*#ffffff', src, re.I) or re.search(r'--bg:\s*#D6D3CC', src, re.I):
        return 'tokens'
    return 'skip'

counts = {'tokens': 0, 'owndark': 0, 'skip': 0}
for f in glob.glob('**/*.html', recursive=True):
    src = MARK.sub('', open(f, encoding='utf8').read())
    mode = classify(src)
    counts[mode] += 1
    if mode == 'skip':
        out = src
    elif mode == 'owndark':
        js = ("(function(){var d=document.documentElement,t=null;try{t=localStorage.getItem('teach-theme')}catch(e){}"
              "if(t!=='light'&&!d.hasAttribute('data-theme'))d.setAttribute('data-theme','dark')})();")
        block = f'<!--teach-theme--><script>{js}</script><!--/teach-theme-->'
        out = src.replace('</head>', block + '</head>', 1) if '</head>' in src else block + src
    else:
        src = STYLE.sub(lambda m: m.group(1) + shadow_follows_theme(m.group(2)) + m.group(3), src)
        block = f'<!--teach-theme--><style>{THEME_CSS}</style><script>{theme_js(mode)}</script><!--/teach-theme-->'
        out = src.replace('</head>', block + '</head>', 1) if '</head>' in src else block + src
    if out != open(f, encoding='utf8').read():
        write_keep(f, out)
for f in glob.glob('*/assets/*.css'):
    css = open(f, encoding='utf8').read()
    if shadow_follows_theme(css) != css:
        write_keep(f, shadow_follows_theme(css))
print('dark mode:', counts)


# 7. site navigation: a bar at the top and the bottom of every published page except the landing
# page. "Back" returns to the previous page when you came from inside the site, and otherwise to
# the page one level up, so it never leaves the site. The bar is a plain block in the flow (not
# fixed, not a <nav>): 13 pages style `nav` as sticky and many have sticky top bars of their own.
NAV_CSS = """
.teach-nav{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 12px;margin:0;font:600 13px/1.2 system-ui,-apple-system,"Segoe UI",sans-serif;position:static;background:transparent;border:0}
.teach-nav a{all:unset;display:inline-block;padding:7px 12px;min-height:16px;border-radius:999px;border:2px solid #111;background:#fff;color:#111;
box-shadow:2px 2px 0 #111;cursor:pointer;text-decoration:none;font:inherit;white-space:nowrap}
.teach-nav a:hover{background:#ffd9cf}
.teach-nav a:focus-visible{outline:2px solid #e23a28;outline-offset:2px}
@media print{.teach-nav{display:none}}
"""
NAV_JS = ("document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-teach-back]');if(!a)return;"
          "var r=document.referrer;try{if(r&&new URL(r).origin===location.origin&&history.length>1){e.preventDefault();history.back()}}catch(x){}});")
NAV = re.compile(r'<!--teach-nav-->.*?<!--/teach-nav-->', re.S)

def nav_links(f, where):
    parts = f.split('/')
    up = '../' * (len(parts) - 1)
    home, plan = up + 'index.html', up + 'plan.html'
    if f == 'plan.html':
        return [('&larr; Back', home, True), ('All courses', home, False)]
    if len(parts) == 2 and parts[1] == 'index.html':          # a course map
        out = [('&larr; Back', home, True), ('All courses', home, False), ('Day plan', plan, False)]
        if where == 'top' and COURSE.get(parts[0], {}).get('rows'):
            out.append(('Notes and drills', '#teach-notes', False))
        return out
    if parts[0] in SEM_DIRS:
        sem = up + f'{parts[0]}/index.html'
        return [('&larr; Back', sem, True), (esc(sem_label(parts[0])), sem, False), (esc(SEM), home, False)]
    c = parts[1] if parts[0] == 'notes' else parts[0]
    cmap = up + f'{c}/index.html'
    return [('&larr; Back', cmap, True), (f'{esc(c)} course map', cmap, False), ('All courses', home, False)]

def nav_bar(f, where):
    links = ''.join(f'<a href="{href(u)}"' + (' data-teach-back' if back else '') + f'>{t}</a>' for t, u, back in nav_links(f, where))
    return f'<!--teach-nav--><div class="teach-nav" role="navigation" aria-label="Site, {where}">{links}</div><!--/teach-nav-->'

FIRST_BODY = re.compile(r'<style\b.*?</style>|<script\b.*?</script>|<!--.*?-->|<!doctype[^>]*>|<html[^>]*>|<head[^e>][^>]*>|<head>|'
                        r'<(?!(?:meta|title|link|base|style|script|noscript)\b)([a-z][a-z0-9]*)\b', re.S | re.I)
nav_count, nav_skipped = 0, []
for f in glob.glob('**/*.html', recursive=True):
    if f == 'index.html' or f in SEM_PAGES:
        continue
    cur = open(f, encoding='utf8').read()
    src = NAV.sub('', cur)
    head = f'<!--teach-nav--><style>{NAV_CSS}</style><script>{NAV_JS}</script><script>{track_js(f)}</script><!--/teach-nav-->'
    if re.search(r'<body[^>]*>', src) and '</body>' in src and '</head>' in src:
        out = src.replace('</head>', head + '</head>', 1)
        m = re.search(r'<body[^>]*>', out)
        out = out[:m.end()] + nav_bar(f, 'top') + out[m.end():]
        i = out.rindex('</body>')
        out = out[:i] + nav_bar(f, 'bottom') + out[i:]
    else:
        # A fragment page (34 notes): no <head> or <body> tags. The top bar goes before the first
        # element that is not head content; the CSS goes at the end, so <meta charset> stays in
        # the first 1024 bytes.
        m = next((x for x in FIRST_BODY.finditer(src) if x.group(1)), None)
        if not m:
            nav_skipped.append(f)
            continue
        out = src[:m.start()] + nav_bar(f, 'top') + src[m.start():] + nav_bar(f, 'bottom') + head
    if f == 'plan.html':
        # tick plan items from the tracker before the plan's own script reads its ticks
        out = re.sub(r'<!--teach-auto-->.*?<!--/teach-auto-->', '', out, flags=re.S)
        anchor = re.search(r'<script type="application/json" id="plan-data">.*?</script>', out, re.S)
        if anchor:
            out = (out[:anchor.end()] + '<!--teach-auto--><script>try{teachTrack.auto(JSON.parse(document.getElementById("plan-data").textContent))}catch(e){}</script><!--/teach-auto-->'
                   + out[anchor.end():])
    nav_count += 1
    if out != cur:
        write_keep(f, out)
print('nav bars:', nav_count, 'pages | skipped (no body/head tag):', nav_skipped or 'none')


# 8. Course maps: the one page per course. Each published map gets
#    - the end-sem scope in words (plan.py SCOPE), above its lesson list;
#    - a status beside each lesson (quiz score, opened, not on the end-sem), from the tracker;
#    - its boxes ticked from finished quizzes (teachTrack.syncMap, before the map's own script runs);
#    - "Notes and drills": revision sheets first, then one row per reading in week order, and the
#      notes that are not on the end-sem folded away (plan.py END_SEM_OFF_NOTES; the fold's heading
#      comes from END_SEM_OFF_NOTES_LABEL where "Not on the end-sem" is not true).
# The source maps stay untouched; this runs on the mirrored copies at every publish.
def notes_section(c):
    rows = COURSE[c]['rows']
    if not rows:
        return ''
    on = [r for r in rows if not r['off']]
    rev, weekly, off = [r for r in on if r['revision']], [r for r in on if not r['revision']], [r for r in rows if r['off']]
    pages = sum(len(r['pages']) for r in rows)
    shared = ' A reading with both a drill and notes has one row.' if any(len(r['pages']) > 1 for r in rows) else ''
    out = (f'<section class="tt-notes" id="teach-notes" aria-labelledby="tt-notes-h"><h2 id="tt-notes-h">Notes and drills</h2>'
           f'<p class="tt-intro">{pages} study pages beside the lessons. A drill teaches in short rounds, each with a quiz; '
           f'notes and sheets are for reading.{shared}</p>')
    if rev:
        out += '<h3>Revision sheets</h3>' + note_list(c, rev, False)
    if weekly:
        out += '<h3>By week</h3>' + note_list(c, weekly, True)
    if off:
        out += (f'<details class="tt-off"><summary>{esc(NOTES_OFF_LABEL.get(c, "Not on the end-sem"))} <span class="tt-n">{len(off)}</span></summary>'
                + note_list(c, off, True) + '</details>')
    return out + '</section>'

map_report = []
for c in courses:
    f = f'{c}/index.html'
    cur = open(f, encoding='utf8').read()
    src = MAP_MARK.sub('', cur)
    if '</main>' not in src or '</head>' not in src:
        map_report.append(f'{c}: skipped (no <main> or <head>)')
        continue
    d = COURSE[c]
    data = {'c': c, 'map': d['map'], 'off': sorted(x for x, _ in d['lessons'] if x in OFF)}
    # the boxes are ticked before the map's own script reads them; the tracker is in the nav block above
    src = src.replace('</head>', '<!--teach-map--><script>try{teachTrack.syncMap(' + jsdata(d['map']) + ')}catch(e){}</script><!--/teach-map--></head>', 1)
    if c in SCOPE:
        i = src.find('<h2', src.find('<main'))
        if i > 0:
            src = src[:i] + f'<!--teach-map--><div class="tt-scope"><strong>End-sem scope</strong>{esc(SCOPE[c])}</div><!--/teach-map-->' + src[i:]
    block = (f'<!--teach-map--><style>{MAP_CSS}</style>{notes_section(c)}'
             f'<script>{MAP_JS.replace("__DATA__", jsdata(data))}</script><!--/teach-map-->')
    end = src.find('</main>')
    ask = src.rfind('<div class="ask">', 0, end)
    at = ask if ask > 0 else end
    src = src[:at] + block + src[at:]
    if src != cur:
        write_keep(f, src)
    rows = d['rows']
    map_report.append(f'{c} {len(rows)} rows ({sum(r["off"] for r in rows)} folded)')
print('course maps:', ' | '.join(map_report))


# 9. report links that do not resolve (course PDFs are expected to be missing). Last, so it also
# checks the bars and the notes lists added above.
bad = {}
for f in glob.glob('**/*.html', recursive=True):
    for m in re.findall(r'(?:href|src)="([^"#]+)"', open(f, encoding='utf8').read()):
        if re.match(r'(data:|https?:|mailto:)', m): continue
        p = os.path.normpath(os.path.join(os.path.dirname(f), urllib.parse.unquote(m.replace('&amp;', '&'))))
        if not os.path.exists(p):
            bad.setdefault(os.path.splitext(p)[1] or 'other', []).append((f, m))
print('pages:', total, '| broken links by type:', {k: len(v) for k, v in bad.items()} or 'none')
for k, v in bad.items():
    if k not in ('.pdf', '.docx', '.pptx', '.ppt', '.doc', '.xlsx'):
        for f, m in v[:15]: print('  UNEXPECTED', f, '->', m)
