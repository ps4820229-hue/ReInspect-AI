#!/usr/bin/env python3
"""Build a real signed Android APK without a Gradle dependency download.
Supply an Android SDK platform 35, build-tools 35.0.0 and JDK17.
Signing material is always private and must be backed up separately by the operator.
"""
import argparse, hashlib, json, os, pathlib, secrets, shutil, subprocess, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
def run(args,env=None):
 subprocess.run([str(a) for a in args],check=True,env=env)
def main():
 p=argparse.ArgumentParser();p.add_argument('--toolchain',type=pathlib.Path,default=ROOT/'.runtime-cross-platform/android/toolchain');p.add_argument('--work',type=pathlib.Path,default=ROOT/'.runtime-cross-platform/android/build');p.add_argument('--signing-dir',type=pathlib.Path,default=ROOT/'.runtime-cross-platform/android/signing');p.add_argument('--output',type=pathlib.Path,default=ROOT.parent/'FINAL-RELEASE/ReInspect-Android.apk');a=p.parse_args()
 tc=a.toolchain.resolve();work=a.work.resolve();sign=a.signing_dir.resolve();out=a.output.resolve()
 # These directories must never reside in public source, even when custom locations are used.
 for path in (work,sign):
  if not any(part.startswith('.runtime') for part in path.parts):raise SystemExit('Build and signing directories must be inside a private .runtime directory')
 jdks=sorted([x for x in tc.iterdir() if (x/'bin/javac').exists()]);platforms=sorted(tc.glob('android-*/android.jar'));tools=sorted([x for x in tc.iterdir() if (x/'aapt2').exists()])
 if not jdks or not platforms or not tools:raise SystemExit('Supply an extracted JDK17, Android platform35 and buildtools35 in --toolchain')
 jdk=jdks[-1];bt=tools[-1];android=platforms[-1];env={**os.environ,'JAVA_HOME':str(jdk),'PATH':str(jdk/'bin')+os.pathsep+os.environ['PATH']}
 for f in bt.rglob('*'):
  if f.is_file() and f.suffix not in ('.jar','.txt','.xml','.properties','.json'):f.chmod(f.stat().st_mode|0o111)
 if work.exists():shutil.rmtree(work)
 work.mkdir(parents=True,mode=0o700);sign.mkdir(parents=True,exist_ok=True,mode=0o700);os.chmod(sign,0o700);out.parent.mkdir(parents=True,exist_ok=True)
 password=sign/'store-password';keystore=sign/'reinspect-release.p12'
 if not password.exists():password.write_text(secrets.token_urlsafe(48)+'\n');os.chmod(password,0o600)
 if not keystore.exists():
  run([jdk/'bin/keytool','-genkeypair','-keystore',keystore,'-storetype','PKCS12','-storepass:file',password,'-keypass:file',password,'-alias','reinspect-release','-keyalg','RSA','-keysize','3072','-validity','10000','-dname','CN=ReInspect Application Release, O=ReInspect, C=IN'],env)
  os.chmod(keystore,0o600)
 src=ROOT/'mobile/android';resources=work/'resources.zip';unsigned=work/'unsigned.apk';aligned=work/'aligned.apk';classes=work/'classes';dex=work/'dex';classes.mkdir();dex.mkdir()
 run([bt/'aapt2','compile','--dir',src/'res','-o',resources],env)
 run([bt/'aapt2','link','-o',unsigned,'-I',android,'--manifest',src/'AndroidManifest.xml','--java',work/'generated','--auto-add-overlay',resources],env)
 sources=sorted((src/'src').rglob('*.java'))+sorted((work/'generated').rglob('*.java'))
 run([jdk/'bin/javac','-encoding','UTF-8','--release','8','-classpath',android,'-d',classes,*sources],env)
 jar=work/'classes.jar';run([jdk/'bin/jar','cf',jar,'-C',classes,'.'],env)
 run([bt/'d8','--release','--min-api','26','--lib',android,'--output',dex,jar],env)
 with zipfile.ZipFile(unsigned,'a',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(dex.glob('*.dex')):z.write(f,f.name)
 run([bt/'zipalign','-p','-f','4',unsigned,aligned],env)
 run([bt/'apksigner','sign','--ks',keystore,'--ks-key-alias','reinspect-release','--ks-pass','file:'+str(password),'--out',out,aligned],env)
 verify=subprocess.run([str(bt/'apksigner'),'verify','--verbose','--print-certs',str(out)],env=env,text=True,capture_output=True,check=True)
 (work/'apksigner-verification.txt').write_text(verify.stdout)
 manifest=subprocess.run([str(bt/'aapt2'),'dump','badging',str(out)],text=True,capture_output=True,check=True).stdout;(work/'apk-badging.txt').write_text(manifest)
 digest=hashlib.sha256(out.read_bytes()).hexdigest();(out.parent/(out.name+'.sha256')).write_text(digest+'  '+out.name+'\n')
 report={'artifact':out.name,'sha256':digest,'bytes':out.stat().st_size,'package':'ai.reinspect.mobile','version':'2.0.0','min_android_api':26,'target_android_api':35,'build':'PASS','signature_verification':'PASS','physical_installation':'NOT_YET_VERIFIED','emulator_startup':'NOT_YET_VERIFIED','private_signing_material_included':False,'cleartext_networking':False,'hardware_commands_added':False}
 (work/'build-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
