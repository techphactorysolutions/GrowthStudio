"""Track caption openings and compare measurements collected at similar post ages."""
import random
import re
import statistics

ARMS=("question","statement")
HOUR=3600
MIN_POSTS=4


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS opening_trials (
        post_id INTEGER PRIMARY KEY, kind TEXT NOT NULL, goal TEXT NOT NULL, basis TEXT NOT NULL,
        variant TEXT NOT NULL, opening TEXT NOT NULL, matched INTEGER NOT NULL, value INTEGER, reach INTEGER, measured REAL)""")


def first_sentence(caption):
    first_line=next((s.strip() for s in caption.splitlines() if s.strip()),"")
    match=re.search(r"[?!.！？。]+(?=\s|$)", first_line)
    return first_line[:match.end()] if match else first_line


def observed(caption):
    return "question" if first_sentence(caption).endswith(("?","？")) else "statement"


def instruction(arm):
    if arm=="question":
        return "Start the caption with a specific, relevant question ending in a question mark. Answer or develop it in the next sentence."
    return "Start the caption with a short, concrete declarative statement ending in a period. Develop it in the next sentence."


def metric(kind,goal,basis):
    if basis=="manual":
        return "likes" if goal=="likes" else None
    if goal=="likes":
        return "likes"
    return "shares" if kind=="Reel" else "follows"


def summary(db,kind,goal,basis):
    rows=db.execute("SELECT variant,value,reach FROM opening_trials WHERE kind=? AND goal=? AND basis=?",
                    (kind,goal,basis)).fetchall()
    arms={}
    for arm in ARMS:
        group=[r for r in rows if r["variant"]==arm]
        values=[1000*r["value"]/r["reach"] if basis=="api" else r["value"] for r in group
                if r["value"] is not None and (basis=="manual" or r["reach"])]
        arms[arm]={"assigned":len(group),"scored":len(values),"median":statistics.median(values) if values else None}
    leader=None
    if all(arms[a]["scored"]>=MIN_POSTS for a in ARMS):
        q,s=(arms[a]["median"] for a in ARMS)
        if q!=s:
            leader="question" if q>s else "statement"
    return {"kind":kind,"goal":goal,"basis":basis,"metric":metric(kind,goal,basis),"arms":arms,"leader":leader}


def choose(db,kind,goal,basis):
    result=summary(db,kind,goal,basis)
    if result["leader"]:
        leader=result["leader"]
        return leader if random.randrange(4) else next(a for a in ARMS if a!=leader)
    counts={k:v["assigned"] for k,v in result["arms"].items()}
    return random.choice([a for a in ARMS if counts[a]==min(counts.values())])


def register(db,pid,kind,goal,basis,arm,caption):
    # An off-prompt generation can still be posted, but it cannot score as the requested style.
    db.execute("INSERT INTO opening_trials(post_id,kind,goal,basis,variant,opening,matched) VALUES (?,?,?,?,?,?,?)",
               (pid,kind,goal,basis,arm,first_sentence(caption),int(observed(caption)==arm)))


def capture(db,pid,post,caption,basis,published,measured,value,reach=None):
    if not (48*HOUR <= measured-published <= 72*HOUR) or type(value) is not int or value<0:
        return
    if basis=="api" and (type(reach) is not int or reach<=0):
        return
    condition="AND measured IS NULL" if basis=="api" else ""
    db.execute(f"""UPDATE opening_trials SET value=?,reach=?,measured=? WHERE post_id=? AND goal=?
        AND kind=? AND basis=? AND opening=? AND matched=1 {condition}""",
        (value,reach,measured,pid,post["goal"],post["kind"],basis,first_sentence(caption)))


def capture_api(db,r):
    p=db.execute("""SELECT p.id,p.kind,p.goal FROM posts p JOIN opening_trials t ON t.post_id=p.id
        WHERE p.media=? AND p.state='Published' AND p.kind=? AND t.basis='api' AND t.measured IS NULL""",
        (r["id"],"Reel" if r["kind"]=="REELS" else "Photo")).fetchone()
    if p:
        name=metric(p["kind"],p["goal"],"api")
        capture(db,p["id"],p,r["caption"],"api",r["published"],r["measured"],r[name],r["reach"])


def capture_manual(db,pid,value,measured):
    p=db.execute("""SELECT p.kind,p.goal,p.caption,m.posted FROM posts p JOIN manual_posts m ON p.id=m.post_id
        WHERE p.id=? AND p.goal='likes'""",(pid,)).fetchone()
    if p:
        capture(db,pid,p,p["caption"],"manual",p["posted"],measured,value)
