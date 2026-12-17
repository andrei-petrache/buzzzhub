# Orchestrator AI pe Windows

Repornește BuzzzHub și deschide **⚡ Orchestrator**. La prima pornire Hub recalculează indexul de consum. Cei doi agenți standard apar în lista de profiluri dacă există fișierul local profiles.json. Profilul identifică un director al aplicației. Verifică identitatea și facturarea în client înainte să îl folosești. Un director separat nu garantează că fiecare client folosește un cont diferit.

## Cum adaugi profiluri

### Cum citești contul afișat

În Orchestrator apare contul conectat în clientul profilului. Datele se verifică în fundal la intervale de circa un minut cât timp interfața actualizează datele. **Verifică login** solicită o verificare nouă. La pornirea unei sarcini din Orchestrator, Hub verifică din nou contul și anulează lansarea dacă rezultatul diferă de cel confirmat.

- **Cont** indică potrivirea utilizatorului conectat cu proprietarul înregistrat la crearea sesiunii. Nu dovedește cine a plătit fiecare cerere din istoric.
- **Alt proprietar** semnalează că sesiunea aparține unui alt utilizator. Dacă acesta nu apare în celelalte profiluri, Hub arată un cod scurt și contul curent al clientului.
- **Sesiune neconfirmată** indică lipsa identificatorului necesar pentru comparație. Adresa afișată după „Client” aparține profilului conectat acum.
- **Cheie API** indică autentificarea prin cheie. Hub nu afișează cheia. Rezumarea locală prin Ollama nu folosește un cont Claude sau ChatGPT.

Adresele sunt vizibile în interfața locală. Ține cont de acest lucru când distribui capturi de ecran.

În **Orchestrator → Adaugă profil**, alege un nume, motorul, dosarul existent al proiectului, rolurile și rezerva minimă. Profilurile noi sunt create în `~/.buzzzhub-profiles` și pornesc în pauză. Apasă **Conectare**, termină autentificarea în clientul oficial, apoi **Verifică login** și **Activează**. Verificarea confirmă starea raportată de client. Verifică separat identitatea contului în client. Hub nu îți cere datele de acces. Conturile standard se conectează din aplicațiile lor.

**Modifică** schimbă dosarul, rolurile și rezerva. **Pauză rutare** exclude profilul din lansările noi. Terminalele rămân deschise. Hub blochează o a doua lansare prin orchestrator pe același profil sau în același dosar cât timp procesul lansat este încă deschis. Această protecție durează până la repornirea Hub și nu detectează toate terminalele externe.

### Configurare manuală alternativă

Într-o fereastră PowerShell nouă, pentru un cont autorizat separat, alege unul dintre exemple. Autentifică-te direct în client. Închide fereastra după verificarea contului.

```powershell
$env:CLAUDE_CONFIG_DIR = "$HOME\.claude-work"
claude
```

```powershell
$env:CODEX_HOME = "$HOME\.codex-work"
codex login
```

În profiles.json din directorul BuzzzHub adaugă câte un obiect în listă pentru fiecare profil deja configurat. Folosește numai directoare locale de încredere, cu un nume și un director home unic per profil. Exemplu pentru două profiluri de lucru:

```json
[
  {"name":"Codex work","engine":"codex","home":"~/.codex-work","folder":"~/buzzzhub","tasks":["code","review"]},
  {"name":"Claude work","engine":"claude","home":"~/.claude-work","folder":"~/buzzzhub","tasks":["plan","review"]}
]
```

Păstrează fișierul privat. Nu pune chei sau tokeni în el. Folosește un director distinct pentru fiecare cont. Dacă schimbi contul în același director, datele profilului anterior pot rămâne vizibile până la următorul raport sau până la resetare. Verifică dacă setările clientului sau ale proiectului suprascriu autentificarea. Exemplele de roluri sunt preferințe configurabile. Rolul filtrează profilurile, iar instrucțiunile efective le scrii în cerere.

## Cota disponibilă

Pagina principală și Orchestratorul afișează pentru fiecare profil două bare de consum, pentru 5 ore și 7 zile. Data raportului și ora resetării sunt locale. Ultima măsurătoare se păstrează până la resetarea ferestrei respective. Un raport mai vechi de 15 minute este marcat ca vechi. Când ultima măsurătoare a atins rezerva stabilită, profilul rămâne exclus până la resetare sau până la un raport nou care arată că s-a eliberat cotă.

Pentru Claude, Hub pornește la cinci minute comanda oficială `/usage` a clientului, în fundal, pentru fiecare profil conectat. Comanda nu trimite nimic unui model și nu consumă tokeni. Merge și pentru un cont folosit numai în aplicația Claude, dacă profilul lui este conectat în Hub. **Verifică login** citește limitele imediat. Dacă Anthropic schimbă textul comenzii, bara arată „Fără raport”.

Dacă ai comanda statusLine `claude_quota.py` în settings.json, raportul ei se folosește în plus. În aceeași fereastră rămâne numărul mai mare: un terminal inactiv poate redesena un procent vechi. „Nefolosit acum” înseamnă că fereastra nu a început.

Codex folosește ultima raportare din jurnalele locale.

Pentru o valoare Claude introdusă manual adaugă în obiectul profilului remaining (procent rămas) și valid_until (momentul expirării în secunde Unix). Această valoare este folosită doar dacă nu există o măsurătoare validă.

## Contul fiecărui agent

Un terminal Claude consumă din contul conectat în dosarul lui, oricine a început conversația. O sesiune din aplicația Claude consumă din contul aplicației, care poate fi altul. Hub citește din istoricul sesiunii contul folosit de aplicație. Dacă istoricul nu îl conține, apare „cont necunoscut”.

În panou alege dosarul și rolul. Hub recomandă profilul eligibil cu cel mai mare procent disponibil. Exclude profilurile cu activitate în ultimul minut sau ajunse la rezerva configurată (implicit 10%). Semnul ? indică date absente, expirate sau mai vechi de 15 minute. Un asemenea profil cere selecție manuală. Procentele nu indică un număr comun de tokeni între furnizori. Verifică în client cota și eventualele cheltuieli suplimentare. Nu folosi profilurile pentru a ocoli restricțiile furnizorului.

Confirmarea pornește un terminal nou al clientului oficial, doar cu cererea introdusă. Promptul este argument local al procesului, deci evită secretele. Nu se transferă conversația și nu se reîncearcă automat o acțiune care ar putea dubla editări. Verifică dacă alt agent lucrează deja în același dosar. Profilurile suplimentare au monitorizare separată în acest panou. Nu primesc automat toate comenzile atelierului.

## Mută un agent pe alt cont

În panoul agentului apasă **🔀 Mută**, alege contul și confirmă. Lângă fiecare cont vezi cât a rămas din limită. Hub nu mută niciodată singur.

- **Toată conversația**: numai între conturi Claude. Hub oprește agentul, mută fișierul conversației în dosarul celuilalt cont și îl redeschide acolo. Numele, proiectul și istoricul rămân. Dacă agentul era în mijlocul lucrului sau l-a oprit limita, continuă singur de la pasul următor. Dacă terminase, îți așteaptă mesajul. Pasul întrerupt chiar în clipa mutării se poate repeta. Serverul încarcă o dată contextul pe contul nou, iar asta intră în limită. Poți muta agentul înapoi la fel.
- **Un rezumat (agent nou)**: merge și între Claude și ChatGPT, și pentru sesiunile din aplicația Claude. Hub face local, fără tokeni, un fișier de predare în `relay/handoff`: ultimul rezumat, ultimele cereri, ultimele răspunsuri, pașii turei întrerupte și fișierele editate. Agentul nou îl citește și continuă direct, fără să refacă sau să reverifice. Cel vechi rămâne în listă. Fișierul de predare nu se șterge singur.

Ce ai scris în căsuța de mesaj pleacă odată cu agentul. Dacă agentul aștepta un acord de la tine, te întreabă din nou.

Pe alt cont Claude, agentul primește la pornire permisiunile, protecțiile (hooks), memoria proiectului și legătura cu ceilalți agenți de la contul principal. Parolele, cheile și celelalte servere MCP nu se copiază. Dacă folderul nu e marcat ca sigur pe contul nou, fereastra îți cere o confirmare.

## Alerte

Pragul inițial este 50.000 de tokeni noi în ultimele 60 s per agent, cu subagenții lui. Citirile din cache nu se numără. Nici cea mai mare scriere în cache din fiecare jurnal nu se numără: după o pauză, o conversație lungă își rescrie o dată tot contextul. La dublul pragului alerta este critică. Același agent este anunțat cel mult o dată la cinci minute pentru fiecare nivel. Un cont ajuns la rezervă este anunțat o singură dată până la resetare.

Hub anunță și un agent blocat: aceeași eroare în 3 pași diferiți, în 15 minute. La 6 pași alerta este critică. Merge pentru Claude și Codex, cu subagenții lor. Nu se numără acțiunile refuzate de tine și nici erorile din același pas. Hub păstrează doar amprenta erorii și numele uneltei, nu textul.

Hub verifică la 15 secunde, și cu fereastra minimizată. Alertele apar în Hub și ca notificări Windows, pe care le poți opri din panou. Pragul și ultimele 20 de alerte se păstrează la repornire. Hub trebuie să fie pornit.

Folosește **Verifică** și comanda de somn pentru sesiunile controlabile. Aceasta oprește procesul și poate întrerupe o editare. Pentru celelalte sesiuni oprește execuția în terminal sau în aplicația de origine. Nu există oprire automată sau garanție de buget.

## Rezumare locală

Apasă **Rezumă local** pentru a trimite exclusiv instrucțiunile din editor către Ollama la 127.0.0.1 pe portul 11434. Este necesar modelul local llama3:latest. Funcția așteaptă până la patru minute pentru generare și nu descarcă modele. Hub respinge ieșirile trunchiate, cele care nu scurtează textul sau care schimbă setul de valori numerice. Verifică sensul, căile și interdicțiile. Un text mai scurt nu garantează mai puțini tokeni. **Înlocuiește textul** schimbă între ele cele două texte. Agentul vede cererea numai după confirmarea lansării.

## Surse de inspirație

- [LiteLLM](https://github.com/BerriAI/litellm-docs/blob/main/docs/router/learn/reliability.md) pentru excluderea temporară a destinațiilor.
- [ccusage](https://github.com/ccusage/ccusage/blob/main/docs/guide/statusline.md) pentru viteza consumului.
- [Agent Orchestrator](https://github.com/ComposioHQ/agent-orchestrator) pentru izolarea viitoare a editărilor prin Git worktrees.
- [Claude Code statusLine](https://code.claude.com/docs/en/statusline) pentru sursa procentelor.
