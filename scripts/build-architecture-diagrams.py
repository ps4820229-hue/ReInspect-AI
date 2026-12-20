#!/usr/bin/env python3
"""Generate matching submission SVG/PNG diagrams; Python + Pillow, no hardware I/O."""
from pathlib import Path
from html import escape
import json,math,textwrap
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/diagrams'
W,H=1600,1100
REG=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
BOLD=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
# Each row is read left to right. Edges are explicit, not implied by position.
SPECS=[
('01-complete-ecosystem','Complete ReInspect ecosystem','Four purpose-built workspaces; shared, property-scoped records.',[
('Administrator','Property setup, map versions,\nworkflow configuration and access','implemented'),('Manager','Assignments, evidence review,\ninspection and materials planning','implemented'),('Resident + worker','Private reports, task progress,\nmaterials and repair evidence','implemented'),
('Shared FastAPI service','Authentication, membership scope,\nrevision checks and durable workflows','implemented'),('Database + private evidence','SQLAlchemy / Alembic / SQLite\nProtected files and audit history','implemented'),('Fleet + camera interfaces','Contracts, isolated simulator and\nauthenticated signaling','implemented'),
('Jetson Orin Nano 8GB','Separately integrated local AI,\ncamera and sensor services','pending'),('Physical robot','LiDAR, Arduino, encoders,\nlocalization and navigation','pending'),('Operational deployment','Commissioning, network review\nand field evaluation required','pending')],[(0,3),(1,4),(2,5),(3,4),(4,5),(3,6),(4,7),(5,8)]),
('02-jetson-hardware','Jetson hardware architecture','Target components and responsibility boundaries; no physical commissioning claimed.',[
('FINGERS USB webcam','1080 Hi-Res USB source\nOne acquisition owner','pending'),('Jetson Orin Nano 8GB','Existing local AI and\nread-only publisher integration','pending'),('LiDAR','Actual driver, scan freshness\nand frame alignment required','pending'),
('Acquisition + privacy','Shared frames; privacy processing\nbefore the viewing branch','pending'),('AI / sensor service','Inference, odometry and\nlocalization owned externally','pending'),('Arduino + encoders','Communication and feedback\nrequire physical verification','pending'),
('Camera publisher interface','Authenticated demand and\nbounded video-only sessions','implemented'),('Backend diagnostics','Scoped ingestion and truthful\nunavailable/null states','implemented'),('Navigation / actuators','Physical operation disabled\nin this software delivery','pending')],[(0,1),(1,2),(0,3),(1,4),(2,5),(3,6),(4,7),(5,8)]),
('03-camera-local-ai','Camera and local AI processing','Viewing lifecycle never owns the inference lifecycle.',[
('Single USB acquisition','Existing Jetson owner\nNo reopening per viewer','pending'),('Local AI inference','Runs during authorised inspection\nindependent of viewer count','pending'),('Privacy processing','Apply current property policy\nand restricted-zone rules','pending'),
('Shared frame hub','Bounded latest-frame queues\nNo retained frame for new viewers','implemented'),('Frame metadata','Actual capture time; measured FPS\nNo guessed overlay association','implemented'),('Video-only peer adapter','Target 640×480, up to 15 FPS\nNo microphone or audio track','implemented'),
('Authorised viewer','Explicit start; fresh-frame display\nStop / fullscreen / overlay controls','implemented'),('Protected evidence request','Separate authority; bounded capture\nAuthenticated image retrieval','implemented'),('Physical acceptance','Validate image quality, privacy\nand inference resource priority','pending')],[(0,1),(1,2),(0,3),(1,4),(2,5),(3,6),(4,7),(5,8)]),
('04-on-demand-streaming','On-demand video streaming','Implemented session/signaling software; publisher connection awaits commissioning.',[
('User selects View live camera','Page opening does not start media\nAdmin / manager only with grant','implemented'),('Backend checks authority','Active login, property scope,\npolicy, grant and fresh publisher','implemented'),('Bounded viewing session','Offer / answer signaling\nOne video section, no audio','implemented'),
('Publisher demand lease','First viewer requests transmission\nExpired demand closes media','implemented'),('Jetson media source','Existing shared acquisition\nPrivacy enforced before encoding','pending'),('Browser WebRTC viewer','Show only fresh frames\nNo public camera URL','implemented'),
('Disconnect / stop / logout','Session cleanup, grant revocation\nand server-side expiry','implemented'),('Last viewer leaves','Close media peers and tracks\nNever stop local inference','implemented'),('Audit + evidence','Session history and separately\nauthorised evidence capture','implemented')],[(0,1),(1,2),(0,3),(1,4),(2,5),(3,6),(4,7),(5,8)]),
('05-lidar-mapping','LiDAR and mapping architecture','Stored-map workflows work without claiming live sensor or pose availability.',[
('LiDAR + pose source','Real scan / odometry / localization\nSeparately commissioned','pending'),('Read-only mapping contract','Robot, scope, timestamps,\nmap revision and frame proof','implemented'),('Defensive renderer','Reject stale / unaligned data\nUnavailable until proven fresh','implemented'),
('Offline map import','PGM / YAML and validated\nmap geometry / coordinates','implemented'),('Administrator draft','Stations, checkpoints and\nrestricted zones; revision checks','implemented'),('Immutable map storage','Revision bundles; export\nRestore creates a new draft','implemented'),
('Publish canonical revision','Property / floor scope retained\nHistorical references preserved','implemented'),('Manager map + workflows','Use published geometry\nPin exact revision for planning','implemented'),('Physical mapping/navigation','No sensor connection or motion\nauthorized by map publication','pending')],[(0,1),(1,2),(0,3),(1,4),(2,5),(3,4),(4,5),(3,6),(4,7),(5,8)]),
('06-resident-complaint','Resident complaint lifecycle','Private reporting connects to shared maintenance work without exposing other residents.',[
('Approved resident','Active scoped membership\nValid unit for private requests','implemented'),('Submit complaint','Description, allowed location\nand optional protected evidence','implemented'),('Manager reviews','Shared work record; approve /\nreject / assign through valid states','implemented'),
('Resident timeline','Durable scoped status and\nnotification records','implemented'),('Worker repairs','Assignment, evidence and\ncompletion request','implemented'),('Manager verifies','Review required evidence\nExplicit verification / closure','implemented'),
('Resident informed','Review outcome in own account\nNo external delivery guarantee','implemented'),('Unresolved issue','Supported reopening returns\nthe issue for review','implemented'),('History retained','Complaint, work and decisions\nremain linked and auditable','implemented')],[(0,1),(1,2),(0,3),(1,4),(2,5),(3,6),(4,7),(5,8),(6,7),(7,8)]),
('07-worker-maintenance','Worker maintenance lifecycle','People perform repairs; the application coordinates tasks and evidence.',[
('Approved worker','Property-scoped account\nOnly assigned work is accessible','implemented'),('Accept assignment','Offered → accepted\nRevision-protected transitions','implemented'),('Start work / report hold','Actionable task and location\nHold reason when needed','implemented'),
('Request materials','Catalogue quantities, purpose\nand destination; task optional','implemented'),('Repair evidence','Protected attachment and notes\nEvidence gates / explicit exceptions','implemented'),('Submit completion','Completion requests verification\nDoes not silently close the issue','implemented'),
('Manager review','Inspect evidence and permitted\nverification / closure states','implemented'),('Resident update','Durable account notification\nand visible complaint history','implemented'),('Rework when needed','Return to review / reopen through\nexisting permitted workflow','implemented')],[(0,1),(1,2),(0,3),(1,4),(2,5),(3,4),(4,5),(3,6),(4,7),(5,8)]),
('08-material-delivery','Material delivery workflow','Approval, planning and receipt are software workflows; physical transport is gated.',[
('Worker material request','Items, quantities, purpose\nand allowed destination','implemented'),('Manager decision','Approve actual quantities\nor reject with reason','implemented'),('Delivery plan','Stations, cargo capability and\nmap revision validated','implemented'),
('Recurring schedule','Preview occurrences and limits\nTimer creates review requests only','implemented'),('Loading / dispatch gates','Verified capability and authority\nPhysical dispatch remains disabled','implemented'),('Robot carries materials','Commissioned hardware, safety\nand fleet authority required','pending'),
('Worker receipt','Confirm quantities / wrong items\nwithin the permitted lifecycle','implemented'),('Unused return','Bounded by original delivered\nquantity and ownership','implemented'),('Durable delivery history','Shared request / delivery / events\nNo separate duplicate task engine','implemented')],[(0,1),(1,2),(0,3),(1,4),(2,5),(3,6),(4,7),(5,8),(6,7),(7,8)]),
('09-role-permissions','Role-based permissions','Every request is checked at the backend; a visible button is not authority.',[
('Administrator','Property setup, maps, access\nand authorised diagnostics','implemented'),('Property manager','Scoped work, verification,\ninspection and materials planning','implemented'),('Resident / worker','Resident: own complaints\nWorker: assigned maintenance','implemented'),
('Authentication + membership','Active user / session / expiry\nRole, property and ownership','implemented'),('State + revision gates','Permitted transition, current map\nand optimistic concurrency','implemented'),('Camera-specific authority','Admin / manager plus explicit grant\nResident / worker denied','implemented'),
('Integration account','Dedicated identity, property\nand device-bound publisher policy','implemented'),('Privacy + audit','Policy enforcement, protected files\nand traceable decisions','implemented'),('Physical operation boundary','No role can enable actual motion\nfrom this software build','implemented')],[(0,3),(1,4),(2,5),(3,4),(4,5),(3,6),(4,7),(5,8)]),
('10-database-relationships','Database relationships — key entities','Selected actual foreign-key paths; property_id scopes the operational records.',[
('Property → Membership','memberships.property_id\nmemberships.user_id → User','implemented'),('Property → Building','buildings.property_id\nFloor.building_id → Building','implemented'),('Floor → Checkpoint','checkpoints.floor_id\nUnit.floor_id → Floor','implemented'),
('User → Complaint','complaints.resident_id\ncomplaints.ticket_id → Ticket','implemented'),('Checkpoint → Ticket','tickets.checkpoint_id\nAssignment.ticket_id → Ticket','implemented'),('Technician → Assignment','assignments.technician_id\nassignments.assigned_by → User','implemented'),
('Evidence → Complaint','complaints.evidence_id\nassignments.evidence_id → Evidence','implemented'),('Schedule → Occurrence','workflow_occurrences.schedule_id\nOccurrence → reviewed request','implemented'),('Delivery → DeliveryEvent','delivery_events.delivery_id\nDelivery.support_request_id','implemented')],[]) ]

# Explicit data/control relationships replace layout-only connections.
EDGE_OVERRIDES={
 '01-complete-ecosystem':[(0,3),(1,3),(2,3),(3,4),(3,5),(5,6),(6,7),(7,8)],
 '02-jetson-hardware':[(0,1),(2,1),(1,3),(1,4),(5,4),(3,6),(4,7),(5,8)],
 '03-camera-local-ai':[(0,1),(0,2),(2,3),(1,4),(3,5),(5,6),(4,7),(5,8)],
 '04-on-demand-streaming':[(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(7,8)],
 '05-lidar-mapping':[(0,1),(1,2),(3,4),(4,5),(5,6),(6,7),(7,8)],
 '06-resident-complaint':[(0,1),(1,2),(2,4),(4,5),(5,3),(3,6),(6,7),(7,8)],
 '07-worker-maintenance':[(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(7,8)],
 '08-material-delivery':[(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(7,8)],
 '09-role-permissions':[(0,3),(1,3),(2,3),(3,4),(4,5),(6,3),(3,7),(4,8)],
}

def font(n,bold=False): return ImageFont.truetype(str(BOLD if bold else REG),n)
def generate(spec):
 slug,title,subtitle,nodes,edges=spec
 image=Image.new('RGB',(W,H),'#f5f6f8');draw=ImageDraw.Draw(image)
 svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><title>{escape(title)}</title><desc>{escape(subtitle)}</desc><rect width="100%" height="100%" fill="#f5f6f8"/><defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="none" stroke="#7b8793" stroke-width="1.5"/></marker></defs>']
 def text(x,y,s,n=20,color='#18212b',bold=False):
  draw.text((x,y),s,font=font(n,bold),fill=color)
  svg.append(f'<text x="{x}" y="{y+n*.92}" fill="{color}" font-family="DejaVu Sans, sans-serif" font-size="{n}" font-weight="{700 if bold else 400}">{escape(s)}</text>')
 text(54,35,'ReInspect AI',25,'#e84d00',True);text(54,85,title,34,bold=True);text(54,139,subtitle,20,'#596674')
 boxes=[]
 for i in range(len(nodes)):
  c=i%3;r=i//3;boxes.append((54+c*510,220+r*250,460,166))
 for a,b in EDGE_OVERRIDES.get(slug,edges):
  x,y,w,h=boxes[a];xx,yy,ww,hh=boxes[b]
  if y==yy and abs(xx-x)==510:
   p=[(x+w,y+h/2),(xx-12,yy+hh/2)] if xx>x else [(x,y+h/2),(xx+ww+12,yy+hh/2)]
  elif x==xx:
   p=[(x+w/2,y+h),(xx+ww/2,yy-10)] if yy>y else [(x+w/2,y),(xx+ww/2,yy+hh+10)]
  else:
   # Route between rows, outside every card; right-angle paths remain visible.
   if yy>y: p=[(x+w/2,y+h),(x+w/2,y+h+34),(xx+ww/2,yy-34),(xx+ww/2,yy-10)]
   elif yy<y:p=[(x+w/2,y),(x+w/2,y-34),(xx+ww/2,yy+hh+34),(xx+ww/2,yy+hh+10)]
   else:p=[(x+w/2,y),(x+w/2,y-30),(xx+ww/2,yy-30),(xx+ww/2,yy-10)]
  draw.line(p,fill='#7b8793',width=3);ex,ey=p[-1];sx,sy=p[-2];ang=math.atan2(ey-sy,ex-sx);draw.line([(ex-11*math.cos(ang-.5),ey-11*math.sin(ang-.5)),(ex,ey),(ex-11*math.cos(ang+.5),ey-11*math.sin(ang+.5))],fill='#7b8793',width=3)
  path='M'+' L'.join(f'{px} {py}' for px,py in p)
  svg.append(f'<path d="{path}" stroke="#7b8793" stroke-width="3" fill="none" marker-end="url(#arrow)"/>')
 for i,(label,body,status) in enumerate(nodes):
  x,y,w,h=boxes[i];pending=status=='pending';fill='#fff8ed' if pending else '#ffffff';stroke='#b57a23' if pending else '#dce1e6'
  draw.rounded_rectangle((x,y,x+w,y+h),radius=15,fill=fill,outline=None if pending else stroke,width=2)
  if pending:
   for dx in range(14,w-14,12):
    draw.line([(x+dx,y),(min(x+dx+7,x+w-14),y)],fill=stroke,width=2)
    draw.line([(x+dx,y+h),(min(x+dx+7,x+w-14),y+h)],fill=stroke,width=2)
   for dy in range(14,h-14,12):
    draw.line([(x,y+dy),(x,min(y+dy+7,y+h-14))],fill=stroke,width=2)
    draw.line([(x+w,y+dy),(x+w,min(y+dy+7,y+h-14))],fill=stroke,width=2)
  svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="15" fill="{fill}" stroke="{stroke}" stroke-width="2"'+(' stroke-dasharray="7 5"' if pending else '')+'/>')
  draw.rectangle((x+1,y+20,x+5,y+h-20),fill='#b57a23' if pending else '#e84d00')
  svg.append(f'<path d="M{x+3} {y+20} V{y+h-20}" stroke="'+('#b57a23' if pending else '#e84d00')+'" stroke-width="4"/>')
  text(x+22,y+16,label,21,bold=True)
  for j,line in enumerate(body.split('\n')):text(x+22,y+57+j*27,line,18,'#596674')
  text(x+22,y+131,'PHYSICAL INTEGRATION PENDING' if pending else 'IMPLEMENTED SOFTWARE',12,'#8b5c1b' if pending else '#b43d00',True)
 text(54,1000,'Solid / white: implemented software     Dashed / amber: physical integration or field validation pending',18,'#596674')
 text(54,1035,'Architecture scope • No fabricated measurements • No physical robot commands • 20 December 2026',17,'#596674')
 svg.append('</svg>');(OUT/(slug+'.svg')).write_text('\n'.join(svg));image.save(OUT/(slug+'.png'))
 return {'slug':slug,'title':title,'width':W,'height':H,'nodes':len(nodes),'edges':len(EDGE_OVERRIDES.get(slug,edges))}
if __name__=='__main__':
 OUT.mkdir(parents=True,exist_ok=True)
 results=[generate(s) for s in SPECS]
 (OUT/'manifest.json').write_text(json.dumps({'generator':'scripts/build-architecture-diagrams.py','dependency':'Python 3 + Pillow; DejaVu Sans system fonts','diagrams':results},indent=2)+'\n')
 print(f'Generated {len(results)} SVG and {len(results)} PNG diagrams')
