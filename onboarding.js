// One decision or input per step; pairing codes stay in this page only.
const setupDialog=document.querySelector('#connectionDialog');
const setupNext=document.querySelector('#setupNext'),setupBack=document.querySelector('#setupBack');
const setupError=document.querySelector('#setupError');
let setupStep=0,setupBusy=false;
function showSetupStep(step){
  setupStep=step;setupError.textContent='';
  setupDialog.setAttribute('aria-label',document.querySelector(`[data-setup-step="${step}"] h2`).textContent);
  document.querySelectorAll('[data-setup-step]').forEach(el=>el.hidden=Number(el.dataset.setupStep)!==step);
  document.querySelector('#setupProgress').textContent=`Step ${step+1} of 5`;
  document.querySelector('#setupMeter').value=step+1;
  setupBack.hidden=step===0;
  setupNext.textContent=step===3?'Pair this computer':step===4?'Connect to TV':'Continue';
  const input=document.querySelector(`[data-setup-step="${step}"] input`);
  if(input)setTimeout(()=>input.focus(),0);
}
function openConnectionSetup(){
  document.querySelector('#setupDevice').value=document.querySelector('#device').value;
  document.querySelector('#setupCode').value='';
  showSetupStep(document.querySelector('#device').value?4:0);
  setupDialog.showModal();
}
document.querySelector('#connectionWizard').onclick=openConnectionSetup;
setupBack.onclick=()=>showSetupStep(setupStep===4?2:Math.max(0,setupStep-1));
document.querySelector('#setupSkipPair').onclick=()=>{showSetupStep(4);findSetupTV();};
document.querySelector('#setupClose').onclick=()=>{document.querySelector('#setupCode').value='';setupDialog.close();};
setupDialog.addEventListener('cancel',()=>{document.querySelector('#setupCode').value='';});
async function findSetupTV(){
  const hint=document.querySelector('#setupFindMessage');
  hint.textContent='Looking for your TV…';
  try{
    const enteredAddress=document.querySelector('#setupDevice').value.trim();
    const result=await api('discover',{device:enteredAddress||document.querySelector('#device').value.trim()});
    const pairedHost=(enteredAddress||document.querySelector('#setupPairAddress').value.trim()||document.querySelector('#device').value.trim()).split(':')[0];
    const matches=result.devices.filter(address=>!pairedHost||address.split(':')[0]===pairedHost);
    if(matches.length===1){document.querySelector('#setupDevice').value=matches[0];hint.textContent='Found an address. Select Connect to TV to verify it.';}
    else hint.textContent=matches.length?'More than one device was found. Enter the address shown on your TV.':'No wireless-debugging address was found. Check that Wireless debugging is on, then use the address on its main page. An existing pairing does not guarantee that the old connection port still works.';
  }catch(e){hint.textContent=e.message;}
}
document.querySelector('#setupFind').onclick=findSetupTV;
setupNext.onclick=async()=>{
  if(setupBusy)return;
  setupBusy=true;setupNext.disabled=true;setupBack.disabled=true;setupError.textContent='';
  try{
    if(setupStep===2){
      const address=document.querySelector('#setupPairAddress').value.trim();
      if(!/^[A-Za-z0-9][A-Za-z0-9.\-]*:[0-9]{1,5}$/.test(address))throw Error('Enter the address and port from the pairing dialog.');
    }
    if(setupStep===3){
      const input=document.querySelector('#setupCode'),code=input.value.trim();
      if(!/^\d{6}$/.test(code))throw Error('Enter the six-digit code shown on your TV.');
      try{await api('pair',{address:document.querySelector('#setupPairAddress').value.trim(),code});}
      finally{input.value='';}
    }
    if(setupStep===4){
      const device=document.querySelector('#setupDevice').value.trim();
      const result=await api('connect',{device});
      document.querySelector('#device').value=result.device;document.querySelector('#connectionSummary').textContent='Saved TV: '+result.device;document.querySelector('.placeholder span').textContent='Start capture to preview your TV.';
      document.querySelector('#setup').open=false;
      message.textContent='TV connected. Choose your picture quality, then start capture.';
      setupDialog.close();return;
    }
    showSetupStep(setupStep+1);
    if(setupStep===4)findSetupTV();
  }catch(e){setupError.textContent=e.message;}
  finally{setupBusy=false;setupNext.disabled=false;setupBack.disabled=false;}
};
setupDialog.addEventListener('keydown',event=>{
  if(event.key==='Enter'&&event.target.tagName==='INPUT'){event.preventDefault();setupNext.click();}
});
(async()=>{
  try{
    const status=await(await fetch('/api/status')).json();
    if(!status.settings.device){document.querySelector('#setup').open=false;openConnectionSetup();}
  }catch(e){}
})();
