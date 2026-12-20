// Run from repository root after installing the existing browser test dependencies.
// Uses disposable XDG storage; never connects to an operator's active deployment.
import {chromium} from 'playwright';
import {spawn} from 'node:child_process';
import {mkdtemp,readFile,mkdir,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const temporary=await mkdtemp(path.join(tmpdir(),'reinspect-desktop-visual-'));
const screenshots=path.join(root,'screenshots/final-release');
await mkdir(screenshots,{recursive:true});
const child=spawn('python3',[path.join(root,'desktop/launch.py'),'--serve','--no-browser'],{cwd:root,env:{...process.env,XDG_DATA_HOME:path.join(temporary,'data'),XDG_STATE_HOME:path.join(temporary,'state')},stdio:'ignore'});
let browser;
const report={scope:'Isolated desktop first-run and control center, real backend, no hardware',cases:[],errors:[]};
try{
  let info;
  for(let i=0;i<200;i++){try{info=JSON.parse(await readFile(path.join(temporary,'state/reinspect-desktop/instance.json'),'utf8'));break}catch{}await new Promise(r=>setTimeout(r,50))}
  if(!info)throw Error('Desktop control center not available');
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BINARY||'/usr/bin/google-chrome'});
  const context=await browser.newContext({viewport:{width:1280,height:900},colorScheme:'light'});
  const page=await context.newPage();
  page.on('pageerror',e=>report.errors.push(e.message));
  await page.goto(`http://127.0.0.1:${info.port}/?launch=${info.token}`);
  await page.locator('#setup').waitFor({state:'visible',timeout:60000});
  await page.screenshot({path:path.join(screenshots,'desktop-first-run-light.png'),fullPage:true});
  report.cases.push('Branded first-run setup visible');
  const password=crypto.randomBytes(24).toString('base64url');
  await page.locator('#property').fill('Desktop review property');
  await page.locator('#password').fill(password);
  await page.locator('#confirm').fill(password);
  await page.getByRole('button',{name:'Create workspace'}).click();
  await page.locator('#apps').waitFor({state:'visible',timeout:90000});
  await page.getByText('Connected · Background server running').waitFor();
  await page.screenshot({path:path.join(screenshots,'desktop-control-center-light.png'),fullPage:true});
  report.cases.push('Private empty workspace provisioned and owned backend connected');
  if(await page.locator('#apps a').count()!==4)throw Error('Four workspace links not present');
  const popupPromise=page.waitForEvent('popup');
  report.managerLink=await page.locator('[data-app=manager]').getAttribute('href');
  await page.locator('[data-app=manager]').click();
  const popup=await popupPromise;
  await popup.waitForLoadState('networkidle');
  if(!popup.url().includes('/manager/'))throw Error('Manager workspace link did not open: '+popup.url()+'; target='+report.managerLink);
  await popup.close();
  report.cases.push('Manager workspace opens from control center');
  await page.emulateMedia({colorScheme:'dark'});
  await page.screenshot({path:path.join(screenshots,'desktop-control-center-dark.png'),fullPage:true});
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:path.join(screenshots,'desktop-control-center-mobile.png'),fullPage:true});
  if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Horizontal overflow at mobile viewport');
  report.cases.push('Dark theme and 390px layout without horizontal overflow');
  await page.getByRole('button',{name:'Quit ReInspect'}).click();
  await page.getByRole('heading',{name:'ReInspect is closing.'}).waitFor();
  report.cases.push('Explicit quit shows saved/closing state');
  if(report.errors.length)throw Error('Browser errors were recorded');
  report.passed=true;
}finally{
  if(browser)await browser.close();
  child.kill('SIGTERM');
  await Promise.race([new Promise(r=>child.once('exit',r)),new Promise(r=>setTimeout(r,20000))]);
  await rm(temporary,{recursive:true,force:true});
  await mkdir(path.join(root,'verification/final-release'),{recursive:true});
  await writeFile(path.join(root,'verification/final-release/desktop-visual.json'),JSON.stringify(report,null,2)+'\n');
}
console.log(JSON.stringify({passed:report.passed,cases:report.cases.length,errors:report.errors.length}));
