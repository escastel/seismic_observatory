# Independent check of phenomenon-coverage: the rule of data-model section 5 written as plain Python loops.
import csv, datetime as dt, json, sys
import psycopg, pgserver, tempfile
SNAP="/snap"
def ts(v): return dt.datetime.fromisoformat(v.replace("Z","+00:00")) if v else None
ref=ts(open(f"{SNAP}/ref.txt").read().strip())
ext=list(csv.DictReader(open(f"{SNAP}/extraction.csv",encoding="utf-8")))
q=sorted(ts(r["requested_at"]) for r in ext if r["source"]=="usgs_feed" and r["purpose"]=="live" and r["outcome"] in ("ok","not_modified"))
load_end=max([ts(r["window_end"]) for r in ext if r["purpose"]=="historical_load" and r["window_end"]],default=None)
ev=list(csv.DictReader(open(f"{SNAP}/event_current.csv",encoding="utf-8")))
first=min(ts(r["event_time"]) for r in ev).astimezone(dt.timezone.utc).date()
refday=ref.astimezone(dt.timezone.utc).date()
gaps=[(dt.datetime(2000,1,1,tzinfo=dt.timezone.utc),q[0])]+[(a,b) for a,b in zip(q,q[1:]) if b-a>dt.timedelta(hours=24)]+([(q[-1],ref+dt.timedelta(hours=24))] if ref-q[-1]>dt.timedelta(hours=24) else [])
gaps=[g for g in gaps if g[1]-g[0]>dt.timedelta(hours=24) or g[0].year==2000]
exp=[]
d=first
while d<=refday:
    start=dt.datetime(d.year,d.month,d.day,tzinfo=dt.timezone.utc)
    ok=not any(a<start+dt.timedelta(hours=24) and b-dt.timedelta(hours=24)>start for a,b in gaps)
    m4=(load_end is not None and start+dt.timedelta(days=1)<=load_end) or ok
    exp.append((d.isoformat(),m4,ok)); d+=dt.timedelta(days=1)
srv=pgserver.get_server(tempfile.mkdtemp(prefix="pgdata_"))
c=psycopg.connect(srv.get_uri(),autocommit=True)
c.execute("""CREATE SCHEMA core; CREATE SCHEMA snap;
CREATE TABLE core.event_current (event_id text, source text, event_time timestamptz, magnitude double precision, mag_type text, depth_km double precision, country_id text, quality_flags text[], first_ingested_at timestamptz);
CREATE TABLE core.extraction (extraction_id bigint, source text, purpose text, requested_at timestamptz, outcome text, duration_ms integer, attempt_count smallint, window_start timestamptz, window_end timestamptz);""")
for t in ("event_current","extraction"):
    with open(f"{SNAP}/{t}.csv","rb") as fh, c.cursor().copy(f"COPY core.{t} FROM STDIN WITH CSV HEADER") as cp: cp.write(fh.read())
c.execute(f"CREATE FUNCTION snap.now() RETURNS timestamptz LANGUAGE sql STABLE AS $$ SELECT timestamptz '{ref.isoformat()}' $$")
c.execute("SET search_path = snap, pg_catalog")
sql=open("/queries/dashboard.sql",encoding="utf-8").read().split("-- name: phenomenon-coverage\n")[1].split("-- name:")[0]
got=[(r[0].isoformat(),r[1],r[2]) for r in c.execute(sql).fetchall()]
print("rows sql/python:",len(got),len(exp),"| load_end",load_end)
diff=[(g,e) for g,e in zip(got,exp) if g!=e]
print("differences:",len(diff)); [print(x) for x in diff[:10]]
print("all_covered days:",[g[0] for g in got if g[2]])
print("M4 uncovered days:",[g[0] for g in got if not g[1]])
