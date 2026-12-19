# Coro Pi

Karaoke per Raspberry Pi 4 con TV HDMI e telefoni sulla stessa rete. Versione 0.2.2, beta. Il server è in Python, la TV usa Chromium e gli ospiti entrano dal browser.

![Grafica del palco di Coro Pi](web/stage.webp)

## Aggiorna una versione già installata

Aspetta che termini la prima installazione e concludi il brano in corso. Nel terminale dello stesso utente esegui

```bash
cd ~/coro-pi && git pull --ff-only && bash update.sh
```

L'aggiornamento esegue i test, conserva una copia del programma precedente, cambia i file dell'app e riavvia il servizio. Non invoca APT e mantiene le basi, l'avvio automatico, le opzioni YouTube e la scaletta. Se il controllo di avvio fallisce ripristina il codice precedente. Il riavvio interrompe l'audio, cambia i codici e chiude le sessioni. Ricarica la TV con **Ctrl+R**, rientra dal telefono con il nuovo QR e rileggi il PIN gestore con `cat ~/.local/share/coro-pi/gestore.txt`.

### Cena di Natale 2026

Il pacchetto grafico è privato e separato dal repository. Senza pacchetto l'app continua a usare il tema classico.

1. Salva lo ZIP del tema senza estrarlo su un telefono o un computer nella stessa rete del Pi. Lo ZIP del codice GitHub è un file diverso.
2. Entra nella sala, tocca il nome, abilita la regia con il PIN e tocca nuovamente il nome. Scegli **Importa tema di Natale** e seleziona lo ZIP originale. La grafica cambia su TV e telefoni collegati.
3. Ogni ospite può toccare il proprio nome e scegliere uno dei nove personaggi per la scaletta e la presentazione del cantante. Il personaggio è assegnato alla sessione e alle sue prenotazioni. I duetti mostrano l'avatar di chi prenota.
4. La regia può scegliere **Torna al tema classico**, riattivare il tema oppure usare **Rimuovi foto dal Pi**. Il cambio di tema non riavvia il player. Durante i video rimane visibile la base originale, durante i brani audio una versione scurita dello sfondo lascia spazio al testo.

Per ricavare gli avatar, il browser di ogni partecipante riceve la locandina completa. Importa il pacchetto solo in una sala in cui intendi condividere queste immagini. Le immagini non sono nella pagina pubblica di accesso né nel repository.

## Installazione rapida

Destinazione prevista **Raspberry Pi OS Desktop a 64 bit con labwc**, Chromium, utente normale con accesso a sudo. Il servizio parte quando l'utente accede al sistema. Per accendere il Pi e vedere subito la TV serve l'accesso automatico al desktop. Per un Pi con sistema Lite manca la sessione grafica.

Dal terminale del desktop del Pi puoi scaricare il repository pubblico con Git via HTTPS.

```bash
git clone https://github.com/lucairr/coro-pi.git
cd coro-pi
bash install.sh --kiosk --youtube
```

In alternativa scarica [lo ZIP di main](https://github.com/lucairr/coro-pi/archive/refs/heads/main.zip) dal browser, estrailo, apri un terminale nella cartella estratta ed esegui la sola ultima riga. Non eseguire lo script con sudo. Lo script usa sudo solo per APT. Con la versione ZIP puoi cancellare i sorgenti estratti dopo l'installazione.

| Opzione | Effetto |
| --- | --- |
| Nessuna | Installa il server locale e crea tre basi demo in ~/pikaraoke-songs/Coro demo. Apri sul Pi [la TV](http://127.0.0.1:8787/tv). |
| --kiosk | Aggiunge l'avvio di Chromium a tutto schermo al file di avvio di labwc. Se sei al desktop lo apre subito. Con SSH accedi poi al desktop. Per uscire premi Alt+F4. |
| --youtube | Installa yt-dlp per la ricerca e abilita link e player incorporato YouTube. Se reinstalli senza questa opzione il modulo online viene disattivato. |
| --no-demo | Non crea i brani dimostrativi. Non elimina quelli già presenti. |

Richiede Internet per installare i pacchetti. Il comando esegue i test del server prima di copiare l'app e riavviare il servizio. Il profilo Chromium è dedicato. Per avviarlo a mano dal desktop usa `~/.local/opt/coro-pi/kiosk.sh`. Tieni aperta una sola finestra TV.

## La prima canzone

1. Collega l'uscita audio HDMI o la tua cassa. Per la voce usa un microfono con mixer o una cassa karaoke. L'app riproduce le basi e non amplifica il microfono.
2. Dal telefono sulla stessa rete inquadra il QR e scrivi il nome. Puoi anche inserire l'indirizzo e le sei cifre mostrati sulla TV.
3. Tocca **+** accanto a **Luci di Roma**. Per un duetto aggiungi il secondo nome. Puoi prenotare fino a tre brani per cantante e sessione, contando quello in corso. I turni tengono conto di entrambi i cantanti di un duetto.
4. Sul Pi, in un terminale separato o via SSH, leggi il codice riservato. Evita di mostrarlo agli ospiti.

   ```bash
   cat ~/.local/share/coro-pi/gestore.txt
   ```

5. Sul tuo telefono tocca il nome in alto, inserisci le otto cifre e premi **Abilita regia**, poi **▶**. Il primo brano parte su comando. I successivi avanzano automaticamente. Dopo una scaletta esaurita serve un nuovo via.
6. Gli ospiti possono applaudire, salvare preferiti, chiedere un brano a sorpresa e riprenotare dalla cronologia. La regia può controllare volume, pausa, ripresa, riavvio del brano e salto, chiudere le prenotazioni o avviare una nuova serata. **Nuova serata** cancella scaletta e cronologia e disconnette gli altri ospiti.

## Basi e video

Copia i tuoi file in `~/pikaraoke-songs` o in una sottocartella. Per caricarli senza riavviare, apri il profilo gestore e premi **Aggiorna libreria**. Sugli altri telefoni aggiorna la pagina. La cartella è compatibile con il percorso abituale di PiKaraoke.

Il formato previsto è `Artista - Titolo`. La libreria riconosce le etichette tecniche in coda, ad esempio in `Artista - Titolo - Karaoke (Fair Use).mp4`. Mantiene gli altri trattini nel titolo. All’avvio e quando aggiorni la libreria, il programma corregge anche i turni salvati per i file ancora disponibili. I nomi sul disco rimangono invariati.

- Video con testo già impresso, MP4 o WebM. Inizia con 720p. La decodifica dipende dai codec disponibili in Chromium.
- Audio MP3, M4A, WAV, FLAC oppure OGG. Affianca un file di testo UTF-8 con lo stesso nome e l'estensione minuscola .lrc. Senza testo compariranno titolo e cantanti.
- Esempio di coppia di file `Artista - Titolo.mp3` e `Artista - Titolo.lrc`. Il testo scorre per riga.

```text
[00:04.50]Prima riga
[00:08.00]Seconda riga
```

Con YouTube attivo seleziona la scheda YouTube. Cerca titolo e artista oppure incolla un link. Il server aggiunge “karaoke” alla ricerca. Il player incorporato richiede Internet e può avere pubblicità o restrizioni. Se una ricerca fallisce prova un link. Se un video non consente l'incorporamento usa **Salta**. Sono supportati solo contenuti che puoi utilizzare. Questo progetto non salva video da YouTube.

## Diagnostica e aggiornamenti

- Se la TV mostra 127.0.0.1 come indirizzo per gli ospiti, verifica il Wi-Fi e riavvia il servizio. Con più interfacce controlla `hostname -I`. Per scegliere un indirizzo specifico scrivi il vero IPv4 privato del Pi in `~/.config/coro-pi/ip` e riavvia. Per tornare alla scelta automatica rimuovi il file. È utile una prenotazione DHCP sul router.
- Se il telefono non si collega controlla la rete, il firewall locale e l'isolamento dei client Wi-Fi. Non aprire porte sul router. Vedi [sicurezza e privacy](SICUREZZA.md).
- Se Chromium blocca l'audio, premi **Avvia audio** sul Pi. Se l'audio non arriva verifica l'uscita del desktop. Su desktop diversi da labwc usa l'avvio manuale.
- Un riavvio cambia entrambi i codici e invalida le sessioni. La canzone corrente rimane in pausa e riparte dall'inizio. Aggiorna la pagina TV se occorre.

```bash
systemctl --user status coro-pi
journalctl --user -u coro-pi -n 40
systemctl --user restart coro-pi
```

Per aggiornare un clone usa `git pull --ff-only && bash update.sh` dalla cartella del progetto. Con lo ZIP del codice scarica una versione nuova ed esegui `bash update.sh` dalla cartella estratta. Evita aggiornamenti durante una canzone. Riapri la TV per caricare la nuova grafica.

Per rimuovere l'app, chiudi la TV e usa i comandi seguenti. Rimangono le basi, i pacchetti di sistema, le preferenze, il profilo Chromium e la cronologia sotto la home.

```bash
systemctl --user disable --now coro-pi.service
rm -f ~/.config/systemd/user/coro-pi.service
systemctl --user daemon-reload
if [ -f ~/.config/labwc/autostart ]; then
  sed -i '/# coro-pi$/d' ~/.config/labwc/autostart
fi
rm -rf ~/.local/opt/coro-pi
```

## Sviluppo e limiti della beta

Il progetto riutilizza parti di PiKaraoke 1.23.0. Vedi [origine e licenze](NOTICE.md). La versione corrente usa la riproduzione diretta del browser. Cambio di tonalità in tempo reale, CD+G, importazione del database PiKaraoke e transcodifica dei formati incompatibili non sono inclusi. Gli applausi sono attribuiti dal pubblico. Nessun punteggio vocale automatico.

Con Python 3.11 o successivo e aiohttp installato, i test API si eseguono dalla cartella del progetto. Il test opzionale delle interfacce richiede Playwright per Python e Chromium in /usr/bin/chromium. Genera basi temporanee ed esegue una TV e due telefoni simulati.

```bash
python3 -m unittest discover -s tests -v
python3 tests/browser.py
```

Prima di usare la beta a una festa prova il QR da un telefono sulla LAN, un brano LRC fino alla fine, una base video con audio, YouTube se attivo, l'avvio dopo riaccensione e la latenza del tuo mixer. Non è stato eseguito un collaudo su Raspberry Pi fisico.
