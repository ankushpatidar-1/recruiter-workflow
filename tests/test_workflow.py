"""Regression tests. All external actions are simulated; no network."""
import datetime as dt
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook, load_workbook

BASE=Path(__file__).resolve().parents[1]
SCRIPT=BASE/"scripts/recruiter.py"
spec=importlib.util.spec_from_file_location("recruiter",SCRIPT)
r=importlib.util.module_from_spec(spec); spec.loader.exec_module(r)

class Workflow(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"fixture.xlsx"
        wb=Workbook(); wb.active.title="Overview"; wb.active["A1"]="=1+1"
        for name,cols in (("Jobs",r.JOB),("Chaayos Candidates",r.CAND),("Tasks",r.TASK),("Activity Log",r.LOG),("Business Context",r.CONTEXT)):
            ws=wb.create_sheet(name); ws.append(cols)
        # These are reference rows and must not accept applications.
        wb["Jobs"].append(["CH-MUM-REF","Chaayos",None,"Mumbai","User supplied",None,"Location reference"])
        wb.save(self.path)
        self.biz=r.business("chaayos")
    def tearDown(self): self.temp.cleanup()
    def get(self): return load_workbook(self.path)
    def cli(self,*args,ok=True):
        out=subprocess.run([sys.executable,str(SCRIPT),"--workbook",str(self.path),*args],capture_output=True,text=True)
        if ok:
            self.assertEqual(out.returncode,0,out.stderr)
            return json.loads(out.stdout)["result"]
        self.assertNotEqual(out.returncode,0,out.stdout)
        return json.loads(out.stderr)["error"]
    def job(self,job="SYN-JOB"):
        with r.workbook_transaction(self.path) as wb:
            return r.add_job(wb,self.biz,{"Job ID":job,"Job title / name":"Synthetic role","Source / portal":"Synthetic","Status":"Open","Job Posted At (IST)":"2026-01-10"},"Test")
    def app(self,phone="+12025550101",name="Synthetic A",stamp="2026-01-10T09:15:00+05:30",job="SYN-JOB",**extra):
        data={"Job ID":job,"Phone":phone,"Candidate name":name,"Source":"Synthetic","Application Received At (IST)":stamp,**extra}
        with r.workbook_transaction(self.path) as wb:
            return r.upsert_application(wb,self.biz,data,"Test")
    def test_phone_normalization(self):
        self.assertEqual(r.normalize_phone(" +91 98765-43210 "),"+919876543210")
        self.assertEqual(r.normalize_phone("9876543210"),"+919876543210")
        self.assertEqual(r.normalize_phone("09876543210"),"+919876543210")
        for bad in ("", "xxxx1234", "123", "+abc1111111111", "999+9999999"):
            with self.assertRaises(r.Rejected): r.normalize_phone(bad)
    def test_source_times_and_sorting(self):
        self.assertEqual(r.source_time("2026-01-10T04:00:00Z"),dt.datetime(2026,1,10,9,30))
        self.assertEqual(r.source_time("2026-01-11"),dt.date(2026,1,11))
        self.job()
        self.app(name="Earlier"); self.app(phone="+12025550102",name="Newer",stamp="2026-01-11")
        self.app(phone="+12025550103",name="Unknown",stamp=None)
        rows=r.search_candidates(self.get(),self.biz)
        self.assertEqual([x["Candidate name"] for x in rows],["Newer","Earlier","Unknown"])
        self.assertIsNone(rows[-1]["Application Received At (IST)"]); self.assertEqual(rows[0]["Application Received At (IST)"],dt.date(2026,1,11))
        self.assertIsNotNone(rows[-1]["Imported At (IST)"])
        # Date-only import round-trips without inventing a verified hour.
        same=self.app(phone="+12025550102",name="Newer",stamp="2026-01-11")
        self.assertFalse(same["created"])
    def test_dedup_and_cross_job(self):
        self.job(); self.job("SYN-OTHER")
        a=self.app(phone="9876543210")
        stamp=r.search_candidates(self.get(),self.biz)[0]["Imported At (IST)"]
        b=self.app(phone="+91 9876543210",**{"Salary as provided":"Not agreed"})
        self.assertEqual(a["application_id"],b["application_id"])
        self.assertFalse(b["created"])
        self.assertEqual(len(r.search_candidates(self.get(),self.biz)),1)
        self.assertEqual(r.search_candidates(self.get(),self.biz)[0]["Imported At (IST)"],stamp)
        self.assertNotEqual(a["application_id"],self.app(phone="9876543210",job="SYN-OTHER")["application_id"])
    def test_hidden_phone_then_confirmed(self):
        self.job()
        a=self.app(phone="xxxxxx0101",**{"Portal candidate ID":"SYN-PORTAL"})
        row=r.search_candidates(self.get(),self.biz)[0]; self.assertIn(row["Phone"],(None,""))
        b=self.app(phone="+12025550101",**{"Portal candidate ID":"SYN-PORTAL"})
        self.assertEqual(a["application_id"],b["application_id"])
        self.app(phone=None,**{"Portal candidate ID":"SYN-PORTAL"})
        self.assertEqual(r.search_candidates(self.get(),self.biz)[0]["Phone"],"+12025550101")
        with self.assertRaises(r.Rejected): self.app(phone=None)

    def test_conflicts_dont_write(self):
        self.job(); self.app()
        before=r.filehash(self.path)
        with self.assertRaises(r.Rejected): self.app(name="Different person")
        with self.assertRaises(r.Rejected): self.app(stamp="2026-01-12T09:15:00+05:30")
        with self.assertRaises(r.Rejected): self.app(phone="+12025550102",job="CH-MUM-REF")
        self.assertEqual(r.filehash(self.path),before)
    def test_text_not_formula(self):
        self.job(); self.app(**{"Notes / latest response":"=1+1"})
        wb=self.get(); tab=r.candidate_table(wb,self.biz); row=next(tab.rows())[0]
        self.assertEqual(tab.ws.cell(row,tab.cols["Notes / latest response"]).data_type,"s")
    def test_queue_and_audit(self):
        self.job(); app=self.app()["application_id"]
        req={"Task ID":"SYN-TASK","Requested action":"Draft venue","Application ID":app}
        self.cli("new-task","--json",json.dumps(req))
        self.assertFalse(self.cli("new-task","--json",json.dumps(req))["created"])
        self.assertEqual(self.cli("tasks","--id","SYN-TASK")["Company"],"Chaayos")
        self.cli("claim","SYN-TASK")
        err=self.cli("claim","SYN-TASK",ok=False); self.assertIn("pending",err.lower())
        draft=self.cli("draft-venue","--app",app,"--task","SYN-TASK","--city","mumbai")
        self.assertEqual(draft["delivery"],"not sent")
        self.assertIn("Crystal Towers",draft["message"])
        err=self.cli("draft-venue","--app",app,"--task","SYN-TASK","--city","delhi",ok=False)
        self.assertIn("confirmation",err)
        self.assertIn("MG road, Gurgaon, Delhi 400012",self.cli("draft-venue","--app",app,"--task","SYN-TASK","--city","delhi","--address-confirmed")["message"])
        err=self.cli("status","SYN-TASK","Completed","--evidence","done",ok=False)
        self.assertIn("evidence",err.lower())
        self.cli("status","SYN-TASK","Needs Attention","--evidence","Waiting for authorized external connection")
        self.cli("edit","SYN-TASK","--json",'{"Requested action":"Draft revised venue"}')
        self.cli("status","SYN-TASK","Pending")
        self.cli("claim","SYN-TASK")
        self.cli("cancel","SYN-TASK")
        self.assertIn("Invalid transition",self.cli("status","SYN-TASK","Completed","--evidence","Synthetic verified result only",ok=False))
        rows=[d for _,d in r.table(self.get(),"Activity Log",r.LOG).rows() if d["Task ID"]=="SYN-TASK"]
        self.assertEqual([x["Action / change"] for x in rows],["CREATE","CLAIM","STATUS","EDIT","RETRY","CLAIM","CANCEL"])
        self.assertEqual(rows[-1]["Status after action"],"Cancelled")
    def test_lock_dryrun_and_optimistic_version(self):
        before=r.filehash(self.path)
        self.cli("--dry-run","new-task","--json",'{"Requested action":"Dry-run only","Task ID":"D1"}')
        self.assertEqual(before,r.filehash(self.path))
        lock=Path(str(self.path)+".recruiter.lock"); lock.write_text("test")
        try: self.assertIn("lock",self.cli("new-task","--json",'{"Requested action":"Lock test"}',ok=False))
        finally: lock.unlink()
        self.cli("new-task","--json",'{"Requested action":"Version test","Task ID":"V1"}')
        self.assertIn("changed",self.cli("claim","V1","--expected-updated","2020-01-01T00:00:00",ok=False))
        self.assertEqual(self.cli("tasks","--id","V1")["Status"],"Pending")
    def test_separate_company_sheet(self):
        another={"company":"Synthetic Future Company","candidate_sheet":"Future Candidates"}
        with r.workbook_transaction(self.path) as wb:
            r.add_job(wb,another,{"Job ID":"FUTURE-JOB","Job title / name":"Synthetic role","Source / portal":"Synthetic"},"Test")
            r.upsert_application(wb,another,{"Job ID":"FUTURE-JOB","Phone":"+12025550101","Candidate name":"Synthetic"},"Test")
        wb=self.get()
        self.assertEqual(r.search_candidates(wb,self.biz),[])
        self.assertEqual(len(r.search_candidates(wb,another)),1)
    def test_delivered_workbook_copy(self):
        source=os.environ.get("RECRUITING_WORKBOOK")
        if not source: self.skipTest("Set RECRUITING_WORKBOOK for integration test")
        source=Path(source); before=r.filehash(source); shutil.copyfile(source,self.path)
        orig=load_workbook(source); orig_formula={c.coordinate:c.value for row in orig["Overview"] for c in row if c.data_type=="f"}
        job_sheet=orig["Jobs"]; ref=job_sheet.auto_filter.ref
        self.cli("add-job","--json","@"+str(BASE/"examples/job.json"))
        aid=self.cli("upsert-application","--json","@"+str(BASE/"examples/application.json"))["application_id"]
        req={"Task ID":"LOCAL-INTEGRATION","Requested action":"Test only","Application ID":aid}
        self.cli("new-task","--json",json.dumps(req)); self.cli("claim","LOCAL-INTEGRATION")
        self.cli("status","LOCAL-INTEGRATION","Needs Attention","--evidence","Synthetic test: external actions intentionally disabled")
        wb=self.get()
        self.assertEqual(wb.sheetnames,orig.sheetnames)
        self.assertEqual(wb["Jobs"].auto_filter.ref,ref)
        self.assertEqual({c.coordinate:c.value for row in wb["Overview"] for c in row if c.data_type=="f"},orig_formula)
        self.assertEqual(len(r.search_candidates(wb,self.biz)),1)
        self.assertEqual(self.cli("tasks","--id","LOCAL-INTEGRATION")["Status"],"Needs Attention")
        self.assertEqual(r.filehash(source),before)

if __name__=="__main__": unittest.main()
