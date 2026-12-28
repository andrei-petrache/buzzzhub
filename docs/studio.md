# BuzzzHub Studio • Analiză UI/UX

[Deschide demonstrația locală](studio-preview.html) · [Panou general](studio.png) · [Tablou de sarcini](board.png)

## Ce am schimbat și de ce

Evaluarea este o inspecție a interfeței și a fluxurilor din cod. Nu am măsurat timpi de lucru cu utilizatori reali.

| Decizie de luat | Dificultate în interfața clasică | Cum ajută Studio |
| --- | --- | --- |
| Unde intervin prima dată? | Trebuia urmărită starea mai multor sesiuni și a conturilor. | „De verificat” grupează blocajele, alertele și rezultatele de revizuit. Deschizi direct elementul relevant. |
| Cine a generat vârful de consum? | Totalul pe zi ascunde distribuția între agenți. | Selectezi o oră în grafic și vezi contribuția fiecărei sesiuni. Deschizi agentul din listă. |
| Pot folosi contul următor? | Identitatea, rezerva și intervalele de resetare erau greu de comparat. | Profilul apare lângă agent. În „Conturi AI” compari consumul la 5 ore și 7 zile. Un asterisc semnalează date vechi, iar o linie indică lipsa lor. |
| Ce mai rămâne după ce închid chatul? | O recomandare utilă se putea pierde în conversație. | Creezi o sarcină din răspunsul Ollama sau din rezumat. Adaugi obiectivul, criteriile de verificare și responsabilul. |
| Cum lucrez cu un singur agent? | Panoul lateral avea multe butoane, iar chatul era la încă un clic. | Agentul are pagina lui: conversația, modificările, fișierele și pașii sunt taburi, iar ceilalți agenți rămân alături. |
| Cum țin în ordine mulți agenți? | Lista era lungă, iar agenții terminați stăteau amestecați cu cei activi. | Agenții sunt grupați după ce au nevoie de la tine. Îi cauți, îi fixezi sus sau îi arhivezi; cel arhivat revine singur când are ceva nou. Poți alege mai mulți și faci o acțiune pentru toți. |
| Cum găsesc repede proiectul? | Mai multe comenzi concurau pentru același spațiu. | Bara laterală păstrează proiectele la îndemână. Ctrl+K caută agenți, proiecte, sarcini și comenzi. |

## Un flux de lucru recomandat

1. Alege proiectul și deschide **Rezumat live**. Rezumatul se calculează local din datele afișate, fără apel la un model.
2. Verifică blocajele și consumul. La o posibilă suprapunere de editări, compară căile complete. Detectorul folosește dosarul de lucru și numele raportat al fișierului. Două fișiere diferite pot avea același nume.
3. Creează o sarcină direct sau pregătește o întrebare pentru Ollama. Poți ajusta textul înainte de trimitere.
4. Pe tabloul de sarcini apasă **Pornește** și alege cine primește sarcina: un agent nou în folderul proiectului, un agent nou într-o copie separată (cu ramura lui) sau un agent pe care îl ai. Poți schimba textul înainte. Când agentul termină, sarcina trece singură la „De verificat”. Tu verifici și apeși **Finalizat**.
   În fila **Git** a agentului faci commit, trimiți pe server și deschizi un pull request. Înainte de trimitere vezi exact ce pleacă și unde. Tot de acolo aduci o copie separată în ramura proiectului și apoi o ștergi.
5. Pentru harta mesajelor, atelier și rapoarte detaliate, deschide interfața clasică.

## Limite și verificări

- Tokenii includ citirile din cache. Totalul nu reprezintă costul facturat sau procentul din abonament. Limitele depind de datele raportate de furnizor.
- Sarcinile sunt salvate local în text clar în `tasks.local.json`, exclus din Git. Evită secretele în descrieri. Dacă două ferestre ale aceluiași server modifică aceeași versiune, a doua salvare este respinsă.
- Demonstrația folosește date fictive, blochează conexiunile către server și resetează sarcinile la reîncărcare. Capturile sunt demonstrative.
- Verificările automate includ navigarea la 1320 și 780 px în Chrome, rezumatul, graficul, schimbarea etapelor în demo, servirea resurselor, validarea originii și integritatea datelor la erori de scriere. Testele nu trimit sarcini agenților reali.
- Pentru a evalua rezultatul în lucru real, urmărește cât durează identificarea unui vârf de consum, câte alerte sunt false și câte sarcini necesită clarificări după atribuire.

## Repere studiate

Am adaptat idei de interacțiune din [Agent Orchestrator](https://github.com/ComposioHQ/agent-orchestrator) pentru coordonarea sesiunilor, [Vibe Kanban](https://github.com/BloopAI/vibe-kanban) pentru organizarea sarcinilor și [Paperclip](https://github.com/paperclipai/paperclip) pentru supravegherea consumului. Implementarea Studio este proprie.
