"""Three original short singalongs. Generated once, no network or samples."""
import argparse
import array
import math
from pathlib import Path
import random
import sys
import wave

SONGS = [
    ("Luci di Roma", [0, -5, -3, -7], [
        "Luci di Roma, svegliatevi piano", "La notte ci prende per mano",
        "Su questo ponte la luna si posa", "La voce si accende di rosa",
        "Oh oh, siamo qui", "Oh oh, canta così",
        "Luci di Roma, restate un minuto", "Il cielo ci ha appena sentito"]),
    ("Sottosopra", [3,0,-2,-4], [
        "Batti le mani, gira con me", "Tutto il quartiere si chiede perché",
        "Sotto sopra, sopra sotto", "Conto fino a otto",
        "Uno, due, tre, quattro", "Cinque, sei, sette, otto",
        "Sotto sopra, sopra sotto", "Ricomincia il gioco"]),
    ("Ultimo tram", [-2,-7,-5,0], [
        "È già tardi ma tu resta qua", "Passa lento l’ultimo tram",
        "La città suona un disco per noi", "Balla ancora se vuoi",
        "Un altro giro, un altro caffè", "Due biglietti, uno per te",
        "È già tardi ma tu resta qua", "Passa lento l’ultimo tram"])
]


def generate(folder):
    folder.mkdir(exist_ok=True, parents=True)
    rate = 22050
    rng = random.Random(12)
    for n, (name, chords, lines) in enumerate(SONGS):
        beat = [0.5, 0.43, 0.56][n]
        path = folder / ("Coro - " + name + ".wav")
        if path.exists() or path.with_suffix(".lrc").exists():
            continue
        pcm = array.array("h")
        for i in range(72):
            root = 130.81 * 2**(chords[i//8 % 4]/12)
            third = 3 if i//8 % 4 == 2 else 4
            keys = [root*2**(k/12) for k in (0,third,7,12)]
            lead = keys[[0,2,1,3,2,1,0,2][i%8]] * 2
            for j in range(round(beat*rate)):
                t = j/rate
                a = math.tau*t
                chord = sum(math.sin(a*f) for f in keys)
                fade = min(1,t*120,(beat-t)*35)
                pad = (0.068*chord + 0.15*math.sin(a*lead))*math.exp(-3.2*t)
                bass = 0.22*math.sin(a*root/2)*math.exp(-4*t)
                drum = (0.32*math.sin(a*(90-85*t)) if i%2==0 else rng.uniform(-.19,.19))
                hat = rng.uniform(-.07,.07)*math.exp(-62*abs(t-beat*.5))
                sample = fade*(pad+bass+drum*math.exp(-20*t)+hat)
                pcm.append(round(29000*sample*min(1,(72-i-t/beat)/4)))
        if sys.byteorder!='little':
            pcm.byteswap()
        with wave.open(str(path),'wb') as out:
            out.setparams((1,2,rate,0,'NONE','not compressed'))
            out.writeframes(pcm.tobytes())
        lyrics=["[00:00.00]♪  "+name, f"[00:{beat*4:05.2f}]Uno, due, tre, via…"]
        lyrics.extend(f"[00:{(i+1)*8*beat:05.2f}]{line}" for i,line in enumerate(lines))
        path.with_suffix(".lrc").write_text("\n".join(lyrics)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    generate(parser.parse_args().folder)
