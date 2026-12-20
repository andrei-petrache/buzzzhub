"""Offline smoke test for the dashboard. No account data or real agent actions."""
import subprocess
import tempfile
import unittest
from pathlib import Path


class Dashboard(unittest.TestCase):
    def test_dashboard(self):
        chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
        if not chrome.exists():
            self.skipTest("Chrome unavailable")
        html = Path(__file__).with_name("index.html").read_text(encoding="utf-8")
        script = """
        (async()=>{
        try{
          LANG='ro';
          const p={name:'Test',engine:'claude',folder:'work',tasks:['code'],reserve:10,left:45,agents:[],
                   account:{kind:'signed',email:'demo@example.org',plan:'max',owner:'demo'}};
          p.quotaSetup='enabled';
          p.windows={primary:{used:55,reset:1900000000,observed:1800000000},secondary:{used:12,reset:1900050000,observed:1800000000,stale:true}};
          DATA={projects:[],profiles:[p,{...p,name:'Paused',paused:true,left:null,windows:{}}]};
          $('#router').click();
          if(document.querySelectorAll('#accounts [role=meter]').length!==2||document.querySelectorAll('#accounts .qtrack.noreport').length!==2)throw Error('quota windows');
          if($('#accounts [data-op=quota]')||!$('#accounts').textContent.includes('88% rămas'))throw Error('quota setup or value');
          if(!$('#accounts').textContent.includes('Autentificare reușită'))throw Error('missing routing hint');
          const a={profile:'Test',owner:'demo',engine:'claude'};
          if(!$('#accounts').textContent.includes('demo@example.org')||!$('#pick').textContent.includes('demo@example.org'))throw Error('missing profile');
          if(!accountBadge(a).includes('demo@example.org')||agentAccount(a).warn)throw Error('missing owner');
          // a Claude terminal pays with its current login, whoever started the conversation
          for(const owner of ['another',null]){const v=agentAccount({...a,owner});if(v.warn||!v.text.includes('demo@example.org'))throw Error('payer');}
          if(!agentAccount({...a,desktop:true}).text.includes('aplicația Claude'))throw Error('app session');
          if(!agentAccount({...a,desktop:true,profile:null}).text.includes('cont necunoscut'))throw Error('unknown app account');
          p.engine='codex';
          if(!agentAccount({...a,engine:'codex',owner:'another'}).warn)throw Error('mismatch');
          if(!agentAccount({...a,engine:'codex',owner:null}).text.includes('neconfirmată'))throw Error('missing fallback');
          p.engine='claude';
          if(accountBadge({...a,profile:null}).includes('demo@example.org'))throw Error('wrong profile');
          p.account.email='new@example.org';monitor();
          if(!$('#accounts').textContent.includes('new@example.org'))throw Error('cached email');
          if($('#pick').value!=='Test')throw Error('wrong pick');
          const br=$('#bridge-on'),ba=$('#bridge-account'),realPost=post,sent=[];
          if(br.checked||ba.options.length!==3)throw Error('bridge default');
          post=async(u,d)=>{sent.push(d);return {ok:true};};
          br.checked=true;await br.onchange();
          if(br.checked||sent.length)throw Error('bridge without account');
          ba.value='Test';br.checked=true;await br.onchange();
          if(!br.checked||sent[0].op!=='bridge_start'||sent[0].on!==true||sent[0].account!=='Test')throw Error('bridge on');
          post=async()=>({ok:false});br.checked=false;await br.onchange();
          if(!br.checked)throw Error('bridge must show the saved state');
          post=realPost;
          $('#request').value='keep draft';
          p.busy=true; monitor();
          if($('#pick').value || $('#request').value!=='keep draft')throw Error('stale selection');
          $('#add-profile').click();
          if($('#profile-editor').hidden)throw Error('editor hidden');
          $('#cancel-profile').click();
          $('#accounts [data-op=edit]').click();
          if($('#profile-name').value!=='Test')throw Error('edit');
          p.agents=[{session:'123',fresh:230000,burn:2000,cached:500,requests:3}];monitor();
          if($('#router').textContent.includes('⚠'))throw Error('context reload reported');
          p.agents=[{session:'123',fresh:130000,burn:130000,cached:500,requests:3}];
          DATA.alerts={limit:50000,notify:true,lang:'ro',history:[{at:1800000000,kind:'burn',name:'Test',value:130000,critical:true},
            {at:1800000000,kind:'quota',name:'Test',slot:'primary',value:92,critical:false}]};monitor();
          if(!$('#router').textContent.includes('⚠ 1'))throw Error('burn');
          p.agents=[{session:'123',fresh:10,burn:10,cached:0,requests:1,loop:{n:4,tool:'Bash',at:Date.now()/1000-5}}];monitor();
          if(!$('#router').textContent.includes('⚠ 1')||!$('#burn-list').textContent.includes('Aceeași eroare de 4 ori'))throw Error('loop');
          p.agents[0].loop.at-=600;monitor();
          if($('#router').textContent.includes('⚠'))throw Error('old loop still reported');
          if(!$('#alert-history').textContent.includes('CRITIC')||!$('#alert-history').textContent.includes('92%'))throw Error('alert');
          document.querySelector('.modal-bg [data-x]').click();
          DATA.projects=[{name:'One',paths:['work'],agents:[]},{name:'Two',agents:[]}];
          PROJ='One';
          const calls=[];
          post=async(path,d)=>{
            calls.push(d);
            return d.op==='profile_local_models'?{ok:true,models:['qwen3.5:9b']}:
              {ok:true,model:d.model,reply:'<b>review</b>',inputs:11,tokens:4,facts:{project:d.project}};
          };
          await $('#local-ai').onclick();
          if($('#lc-ro').getAttribute('aria-pressed')!=='true'||$('#lc-style').value!=='simple')throw Error('RO default');
          $('#lc-text').value='please review';await $('#lc-send').onclick();
          if(calls[1].replyLang!=='ro'||calls[1].style!=='simple')throw Error('reply defaults');
          if($('#lc-log b')||!$('#lc-log').textContent.includes('<b>review</b>'))throw Error('unsafe chat rendering');
          await $('#lc-en').onclick();$('#lc-style').value='strict';await $('#lc-style').onchange();
          $('#lc-text').value='pregateste taskuri';await $('#lc-send').onclick();
          if(calls.at(-1).history.length||calls.at(-1).style!=='strict'||calls.at(-1).replyLang!=='en')throw Error('mixed language');
          $('#lc-project').value='Two';$('#lc-project').onchange();
          if($('#lc-log article'))throw Error('context leaked');
          $('#lc-project').value='One';$('#lc-project').onchange();$('#lc-draft').click();
          if($('#request').value!=='<b>review</b>'||calls.length!==5)throw Error('handoff');
          document.body.textContent='DASHBOARD_PASS';
        }catch(e){document.body.textContent='DASHBOARD_FAIL '+e.stack}
        })();
        """
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            page = Path(tmp)/"test.html"
            page.write_text(html.split("load(); setInterval(")[0]+script+"</script></body></html>", encoding="utf-8")
            result = subprocess.run([str(chrome),"--headless","--disable-background-networking","--no-first-run",
                                     "--user-data-dir="+str(Path(tmp)/"test-profile"),"--dump-dom",page.as_uri()],
                                    capture_output=True, timeout=45)
            body = result.stdout.decode("utf-8","replace").split("<body>")[-1]
            self.assertTrue(">DASHBOARD_PASS</body>" in ">"+body, body[:300])


if __name__ == "__main__":
    unittest.main()
