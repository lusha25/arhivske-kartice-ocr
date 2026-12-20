"""Predobdelava izrezov vrstic za TrOCR: obrezovanje na besedilo.

TrOCR vhod stisne na 384x384. Če je izrez zelo širok s praznim ozadjem (npr. 1100x70 px),
je pisava po stisku komaj vidna in model "haluciniran" dolge angleške stavke.
Obrežemo sliko na ovojnico črnila (brez pik šuma in dolgih črt tabele) in dodamo rob.
"""
import random

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps


def _maska_besedila(slika: Image.Image, min_povrsina: int = 20):
    """Maska črnila brez pik šuma, dolgih črt in tabelarnih elementov."""
    siva = np.array(slika.convert("L"))
    visina, sirina = siva.shape
    _, crnilo = cv2.threshold(siva, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Odstranimo dolge vodoravne in navpične črte (mreža tabele, podčrtaj), besedilo ostane.
    vod = cv2.morphologyEx(crnilo, cv2.MORPH_OPEN, cv2.getStructuringElement(
        cv2.MORPH_RECT, (max(25, sirina // 20), 1)))
    nav = cv2.morphologyEx(crnilo, cv2.MORPH_OPEN, cv2.getStructuringElement(
        cv2.MORPH_RECT, (1, max(15, int(visina * 0.6)))))
    crte = cv2.dilate(cv2.bitwise_or(vod, nav), np.ones((3, 3), np.uint8))
    crnilo = cv2.bitwise_and(crnilo, cv2.bitwise_not(crte))

    n, oznake, stat, _ = cv2.connectedComponentsWithStats(crnilo, connectivity=8)
    maska = np.zeros_like(crnilo)
    for i in range(1, n):
        x, y, w, h, povrsina = stat[i]
        if povrsina < min_povrsina:                      # pike šuma
            continue
        if w > 0.6 * sirina and h < 0.25 * visina:       # dolga vodoravna črta
            continue
        if h > 0.85 * visina and w < 0.12 * sirina:      # navpična črta tabele
            continue
        if h > 0.5 * visina and w <= 4:                  # tanka navpična črtica
            continue
        maska[oznake == i] = 255
    return maska, visina, sirina


def je_prazna(slika: Image.Image, min_pikslov: int = 150, min_komponenta: int = 60) -> bool:
    """True, če izrez vsebuje (skoraj) samo šum, ostanke črt ali drobce, torej prazno vrstico kartice.
    Šteje samo piksle v komponentah, večjih od `min_komponenta`; drobci ne naredijo vrstice neprazne."""
    maska, _, _ = _maska_besedila(slika)
    n, _, stat, _ = cv2.connectedComponentsWithStats((maska > 0).astype(np.uint8), 8)
    velike = sum(int(stat[i, cv2.CC_STAT_AREA]) for i in range(1, n) if stat[i, cv2.CC_STAT_AREA] >= min_komponenta)
    return velike < min_pikslov


def obrezi_na_besedilo(slika: Image.Image, rob: int = 10, min_povrsina: int = 20) -> Image.Image:
    maska, visina, sirina = _maska_besedila(slika, min_povrsina)
    ys, xs = np.nonzero(maska)
    if len(xs) == 0:
        return slika.convert("RGB")
    x1, x2 = max(xs.min() - rob, 0), min(xs.max() + rob + 1, sirina)
    y1, y2 = max(ys.min() - rob, 0), min(ys.max() + rob + 1, visina)
    return slika.convert("RGB").crop((x1, y1, x2, y2))


def augmentiraj(slika: Image.Image) -> Image.Image:
    """Naključne majhne spremembe učne slike (samo pri učenju): velikost, rahel nagib,
    rob, debelina potez, kontrast, svetlost, zameglitev. Vsaka epoha vidi drugačno različico."""
    slika = slika.convert("RGB")
    w, h = slika.size
    faktor = random.uniform(0.85, 1.15)
    raztegni = random.uniform(0.9, 1.1)
    slika = slika.resize((max(8, int(w * faktor * raztegni)), max(8, int(h * faktor))), Image.BICUBIC)
    slika = slika.rotate(random.uniform(-3, 3), resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255))
    slika = ImageOps.expand(slika, border=random.randint(0, 12), fill=(255, 255, 255))
    r = random.random()
    if r < 0.2:
        slika = slika.filter(ImageFilter.MinFilter(3))   # debelejše poteze
    elif r < 0.3:
        slika = slika.filter(ImageFilter.MaxFilter(3))   # tanjše poteze
    slika = ImageEnhance.Contrast(slika).enhance(random.uniform(0.7, 1.3))
    slika = ImageEnhance.Brightness(slika).enhance(random.uniform(0.85, 1.1))
    if random.random() < 0.3:
        slika = slika.filter(ImageFilter.GaussianBlur(random.uniform(0.3, 0.9)))
    return slika
