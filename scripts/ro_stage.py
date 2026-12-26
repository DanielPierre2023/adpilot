"""Ephemeral inbox for a single authorized staging run. No production bindings."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time

def main():
    import requests
    run = os.environ["GITHUB_RUN_ID"]
    account = os.environ["STAGING_ACCOUNT_ID"]
    if (os.environ["GITHUB_REPOSITORY"] != "DanielPierre2023/adpilot" or
        os.environ["GITHUB_REF_NAME"] != "qa/ro-paired-avatars-20261225" or
        os.environ["GITHUB_RUN_ATTEMPT"] != "1" or not run.isdigit() or
        not re.fullmatch('[a-f0-9]{32}',account)):
        sys.exit("Invalid staging target")
    work = Path(os.environ["RUNNER_TEMP"])/'paired'
    script = "adpilot-staging-ro-"+run
    url = f'https://api.cloudflare.com/client/v4/accounts/{account}/workers/scripts/{script}'
    if not os.environ.get('SHARED_WORKERS_TOKEN'):
        sys.exit("Not configured as shared staging Workers account")
    headers = {'Authorization': 'Bearer '+os.environ['SHARED_WORKERS_TOKEN']}
    def call(method, suffix='', **args):
        return requests.request(method,url+suffix,headers=headers,timeout=40,allow_redirects=False,**args)
    def require(r,operation):
        if not (r.status_code in (200,201) and r.json()['success']):
            try:
                code = int(r.json()['errors'][0]['code'])
            except Exception:
                code = 0
            sys.exit(f"Temporary staging {operation} failed HTTP {r.status_code} / {code}")
    identity=requests.get(f'https://api.cloudflare.com/client/v4/accounts/{account}/workers/subdomain',
                          headers=headers,timeout=15,allow_redirects=False)
    require(identity,'identity')
    if identity.json()['result']['subdomain'] != 'daniel-dobos' or not re.fullmatch('adpilot-staging-ro-[0-9]{8,18}',script):
        sys.exit("Wrong staging target")
    def absent():
        listing = requests.get(url.rsplit("/", 1)[0],headers=headers,timeout=25,allow_redirects=False)
        require(listing,"check")
        payload = listing.json()
        rows = payload['result']
        if not isinstance(rows,list) or not all(isinstance(obj.get('id'),str) for obj in rows):
            sys.exit("Unable to verify staging worker list.")
        if (payload.get('result_info') or {}).get('total_pages',1) > 1:
            sys.exit("Ambiguous staging worker list.")
        return not any(obj["id"] == script for obj in rows)
    marker = work / 'inbox-owner'
    if sys.argv[1] == "remove":
        if not marker.exists() or marker.read_text() != script:
            return
        for delay in (1,3,7):
            r=call("DELETE")
            if r.status_code in (200,204,404) and absent():
                print("Verified deletion of this run's temporary staging inbox.")
                marker.unlink()
                return
            time.sleep(delay)
        sys.exit("Check temporary inbox deletion")
    if sys.argv[1] != "create" or not absent():
        sys.exit("Cannot confirm an unused staging name")
    token = 'Bearer '+secrets.token_urlsafe(32)
    (work/'poll').write_text(token)
    vars_ = {'RUN':run,'POLL':hashlib.sha256(token.encode()).hexdigest(),
             'EXPIRES':str(int((time.time()+1320)*1000))}
    meta = {"main_module":"service.mjs","compatibility_date":"2025-09-01",
            "bindings":[{"type":"durable_object_namespace","name":"INBOX","class_name":"StagingInbox"},
                        *[dict(type="plain_text",name=k,text=v) for k,v in vars_.items()]],
            "migrations":{"new_tag":"v1","steps":[{"new_sqlite_classes":["StagingInbox"]}]}}
    module = Path(__file__).with_name('ro_inbox.mjs').read_bytes()
    marker.write_text(script)
    r=call("PUT",files={'metadata':(None,json.dumps(meta),'application/json'),
                        'service.mjs':('service.mjs',module,'application/javascript+module')})
    require(r,"creation")
    require(call("POST","/subdomain",json={"enabled":True,"previews_enabled":False}),"address")
    address=f'https://{script}.daniel-dobos.workers.dev'
    for _ in range(10):
        try:
            page=requests.get(address,timeout=7,allow_redirects=False)
            if page.status_code==200 and "Run "+run in page.text:
                print("Temporary staging inbox active for this run only.")
                return
        except requests.RequestException:
            pass
        time.sleep(3)
    sys.exit("Staging URL did not become ready")

if __name__=="__main__":
    os.umask(0o077)
    main()
