# Automatizări locale și controlul consumului

[Automatizări](automation.png) · [Consum](efficiency.png) · [Demo offline](studio-preview.html)

## Utilizare

Din chatul privat autorizat al botului, trimite una dintre comenzile următoare.

| Comandă | Rezultat |
| --- | --- |
| /status | Numărul de agenți activi, blocați și în buclă. Pentru sesiunile eligibile apar controale temporare. |
| /limite | Utilizarea pe 5 ore și 7 zile, plus resetările cunoscute. Un interval lipsă sau vechi apare cu o linie. |
| /proiecte | Proiectele autorizate și numărul sesiunilor recente. |
| /raport | Tokenii pe proiect în cele 24 de intervale orare recente, inclusiv ora în curs. |
| /task Verifică formularul | Creează o sarcină neatribuită în etapa „De verificat”. Textul introdus ajunge la Telegram, n8n și în fișierul local de sarcini. |

## Control de la distanță

| Comandă | Rezultat |
| --- | --- |
| /task @remote | Cel mult 8 agenți Claude și Codex: proiect, profil, ID scurt, model, efort, stare. Fiecare are un buton pentru ultimul răspuns. |
| /task @remote ID cerere | Pregătește cererea pentru un agent liber. O trimite doar după „Trimite cererea”. „Anulează” o abandonează. |

- Apar doar agenții cu proiectul **și** profilul în automation.private.json. Sesiunile WSL sunt excluse. Sesiunile din aplicația Claude Desktop pot fi citite, dar nu primesc cereri.
- Un agent este liber când așteaptă sau doarme, fără aprobare ori întrebare în curs. Aprobările și verificarea folderului de încredere rămân cele native ale clientului.
- Cererea nu poate începe cu /, ! sau -. Confirmarea este unică, expiră în 60 de secunde și se anulează dacă agentul are activitate nouă. Nu se schimbă contul și nu se transferă conversația.
- Ultimul răspuns este filtrat de secrete, adrese și căi cunoscute. Filtrul nu este garantat și textul ajunge la Telegram și n8n.
- Cererea trimisă apare în jurnalul local de mesaje BuzzzHub, ca mesajele din Studio, dar nu în jurnalul automatizărilor.
- Trimiterea poate dura câteva minute. Dacă nu primești răspuns, verifică starea înainte să repeți.

BuzzzHub calculează aceste răspunsuri din date locale. Nu cere unui model AI să rezume conversațiile. Raportul măsoară consumul, nu confirmă finalizarea sarcinilor.

## Ce verifici la o alertă

1. În **Consum** deschide proiectul. Agenții sunt ordonați după tokenii noi. Citirile din cache apar separat. Tokenii noi includ scrierile în cache. Datele incomplete sunt marcate separat.
2. Selectează ora vârfului pentru contribuția fiecărei sesiuni. Graficul orar include cache. Dacă fiecare agent rămâne sub pragul pe minut, dar împreună îl ating, primești o alertă comună pentru proiect. Același nivel are o pauză de cinci minute între avertizări.
3. Verifică dacă agenții repetă o eroare sau execută aceeași verificare. Păstrează un singur responsabil pentru acea verificare. Pentru o delegare scurtă, trimite obiectivul, fișierele relevante și criteriul de acceptare.
4. Folosește Ollama pentru clasificare și schițe când nu e necesar un model extern. Evită trimiterea automată a întregului istoric la fiecare pas.

## Limitele controlului

- Doar agenții gestionați în fundal, identificați prin proiect, profil și prefixul sesiunii, pot fi opriți prin această punte. Oprirea întrerupe procesul. Nu garantează salvarea lucrului în curs.
- Mutarea oferită aici transferă conversația completă între conturi Claude eligibile. Poate relua lucrul pe destinație. Verifică înainte dacă proiectul poate fi partajat cu acel cont. Nu se face transfer automat la epuizarea cotei.
- Butonul inițial expiră după 10 minute. Confirmarea separată expiră după 60 de secunde. Schimbarea procesului, a stării sau a contului invalidează acțiunea. La expirare, cere din nou /status. La timeout verifică starea înainte de a repeta.
- Telegram este autentificat în componenta locală de acces. Fișierele din automation.local sunt o interfață locală de încredere. Păstrează accesul de scriere doar pentru utilizatorul local și containerul autorizat. Nu publica dosarul. Nu partaja cheia botului.
- În automation.private.json, listele projects și profiles conțin nume autorizate explicit. Proiectele noi nu intră automat în rapoartele Telegram. Fișierul nu se sincronizează prin Git.
- Studio verifică disponibilitatea n8n și semnalul de conectare al botului. Jurnalul BuzzzHub păstrează ultimele 40 de rezultate locale fără conținutul mesajelor. Pentru livrarea efectivă verifică Telegram și istoricul execuțiilor din n8n.
- Pentru pornirea normală, deschide aplicația desktop actualizată și menține Docker, n8n și componenta Telegram active. Workerul temporar folosit la actualizare se oprește după închiderea serverului vechi.
