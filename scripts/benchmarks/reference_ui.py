"""Offline reference fixture. Run from repository root, never part of the app."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

REV="c79d946702f215bc59c95b69a2ff0ae76d33d8bf"
TMP=Path(".phase0-backups/repair-ui")
REF=TMP/"frontend"
OUT=Path("docs/v3/13-testing/ui-parity")
def git(*args):
    return subprocess.check_output(["git", *args])
def put(path,text):
    p=REF/path
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(text.strip()+"\n","utf-8")
def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    excluded=["firebase.js","context/AuthContext","api/client.js","services/apiClient","test.js"]
    archive=git("archive",REV,"frontend/src","frontend/public")
    inventory={}
    for item in (arc:=tarfile.open(fileobj=io.BytesIO(archive))):
        if not item.isfile() or not item.name.startswith("frontend/") or ".." in item.name:continue
        if any(k in item.name for k in excluded): continue
        data=arc.extractfile(item).read()
        inventory[item.name]=hashlib.sha256(data).hexdigest()
        path=TMP/item.name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(data)
    lock=json.loads(git("show",REV+":frontend/package-lock.json"))["packages"]
    keys=list(lock[""]["dependencies"])+["vite","@vitejs/plugin-react"]
    deps={k:lock["node_modules/"+k]["version"] for k in keys if k!="firebase"}
    put("package.json",json.dumps(dict(type="module",private=True,dependencies=deps)))
    put("index.html",'<html lang="vi"><meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1"><body style="margin:0"><div id="root"></div><script type="module" src="/src/main.jsx"></script></body></html>')
    put("vite.config.js",'''import react from '@vitejs/plugin-react'
export default {plugins:[react()],resolve:{alias:{"firebase/auth":new URL("./src/firebase.js",import.meta.url).pathname.replace(/^\\/([A-Z]:)/,"$1")}}}''')
    put("src/firebase.js",'''export const browserLocalPersistence={},browserSessionPersistence={},googleProvider={},auth={},EmailAuthProvider={}
export const getRedirectResult=async()=>null
export const signOut=getRedirectResult,signInWithPopup=getRedirectResult,signInWithRedirect=getRedirectResult,signInWithEmailAndPassword=getRedirectResult,
sendPasswordResetEmail=getRedirectResult,setPersistence=getRedirectResult,reauthenticateWithCredential=getRedirectResult,updatePassword=getRedirectResult''')
    put("src/context/AuthContext.jsx",'''import {createContext} from "react"
export const AuthContext=createContext({})
const role=window.fixtureRole
const user=role==="Guest"?null:{id:"fixture",role,username:"Giảng viên",full_name:"Giảng viên",displayName:"Giảng viên",email:"fixture@example.invalid",name:"Giảng viên",status:"active"}
export const AuthProvider=({children})=><AuthContext.Provider value={{user,loading:false}}>{children}</AuthContext.Provider>''')
    put("src/services/apiClient.js",'''export class ApiError extends Error {}
export async function apiRequest(path){
 const items=Object.assign([],{items:[],data:[],total:0,page:1,pages:1,subjects:[],users:[],questions:[],results:[],documents:[],jobs:[],outcomes:[],notifications:[],mappings:[],roles:[],targets:[],prompt_templates:[],evaluation_policies:[],ai_models:[],by_clo:[],by_type:[],by_creator:[],by_origin:[],review_activity:[],clo_bloom:[],unread_count:0})
 if (path==="/exams/fixture")return {id:"fixture",name:"Đề thi",title:"Đề thi",questions:[],status:"DRAFT",variants:[]}
 return items
}''')
    put("src/api/client.js",'''export const API_BASE_URL="/fixture",authHeaders=async()=>({}),parseError=async()=>new Error(),apiFetch=async()=>new Response('{"items":[]}')''')
    record=dict(label="VISUAL_REFERENCE_FIXTURE",commit=REV,tree=git("rev-parse",REV+":frontend").decode().strip(),
                date=git("show","-s","--format=%ci",REV).decode().strip(),excluded=excluded,dependencies=deps,source=inventory)
    (OUT/"reference.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":
    prepare()
