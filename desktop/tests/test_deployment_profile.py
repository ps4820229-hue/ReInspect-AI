"""An explicit private profile must preserve an existing workspace and its services."""
import importlib.util,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
launcher=module('deployment_launcher',ROOT/'desktop/launch.py');deployment=module('profile',ROOT/'desktop/deployment.py')
class DeploymentProfileTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name);runtime=self.base/'workspace';runtime.mkdir();(runtime/'reinspect.db').write_bytes(b'preserved')
  self.record={'version':1,'project_root':str(ROOT),'runtime':str(runtime),'environment':{'REINSPECT_WORKSPACE':'production','REINSPECT_RUNTIME':str(runtime),'DATABASE_URL':'sqlite:///'+str(runtime/'reinspect.db'),'REINSPECT_HOST':'127.0.0.1','REINSPECT_PORT':'18880','REINSPECT_SIMULATOR':'false','PHYSICAL_DISPATCH_ENABLED':'false','ALLOW_LIVE_CONNECTION':'false','ROBOT_MODE':'replay'},'start_existing_tls':False};self.path=self.base/'profile.json';self.write()
 def write(self):self.path.write_text(json.dumps(self.record));self.path.chmod(0o600)
 def tearDown(self):self.temp.cleanup()
 def test_profile_is_explicit_private_and_does_not_initialize_database(self):
  p=deployment.load_profile(self.path,ROOT);self.assertEqual(p['port'],18880);self.assertEqual((Path(p['runtime'])/'reinspect.db').read_bytes(),b'preserved');self.assertNotEqual(deployment.storage_name(p),'reinspect-desktop')
 def test_world_readable_symlink_and_foreign_root_are_denied(self):
  self.path.chmod(0o644)
  with self.assertRaises(ValueError):deployment.load_profile(self.path,ROOT)
  self.path.chmod(0o600);link=self.base/'link';link.symlink_to(self.path)
  with self.assertRaises(ValueError):deployment.load_profile(link,ROOT)
  self.record['project_root']=str(self.base);self.write()
  with self.assertRaises(ValueError):deployment.load_profile(self.path,ROOT)
 def test_motion_flags_wrong_database_and_missing_tls_never_start(self):
  for key,value in [('PHYSICAL_DISPATCH_ENABLED','true'),('ALLOW_LIVE_CONNECTION','true'),('REINSPECT_HOST','0.0.0.0'),('DATABASE_URL','sqlite:////wrong.db')]:
   before=self.record['environment'][key];self.record['environment'][key]=value;self.write()
   with self.assertRaises(ValueError):deployment.load_profile(self.path,ROOT)
   self.record['environment'][key]=before
  self.record['start_existing_tls']=True;self.write()
  with self.assertRaises(ValueError):deployment.load_profile(self.path,ROOT)
 def test_attach_and_close_leave_preexisting_backend_untouched(self):
  profile=deployment.load_profile(self.path,ROOT);desktop=deployment.desktop_type(launcher.Desktop)(launcher.private_directory(self.base/'data'),launcher.private_directory(self.base/'state'),profile)
  def dependencies():desktop.python=os.sys.executable
  with patch.object(desktop,'prepare_dependencies',dependencies),patch.object(desktop,'owned_pid',return_value=12345),patch.object(desktop,'backend_health',return_value=True),patch.object(desktop,'run_checked') as run:
   desktop.start();self.assertEqual(desktop.status['stage'],'ready');self.assertFalse(desktop.status['owns_backend']);desktop.close();self.assertEqual(run.call_count,1);self.assertIn('scripts/check-contract-freeze.py',run.call_args.args[0])
 def test_lan_is_explicit_and_requires_preexisting_material(self):
  self.record['start_existing_lan']='yes';self.write()
  with self.assertRaises(ValueError):deployment.load_profile(self.path,ROOT)
  self.record['start_existing_lan']=True;self.write()
  with self.assertRaises(ValueError):deployment.load_profile(self.path,ROOT)
  d=Path(self.record['runtime'])/'lan-transport';d.mkdir()
  for name in ['ca.crt','server.crt','server.key','settings.json']:(d/name).write_bytes(b'isolated sentinel')
  self.assertTrue(deployment.load_profile(self.path,ROOT)['start_existing_lan'])
 def test_adopted_lan_proxy_is_not_stopped_on_quit(self):
  profile=deployment.load_profile(self.path,ROOT);profile['start_existing_lan']=True
  desktop=deployment.desktop_type(launcher.Desktop)(launcher.private_directory(self.base/'data'),launcher.private_directory(self.base/'state'),profile)
  def dependencies():desktop.python=os.sys.executable
  with patch.object(desktop,'prepare_dependencies',dependencies),patch.object(desktop,'owned_pid',return_value=12345),patch.object(desktop,'backend_health',return_value=True),patch.object(desktop,'lan_health',return_value=True),patch.object(desktop,'run_checked') as run:
   desktop.start();self.assertEqual(desktop.status['stage'],'ready');self.assertTrue(desktop.status['lan_connected']);self.assertIsNone(desktop.lan_pid);desktop.close();self.assertEqual(run.call_count,2);self.assertEqual(run.call_args.args[0][1:3],['scripts/manage-lan-transport.py','start'])
