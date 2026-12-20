#!/usr/bin/env python3
"""Produce distributable guides without loading operational storage or secrets.

Run from the project root. Optional --status-json supplies non-secret acceptance
results for Android/Windows/network testing; absent results remain unverified.
"""
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Flowable

ROOT = Path(__file__).resolve().parents[2]
INK = colors.HexColor('#142E36')
TEAL = colors.HexColor('#087D79')
MUTED = colors.HexColor('#53656B')
PALE = colors.HexColor('#EFF6F5')
LINE = colors.HexColor('#D9E4E3')
FONTROOT = Path('/usr/share/fonts/truetype/dejavu')
for name, filename in [('RI', 'DejaVuSans.ttf'), ('RI-Bold', 'DejaVuSans-Bold.ttf'), ('RI-Mono', 'DejaVuSansMono.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(FONTROOT / filename)))
pdfmetrics.registerFontFamily('RI', normal='RI', bold='RI-Bold', italic='RI', boldItalic='RI-Bold')
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='TitleRI', fontName='RI-Bold', fontSize=26, leading=32, textColor=INK, spaceAfter=12))
styles.add(ParagraphStyle(name='KickerRI', fontName='RI-Bold', fontSize=9, leading=13, textColor=TEAL, spaceAfter=12))
styles.add(ParagraphStyle(name='HeadingRI', fontName='RI-Bold', fontSize=17, leading=23, textColor=INK, spaceAfter=14))
styles.add(ParagraphStyle(name='SubRI', fontName='RI-Bold', fontSize=11, leading=16, textColor=INK, spaceBefore=11, spaceAfter=6))
styles.add(ParagraphStyle(name='BodyRI', fontName='RI', fontSize=9.4, leading=15.2, textColor=INK, spaceAfter=9))
styles.add(ParagraphStyle(name='SmallRI', fontName='RI', fontSize=8, leading=12, textColor=MUTED, spaceAfter=6))
styles.add(ParagraphStyle(name='CellRI', fontName='RI', fontSize=8.4, leading=12.7, textColor=INK))
styles.add(ParagraphStyle(name='CodeRI', fontName='RI-Mono', fontSize=8, leading=12.5, textColor=INK, backColor=PALE, borderPadding=8, spaceAfter=10))

def p(text, style='BodyRI'):
    return Paragraph(escape(text).replace('\n', '<br/>'), styles[style])

def table(rows, widths, header=True):
    cells = [[p(str(c), 'CellRI') for c in row] for row in rows]
    t = Table(cells, colWidths=widths, repeatRows=1 if header else 0, hAlign='LEFT')
    commands = [('VALIGN', (0,0), (-1,-1), 'TOP'), ('LEFTPADDING',(0,0),(-1,-1),9), ('RIGHTPADDING',(0,0),(-1,-1),9), ('TOPPADDING',(0,0),(-1,-1),8), ('BOTTOMPADDING',(0,0),(-1,-1),8), ('LINEBELOW',(0,0),(-1,-1),0.4,LINE)]
    if header:
        commands += [('BACKGROUND',(0,0),(-1,0),PALE)]
    t.setStyle(TableStyle(commands))
    return t

class Architecture(Flowable):
    def __init__(self):
        Flowable.__init__(self)
        self.width, self.height = 480, 190
    def draw(self):
        c = self.canv
        def box(x,y,w,h,label,sub):
            c.setFillColor(PALE); c.setStrokeColor(LINE); c.roundRect(x,y,w,h,7,stroke=1,fill=1)
            c.setFillColor(INK); c.setFont('RI-Bold',9); c.drawCentredString(x+w/2,y+h-18,label)
            c.setFont('RI',7.5); c.drawCentredString(x+w/2,y+13,sub)
        for x,label in [(0,'Administrator'),(121,'Manager'),(242,'Resident'),(363,'Worker')]:
            box(x,137,112,48,label,'Existing role workspace')
        box(0,66,475,49,'Private HTTPS application origin','FastAPI + shared permissions + durable workflows + notifications')
        box(0,0,232,43,'Private application storage','Database, evidence and map bundles')
        box(243,0,232,43,'Jetson integration boundary','Authenticated telemetry / sensors / evidence')
        c.setStrokeColor(TEAL); c.setLineWidth(1.2)
        for x in [56,177,298,419]: c.line(x,137,x,115)
        c.line(116,66,116,43); c.line(359,66,359,43)

def page(title, section, content):
    return [p(section.upper(),'KickerRI'), p(title,'HeadingRI')] + content

def sub(title, text):
    return [p(title,'SubRI'), p(text)]

def build(path, pages, subtitle):
    story=[]
    for index, items in enumerate(pages):
        if index: story.append(PageBreak())
        story += items
    def chrome(c, doc):
        c.setStrokeColor(LINE); c.line(21*mm,20*mm,189*mm,20*mm)
        c.setFont('RI',7.3); c.setFillColor(MUTED)
        c.drawString(21*mm,15*mm,'REINSPECT AI  |  '+subtitle)
        c.drawRightString(189*mm,15*mm,str(doc.page))
    SimpleDocTemplate(str(path), pagesize=(210*mm,297*mm), leftMargin=21*mm,rightMargin=21*mm,topMargin=20*mm,bottomMargin=26*mm,
                      title='ReInspect AI - '+subtitle,author='ReInspect Project',subject='Application release documentation',pageCompression=1).build(story,onFirstPage=chrome,onLaterPages=chrome)

def technical():
    return [
      [p('APPLICATION ENGINEERING','KickerRI'),p('ReInspect AI\nTechnical documentation','TitleRI'),p('Cross-platform application release | 20 December 2026','SmallRI'),
       p('A property operations application connecting resident reports, manager review, worker maintenance and administrator-controlled robot integration. The four existing workspaces share one operational backend; mobile and Windows clients do not create separate property databases.'),Architecture(),Spacer(1,10),
       p('Scope and evidence','SubRI'),p('This guide documents implemented application behavior and the boundary with independently maintained Jetson services. Software regression results do not certify physical navigation, sensor calibration, AI accuracy, privacy redaction or transport performance. Operational floor plans and private connection material are excluded from distribution.')],
      page('Four workspaces, one permission model','01 / Identity and scope',[
        p('Authentication identifies the user; the backend separately checks role, active property membership, ownership, assignment and current policy. Opening a workspace URL or hiding a button does not confer access.'),
        table([['Role','Application responsibility','Limits'],['Administrator','Property, equipment, maps, stations and explicit camera grants.','Property-scoped. Does not inherit manager review or worker identity.'],['Manager','Resident approval, AI review, maintenance assignment, completion verification, schedules and delivery oversight.','Only permitted properties; camera viewing needs its own current grant.'],['Resident','Approved unit, private complaint evidence, updates, resolution feedback and reopening.','Own complaints and permitted location only; no robot or live-camera controls.'],['Worker','Assigned tasks, progress, blockage, materials and completion evidence.','Own approved assignments; cannot independently close its own repair.']],[75,220,181]),
        *sub('Sessions and reconnect','Each role keeps its authenticated application session. Logout revokes the current session through the established backend. Network recovery refreshes authoritative server state; an offline screen is not proof that an action was committed. Do not place passwords or bearer credentials into QR codes, server addresses or release files.'),
        *sub('Onboarding','New resident and worker access follows contact verification and manager approval. Apartment and unit associations are legitimate property records. An existing installation retains its accounts rather than recreating users during an update.')]),
      page('Human review from observation to closure','02 / Maintenance lifecycle',[
        table([['Stage','Durable application behavior'],['1. Receive','A bound integration identity submits an AI observation and authorized evidence. Repeated observations retain stable source associations.'],['2. Review','The manager receives a notification, inspects evidence and explicitly dismisses or confirms the finding with a legitimate location. Confidence alone is not confirmation.'],['3. Create / reuse','An explicit reviewed association creates or reuses a maintenance ticket, preventing duplicate work orders for repeated source observations.'],['4. Assign','A manager sets priority, deadline, instructions and an eligible worker. The worker receives assignment updates.'],['5. Perform','The worker accepts, starts, reports progress or blockage, requests materials and submits before/after evidence.'],['6. Verify','Completion requests independent manager verification. The manager closes or reopens the ticket; resident resolution feedback and maintenance history remain linked.']],[80,396]),
        *sub('Evidence handling','Complaint and worker uploads use the existing authenticated evidence workflows. Passive AI evidence remains private to authorized manager review; it is not silently copied into worker-visible records. Evidence capture from live video requires a separate permission and qualified genuine frame.'),
        *sub('Resident workflow','Approved residents report an issue with photographs and a valid location, track status, receive updates, confirm resolution, reopen unresolved complaints and submit feedback. Backend ownership checks prevent access to another resident\'s private complaint.')]),
      page('Maps describe space; they do not certify localization','03 / Mapping and navigation',[
        p('The private recovered library contains 19 genuine imported map assets in the operational installation. They are unassigned and unpublished unless an administrator performs a verified association. None of these assets or their thumbnails is included in the public release.'),
        table([['Implemented application capability','Acceptance boundary'],['PGM/YAML pair and archive import; image previews, content-hash deduplication, fullscreen, zoom, pan, measurement and comparison.','Archive paths and metadata are validated. A file name is never used as a genuine floor association.'],['Administrator floor assignment, draft waypoint/station editing, immutable map publication and version references.','Assignment and explicit publication are separate decisions. Import never activates localization.'],['Authenticated occupancy reception and draft saving; prepared robot pose, heading, route and mission displays.','Live SLAM start/stop, loading and navigation progress must match Codex 1\'s actual service definitions and current frame/time provenance.'],['On-demand LiDAR viewing and session lifecycle helpers.','Raw scans do not prove map calibration, global pose or successful navigation. Missing/stale data remains unavailable.']],[253,223]),
        *sub('Mission preparation','Destination selection, waypoints, patrol repetition and delivery scheduling reference configured property geometry. Actual mission progress, cancellation acknowledgments, obstacle state and physical completion must come from verified hardware events. Software tests keep dispatch disabled.'),
        *sub('Ownership boundary','Codex 1 independently maintains Jetson mapping and autonomous navigation. This release does not invent service names, progress messages, coordinates, floor assignments or commissioning results.')]),
      page('On-demand video without continuous transmission','04 / Camera and AI',[
        p('The intended sensor is a FINGERS 1080 Hi-Res USB webcam on an NVIDIA Jetson Orin Nano 8GB. No Intel RealSense dependency is required. One Jetson acquisition owner feeds local AI inference and a separate privacy-filtered streaming branch.'),
        table([['Lifecycle','Required behavior'],['Idle','Dashboard opening does not start video. Local authorized AI inference is independent of live viewing.'],['Explicit viewing','An administrator or manager with a current bounded grant requests a viewer session. Residents and workers are denied at the backend.'],['Transmission','Authenticated video-only WebRTC signaling is prepared for the Jetson publisher. The first qualified viewer creates demand; multiple viewers share acquisition.'],['Stop and cleanup','Stop, logout, browser closure, inactivity, permission revocation, session expiry and server/publisher watchdogs remove demand. The last viewer stops transmission, not inference.'],['Evidence','A separately authorized image capture is explicit. Continuous video recording and microphone/audio capture remain disabled.']],[92,384]),
        *sub('Truthful status','Camera hardware health, publisher readiness and viewing authorization are distinct. A healthy camera with an expired permission is displayed as connected with viewing permission expired. Stale frames must never remain labelled live; FPS and latency are shown only when measured.'),
        *sub('Privacy and media qualification','Configured capture areas, consent and redaction must be enforced before transmission. Physical redaction, per-peer frame timestamp association, actual quality and a reachable private media route require Jetson-side acceptance. API/TLS connectivity alone does not prove media delivery.')]),
      page('Material requests and repeated transportation','05 / Delivery operations',[
        p('The existing workflow supports a material catalogue, legitimate pickup/destination stations, robot selection, quantity and weight metadata, one-time requests and bounded recurring schedules. No robot payload capacity is inferred from its name or equipment class.'),
        table([['Step','Application rule'],['Plan','Use configured stations, compatible cargo limits and the intended robot/map revision. Missing measured capacity or location remains a prerequisite.'],['Schedule','Once, daily, weekly or interval requests use finite recurrence and stable occurrence identifiers. Schedule generation creates requests; it does not physically approve or dispatch itself.'],['Approve / reserve','Permission, revision, availability and compatibility checks govern progression. A worker supplies request does not itself move a robot.'],['Load','Only an eligible explicitly assigned person confirms loading through the supported handoff.'],['Transport / receipt','Genuine mission and unloading/receipt events are required. A timer or successful request is not proof of delivery.'],['Exceptions','Cancellation, failed delivery, return information and history remain durable for review.']],[92,384]),
        *sub('Patrol-to-maintenance continuity','A manager can prepare an inspection route, robot and repetition. Authorized requests and genuine progress are separate from AI observations. New findings enter the same human-review process before maintenance confirmation and assignment.'),
        *sub('Physical safeguards','Physical movement, autonomous dispatch and hardware commissioning are outside isolated release tests. Prepared schedules, saved maps and sensor-publishing bindings cannot bypass existing motion protections.')]),
      page('Distribution, storage and transport','06 / Deployment architecture',[
        table([['Component','Current architecture'],['Browser applications','React, TypeScript and Vite builds at /admin/, /manager/, /resident/ and /worker/. Shared components preserve the existing interface.'],['Backend','One FastAPI service, SQLAlchemy transactions and Alembic migrations. SQLite is the supported local deployment; one backend worker owns application tasks.'],['Android','A native client hosts the existing workspace in a private WebView. Server configuration is HTTPS-only; role selection opens its existing login.'],['Windows','A native x64 connection launcher opens the selected existing workspace in the system browser. It bundles neither browser engine nor backend.'],['Linux desktop','A small supervisor opens browser app windows or a normal browser fallback. A new installation uses private user storage; an explicit private profile can adopt an existing deployment.'],['Notifications','Durable in-application inbox with authenticated WebSocket invalidations and REST refresh. Native operating-system push delivery is not asserted.']],[105,371]),
        *sub('Trust and network','The backend remains on the application laptop. Remote clients need an authorized private HTTPS route, an exact matching certificate hostname and a trusted issuing CA. Never disable certificate validation, use permissive CORS, expose public router ports or embed private keys. The existing Jetson-only loopback tunnel is not automatically a LAN endpoint for phones.'),
        *sub('Durability and recovery','Runtime databases, evidence, map bundles, deployment profiles and trust material remain outside distributable source. Upgrade from a consistent backup; never initialize over operational storage. Startup checks integrity and migration state. Retain the matching source, lockfiles and backup for rollback.')]),
      page('Verification evidence and remaining acceptance','07 / Release quality',[
        p('The preceding application integration completed the following checks in isolated storage. Focused suites overlap with the full suite and are not independent totals.'),
        table([['Recorded check','Result'],['Application regression','685 passed.'],['Camera compatibility and focused follow-up','47 passed; four status tests repeated after final refinement.'],['JavaScript / publisher reference','66 passed; publisher 13 passed and one optional media test skipped.'],['Desktop / frontend','12 desktop checks passed, four profile checks repeated; all four frontends typechecked and built.'],['Responsive browser matrix','318 checks across 40 routes, desktop/tablet/mobile widths, light/dark and resident/worker English/Tamil.'],['Workflow browser checks','41 inbox/permission/reconnect checks; five AI-review checks; 11 resident/worker action checks.'],['Operational read-only verification','40 private-map checks and 25 four-dashboard checks passed. Actual operational images remain private.']],[235,241]),
        *sub('Cross-platform release qualification','APK signing, installer construction and execution checks are reported separately in the installation guide and accompanying machine-readable validation. Build success is not Android device acceptance or Windows execution acceptance.'),
        *sub('Remaining genuine dependencies','The actual SLAM/navigation interface handoff, map-to-floor verification, localization calibration, measured cargo limits, approved camera privacy enforcement and hardware commissioning remain separately owned acceptance work. No hardware precision, AI accuracy, sustained video FPS or physical delivery achievement is claimed.'),
        p('Source references: ARCHITECTURE.md; ROLE_PERMISSION_MATRIX.md; FINAL_APPLICATION_INTEGRATION_REPORT.md; FINAL_INTEGRATION_TEST_RESULTS.md; LIVE_CAMERA_ARCHITECTURE.md; MATERIAL_DELIVERY_ARCHITECTURE.md; INSTALLATION.md; DEPLOYMENT.md; desktop/README.md.','SmallRI')])
    ]

def installation(status):
    android=status.get('android','Build and device/emulator validation not yet recorded in this guide.')
    windows=status.get('windows','Build and Windows execution validation not yet recorded in this guide.')
    network=status.get('network','An authorized reachable private HTTPS origin must be verified for each client; existing loopback transport alone is insufficient.')
    return [
      [p('INSTALLATION AND DAILY USE','KickerRI'),p('ReInspect AI\nInstallation guide','TitleRI'),p('Cross-platform application release | 20 December 2026','SmallRI'),p('Use the existing property backend from an authorized phone, Windows computer or Linux desktop. Keep the operational database on its configured host; installing a client does not transfer accounts, camera permission or robot authority.'),
       table([['Release file','Purpose'],['ReInspect-Android.apk','Signed Android client for the existing private server.'],['ReInspect-Windows-Setup.exe','Windows remote-client installation wizard.'],['ReInspect-Linux.zip','Linux application/desktop distribution.'],['ReInspect-GitHub-Source.zip','Complete sanitized application source and contracts.'],['SHA256SUMS.txt','SHA-256 integrity manifest for final release files.']],[243,233]),
       *sub('Acceptance status','Android: '+android),p('Windows: '+windows),p('Connectivity: '+network),p('Use an account supplied through the authorized onboarding or account-provisioning process. Passwords and private connection material are intentionally not shipped. No release package contains genuine private maps or operational records.','SmallRI')],
      page('Connect to the same authorized backend','01 / Before installing clients',[
        p('An Android device or remote Windows computer must use the laptop\'s authorized private HTTPS origin. On those devices, 127.0.0.1 and localhost refer to the device itself, not the application laptop.'),
        table([['Required item','What to verify'],['Server origin','An administrator-approved https:// origin and port, without a username, password, token or application path. Example only: https://192.168.1.10:8443. This address is illustrative, not the operator address.'],['Network route','The client and laptop can reach each other on the approved private network. No public forwarding, public tunnel or arbitrary subnet access is required.'],['Certificate','Its subject alternative name matches the exact configured host/IP and its validity period is current. The issuing CA is verified through a trusted operator channel.'],['Trust','If a private CA is used, install the verified public CA certificate in the appropriate device trust store. Never install or distribute the server private key.'],['Authorization','Use an existing active account and membership. Camera viewing additionally needs an explicit unexpired grant.']],[99,377]),
        *sub('Private CA installation','Android: use the system Security / Encryption and credentials / Install a certificate / CA certificate workflow, or the organization\'s managed trust deployment. Labels vary by Android version. Windows: have an authorized operator import the verified CA into the appropriate Trusted Root Certification Authorities store. Follow local device policy. If trust cannot be established, stop and resolve it; never accept a TLS bypass.'),
        *sub('The separate private client listener','A private HTTPS listener can bind only the laptop\'s explicitly selected assigned private IPv4 address and forward to its loopback backend. It uses separately managed trust material and does not replace the established Jetson SSH/TLS route. A loopback-only proxy is not itself reachable from another device. Verify the approved route from each actual client.')]),
      page('Install and open Android','02 / Android APK',[
        table([['Step','Action'],['1. Verify','Compare the APK SHA-256 with the supplied manifest using a trusted checksum utility before installation.'],['2. Install','Transfer the genuine APK to the authorized device. Open it with Android Package Installer. If local installation is allowed, grant install permission only to the chosen file manager and remove that permission afterward.'],['3. Configure','Tap Server to open Secure server connection. Enter the approved private HTTPS origin and choose Save and connect. HTTP, localhost and invalid TLS are refused. Never enter account passwords in the origin field.'],['4. Authenticate','Tap Workspace and select Administrator, Manager, Resident or Worker. Its existing login page opens. Sign in with that role\'s account; the backend enforces role and property access.'],['5. Evidence','Use the existing photograph upload controls. Select or capture an appropriate image when the device offers that action; allow camera/file access only when needed. Private bystanders, documents and screens must be excluded.'],['6. Reconnect','The toolbar reports Connected with the role, or Disconnected and reconnecting. Restore the private network, then refresh the record before retrying an uncertain action.']],[80,396]),
        *sub('Sessions and notifications','The native client protects persisted authentication with the Android Keystore and a 12-hour upper bound, additionally limited by server expiry. Expired or revoked sessions require login again; use the existing logout control to end a session. Notifications are the existing in-application inbox and foreground live invalidations; background native push is not claimed.'),
        *sub('Upgrade and removal','Retain the application identity and signing continuity for updates. Do not uninstall as a repair for an update failure: removal can delete local session and server preferences. Operational records remain on the backend. A signature mismatch requires operator review, never an attempt to bypass Android installation verification.'),
        p('Android validation: '+android,'SmallRI')]),
      page('Install and open Windows','03 / Windows installer',[
        table([['Step','Action'],['1. Verify','Match the installer SHA-256 with SHA256SUMS.txt. Windows 10/11 x64 is the intended platform. The executable has no Authenticode publisher certificate.'],['2. Run','Open ReInspect-Windows-Setup.exe. Follow Welcome, Choose Install Location, Installing and Finish. The per-user installation adds desktop/Start menu shortcuts and an uninstaller. Open ReInspect connection settings can launch it at Finish.'],['3. Configure','In Secure application server enter the approved private IPv4 HTTPS origin, then Save. The native launcher stores server/workspace settings, not passwords. It bundles neither a browser engine nor a backend.'],['4. Sign in','Choose Workspace and Open workspace. The system browser opens the selected role login; browser authentication, sessions, uploads and in-application notifications remain unchanged.'],['5. Offline behavior','The launcher monitors connection health, retries after 15 seconds and offers Retry connection. Refresh authoritative records after reconnect; an offline screen does not commit actions.'],['6. Close','Close the launcher normally to stop monitoring. Its browser and the remote shared backend remain running. The launcher is single-instance.']],[80,396]),
        *sub('Trust and operating-system support','The certificate must validate in Windows trusted CAs and match the exact configured IP. The launcher rejects public hosts, redirects, credentials and URL paths. Unknown-publisher warnings are possible; verify source/checksum under local policy and do not disable Windows protections. Build checks alone do not prove execution on Windows.'),
        *sub('Updates and uninstall','Close the client before installing an update. Use Windows Apps / Installed apps for removal. Preserve operator-managed server details where policy permits; no property database is part of this client installation.'),
        p('Windows validation: '+windows,'SmallRI')]),
      page('Install and run Linux','04 / Linux desktop and source',[
        p('The supplied Linux distribution contains the existing desktop architecture and runnable application source. A new desktop installation creates separate private user storage. To view the existing operational property, use its authorized remote browser origin or an operator-prepared existing-deployment profile.'),
        *sub('Graphical desktop installation','Extract ReInspect-Linux.zip into a writable location and open its installation instructions. On Debian-family systems, install the supplied .deb with the normal graphical package installer. Open ReInspect in the application menu. A normal browser is the fallback when a supported app-mode browser is unavailable.'),
        *sub('Requirements and first launch','Python 3.10+, pip/venv, a graphical session and a current browser are required. Initial dependency installation needs access to the configured package registry. Prebuilt frontends do not require Node.js for normal desktop use. First launch of a new workspace requests its property and manager credentials; it never initializes over existing storage.'),
        *sub('Existing operator workspace','A private owner-only deployment profile can adopt the existing backend and optional already-configured TLS endpoint. The graphical launcher then preserves the selected database, accounts and maps. Profiles and private TLS material are not distributed. Quit leaves adopted pre-existing services running; it stops only matching services owned and started by that launcher.'),
        p('Operator source setup (new empty installation only):','SmallRI'),p('bash scripts/setup.sh\n.venv/bin/python scripts/init-workspace.py\nbash scripts/start-local.sh','CodeRI'),
        p('Setup installs locked dependencies and builds all four frontends. Source rebuilding requires Node.js 22 LTS with npm. Provision an administrator explicitly using scripts/provision-admin.py against the same selected storage; invite residents/workers through the existing onboarding workflows.','SmallRI'),
        *sub('Everyday shutdown','Use Quit ReInspect in the control center. Closing a workspace tab intentionally leaves the background backend running. Reopening the launcher reuses its single instance. Do not stop unrelated processes or remove a database to solve a startup error.')]),
      page('Operate safely and recover without data loss','05 / Acceptance checklist',[
        table([['Check','Expected result'],['Identity','Each role signs in and out; residents see only their own private complaints and workers only their assigned tasks.'],['Workflow','A manager approves onboarding and assigns a ticket; a worker submits completion evidence; independent manager verification controls closure.'],['Cross-device state','Change a permitted record on one client, then refresh another authorized client against the same origin. Verify the same committed status and notification.'],['Camera / LiDAR','Viewing remains explicit and on demand. An expired camera grant does not label connected hardware offline. Do not renew or broaden grants without authorization.'],['Maps / missions','Private recovered maps remain on the operational host. Import does not publish, assign floors, localize or activate navigation. Tests do not enable physical dispatch.'],['Disconnection','Disconnect and reconnect the client network. Check server status and authoritative record state before retrying an operation whose response was lost.']],[103,373]),
        *sub('Common failures','Certificate error: verify hostname, clock, certificate chain and CA trust. Connection refused: verify the approved listener and private route, rather than using a public exposure workaround. Unauthorized/expired: authenticate again or contact the account administrator. Empty maps: distinguish private unassigned library assets from published property maps. Camera unavailable: distinguish hardware freshness, publisher readiness, privacy policy and grant expiry.'),
        *sub('Backup, upgrade and rollback','Back up SQLite consistently together with all evidence and map bundles, outside distributable source. Test migration on a disposable restore, retain the matching source and lockfiles, and preserve existing accounts. Never run the first-time initializer on an existing database. Restore the matching complete backup for rollback; do not downgrade genuine records blindly.'),
        p('Source references: INSTALLATION.md; DEPLOYMENT.md; desktop/README.md; FINAL_INTEGRATION_TEST_RESULTS.md. The accompanying validation files record platform-specific checks and limitations. No physical commissioning, public publishing or competition submission is performed by installation.','SmallRI')])
    ]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,default=ROOT.parent/'FINAL-RELEASE')
    parser.add_argument('--status-json',type=Path)
    args=parser.parse_args()
    status=json.loads(args.status_json.read_text()) if args.status_json else {}
    args.output_dir.mkdir(parents=True,exist_ok=True)
    build(args.output_dir/'ReInspect-Technical-Documentation.pdf',technical(),'Technical documentation')
    build(args.output_dir/'ReInspect-Installation-Guide.pdf',installation(status),'Installation guide')
    print(json.dumps({'documents':[{'file':name,'bytes':(args.output_dir/name).stat().st_size} for name in ['ReInspect-Technical-Documentation.pdf','ReInspect-Installation-Guide.pdf']]}))

if __name__=='__main__': main()
