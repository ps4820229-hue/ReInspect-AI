#!/usr/bin/env python3
"""Create unpublished competition distributions without exporting operator deployments.

Source code and frozen contracts are copied byte-for-byte. Only historical
operator-specific Markdown is made portable; live connection files are never edited.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,os,re,shutil,stat,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OMIT={'scripts/activate-jetson-tunnel.sh','tests/test_jetson_tunnel_activation.py','CODEX2_FINAL_ACTIONS.md','CODEX1_FINAL_ACTIVATION_REPLY.md','CODEX1_INTEGRATION_FEEDBACK.md','CODEX2_EXISTING_AMR_INTEGRATION.md'}
PRIVATE_WORDS=tuple('-----BEGIN '+kind+'PRIVATE KEY-----' for kind in ('OPENSSH ','','RSA ','EC '))
TEXT={'.md','.txt','.json','.py','.ts','.tsx','.js','.mjs','.cjs','.sh','.html','.css','.yml','.yaml','.ini','.toml','.svg','.desktop'}
WORKFLOW_AUDIT_DOCUMENTS={'COMPLETE_WORKFLOW_AUDIT.md','ROLE_PERMISSION_MATRIX.md','CROSS_DASHBOARD_TEST_RESULTS.md','REMAINING_FUNCTIONAL_GAPS.md','FINAL_RELEASE_CHECKLIST.md','MAPPING_NAVIGATION_AUDIT.md','MISSION_MANAGEMENT_RESULTS.md','CODEX1_MAPPING_UI_REQUIREMENTS.md','MAPPING_INTEGRATION_CONTRACT.json','FINAL_INTEGRATION_GAPS.md','FINAL_APPLICATION_INTEGRATION_REPORT.md','RECOVERED_MAP_LIBRARY.md','RECOVERED_MAP_IMPORT_RESULTS.md','FINAL_INTEGRATION_TEST_RESULTS.md','CODEX1_FINAL_INTERFACE_REQUIREMENTS.md','MAPPING_UI_REFINEMENT.md','CROSS_PLATFORM_RELEASE_REPORT.md'}

def module(name,script):
 spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/script);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def sources():
 legacy=module('release_source_selection','package-release.py')
 legacy.SOURCE_DIRECTORIES.update({'desktop','deployment','FINAL_SUBMISSION'})
 legacy.ROOT_FILES.update({'LIDAR_VIEWING_CONTRACT.json','MAPPING_INTEGRATION_CONTRACT.json'})
 paths,_,_=legacy.collect_files()
 result=[]
 for p in paths:
  s=p.as_posix()
  if s in OMIT or s.startswith('docs/jetson-connection/') or p.suffix in {'.crt','.pub','.age','.token','.deb'}:continue
  if p.parts[0]=='screenshots' and p.parts[1] not in {'final-release','submission','jetson-v2','live-integration','lidar-on-demand','workflow-audit','mapping-navigation','final-integration','cross-platform','mapping-refinement'}:continue
  if p.parts[0]=='verification' and (len(p.parts)<3 or p.parts[1] not in {'final-release','live-integration','lidar-on-demand','workflow-audit','mapping-navigation','final-integration','cross-platform','mapping-refinement'} or p.suffix!='.json' or p.name.startswith('clean-')):continue
  result.append(p)
 result.extend(p.relative_to(ROOT) for p in (ROOT/'.github/workflows').glob('*.yml') if p.is_file() and not p.is_symlink())
 return sorted(set(result))

def exported_bytes(relative):
 data=(ROOT/relative).read_bytes()
 if relative.suffix=='.md':
  text=data.decode('utf-8')
  if relative.as_posix()=='CODEX1_CONNECTION_REPLY.md':
   text='''# Portable integration connection guide\n\nThis public distribution intentionally excludes actual deployment addresses, account bindings, public trust anchors, private credentials and the operator deployment receipt. Existing installations must keep their current private connection configuration. The active integration handoff is a separate operator artifact and was not changed by this export.\n\nRead [v2 integration](docs/JETSON_INTEGRATION_V2.md), [API contracts](API_DOCUMENTATION.md), [camera contract](JETSON_CAMERA_STREAM_CONTRACT.md), [deployment](DEPLOYMENT.md) and [hardware commissioning](HARDWARE_COMMISSIONING.md). Provision trust and scoped identities independently for each installation. Never reuse another deployment's host keys, certificates or access credentials. No tunnel or hardware service is activated by source installation.\n'''
  else:
   changed=False
   for old,new in [('.'.join(('10','206','163',last)),'192.0.2.'+last) for last in ('149','55')]:
    if old in text:text=text.replace(old,new);changed=True
   text=re.sub(r'/(?:home|Users)/[^/\s]+/[^\s`<>\)\]]+', '[operator-local-path]',text)
   if changed:text='> Public export: addresses in this historical document are documentation examples, not connection configuration. Consult docs/release/RELEASE_VALIDATION.md for this release.\n\n'+text
  data=text.encode()
 if relative.suffix in TEXT:
  text=data.decode('utf-8')
  if any(marker in text for marker in PRIVATE_WORDS):raise ValueError('Private-key marker in selected release file: '+relative.as_posix())
  if re.search(r'/home/'+re.escape(Path.home().name)+r'(?:/|\b)|'+re.escape(Path.home().name)+r'@|10[.]206[.]163[.](?:55|149)\b',text):raise ValueError('Operator identity/address in selected release file: '+relative.as_posix())
 return data

def stage(destination,frontend_root=None):
 destination=Path(destination)
 if destination.exists() and any(destination.iterdir()):raise ValueError('Staging directory must be new or empty')
 destination.mkdir(parents=True,exist_ok=True)
 records=[]
 for relative in sources():
  source=ROOT/relative
  if source.is_symlink() or not source.is_file():raise ValueError('Release source is not a regular file')
  data=exported_bytes(relative);target=destination/relative
  target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
  target.chmod(0o755 if source.stat().st_mode&0o111 else 0o644)
  records.append({'path':relative.as_posix(),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)})
 deployment=destination/'docs/jetson-connection/README.md';deployment.parent.mkdir(parents=True,exist_ok=True)
 deployment.write_text('# Deployment trust remains operator-owned\n\nCertificates, known_hosts, actual host public keys, deployment receipts and the source-bound account activation utility are excluded from the public distribution. Supply independently verified trust and scoped identities for your installation. Source startup never activates SSH or hardware services. See ../../DEPLOYMENT.md and ../release/TECHNICAL_DOCUMENTATION.md.\n')
 declaration={'profile':'public','version':'2.0.0','physical_operation_enabled':False,'operator_configuration_exported':False,'operational_omissions':['docs/jetson-connection deployment trust and receipt','source-bound SSH account activation utility and its four deployment-specific tests'],'documentation_export':'Operator-specific historical Markdown uses example addresses; runnable sources and frozen contracts are unmodified.'}
 (destination/'PUBLIC_RELEASE.json').write_text(json.dumps(declaration,indent=2)+'\n')
 records.extend({'path':str(p.relative_to(destination)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in [deployment,destination/'PUBLIC_RELEASE.json'])
 if frontend_root is not None:
  # Export validated candidate builds without touching an active deployment.
  frontend_root=Path(frontend_root).resolve()
  prefixes=tuple(app+'-app/dist/' for app in ('admin','manager','resident','worker'))
  records=[entry for entry in records if not entry['path'].startswith(prefixes)]
  for app in ('admin','manager','resident','worker'):
   source=frontend_root/(app+'-app')/'dist';target=destination/(app+'-app')/'dist'
   if not (source/'index.html').is_file():raise ValueError('Candidate frontend index is missing')
   if target.exists():shutil.rmtree(target)
   for file in sorted(source.rglob('*')):
    if file.is_symlink():raise ValueError('Candidate frontend must not contain symbolic links')
    if not file.is_file():continue
    if file.suffix.lower() in {'.key','.pem','.age','.db','.sqlite','.token'} or file.name=='.env':raise ValueError('Private file in candidate frontend')
    dest=target/file.relative_to(source);dest.parent.mkdir(parents=True,exist_ok=True);data=file.read_bytes();dest.write_bytes(data);dest.chmod(0o644)
    records.append({'path':str(dest.relative_to(destination)),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)})
 (destination/'RELEASE_MANIFEST.json').write_text(json.dumps({'format_version':1,'profile':'public','files':records},indent=2)+'\n')
 return destination

def archive(destination,source,paths=None,prefix='reinspect-ai'):
 paths=sorted(paths if paths is not None else [p.relative_to(source) for p in source.rglob('*') if p.is_file()])
 with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for p in paths:
   file=source/p;info=zipfile.ZipInfo(prefix+'/'+p.as_posix(),(1980,1,1,0,0,0));info.create_system=3;info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=(stat.S_IFREG|(0o755 if file.stat().st_mode&0o111 else 0o644))<<16;z.writestr(info,file.read_bytes())
 with zipfile.ZipFile(destination) as z:
  if z.testzip():raise ValueError('Archive integrity failed')
 digest=hashlib.sha256(destination.read_bytes()).hexdigest();destination.with_suffix('.zip.sha256').write_text(digest+'  '+destination.name+'\n')
 return {'name':destination.name,'files':len(paths),'bytes':destination.stat().st_size,'sha256':digest}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--stage',type=Path);parser.add_argument('--frontend-root',type=Path,help='Validated candidate build root; does not modify the active application');parser.add_argument('--output-dir',type=Path,default=ROOT.parent);args=parser.parse_args()
 if args.stage:stage(args.stage,args.frontend_root);print('Prepared public source tree:',args.stage);return
 args.output_dir.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='reinspect-public-') as temp:
  tree=stage(Path(temp)/'reinspect-ai',args.frontend_root);allfiles=[p.relative_to(tree) for p in tree.rglob('*') if p.is_file()]
  github=args.output_dir/'ReInspect-Final-GitHub.zip';reports=[archive(github,tree)]
  with zipfile.ZipFile(github) as z:
   failures,summary=module('final_release_verifier','verify-package.py').validate(z,public=True)
  if failures:raise ValueError('Public package invalid: '+'; '.join(failures))
  competition=[p for p in allfiles if p.parts[0]=='FINAL_SUBMISSION' or p.as_posix() in WORKFLOW_AUDIT_DOCUMENTS|{'docs/release/RELEASE_VALIDATION.md','LIVE_INTEGRATION_ACCEPTANCE.md','LIDAR_UI_TEST_RESULTS.md'} or p.parts[0]=='verification']
  docs=[p for p in allfiles if p.suffix=='.md' or p.parts[0]=='docs' or p.parts[0]=='verification' or p.parts[:2] in {('screenshots','final-release'),('screenshots','live-integration'),('screenshots','lidar-on-demand'),('screenshots','workflow-audit'),('screenshots','mapping-navigation'),('screenshots','final-integration')} or p.name in {'.env.example','PUBLIC_RELEASE.json','THIRD_PARTY_NOTICES.md','LIDAR_VIEWING_CONTRACT.json','MAPPING_INTEGRATION_CONTRACT.json'}]
  reports.append(archive(args.output_dir/'ReInspect-Competition-Submission.zip',tree,competition))
  reports.append(archive(args.output_dir/'ReInspect-Technical-Documentation.zip',tree,docs))
  print(json.dumps({'archives':reports,'source_validation':summary},indent=2))
if __name__=='__main__':main()
