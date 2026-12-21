# Roxforti csata – Útitárs

Nem hivatalos segéd a fizikai társasjátékhoz. A paklikat, jelölőket és a
kártyahatásokat a játékosok kezelik. A csomag nem tartalmaz helyszínfotókat.

1. A ParaFactor Boardban állítsd be az **Asztali kijelző** látható területét,
   majd indítsd el az **Útitársat**. Beállított tévén automatikusan megnyílik
   a tábla. Egy monitoron a **Tábla megnyitása** gombbal mutathatod meg.
2. Válassz tanévet és helyszínt. A bal és jobb nyíl az adott tanéven belül
   léptet. A lapváltást te jelzed, nincs kamerás felismerés. A program
   megjegyzi az utolsó helyszínt.
3. A **Lapméretek** alatt add meg a fizikai kártyák méreteit. Tegyél egy
   kártyát a tévére, és a +/− gombokkal vagy az előnézet feletti görgővel
   igazítsd hozzá a táblát. Az előnézet húzásával mozgathatod, a százalékra
   kattintva visszaállíthatod. A televízióhoz nem kell érintőképernyő.
4. A **↻ 90°** gomb vagy az **R** billentyű jobbra, a **Shift+R** balra
   forgatja a táblát. Két kattintással az asztal túloldala felé fordíthatod.
   A forgatás, a nagyítás, a kicsinyítés és az eltolás csak a külön táblaablakra
   hat. Az Útitárs előnézetében mindig a teljes tábla látszik, olvasható
   irányban. Az önálló táblákon a nagyítógombok mellett találod a forgatást.
   Az alaptábla és a játékostábla külön megjegyzi az irányát. A nagyítás
   visszaállítása nem módosítja a forgatást.

Az **Alaptábla** és **Játékostábla** önállóan, saját kezelőgombokkal is
indítható. Az Útitárs a saját táblaablakát vezérli, nincs szükség a külön
Alaptábla egyidejű indítására.

## Export és import

Zárd be az Útitársat és a táblaablakokat. A [ParaFactor Board](https://github.com/Parafactor-Board/board)
indítójában a **Roxforti csata** kártyáján kattints az **Export…** gombra.
A másik gépen telepítsd a plugint, majd ugyanazon a kártyán az **Import…**
gombbal válaszd ki a ZIP-et. Ha a gombok hiányoznak, frissítsd az indítót is.

A ZIP a beállított háttereket a forrásadatokkal együtt, a saját galériát,
az utolsó helyszínt, a lapméreteket, a két tábla nézetét és a mentett
lejátszási listák hivatkozásait tartalmazza. Az eredeti képfájlokra nincs
szükség a visszaállításhoz. Az AI-modell, az indító monitorkalibrációja
és a régi biztonsági másolatok nem kerülnek bele.

Az import az azonos nevű fájlokat lecseréli, nem egyesíti. A lecserélt
fájlokat az indító a `userdata/backups/` mappába menti. A saját képeket is
tartalmazó ZIP-et tartsd meg magadnak, és csak megbízható csomagot importálj.

## Zene

Az **Útitárs → ♫ Zene** menüben válassz **YouTube** vagy **Spotify**
szolgáltatót, majd a böngészőben egy lejátszási listát. A két szolgáltató
között a böngészőben is válthatsz. Játék közben hagyd nyitva a lapot.

Az Útitárs bal alsó sarkában látszik az aktív lista és a hozzá tartozó
vezérlősor. Mindkét szolgáltatónál indíthatsz, szüneteltethetsz és a **■**
gombbal leállíthatod a beágyazott lejátszót. YouTube-on a **⏮** és **⏭**
az előző és a következő számra lép. Spotifyon az **Előző lista** és a
**Köv. lista** a mentett Spotify-listák között vált, a **↺** újraindítja
a lejátszást. Számot a Spotify saját lejátszójában válthatsz. A külön
megnyitott szolgáltatói oldalt az Útitárs nem vezérli.

Ha a YouTube egy videót nem tud lejátszani, az Útitárs automatikusan
a következő számra lép ugyanazon a listán. Ha a YouTube a lista tartalmát
sem adja vissza, az Útitárs legfeljebb öt további számot próbál meg.
A böngésző által letiltott automatikus indításnál nyomd meg a ▶ gombot.

YouTube-alaplisták:

- [Jeremy Soule’s Harry Potter Score](https://www.youtube.com/playlist?list=PLic8D-zf1g4zcLqRLtJnVySGQXxZeTRi3) – a Harry Potter-videojátékok zenéi.
- [Harry Potter Music and Ambience](https://www.youtube.com/playlist?list=PLYSqJ3BBUHqho9Af8rZQCfJwiYtNGdzAA) – filmzene környezeti hangokkal.
- [Harry Potter · ASMR Rooms](https://www.youtube.com/playlist?list=PLjFwUFnGRUqN9pIvCq6TS1FMaJNxX0KEv) – hosszú, nyugodt háttérhangok, például a roxforti könyvtárból.
- [HP Ambience](https://www.youtube.com/playlist?list=PLcq5Cd0v01HrXJ9fj4GIDkZT94dSWeMsd) – a varázsvilág különböző helyszíneinek hangjai.

Spotify-alaplisták: [Harry Potter: The Official Playlist](https://open.spotify.com/playlist/3zS3jhuO3m2KlMX4N3TAJQ)
és [Best Harry Potter OST for studying](https://open.spotify.com/playlist/4rqsRYumfxGcjxp1MyAU6A).

Saját lista felvételéhez másold be a lejátszási lista megosztási linkjét,
adj neki nevet, ha szeretnél, és kattints a **Hozzáadás** gombra. Az **×**
csak a helyi gyűjteményből töröl. Az **Alaplisták visszaállítása** megtartja
a saját listáidat. A módosításokat az Útitárs a `userdata/hogwarts-battle/playlists.json`
fájlba menti. A listák szerkesztéséhez az Útitárs maradjon nyitva.

A lejátszáshoz internet kell. A kiválasztott szolgáltatás saját lejátszója
töltődik be. Ha csak előnézetet kapsz vagy belépés szükséges, a **Spotify ↗**
vagy **YouTube ↗** gombbal nyisd meg a teljes listát. Csak a szolgáltatónál
jelentkezz be, az Útitárs nem kér és nem tárol jelszót.

## Képek és adatkezelés

A helyszín kiválasztása után kattints a **Helyszínfotók keresése…** gombra.
A **Filmképek hozzáadása…** gombbal egyszerre több saját JPEG-, PNG- vagy
WebP-képet adhatsz a kijelölt helyszínhez. Ezek **Saját filmkép** jelöléssel
a galéria elején jelennek meg, internet nélkül is. A széles filmképek
széleit nem vágja le a program. A helyi másolatokat a `backgrounds/stills`
almappában őrzi, nem tölti fel őket. A **Kivétel a galériából** csak ezt
a másolatot törli, az eredeti fájlt és a beállított hátteret nem érinti.

A saját képek mellett a galéria legfeljebb tizenkét webes fotót mutat.
Az ismert Wikimedia Commons-fotókon túl a helyszín angol nevével is keres.
A **Név szerinti találat** feliratú képeknél te ellenőrizd, hogy tényleg a
keresett helyet ábrázolják. Oldalanként hat kép látszik, a nyilakkal lapozhatsz.

Kattints egy fotóra, majd a **Beállítás háttérként** vagy **Háttér cseréje**
gombra. A program csak a kiválasztott képet tölti le teljes méretben, és csak
az adott helyszínhez menti. A **Mégse** és az Esc változatlanul hagyja a
hátteret. A kézi választáshoz nincs szükség az AI-modellre.

A **Hiányzó fotók letöltése** jóváhagyás után automatikusan beállítja az
ismert fotók közül a hiányzó háttereket. A már beállított képeket nem
cseréli le, és név szerinti találatot nem választ ki helyetted.

A 21 helyszín közül 15-höz vannak azonosított fotók. Ezek nem filmkockák:
a felirat jelzi, ha a díszlet helyett kellék, makett vagy külső forgatási
hely látható. Például a Kviddics Világkupánál a Seven Sisters partvidéke
szerepel, nem a stadion. A Szellemszállás, Azkaban, a Jóslatok Terme,
a Zsebpiszok köz, a Csillagvizsgáló torony és a Szükség Szobája esetén
csak név szerinti keresés és saját kép érhető el. Ha nincs találat, marad
a rajzolt alapértelmezett háttér. A **Saját kép importálása**
helyi JPEG-, PNG- vagy WebP-képet másol be, legfeljebb 45 MP-ig.

Az első AI-keresés jóváhagyás után a Hugging Face-ről letölti a
[CLIP-modellt](https://huggingface.co/Xenova/clip-vit-base-patch32) (kb. 156 MB).
A modell helyben, CPU-n rangsorolja az adott helyszínhez rendelt fotók
előnézeteit. Egyetlen jelöltnél nincs szükség a modellre. AI nélkül a program
a felbontást és az oldalarányt használja. API-kulcs nem kell. A helyszín
angol neve, a fájlazonosítók és a letöltési kérések kerülnek a szolgáltatókhoz, a saját képek
nem. A mentett hátterekhez nincs szükség hálózatra.

A **Kép forrása és licence** mutatja a szerzőt, a forrást és a felhasználási
feltételeket. Az álló képek elmosott szélekkel, teljes magasságban látszanak.
A Commons-képeknél a 4:3-as változatra is az eredeti licencet
tartsd meg. Publikálás előtt ellenőrizd a forrásoldalt és a névfeltüntetést.

Mentés: `userdata/hogwarts-battle/` az indító adatmappájában. A `backgrounds/film`
könyvtárban a képek és a forrásadatok együtt vannak. A korábbi `backgrounds`
mappában a saját importok használhatók maradnak, a régi hangulatképeket
a program nem törli, de nem is jeleníti meg. A `clip` könyvtár a
modell gyorsítótára. A kártyák elnevezése és sorrendje a `locations.py` fájlban
található, kiadásonként eltérhet.
