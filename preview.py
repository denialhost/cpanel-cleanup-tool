"""Local, synthetic preview. No account files or real deletion are accessed."""
import argparse
import copy
import json
import mimetypes
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, unquote_plus

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "plugin"
WHM = ROOT / "whm"
sys.path.insert(0, str(PLUGIN))
from cct_core import CleanupError, MAILBOXES, same_item
from cct_mail import normalize_cutoff, checked_scope
GIB = 1024**3
MIB = 1024**2

WHM_ACCOUNTS = [
    {"user": "tienda", "domain": "tienda.cl", "plan": "business", "diskused": "19.4G", "disklimit": "20G", "email": "admin@tienda.cl"},
    {"user": "blogdemo", "domain": "blog.demo", "plan": "starter", "diskused": "3.1G", "disklimit": "5G", "email": "hola@blog.demo"},
    {"user": "agencia", "domain": "agencia.example", "plan": "pro", "diskused": "42G", "disklimit": "50G", "email": "ops@agencia.example"},
    {"user": "correo", "domain": "correo.local", "plan": "mail", "diskused": "980M", "disklimit": "1024M", "email": "postmaster@correo.local"},
    {"user": "archivo", "domain": "archivo.local", "plan": "storage", "diskused": "120G", "disklimit": "200G", "email": "ops@archivo.local"},
    {"user": "demo", "domain": "demo.local", "plan": "starter", "diskused": "180M", "disklimit": "unlimited", "email": "hola@demo.local"},
]


def fixture():
    now = time.time()
    data = [
        ("backups/backup-2026-08-01.tar.gz", 1.82*GIB, 79, "backups", "review", "Confirma que tienes una copia vigente antes de eliminar este respaldo."),
        ("backups/backup-2026-10-18.tar.gz", 2.1*GIB, 1, "backups", "protected", "Se conserva el respaldo más reciente de esta carpeta."),
        ("logs/tienda.cl-ssl_log-Sep-2026.gz", 842*MIB, 33, "logs", "candidate", "Registro rotado sin modificaciones durante al menos 7 días."),
        (".trash/catalogo-anterior.zip", 468*MIB, 48, "trash", "review", "Archivo en la papelera del administrador de archivos."),
        ("public_html/wp-content/updraft/backup-2026-07-15-db.sql.gz", 318*MIB, 96, "backups", "review", "Revisa los respaldos: este puede ser parte de un conjunto de varios archivos."),
        ("public_html/wp-content/updraft/backup-2026-10-17-db.sql.gz", 334*MIB, 2, "backups", "protected", "Se conserva el respaldo más reciente de esta carpeta."),
        ("logs/tienda.cl-Aug-2026.gz", 241*MIB, 63, "logs", "candidate", "Registro rotado antiguo."),
        (".trash/imagenes-campana-2025.zip", 196*MIB, 121, "trash", "review", "Archivo en la papelera del administrador de archivos."),
        ("mail/tienda.cl/ventas/.Junk/cur/1751000021.M932:2,S", 24*MIB, 42, "spam", "review", "Mensaje en spam. Eliminación mediante cPanel por su UID."),
        ("mail/tienda.cl/ventas/.Trash/cur/1751000321.M102:2,S", 18.4*MIB, 51, "mail_trash", "review", "Mensaje en la papelera de correo."),
        ("mail/tienda.cl/contacto/.Junk/cur/1751000721.M122:2,S", 12.8*MIB, 20, "spam", "review", "Mensaje en spam."),
        ("mail/tienda.cl/contacto/.Trash/cur/1751000921.M222:2,S", 8.2*MIB, 11, "mail_trash", "review", "Mensaje en la papelera de correo."),
        ("logs/error_log.3.gz", 76*MIB, 26, "logs", "candidate", "Registro rotado antiguo."),
        ("public_html/error_log", 126*MIB, 0, "logs", "protected", "Puede ser un registro activo. Requiere rotación antes de limpiarlo."),
        (".trash/informe-antiguo.pdf", 6.8*MIB, 32, "trash", "review", "Archivo en la papelera."),
        ("logs/error_log.1.gz", 18*MIB, 2, "logs", "protected", "Registro reciente: conservar durante al menos 7 días."),
        ("mail/tienda.cl/ventas/.Junk/cur/demo-extra-1:2,S", 6*MIB, 55, "spam", "review", "Mensaje de ejemplo en spam."),
        ("mail/tienda.cl/ventas/.Junk/new/demo-extra-2", 4*MIB, 71, "spam", "review", "Mensaje de ejemplo en spam."),
    ]
    items = []
    for n, (path, size, days, category, risk, reason) in enumerate(data):
        item = {"id": f"demo-{n}", "name": path.rsplit("/",1)[-1], "relative_path":path,
                "path":"/home/tienda/"+path, "category":category, "risk":risk,
                "selectable":risk!="protected", "reason":reason, "size_bytes":int(size),
                "reclaimable_bytes":int(size), "modified_at":now-days*86400,
                "fingerprint":[str(v) for v in (0,n,int(size),int(now-days*86400)*10**9,0,1)]}
        if category in {"spam","mail_trash"}:
            item.update(account="ventas@tienda.cl" if "/ventas/" in path else "contacto@tienda.cl",uid=n+100,mailbox_guid="a"*32,uid_validity="1")
        items.append(item)
    limit,used=20*GIB,int(17.6*GIB)
    mail_items=[]
    for item in items:
        if item["category"] in {"spam","mail_trash"}:
            row=copy.deepcopy(item)
            row.update(category="mail_date",mailbox="INBOX.Junk" if item["category"]=="spam" else "INBOX.Trash")
            mail_items.append(row)
    examples=[("ventas@tienda.cl","INBOX",14,5), ("ventas@tienda.cl","INBOX",410,42),
              ("ventas@tienda.cl","INBOX.Sent",680,68), ("ventas@tienda.cl","INBOX.Archivo.2024",760,126),
              ("ventas@tienda.cl","INBOX.Junk",410,8), ("ventas@tienda.cl","INBOX.Trash",500,12),
              ("ventas@tienda.cl","INBOX",62,34), ("ventas@tienda.cl","INBOX.Sent",90,56),
              ("contacto@tienda.cl","INBOX",430,26), ("contacto@tienda.cl","INBOX.Sent",740,41),
              ("contacto@tienda.cl","INBOX.Trash",490,7), ("contacto@tienda.cl","INBOX",10,3),
              ("contacto@tienda.cl","INBOX.Proyectos.Niño",510,55), ("tienda","INBOX",520,11),
              ("tienda","INBOX.Drafts",450,2), ("tienda","INBOX.Trash",470,4)]
    for n,(address,folder,age,size_mib) in enumerate(examples):
        local,domain=address.rsplit('@',1) if '@' in address else ('','')
        base=f"mail/{domain}/{local}" if domain else "mail"
        location=base+("" if folder=="INBOX" else "/."+folder[6:])+f"/cur/demo-message-{n}:2,S"
        size=int(size_mib*MIB)
        mail_items.append({"id":f"mail-demo-{n}","name":f"demo-message-{n}","relative_path":location,"path":"/home/tienda/"+location,
            "category":"mail_date","risk":"review","selectable":True,"reason":"Mensaje anterior a la fecha elegida.",
            "size_bytes":size,"reclaimable_bytes":size,"modified_at":now-age*86400,"fingerprint":[str(v) for v in (0,1000+n,size,int(now-age*86400)*10**9,0,1)],
            "account":address,"uid":200+n,"uid_validity":"42","mailbox_guid":f"{n+1:032x}","mailbox":folder})
    storage={"mail":int(7.6*GIB),"web":int(5.2*GIB),"databases":int(1.4*GIB),"backups":int(2.3*GIB),"logs":int(.25*GIB)}
    storage["other"]=used-sum(storage.values())
    return {"items":items,"mail_items":mail_items,"partial":False,"warnings":[],"scanned_at":now,"visited":8421,
            "storage":{"status":"ok","basis":"allocated_bytes","categories":[{"key":key,"bytes":value} for key,value in storage.items()],"source":"demo"},
            "account":{"username":"tienda","home":"/home/tienda"},"version":"0.4.14",
            "quota":{"limit_bytes":limit,"used_bytes":used,"free_bytes":limit-used,"source":"demo"}}


DEMO_ACCOUNTS=[{"address":"tienda","main":True},{"address":"ventas@tienda.cl","main":False},{"address":"contacto@tienda.cl","main":False}]


def demo_mail_preview(snapshot, addresses, cutoff, scope):
    cutoff,scope=normalize_cutoff(cutoff),checked_scope(scope)
    if not isinstance(addresses,list) or not addresses or not all(isinstance(a,str) for a in addresses) or not set(addresses)<={a['address'] for a in DEMO_ACCOUNTS}:
        raise CleanupError("Selecciona cuentas de correo válidas.")
    rows=[i for i in snapshot['mail_items'] if i['account'] in addresses and i['modified_at']<cutoff['epoch'] and
          (scope=='all' or i['mailbox'].removeprefix('INBOX.').lower() in MAILBOXES)]
    summaries=[]
    for address in addresses:
        selected=[i for i in rows if i['account']==address]
        folders=[]
        for folder in dict.fromkeys(i['mailbox'] for i in selected):
            group=[i for i in selected if i['mailbox']==folder]
            folders.append({'name':folder,'messages':len(group),'bytes':sum(i['reclaimable_bytes'] for i in group)})
        summaries.append({'address':address,'messages':len(selected),'estimated_bytes':sum(i['reclaimable_bytes'] for i in selected),'folders':folders})
    return {'items':rows,'accounts':summaries,'cutoff':cutoff,'scope':scope,'messages':len(rows),
            'estimated_bytes':sum(i['reclaimable_bytes'] for i in rows),'partial':False,'warnings':[],
            'scanned_at':time.time(),'visited':len(snapshot['mail_items']),'quota':copy.deepcopy(snapshot['quota'])}


class Preview(BaseHTTPRequestHandler):
    snapshot = fixture()
    analysis = None
    audit_events = None

    def log_message(self, *_):
        pass

    def send(self, data, status=200, content_type="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        return self.headers.get("Host", "").split(":")[0] in {"127.0.0.1", "localhost"}

    def query(self):
        return {key: values[-1] for key, values in parse_qs(urlsplit(self.path).query, keep_blank_values=True).items()}

    def demo_audit(self):
        if type(self).audit_events is None:
            now = int(time.time())
            type(self).audit_events = [
                {"ts": now - 3600, "actor": "root", "via": "whm", "account": "tienda", "category": "trash",
                 "relative_path": ".trash/informe-antiguo.pdf", "bytes": int(6.8 * MIB), "id": "demo-14", "result": "deleted"},
                {"ts": now - 7200, "actor": "cpanel:tienda", "via": "cpanel", "account": "tienda", "category": "spam",
                 "relative_path": "mail/tienda.cl/ventas/.Junk/cur/1751000021.M932:2,S", "bytes": int(24 * MIB),
                 "id": "demo-8", "result": "deleted"},
                {"ts": now - 10800, "actor": "root", "via": "whm", "account": "tienda", "category": "logs",
                 "relative_path": "logs/tienda.cl-Aug-2026.gz", "bytes": int(241 * MIB), "id": "demo-6",
                 "result": "failed", "error": "El archivo cambió después del análisis."},
            ]
        return type(self).audit_events

    def whm_asset(self, name):
        mapping = {
            "app.js": WHM / "app.js",
            "styles.css": WHM / "styles.css",
            "model.js": PLUGIN / "model.js",
            "activity.js": PLUGIN / "activity.js",
        }
        path = mapping.get(name)
        if path is None or not path.is_file():
            return self.send({"error": "Recurso no disponible."}, 404)
        content_type = "text/css; charset=utf-8" if name.endswith(".css") else "application/javascript; charset=utf-8"
        return self.send(path.read_bytes(), content_type=content_type)

    def handle_whm_get(self, params):
        action = params.get("action", "page")
        if action in {"page", ""}:
            html = (WHM / "index.html").read_text(encoding="utf-8")
            # Preview is served at /whm; pathname already drives API + assetUrl().
            html = html.replace('href="?action=asset&file=', 'href="/whm?action=asset&file=')
            html = html.replace('src="?action=asset&file=', 'src="/whm?action=asset&file=')
            banner = (
                '<div class="whm-banner" role="status" style="margin:12px 4% 0">'
                'Demostración local con datos ficticios. No es un servidor WHM real.'
                '</div>'
            )
            html = html.replace("<main>", banner + "\n  <main>", 1)
            return self.send(html.encode("utf-8"), content_type="text/html; charset=utf-8")
        if action == "asset":
            return self.whm_asset(params.get("file", ""))
        if action == "accounts":
            return self.send({"accounts": WHM_ACCOUNTS, "version": self.snapshot["version"]})
        if action == "update_check":
            current = self.snapshot["version"]
            return self.send({
                "installed": current,
                "latest": current,
                "update_available": False,
                "prerelease": True,
                "release_name": f"CCT v{current}",
                "release_url": "https://github.com/denialhost/cpanel-cleanup-tool/releases",
                "published_at": "",
                "checked_at": int(time.time()),
            })
        if action == "audit_months":
            return self.send({"months": [time.strftime("%Y-%m", time.gmtime())]})
        if action == "audit_read":
            month = params.get("month") or time.strftime("%Y-%m", time.gmtime())
            return self.send({"month": month, "events": self.demo_audit(), "path": f".cct/audit/{month}.log"})
        if action == "quota":
            return self.send({"quota": self.snapshot["quota"], "account": {"username": params.get("user") or "tienda"}})
        return self.send({"error": "Operación no disponible."}, 404)

    def handle_whm_post(self, params, payload):
        action = params.get("action", "")
        if action == "update_apply":
            if payload.get("confirm") is not True:
                return self.send({"error": "Confirma la actualización para continuar."}, 400)
            return self.send({
                "ok": True,
                "installed": self.snapshot["version"],
                "previous": self.snapshot["version"],
                "message": "Demostración local: no se realiza una actualización real.",
                "log_tail": "",
            })
        if action == "scan_start":
            type(self).analysis = {
                "token": "demo-" + str(time.time_ns()), "created": time.time(), "phase": "files", "done": False,
                "partial": False, "warnings": [], "files_visited": 0, "mail_visited": 0, "directories": 0,
                "visited": 0, "batches": 0, "candidates": len(self.snapshot["items"]), "mail_accounts_total": 3,
                "mail_accounts_done": 0, "account": self.snapshot["account"], "version": self.snapshot["version"],
            }
            return self.send({"scan": self.analysis, "quota": self.snapshot["quota"]})
        if action in {"scan_step", "scan_results"}:
            if not self.analysis or payload.get("token") != self.analysis["token"]:
                return self.send({"error": "El análisis ya no está disponible. Vuelve a analizar."}, 400)
            if action == "scan_step":
                self.analysis["batches"] += 1
                self.analysis["files_visited"] = min(8421, self.analysis["batches"] * 4300)
                self.analysis["directories"] = min(340, self.analysis["batches"] * 170)
                self.analysis["phase"] = "files" if self.analysis["batches"] < 2 else "mail" if self.analysis["batches"] < 3 else "done"
                self.analysis["done"] = self.analysis["phase"] == "done"
                self.analysis["mail_accounts_done"] = 3 if self.analysis["done"] else 0
                self.analysis["mail_visited"] = len(self.snapshot["mail_items"]) if self.analysis["done"] else 0
                self.analysis["visited"] = self.analysis["files_visited"] + self.analysis["mail_visited"]
                return self.send({"scan": self.analysis})
            return self.send({"items": self.snapshot["items"], "next_offset": None, "scan": self.analysis, "quota": self.snapshot["quota"]})
        if action == "refresh":
            return self.send({
                "quota": self.snapshot["quota"], "storage": self.snapshot["storage"],
                "cache_refresh": {"status": "built", "message": "Simulación: se regeneró la caché de uso de disco de esta cuenta.",
                                  "retry_after_seconds": 0, "retry_is_guaranteed": False,
                                  "source": "DiskUsage/clearcache+DiskUsage/buildcache"},
            })
        if action == "delete":
            if payload.get("confirm") != "ELIMINAR":
                return self.send({"error": "Confirmación necesaria."}, 400)
            requested = payload.get("items", [])
            if not isinstance(requested, list) or not 1 <= len(requested) <= 250:
                raise ValueError()
            ids = {item["id"] for item in requested}
            selected = [i for i in self.snapshot["items"] if i["id"] in ids and i["selectable"] and (i["category"] != "backups" or payload.get("backups_ack") is True)]
            size = sum(i["reclaimable_bytes"] for i in selected)
            deleted = {i["id"] for i in selected}
            self.snapshot["items"][:] = [i for i in self.snapshot["items"] if i["id"] not in deleted]
            before = copy.deepcopy(self.snapshot["quota"])
            self.snapshot["quota"]["used_bytes"] -= size
            self.snapshot["quota"]["free_bytes"] += size
            now = int(time.time())
            events = self.demo_audit()
            for item in selected:
                events.append({"ts": now, "actor": "root", "via": "whm", "account": params.get("user") or "tienda",
                               "category": item["category"], "relative_path": item["relative_path"],
                               "bytes": item["reclaimable_bytes"], "id": item["id"], "result": "deleted"})
            return self.send({
                "deleted_ids": sorted(deleted), "estimated_removed_bytes": size, "failed": [], "warnings": [],
                "quota_before": before, "quota": self.snapshot["quota"], "observed_quota_delta_bytes": size,
                "cache_refresh": {"status": "built", "message": "Simulación: se regeneró la caché de uso de disco de esta cuenta.",
                                  "retry_after_seconds": 0, "retry_is_guaranteed": False,
                                  "source": "DiskUsage/clearcache+DiskUsage/buildcache"},
            })
        return self.send({"error": "Operación inválida."}, 404)

    def do_GET(self):
        if not self.allowed():
            return self.send({"error":"Host inválido."},403)
        parsed = urlsplit(self.path)
        path = parsed.path
        if path in {"/whm", "/whm/"}:
            return self.handle_whm_get(self.query())
        if path == "/api/scan":
            result=copy.deepcopy(self.snapshot)
            result.pop("mail_items",None)
            result["scanned_at"]=time.time()
            return self.send(result)
        if path == "/api/quota":
            return self.send({"quota":self.snapshot["quota"]})
        if path == "/api/storage":
            return self.send({"storage":self.snapshot["storage"]})
        if path == "/api/mail_accounts":
            return self.send({"accounts":DEMO_ACCOUNTS})
        filename = "index.html" if path == "/" else path.lstrip("/")
        if filename not in {"index.html","styles.css","app.js","model.js","mail.js","mail-model.js","activity.js","icon.svg"}:
            return self.send({"error":"No disponible."},404)
        body=(PLUGIN/filename).read_bytes()
        if filename == "index.html":
            body=body.replace(b'data-demo="false"',b'data-demo="true"')
        content_type={".js":"text/javascript; charset=utf-8",".css":"text/css; charset=utf-8",".html":"text/html; charset=utf-8",".svg":"image/svg+xml"}[Path(filename).suffix]
        self.send(body,content_type=content_type)

    def do_POST(self):
        origin=self.headers.get("Origin")
        expected="http://"+self.headers.get("Host","")
        if not self.allowed() or (origin and origin!=expected) or self.headers.get("X-CCT-Request")!="1":
            return self.send({"error":"Solicitud inválida."},403)
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0 < length <= 1024*1024:
                raise ValueError()
            payload=json.loads(self.rfile.read(length))
            if not isinstance(payload,dict):
                raise ValueError()
            path=urlsplit(self.path).path
            if path in {"/whm", "/whm/"}:
                return self.handle_whm_post(self.query(), payload)
            if path=="/api/scan_start":
                type(self).analysis={"token":"demo-"+str(time.time_ns()),"created":time.time(),"phase":"files","done":False,"partial":False,
                    "warnings":[],"files_visited":0,"mail_visited":0,"directories":0,"visited":0,"batches":0,
                    "candidates":len(self.snapshot['items']),"mail_accounts_total":3,"mail_accounts_done":0,"account":self.snapshot['account'],"version":self.snapshot['version']}
                return self.send({"scan":self.analysis,"quota":self.snapshot['quota']})
            if path in {"/api/scan_step","/api/scan_results"}:
                if not self.analysis or payload.get('token')!=self.analysis['token']:
                    return self.send({"error":"El análisis ya no está disponible. Vuelve a analizar."},400)
                if path=="/api/scan_step":
                    time.sleep(1)
                    self.analysis['batches']+=1
                    self.analysis['files_visited']=min(8421,self.analysis['batches']*4300)
                    self.analysis['directories']=min(340,self.analysis['batches']*170)
                    self.analysis['phase']='files' if self.analysis['batches']<2 else 'mail' if self.analysis['batches']<3 else 'done'
                    self.analysis['done']=self.analysis['phase']=='done'
                    self.analysis['mail_accounts_done']=3 if self.analysis['done'] else 0
                    self.analysis['mail_visited']=len(self.snapshot['mail_items']) if self.analysis['done'] else 0
                    self.analysis['visited']=self.analysis['files_visited']+self.analysis['mail_visited']
                    return self.send({"scan":self.analysis})
                return self.send({"items":self.snapshot['items'],"next_offset":None,"scan":self.analysis,"quota":self.snapshot['quota']})
            if path=="/api/reset":
                type(self).snapshot=fixture()
                type(self).analysis=None
                type(self).audit_events=None
                return self.send({"ok":True})
            if path=="/api/refresh":
                return self.send({"quota":self.snapshot["quota"],"storage":self.snapshot["storage"],"cache_refresh":{"status":"built","message":"Simulación: se regeneró la caché de uso de disco de tu cuenta.","retry_after_seconds":0,"retry_is_guaranteed":False,"source":"DiskUsage/clearcache+DiskUsage/buildcache"}})
            if path=="/api/mail_preview":
                return self.send(demo_mail_preview(self.snapshot,payload.get('accounts'),payload.get('cutoff'),payload.get('scope')))
            if path not in {"/api/delete","/api/mail_delete"}:
                return self.send({"error":"Operación inválida."},404)
            requested=payload.get("items",[])
            if not isinstance(requested,list) or not 1<=len(requested)<=250:
                raise ValueError()
            ids={item["id"] for item in requested}
            if path=="/api/mail_delete":
                if payload.get('confirm')!='ELIMINAR CORREOS' or payload.get('irreversible_ack') is not True or (payload.get('scope')=='all' and payload.get('all_folders_ack') is not True):
                    return self.send({'error':'Confirma el borrado permanente y el alcance.'},400)
                result=demo_mail_preview(self.snapshot,sorted({i['account'] for i in requested}),payload.get('cutoff'),payload.get('scope'))
                eligible={i['id']:i for i in result['items']}
                selected=[eligible[i['id']] for i in requested if i['id'] in eligible and same_item(i,eligible[i['id']])]
            else:
                if payload.get("confirm")!="ELIMINAR":
                    return self.send({"error":"Confirmación necesaria."},400)
                selected=[i for i in self.snapshot["items"] if i["id"] in ids and i["selectable"] and (i["category"]!="backups" or payload.get("backups_ack") is True)]
            size=sum(i["reclaimable_bytes"] for i in selected)
            deleted={i["id"] for i in selected}
            self.snapshot["items"][:]=[i for i in self.snapshot["items"] if i["id"] not in deleted]
            self.snapshot["mail_items"][:]=[i for i in self.snapshot["mail_items"] if i["id"] not in deleted]
            before=copy.deepcopy(self.snapshot["quota"])
            self.snapshot["quota"]["used_bytes"]-=size
            self.snapshot["quota"]["free_bytes"]+=size
            for item in selected:
                relative=item['relative_path']
                root=relative.split('/')[0]
                category='mail' if root=='mail' else 'web' if root in {'public_html','public_ftp'} else 'backups' if root in {'backups','backup'} else 'logs' if root=='logs' else 'other'
                counter=next(row for row in self.snapshot['storage']['categories'] if row['key']==category)
                counter['bytes']=max(0,counter['bytes']-item['reclaimable_bytes'])
            return self.send({"deleted_ids":sorted(deleted),"estimated_removed_bytes":size,"failed":[],"warnings":[],"quota_before":before,"quota":self.snapshot["quota"],"observed_quota_delta_bytes":size,"cache_refresh":{"status":"built","message":"Simulación: se regeneró la caché de uso de disco de tu cuenta.","retry_after_seconds":0,"retry_is_guaranteed":False,"source":"DiskUsage/clearcache+DiskUsage/buildcache"}})
        except (CleanupError,ValueError,TypeError,KeyError):
            self.send({"error":"Solicitud inválida."},400)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Vista previa CCT con datos ficticios, sin borrado real.")
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    server=ThreadingHTTPServer(("127.0.0.1",args.port),Preview)
    port = server.server_address[1]
    print(f"Vista previa cPanel: http://127.0.0.1:{port}/", flush=True)
    print(f"Vista previa WHM:    http://127.0.0.1:{port}/whm", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
