#!/usr/bin/env python3
"""Focused Android address and packaging checks; does not claim device execution."""
import pathlib,subprocess,xml.etree.ElementTree as ET,json
ROOT=pathlib.Path(__file__).resolve().parents[1];work=ROOT/'.runtime-cross-platform/android/test';work.mkdir(parents=True,exist_ok=True)
jdk=next(p for p in (ROOT/'.runtime-cross-platform/android/toolchain').iterdir() if (p/'bin/javac').exists());src=ROOT/'mobile/android'
subprocess.run([str(jdk/'bin/javac'),'-d',str(work),str(src/'src/ai/reinspect/mobile/ConnectionAddress.java'),str(src/'tests/ConnectionAddressTest.java')],check=True)
subprocess.run([str(jdk/'bin/java'),'-cp',str(work),'ConnectionAddressTest'],check=True)
a='{http://schemas.android.com/apk/res/android}';tree=ET.parse(src/'AndroidManifest.xml');app=tree.find('application');assert app.get(a+'allowBackup')=='false';assert app.get(a+'usesCleartextTraffic')=='false';permissions={e.get(a+'name') for e in tree.findall('uses-permission')};assert 'android.permission.RECORD_AUDIO' not in permissions and 'android.permission.CAMERA' not in permissions
main=(src/'src/ai/reinspect/mobile/MainActivity.java').read_text();assert 'h.cancel()' in main and '.proceed(' not in main;assert 'addJavascriptInterface' not in main;assert 'MIXED_CONTENT_NEVER_ALLOW' in main;assert 'setAllowFileAccess(false)' in main;assert 'pagehide' in main
vault=(src/'src/ai/reinspect/mobile/SessionVault.java').read_text();assert 'AndroidKeyStore' in vault and 'AES/GCM/NoPadding' in vault and '12*60*60*1000L' in vault
print('PASS: TLS rejection, microphone denial, private backup exclusion, Keystore sessions, no JS credential bridge, viewer cleanup')
