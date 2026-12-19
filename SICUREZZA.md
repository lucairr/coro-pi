# Configurazione e sicurezza

Revisione difensiva del 19 dicembre 2026. Il perimetro comprende le impostazioni documentate di PiKaraoke 1.23.0, la progettazione di Coro Pi e le prove locali sui controlli implementati. Non sono stati eseguiti test offensivi sul progetto altrui né una scansione completa delle dipendenze. Non viene certificata l'assenza di vulnerabilità.

| Aspetto | Scelta per Coro Pi |
| --- | --- |
| Accesso alla regia | Nel [parser di PiKaraoke](https://github.com/vicwomg/pikaraoke/blob/879c3e5f34f4045b7c37ee9e3b2d19acb6e29532/pikaraoke/lib/args.py) l'opzione --admin-password è facoltativa e, se manca, tutti sono amministratori. Coro Pi genera due codici distinti a ogni avvio e verifica i privilegi sul server. |
| Comandi e file | La regia controlla musica e prenotazioni. Non può riavviare il Pi, cancellare file o eseguire aggiornamenti dal telefono. TV e flussi locali sono accessibili solo tramite loopback. Il processo gira con i diritti del proprio utente. |
| Partecipazione | Il server limita i tentativi sui codici, i posti in coda, gli invii e le ricerche. Ogni sessione può applaudire una volta per esibizione. Un ospite rimuove solo le proprie prenotazioni. Il nome è dichiarato, non verificato. |
| Richieste web | Host e Origin ammessi esplicitamente, POST JSON limitati a 4 KiB, con importazione binaria separata, token nell'header, nessuna autorizzazione CORS esterna. Il QR locale contiene il codice ospiti nel frammento. I testi vengono assegnati al DOM come testo. |
| Indice musicale | I telefoni selezionano ID dell'indice. I file multimediali sono letti sul Pi. Sono esclusi collegamenti simbolici ai file e percorsi risolti fuori libreria. Affidare la scrittura nella cartella a persone fidate. |
| Rete e carico | L'installazione base funziona offline dopo APT. Con --youtube i termini di ricerca escono dalla rete, il Pi carica codice del player esterno e gli ospiti possono proporre video pubblici. La ricerca usa un processo con argomenti distinti, timeout e due posti simultanei. Nessun download permanente da YouTube. |

## Rischi residui

- HTTP locale in chiaro. Usare un Wi-Fi privato fidato. Non esporre la porta 8787 a Internet. Un partecipante in grado di osservare il traffico potrebbe vedere codici, nomi e token. Niente credenziali personali. Tener conto delle altre applicazioni e degli altri utenti sul Pi, che possono contattare il servizio locale.
- L'accesso è pensato per una festa privata. I codici possono essere condivisi. Limiti per indirizzo, nome e sessione non costituiscono identificazione delle persone. Evita la regia su telefoni condivisi. Esci dal profilo a fine serata.
- Il browser salva token, nome e ID preferiti in locale. La regia può iniziare una nuova serata, azzerare scaletta e cronologia, cambiare il codice sala e invalidare le altre sessioni. Per cambiare anche il PIN gestore e invalidare ogni sessione riavvia il servizio. Il PIN si legge solo dal filesystem del Pi. Le registrazioni audio non vengono effettuate.
- Il file locale serata.json conserva i nomi e gli ultimi 100 turni, oltre alla scaletta. Dopo un riavvio le prenotazioni pregresse restano gestibili dalla regia. I telefoni ricevono gli ultimi 15 turni.
- Aggiorna Raspberry Pi OS, Chromium e i pacchetti tramite i canali della distribuzione. Prima di un evento prova Wi-Fi, HDMI, codec e percorso audio reali. Con librerie molto grandi la prima indicizzazione e l'elenco completo inviato al telefono possono rallentare. Usa video 720p per la prima prova.
- Indicazioni di riferimento per i controlli [OWASP REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html). Per segnalare problemi evita di condividere codici reali o dati di sessione.

## Tema opzionale

Solo la regia autenticata può installare, disattivare o rimuovere il tema. L'importazione binaria consente fino a 1 MiB e verifica l'impronta SHA-256 del pacchetto previsto prima di leggere due immagini in memoria. I file interni non vengono estratti sul filesystem. Lo ZIP rimane in `~/.local/share/coro-pi/natale.zip` con permessi 0600. Il profilo gestore consente di eliminarlo.

L'accesso alle immagini richiede una sessione della sala o il player locale e il tema attivo. I dispositivi degli ospiti ricevono la locandina intera e lo sfondo. La disattivazione ferma la distribuzione dal Pi ma non può revocare eventuali copie salvate. Usa una rete fidata e chiedi il consenso delle persone rappresentate prima di condividere le immagini.
