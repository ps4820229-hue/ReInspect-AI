import json,secrets,hashlib,os
from pathlib import Path
from sqlalchemy import select,delete
from .db import ROOT,RUNTIME,now
from .models import *
from .security import hash_password
from .geometry import NODES

def fixture_svg(present=True,capture='Demonstration capture',variant=0):
    box='<path d="M260 239l68-28 53 32-68 31z" fill="#b68a5c"/><path d="M260 239v64l53 36v-65z" fill="#a5754b"/><path d="M313 274v65l68-38v-58z" fill="#c49b6b"/><path d="M291 226l55 34" stroke="#ead6b7" stroke-width="8"/>' if present else '<path d="M280 300l22 20 42-45" fill="none" stroke="#13927d" stroke-width="9"/>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="720" height="440" viewBox="0 0 720 440"><rect width="720" height="440" fill="#e1e8e9"/><path d="M0 0h720L458 202H260z" fill="#f0f4f3"/><path d="M0 440V0l260 202v70z" fill="#c7d4d7"/><path d="M720 0v440L458 272v-70z" fill="#bbcbd0"/><path d="M0 440l260-168h198l262 168z" fill="#9bafb7"/><path d="M260 202h198v70H260z" fill="#e8eeec"/><path d="M0 330l260-89M720 330l-262-89M80 440l206-168M640 440L430 272M0 390h720M190 315h340" stroke="#c4d0d3" stroke-width="2"/><path d="M45 60l105 76v161L45 336zM570 136l105-76v276l-105-39z" fill="#6b8790"/><path d="M57 85l80 57v141l-80 30zM582 142l80-57v228l-80-30z" fill="#7998a0"/><rect x="312" y="157" width="88" height="9" rx="3" fill="#47a58d"/><path d="M177 0l104 202M543 0l-104 202" stroke="#d1dedd" stroke-width="8"/>{box}<rect x="20" y="20" width="187" height="28" rx="4" fill="#102b3c"/><text x="32" y="39" font-family="sans-serif" font-size="13" fill="white">SIMULATED · ILLUSTRATION</text><rect x="0" y="398" width="720" height="42" fill="#102b3c"/><text x="20" y="424" font-size="14" fill="#fff" font-family="sans-serif">Corridor A · {{'Issue visible' if present else 'Clear passage'}} · {capture} · {variant}</text></svg>'''.replace("{'Issue visible' if present else 'Clear passage'}",'Issue visible' if present else 'Clear passage')

def simulated_evidence(db,property_id,present,owner_id=None):
    from .db import uid
    id=uid('EV-');data=fixture_svg(present,now(),secrets.randbelow(999999)).encode()
    folder=RUNTIME/'evidence';folder.mkdir(exist_ok=True)
    filename=id+'.svg';(folder/filename).write_bytes(data)
    ev=Evidence(id=id,property_id=property_id,owner_id=owner_id,filename=filename,media_type='image/svg+xml',sha256=hashlib.sha256(data).hexdigest(),source='simulated',size=len(data))
    db.add(ev);db.flush();return ev

def seed(db):
    if db.scalar(select(Property.id)):return
    for r in ['manager','resident','integration','worker']:
        if not db.get(Role,r):db.add(Role(id=r,name=r.capitalize()))
    p=Property(id='zynk-campus',name='Zynk Campus',settings={'timezone':'Asia/Kolkata','address':'Fictional demonstration campus','notifications':True})
    db.add(p);db.flush()
    db.add(Building(id='block-a',property_id=p.id,name='Academic Block A'));db.flush()
    db.add(Floor(id='ground',property_id=p.id,building_id='block-a',name='Ground Floor',map_id='zynk-ground',map_revision='1'));db.flush()
    db.add(Unit(id='a-101',property_id=p.id,floor_id='ground',name='A-101'));db.add(Unit(id='a-102',property_id=p.id,floor_id='ground',name='A-102'));db.flush()
    credentials={}
    for id,name,role,email,unit in [('manager','Aarav Menon','manager','manager@zynk.local',None),('resident','Priya Shah','resident','resident@zynk.local','a-101'),('resident-two','Rohan Das','resident','resident2@zynk.local','a-102'),('inference','Codex 1 publisher','integration','inference@zynk.local',None)]:
        password=secrets.token_urlsafe(15)
        db.add(User(id=id,name=name,email=email,role=role,password_hash=hash_password(password)));db.flush()
        db.add(Membership(id='membership-'+id,property_id=p.id,user_id=id,unit_id=unit,access_policy='legacy_existing'));db.flush()
        credentials[role if id!='resident-two' else 'resident2']={'email':email,'password':password}
    f=RUNTIME/'credentials.json';f.write_text(json.dumps(credentials,indent=2)+'\n');f.chmod(0o600)
    names={'dock':'Charging Station','entrance':'Main Entrance','corridor-a':'Corridor A','lab':'Laboratory Entrance','corridor-b':'Corridor B','common':'Common Area','maintenance':'Maintenance Room'}
    for id,(x,y) in NODES.items():db.add(Checkpoint(id=id,property_id=p.id,floor_id='ground',name=names[id],x=x,y=y,yaw=0))
    db.add(Zone(id='zone-corridor',property_id=p.id,floor_id='ground',name='Main corridor',kind='cleaning',polygon=[[2,9],[34,9],[34,13],[2,13]]))
    db.add(Zone(id='zone-restricted',property_id=p.id,floor_id='ground',name='Electrical services',kind='restricted',polygon=[[20,15],[24,15],[24,20],[20,20]]))
    db.flush()
    db.add(Robot(id='AMR-01',property_id=p.id,name='Atlas',floor_id='ground',status='available',connection='online',battery=94,x=4,y=11,yaw=0,charging=True,last_seen=now(),source='simulated',requirements='Virtual robot · physical capabilities unverified'));db.flush()
    for cap in ['inspection','reinspection','cleaning','recovery_cleaning']:db.add(Capability(property_id=p.id,robot_id='AMR-01',name=cap,enabled=True,physical_verified=False))
    db.add(Technician(id='tech-ananya',property_id=p.id,name='Ananya Rao',department='Facilities',available=True))
    db.add(Technician(id='tech-vikram',property_id=p.id,name='Vikram Singh',department='Electrical',available=True))
    db.add(SimulationConfig(id='sim-config',property_id=p.id,obstacle_present=True,scenario='normal',speed=4))
    db.add(CleaningSchedule(id='schedule-morning',property_id=p.id,zone_id='zone-corridor',name='Morning corridor round',time_of_day='08:00',enabled=False))
    db.add(Notification(property_id=p.id,user_id='resident',message='Welcome to Zynk Campus. You can report an issue and follow every update here.'))
    db.add(AuditLog(property_id=p.id,actor_id='manager',action='demo.initialized',entity_id=p.id,detail={'fictional':True,'source':'simulated'}))
    db.commit()
