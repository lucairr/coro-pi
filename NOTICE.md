# Origine del codice

Coro Pi 0.2.2, 19 dicembre 2026. Distribuito sotto GNU GPL versione 3, vedi LICENSE.

La base di riferimento è [PiKaraoke 1.23.0](https://github.com/vicwomg/pikaraoke/tree/879c3e5f34f4045b7c37ee9e3b2d19acb6e29532), di Vic Wong e collaboratori, GPL v3. In pikabase.py sono stati adattati il calcolo della posizione nella coda da pikaraoke/lib/queue_manager.py, la normalizzazione Unicode da pikaraoke/lib/singer_manager.py e il riconoscimento degli ID video da pikaraoke/lib/youtube_dl.py. Il 19 dicembre 2026 le funzioni sono state rese indipendenti da Flask, modificando il computo dei turni per le coppie, eliminando i nomi esenti e rimuovendo la registrazione dei link errati. Il server, la persistenza, il client web e il player sono nuovi. Coro Pi è un progetto derivato indipendente.

Il file [qrcodegen.py](https://github.com/nayuki/QR-Code-generator/blob/master/python/qrcodegen.py) di Project Nayuki conserva licenza MIT e avvisi originali. Le tre brevi basi e i testi di esempio sono generati localmente da demo.py. Lo sfondo web/stage.webp è stato creato per il progetto con OpenAI. Il pacchetto non include video o brani commerciali.

Il player incorporato [YouTube IFrame API](https://developers.google.com/youtube/iframe_api_reference) viene caricato da YouTube durante la riproduzione online se la funzione è attiva. Le dipendenze di sistema sono installate separatamente tramite APT.

Il pacchetto fotografico della serata è separato e non distribuito con i sorgenti.
