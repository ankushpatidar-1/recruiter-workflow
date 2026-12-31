#!/usr/bin/env python3
"""Local XLSX tools. No network, credential storage, or external sending."""
from __future__ import annotations
import argparse, contextlib, datetime as dt, hashlib, json, os, re, sys, tempfile, time, uuid
from pathlib import Path
from zoneinfo import ZoneInfo
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

IST = ZoneInfo("Asia/Kolkata")
BASE = Path(__file__).resolve().parent.parent
JOB = ["Job ID","Company","Job title / name","Job location","Source / portal","Portal job ID","Status","Job Posted At (IST)","Imported At (IST)","Last sync (IST)","Notes"]
CAND = ["Application ID","Job ID","Candidate name","Phone","Salary as provided","Location","Experience","Company","Application Received At (IST)","Imported At (IST)","Stage","Portal candidate ID","Source","Last contact (IST)","Next follow-up","Notes / latest response"]
TASK = ["Task ID","Requested action","Status","Owner","Priority","Company","Job ID","Application ID","Created (IST)","Updated (IST)","Due date","Source","Result / evidence"]
LOG = ["Timestamp (IST)","Task ID","Company","Job ID","Application ID","Action / change","Status after action","Actor","Outcome / evidence","Notes"]
CONTEXT = ["Category","Topic","Value / approved wording","Verification","Source / notes"]
STATUS = {"Pending","In Progress","Needs Attention","Completed","Cancelled","Failed"}
PRIORITIES={"High","Normal","Low"}
JOB_STATUS={"Open","On Hold","Closed","Draft","Location reference"}
STAGES={"New","Contacted","Screening","Interview Scheduled","Interviewed","Selected","Hired","Not Proceeding","On Hold"}
TRANSITIONS = {
    "Pending":{"In Progress","Needs Attention","Cancelled"},
    "In Progress":{"Needs Attention","Completed","Cancelled","Failed"},
    "Needs Attention":{"Pending","Cancelled"},
    "Failed":{"Pending","Cancelled"},
    "Completed":set(), "Cancelled":set(),
}
ACTIONS = {"CREATE","EDIT","CLAIM","STATUS","CANCEL","RETRY"}
TIMEFMT = 'dd mmm yyyy hh:mm'
class Rejected(ValueError): pass

def now():
    stamp=dt.datetime.now(IST).replace(tzinfo=None)
    return stamp.replace(microsecond=(stamp.microsecond//1000)*1000)

def normalize_phone(value):
    """Indian national numbers are assumed only for India businesses. Refuse ambiguous strings."""
    raw=str(value or "").strip()
    if not raw or re.search(r'[^0-9+() .-]',raw) or raw.count("+")>1 or ("+" in raw and not raw.startswith("+")):
        raise Rejected("Phone is missing, masked or ambiguous; confirm the full number.")
    digits=re.sub(r'\D','',raw)
    if raw.startswith("+"):
        if 8<=len(digits)<=15 and not digits.startswith("0"): return "+"+digits
    else:
        if len(digits)==10 and digits[0] in "6789": return "+91"+digits
        if len(digits)==12 and digits.startswith("91") and digits[2] in "6789": return "+"+digits
        if len(digits)==11 and digits.startswith("0") and digits[1] in "6789": return "+91"+digits[1:]
    raise Rejected("Phone does not identify a complete number. Provide an explicit international number.")

def source_time(value):
    if value in (None,""): return None
    if isinstance(value,dt.datetime):
        return value.astimezone(IST).replace(tzinfo=None) if value.tzinfo else value
    if isinstance(value,dt.date): return value
    if isinstance(value,str):
        try:
            if re.fullmatch(r'\d{4}-\d{2}-\d{2}',value): return dt.date.fromisoformat(value)
            value=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
            return value.astimezone(IST).replace(tzinfo=None) if value.tzinfo else value
        except ValueError as e: raise Rejected("Source time must be ISO 8601 (naive interpreted as IST), or YYYY-MM-DD if source shows only a date.") from e
    raise Rejected("Unsupported timestamp format.")

def rank_time(value):
    try:
        t=source_time(value)
        if isinstance(t,dt.date) and not isinstance(t,dt.datetime): t=dt.datetime.combine(t,dt.time.min)
        return t or dt.datetime.min
    except Rejected: return dt.datetime.min

def key(value): return str(value or "").strip().casefold()
def stable_id(prefix, *parts):
    return prefix+"-"+uuid.uuid5(uuid.NAMESPACE_URL,"|".join(map(key,parts))).hex[:20].upper()
def nonblank(value, name):
    if not str(value or "").strip(): raise Rejected(f"{name} is required.")
    return str(value).strip()
def approved_text(value):
    # Setting data_type explicitly below prevents formula injection from portal strings.
    return str(value).strip() if value is not None else ""

def business(slug):
    if not re.fullmatch(r"[a-z0-9_-]+",slug): raise Rejected("Invalid business slug.")
    path=BASE/"businesses"/slug/"business.json"
    if not path.is_file(): raise Rejected("Business package not configured.")
    result=json.loads(path.read_text(encoding="utf8"))
    for field in ("company","candidate_sheet","addresses"): nonblank(result.get(field),field)
    if len(result["candidate_sheet"])>31 or re.search(r'[\\/\[\]:*?]',result["candidate_sheet"]): raise Rejected("Invalid configured worksheet name.")
    return result

class Table:
    def __init__(self, sheet, required):
        self.ws=sheet; self.required=required
        for r in range(1,min(sheet.max_row,40)+1):
            cells={str(c.value).strip():c.column for c in sheet[r] if isinstance(c.value,str)}
            if all(h in cells for h in required):
                self.header=r; self.cols=cells; break
        else: raise Rejected(f"Missing required headers on {sheet.title!r}; no write performed.")
    def rows(self):
        primary=self.required[0]
        for r in range(self.header+1,self.ws.max_row+1):
            if self.ws.cell(r,self.cols[primary]).value not in (None,""):
                yield r,{h:self.value(r,h) for h in self.required}
    def value(self, r, h):
        c=self.ws.cell(r,self.cols[h]); v=c.value
        if isinstance(v,dt.datetime) and c.number_format.casefold()=="dd mmm yyyy": return v.date()
        return v
    def find(self, column, value):
        matches=[(r,d) for r,d in self.rows() if key(d[column])==key(value)]
        if len(matches)>1: raise Rejected(f"Duplicate {column}; reconcile first.")
        return matches[0] if matches else (None,None)
    def insert(self, values):
        primary=self.cols[self.required[0]]
        # Fill the first completely empty input row; never overwrite manual partial data.
        r=self.header+1
        while r<=self.ws.max_row and any(self.ws.cell(r,self.cols[h]).value not in (None,"") for h in self.required): r+=1
        if r>5001: raise Rejected("Workbook pilot capacity (5,000 data rows) reached; extend Overview formulas and validation or migrate first.")
        self.write(r,values)
        if self.ws.auto_filter.ref:
            from openpyxl.utils.cell import range_boundaries
            a,b,c,d=range_boundaries(self.ws.auto_filter.ref)
            if r>d: self.ws.auto_filter.ref=f"{get_column_letter(a)}{b}:{get_column_letter(c)}{r}"
        return r
    def write(self, r, values):
        for h,v in values.items():
            if h not in self.required: raise Rejected(f"Unexpected field: {h}.")
            c=self.ws.cell(r,self.cols[h]); c.value=v
            if isinstance(v,str):
                c.data_type="s"
                if h=="Phone": c.number_format="@"
            elif isinstance(v,dt.datetime): c.number_format=TIMEFMT
            elif isinstance(v,dt.date): c.number_format='dd mmm yyyy'
    def require(self, column, value):
        r,record=self.find(column,value)
        if r is None: raise Rejected(f"{column} not found.")
        return r,record

def table(wb, name, fields):
    if name not in wb.sheetnames: raise Rejected(f"Missing worksheet: {name}")
    return Table(wb[name],fields)

def candidate_table(wb,biz):
    return table(wb,biz["candidate_sheet"],CAND)

def add_company_sheet(wb,biz):
    name=biz["candidate_sheet"]
    if name in wb.sheetnames: return candidate_table(wb,biz)
    ws=wb.create_sheet(name); ws.append(CAND); ws.freeze_panes="C2"
    ws.auto_filter.ref=f"A1:{get_column_letter(len(CAND))}2"
    widths=[25,23,25,20,22,22,20,18,25,25,18,24,18,25,20,45]
    for n,width in enumerate(widths,1): ws.column_dimensions[get_column_letter(n)].width=width
    return Table(ws,CAND)

def filehash(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

@contextlib.contextmanager
def workbook_transaction(path, *, dry_run=False):
    p=Path(path).expanduser().resolve()
    if p.suffix.lower()!=".xlsx" or not p.is_file(): raise Rejected("Provide a local existing .xlsx workbook.")
    lock=Path(str(p)+".recruiter.lock")
    try:
        fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as e: raise Rejected("Another writer holds the workbook lock; stop and reconcile (do not delete a live lock).") from e
    tmp=None
    try:
        os.write(fd,str(os.getpid()).encode()); os.close(fd)
        original=filehash(p); wb=load_workbook(p)
        yield wb
        if not dry_run:
            if original!=filehash(p): raise Rejected("Workbook changed during operation; retry against fresh copy.")
            with tempfile.NamedTemporaryFile(prefix=p.stem+"-",suffix=".xlsx",dir=p.parent,delete=False) as f: tmp=Path(f.name)
            wb.save(tmp)
            # The lock serializes this CLI's writers, not a human editing/syncing a file.
            if original!=filehash(p): raise Rejected("Workbook changed during save; no overwrite performed.")
            os.replace(tmp,p); tmp=None
    finally:
        if tmp is not None: tmp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)

def log(wb, *, action, actor, status="", task=None, company="",job="",app="",outcome="",notes=""):
    tab=table(wb,"Activity Log",LOG); stamp=now()
    tab.insert(dict(zip(LOG,[stamp,task or "",company,job,app,action,status,nonblank(actor,"Actor"),outcome,notes])))

def job_row(wb,biz,job_id):
    jt=table(wb,"Jobs",JOB); r,d=jt.require("Job ID",job_id)
    if key(d["Company"])!=key(biz["company"]): raise Rejected("Job belongs to a different company.")
    if str(job_id).endswith("-REF") or "reference" in key(d["Status"]): raise Rejected("Location reference is not a real vacancy; add the actual job first.")
    return d

def add_job(wb,biz,data,actor):
    if data.get("Company") and key(data["Company"])!=key(biz["company"]): raise Rejected("Input company differs from selected business.")
    jt=table(wb,"Jobs",JOB)
    source=nonblank(data.get("Source / portal"),"Source / portal")
    portal=data.get("Portal job ID")
    jid=data.get("Job ID") or (stable_id("JOB",biz["company"],source,portal) if portal else None)
    jid=nonblank(jid,"Job ID (required when portal ID unavailable)")
    if jid.endswith("-REF"): raise Rejected("Reference IDs cannot be used for actual vacancies.")
    if portal:
        duplicates=[d for _,d in jt.rows() if key(d["Company"])==key(biz["company"]) and key(d["Source / portal"])==key(source) and key(d["Portal job ID"])==key(portal)]
        if duplicates:
            if len(duplicates)>1 or key(duplicates[0]["Job ID"])!=key(jid): raise Rejected("Portal job already mapped to another ID; reconcile.")
    r,old=jt.find("Job ID",jid)
    if old and key(old["Company"])!=key(biz["company"]): raise Rejected("Job ID already belongs to another company.")
    if old and portal and key(old["Portal job ID"]) not in ("",key(portal)): raise Rejected("Job ID already maps to a different portal job.")
    if old and key(old["Source / portal"])!=key(source): raise Rejected("Job ID already maps to a different source.")
    values={"Job ID":jid,"Company":biz["company"],"Job title / name":nonblank(data.get("Job title / name"),"Job title / name"),"Job location":approved_text(data.get("Job location")),"Source / portal":source,"Portal job ID":approved_text(portal),"Status":data.get("Status") or (old["Status"] if old else "Open")}
    if values["Status"] not in JOB_STATUS-{"Location reference"}: raise Rejected("Invalid status for real vacancy.")
    if r is None: values["Imported At (IST)"]=now()
    else:
        for h in ("Job location","Portal job ID"):
            if not values[h]: values.pop(h)
    if data.get("Last sync (IST)") not in (None,""): values["Last sync (IST)"]=source_time(data["Last sync (IST)"])
    posted=source_time(data.get("Job Posted At (IST)"))
    if posted is not None or r is None: values["Job Posted At (IST)"]=posted
    if "Notes" in data: values["Notes"]=approved_text(data["Notes"])
    if r is None: jt.insert(values)
    else: jt.write(r,values)
    log(wb,action="JOB_CREATED" if r is None else "JOB_UPDATED",actor=actor,company=biz["company"],job=jid,outcome=source)
    return {"job_id":jid,"created":r is None}

def upsert_application(wb,biz,data,actor):
    if data.get("Company") and key(data["Company"])!=key(biz["company"]): raise Rejected("Input company differs from selected business.")
    jid=nonblank(data.get("Job ID"),"Job ID"); job_row(wb,biz,jid)
    portal=data.get("Portal candidate ID")
    try: phone=normalize_phone(data.get("Phone"))
    except Rejected:
        if not portal or (data.get("Phone") and not re.search(r"[xX*•]",str(data["Phone"]))): raise
        phone=""  # Known portal identity can be recorded without a contactable number.
    cname=nonblank(data.get("Candidate name"),"Candidate name")
    ct=add_company_sheet(wb,biz)
    matches=[]
    for r,d in ct.rows():
        if key(d["Company"])!=key(biz["company"]) or key(d["Job ID"])!=key(jid): continue
        try: existing=normalize_phone(d["Phone"])
        except Rejected: existing=None
        if (phone and existing==phone) or (portal and key(d["Portal candidate ID"])==key(portal)):
            if existing and phone and existing!=phone: raise Rejected("Portal identity has a different phone; confirm manually.")
            matches.append((r,d))
    if len(matches)>1: raise Rejected("Existing duplicate applications for this job and phone; reconcile before import.")
    r,old=matches[0] if matches else (None,None)
    aid=old["Application ID"] if old else stable_id("APP",biz["company"],jid,phone or "portal-id:"+str(portal))
    # If a shared phone is reported under a different name, don't merge blindly.
    if old and key(old["Candidate name"])!=key(cname): raise Rejected("Same phone but different candidate name; confirm identity before merging.")
    if old and portal and old["Portal candidate ID"] and key(old["Portal candidate ID"])!=key(portal):
        raise Rejected("Same phone but different portal ID; confirm which application is correct.")
    values={"Application ID":aid,"Job ID":jid,"Company":biz["company"],"Candidate name":cname,"Phone":phone}
    if old and not phone: values.pop("Phone")
    for h in ("Salary as provided","Location","Experience","Stage","Portal candidate ID","Source","Notes / latest response"):
        if data.get(h) not in (None,""): values[h]=approved_text(data[h])
    if "Stage" in values and values["Stage"] not in STAGES: raise Rejected("Invalid application stage.")
    for h in ("Application Received At (IST)","Last contact (IST)","Next follow-up"):
        if data.get(h) not in (None,""): values[h]=source_time(data[h])
    if not old: values["Imported At (IST)"]=now()
    elif "Application Received At (IST)" in values and old["Application Received At (IST)"] not in (None,""):
        old_stamp=source_time(old["Application Received At (IST)"]); new_stamp=values["Application Received At (IST)"]
        # Preserve established source timestamp; a mismatch may mean a distinct application or bad parsing.
        if rank_time(old_stamp)!=rank_time(new_stamp): raise Rejected("Source application time conflicts with the existing record; verify before changing.")
        values.pop("Application Received At (IST)",None)
    if r is None: ct.insert(values)
    else: ct.write(r,values)
    log(wb,action="APPLICATION_CREATED" if r is None else "APPLICATION_UPDATED",actor=actor,company=biz["company"],job=jid,app=aid,outcome=approved_text(data.get("Source")))
    return {"application_id":aid,"created":r is None}

def search_candidates(wb,biz,*,job="",query=""):
    ct=candidate_table(wb,biz); q=key(query)
    rows=[d for _,d in ct.rows() if key(d["Company"])==key(biz["company"]) and (not job or key(d["Job ID"])==key(job)) and (not q or any(q in key(d[h]) for h in ("Candidate name","Phone","Location","Experience","Salary as provided","Application ID","Stage")))]
    return sorted(rows,key=lambda d:rank_time(d["Application Received At (IST)"]),reverse=True)

def new_task(wb,data,actor):
    tt=table(wb,"Tasks",TASK); action=nonblank(data.get("Requested action"),"Requested action")
    # Optional request key should survive queue retries. Never dedup intentionally separate tasks by text.
    tid=nonblank(data.get("Task ID") or "TASK-"+uuid.uuid4().hex[:20].upper(),"Task ID")
    r,old=tt.find("Task ID",tid)
    if old:
        if old["Requested action"]!=action: raise Rejected("Task ID already exists with a different action.")
        for h in ("Company","Job ID","Application ID"):
            if data.get(h) and key(data[h])!=key(old.get(h)): raise Rejected("Task ID already exists with a different target.")
        return {"task_id":tid,"status":old["Status"],"created":False}
    values={"Task ID":tid,"Requested action":action,"Status":"Pending","Owner":approved_text(data.get("Owner")),"Priority":approved_text(data.get("Priority")) or "Normal","Company":approved_text(data.get("Company")),"Job ID":approved_text(data.get("Job ID")),"Application ID":approved_text(data.get("Application ID")),"Created (IST)":now(),"Updated (IST)":now(),"Due date":source_time(data.get("Due date")),"Source":approved_text(data.get("Source")) or "Manual"}
    if values["Priority"] not in PRIORITIES: raise Rejected("Invalid priority.")
    if values["Job ID"]:
        j=table(wb,"Jobs",JOB).require("Job ID",values["Job ID"])[1]
        if values["Company"] and key(values["Company"])!=key(j["Company"]): raise Rejected("Task job/company mismatch.")
        values["Company"]=j["Company"]
    if values["Application ID"]:
        matches=[]
        for ws in wb:
            if ws.title.endswith(" Candidates"):
                try: a=Table(ws,CAND).find("Application ID",values["Application ID"])[1]
                except Rejected: raise
                if a: matches.append(a)
        if len(matches)!=1: raise Rejected("Task application ID missing or ambiguous.")
        a=matches[0]
        if values["Company"] and key(values["Company"])!=key(a["Company"]): raise Rejected("Task application/company mismatch.")
        if values["Job ID"] and key(values["Job ID"])!=key(a["Job ID"]): raise Rejected("Task application/job mismatch.")
        values["Company"]=a["Company"]; values["Job ID"]=a["Job ID"]
    tt.insert(values)
    log(wb,action="CREATE",actor=actor,status="Pending",task=tid,company=values["Company"],job=values["Job ID"],app=values["Application ID"],outcome="Queued")
    return {"task_id":tid,"status":"Pending","created":True}

def update_task(wb,tid,actor,*,op,status=None,edits=None,evidence="",expected_updated=None):
    tt=table(wb,"Tasks",TASK); r,old=tt.require("Task ID",tid)
    current=old["Status"]
    if current not in STATUS: raise Rejected("Unknown current status; reconcile manually.")
    if expected_updated is not None and source_time(expected_updated)!=source_time(old["Updated (IST)"]): raise Rejected("Task changed; reread before acting.")
    if op=="claim":
        if current!="Pending": raise Rejected("Only a pending task can be claimed.")
        if old["Owner"] and key(old["Owner"])!=key(actor): raise Rejected("Task assigned to another owner; do not claim.")
        values={"Status":"In Progress","Owner":actor}; change="CLAIM"
    elif op=="edit":
        if current not in {"Pending","Needs Attention","Failed"}: raise Rejected("Stop/requeue work before editing; terminal and running tasks cannot be edited.")
        allowed={"Requested action","Owner","Priority","Due date"}
        if not edits or set(edits)-allowed: raise Rejected("Only action, owner, priority and due date may be edited here; create a new task for a new target.")
        values=dict(edits)
        if "Requested action" in values: values["Requested action"]=nonblank(values["Requested action"],"Requested action")
        if "Due date" in values: values["Due date"]=source_time(values["Due date"])
        if "Priority" in values and values["Priority"] not in PRIORITIES: raise Rejected("Invalid priority.")
        change="EDIT"
    else:
        target="Cancelled" if op=="cancel" else status
        if target not in TRANSITIONS[current]: raise Rejected(f"Invalid transition {current} -> {target}.")
        if current=="In Progress" and op!="cancel" and key(old["Owner"])!=key(actor):
            raise Rejected("Only the claiming owner can update a running task, except cancellation.")
        if target in {"Completed","Failed","Needs Attention"}:
            evidence=nonblank(evidence,"Verified result, blocker or failure evidence")
        if target=="Completed" and len(evidence)<12: raise Rejected("Completion evidence must identify the observed action/result, not just 'done'.")
        values={"Status":target}; change="CANCEL" if target=="Cancelled" else ("RETRY" if target=="Pending" else "STATUS")
        if evidence: values["Result / evidence"]=evidence
        elif target=="Pending": values["Result / evidence"]=""
    changed_at=now()
    old_time=source_time(old["Updated (IST)"])
    if isinstance(old_time,dt.datetime):
        if changed_at<old_time: raise Rejected("Task last update is in the future; reconcile timestamps.")
        if changed_at==old_time:
            time.sleep(0.002); changed_at=now()
            if changed_at<=old_time: raise Rejected("Could not obtain a newer timestamp; retry.")
    values["Updated (IST)"]=changed_at
    tt.write(r,values)
    after=values.get("Status",current)
    log(wb,action=change,actor=actor,status=after,task=tid,company=old["Company"],job=old["Job ID"],app=old["Application ID"],outcome=evidence or f"{current} -> {after}",notes=json.dumps(edits,default=str,ensure_ascii=False) if op=="edit" else "")
    return {"task_id":tid,"status":after,"updated_at":changed_at}

def prepare_message(wb,biz,*,app,task,city,confirmed_address=False):
    ct=candidate_table(wb,biz); _,c=ct.require("Application ID",app)
    job_row(wb,biz,c["Job ID"]); tt=table(wb,"Tasks",TASK); _,t=tt.require("Task ID",task)
    if t["Status"] not in {"Pending","In Progress"} or key(t["Company"])!=key(biz["company"]) or key(t["Application ID"])!=key(app) or key(t["Job ID"])!=key(c["Job ID"]):
        raise Rejected("Task must be open and match this candidate/job/company.")
    address=biz["addresses"].get(city.casefold())
    if not address: raise Rejected("City missing or ambiguous.")
    if address.get("requires_confirmation") and not confirmed_address: raise Rejected("Address requires explicit user confirmation before use.")
    if (not address.get("text")): raise Rejected("Address missing.")
    msg=biz["templates"]["venue"].format(name=c["Candidate name"],company=biz["company"],city=address["label"],address=address["text"])
    return {"dry_run":True,"delivery":"not sent","task_id":task,"application_id":app,"recipient":normalize_phone(c["Phone"]),"message":msg,"idempotency_key":stable_id("MSG",task,app,msg),"warning":"Draft only. Recheck current task and exact contact; obtain authority before external send."}

def parse_json(value):
    if value.startswith("@"): return json.loads(Path(value[1:]).read_text(encoding="utf8"))
    return json.loads(value)
def cli(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workbook",required=True)
    p.add_argument("--business",default="chaayos")
    p.add_argument("--actor",default="Dot")
    p.add_argument("--dry-run",action="store_true")
    sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("add-job","upsert-application","new-task"):
        q=sub.add_parser(name); q.add_argument("--json", required=True,help="JSON object or @path")
    q=sub.add_parser("search"); q.add_argument("--job",default=""); q.add_argument("--query",default="")
    q=sub.add_parser("tasks"); q.add_argument("--status",choices=sorted(STATUS)); q.add_argument("--id")
    for name in ("claim","edit","cancel","status"):
        q=sub.add_parser(name); q.add_argument("id"); q.add_argument("--expected-updated")
        if name=="edit": q.add_argument("--json",required=True)
        if name=="status": q.add_argument("status",choices=sorted(STATUS))
        if name in {"status","cancel"}: q.add_argument("--evidence",default="")
    q=sub.add_parser("draft-venue"); q.add_argument("--app",required=True); q.add_argument("--task",required=True); q.add_argument("--city",required=True); q.add_argument("--address-confirmed",action="store_true")
    a=p.parse_args(argv)
    read=a.cmd in {"search","tasks","draft-venue"}
    try:
        b=business(a.business)
        if read:
            wb=load_workbook(Path(a.workbook),read_only=False)
            if a.cmd=="search": result=search_candidates(wb,b,job=a.job,query=a.query)
            elif a.cmd=="tasks":
                tab=table(wb,"Tasks",TASK)
                if a.id: result=tab.require("Task ID",a.id)[1]
                else: result=[d for _,d in tab.rows() if a.status is None or d["Status"]==a.status]
            else: result=prepare_message(wb,b,app=a.app,task=a.task,city=a.city,confirmed_address=a.address_confirmed)
        else:
            with workbook_transaction(a.workbook,dry_run=a.dry_run) as wb:
                if a.cmd=="add-job": result=add_job(wb,b,parse_json(a.json),a.actor)
                elif a.cmd=="upsert-application": result=upsert_application(wb,b,parse_json(a.json),a.actor)
                elif a.cmd=="new-task": result=new_task(wb,parse_json(a.json),a.actor)
                else: result=update_task(wb,a.id,a.actor,op=a.cmd,status=getattr(a,"status",None),edits=parse_json(a.json) if a.cmd=="edit" else None,evidence=getattr(a,"evidence",""),expected_updated=a.expected_updated)
        print(json.dumps({"ok":True,"dry_run":a.dry_run or a.cmd=="draft-venue","result":result},default=str,ensure_ascii=False,indent=2)); return 0
    except (Rejected,FileNotFoundError,PermissionError,KeyError,ValueError) as exc:
        print(json.dumps({"ok":False,"error":str(exc)},ensure_ascii=False),file=sys.stderr); return 2

if __name__=="__main__": sys.exit(cli())
