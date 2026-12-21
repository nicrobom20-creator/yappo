"""Short branching talks. The good line is everyday speech, not a textbook drill."""


def _b(npc: str, good: str, bad_a: str, bad_b: str, ok: str, nudge: str) -> dict:
    return {"npc": npc, "good": good, "bad": [bad_a, bad_b], "ok": ok, "nudge": nudge}


def _pack(beginner: list, advanced: list) -> dict:
    return {"beginner": beginner, "advanced": advanced}


_EN_CAFE_B = [
    _b("Hi! What can I get you?", "A tea, please.", "Tea. Now.", "Where is the station?", "One tea. Milk or lemon?", "A tea, please — мягко и ясно."),
    _b("Milk or lemon?", "Just lemon, thanks.", "Yes.", "I am milk.", "Lemon it is.", "Назови, что хочешь."),
    _b("Anything else?", "No, thank you.", "No money.", "Goodbye station.", "That's three pounds.", "No, thank you закрывает заказ."),
]
_EN_CAFE_A = [
    _b("Busy morning. What are you after?", "Could I have a tea, please?", "Give tea.", "I don't English.", "Of course. Pot or a cup?", "Could I have… звучит спокойно, даже если они спешат."),
    _b("Pot for one?", "A cup is fine, thanks.", "Pot me.", "Where is cup?", "Cup it is. Anything with it?", "A cup is fine, thanks."),
    _b("Here you are.", "Thanks. Could I have the bill when you have a minute?", "Money now.", "I go station.", "I'll bring it over.", "Счёт просят, не требуют."),
]
_EN_MEET_B = [
    _b("Hey, I'm Sam. You new here?", "Hi, I'm Anna. Just arrived.", "I am new person.", "Give me name.", "Welcome. First time in London?", "Hi, I'm Anna. Just arrived."),
    _b("First time?", "Yes, I got here this morning.", "Yes food.", "No station.", "The weather's being kind today.", "Скажи, когда приехал."),
    _b("We should grab a coffee sometime.", "I'd like that.", "No coffee you.", "Goodbye forever.", "I'm around tomorrow.", "I'd like that — коротко и тепло."),
]
_EN_MEET_A = [
    _b("Didn't catch your name.", "I'm Anna. Nice to meet you.", "Name Anna give.", "Who station?", "Anna. Lovely. What brings you over?", "I'm Anna. Nice to meet you."),
    _b("Work or just visiting?", "A bit of both, actually.", "Work visit food.", "I don't know words.", "Dangerous mix. You'll stay busy.", "A bit of both — живой ответ, не анкета."),
    _b("Text me if you get lost.", "I will. Thanks for the offer.", "No phone.", "Lost is bad.", "Anytime.", "Поблагодари за предложение."),
]
_EN_AIR_B = [
    _b("Passport, please. Where are you flying?", "To Paris. Here's my passport.", "Passport where.", "I want food.", "Paris. Window or aisle?", "Назови город и отдай паспорт."),
    _b("Any bags to check?", "Just this one, thanks.", "Bag yes no.", "Where is plane?", "Pop it on the belt.", "Just this one, thanks."),
    _b("Gate closes in twenty minutes.", "Thanks, I'll head there now.", "Twenty what.", "I sit here.", "It's B12, down the hall.", "Скажи, что уже идёшь."),
]
_EN_AIR_A = [
    _b("Boarding pass? And where's the final stop?", "Paris, then a train. Here's the pass.", "Pass give.", "Stop what.", "Tight connection. I'll flag it.", "Скажи маршрут спокойно."),
    _b("Did you pack this yourself?", "Yes, it's all mine.", "Pack you.", "I don't bag.", "Lovely. Any liquids?", "Yes, it's all mine."),
    _b("You're in group three.", "Got it. Is the gate far?", "Group bad.", "I am three person.", "Five minutes if you don't stop for coffee.", "Уточни дорогу, не спорь с группой."),
]
_EN_HOTEL_B = [
    _b("Welcome. Do you have a booking?", "Yes, under Anna Petrova.", "I want room.", "Booking where.", "Found you. One night?", "Назови имя, как в брони."),
    _b("One night. Breakfast?", "Yes, please.", "Food no name.", "Where is bed?", "Breakfast is from seven.", "Yes, please."),
    _b("Here's your key. Third floor.", "Thank you. Is there a lift?", "Key now.", "Floor bad.", "Just past the stairs.", "Спроси лифт, если надо."),
]
_EN_HOTEL_A = [
    _b("Evening. Name on the booking?", "Petrova. I booked a quiet room if you had one.", "Name room give.", "Hotel where.", "Quiet side, away from the lift.", "Добавь пожелание, не только фамилию."),
    _b("We can do a late checkout till twelve.", "That would be great, thanks.", "Twelve no.", "Checkout what.", "I'll note it.", "That would be great, thanks."),
    _b("Anything else before you head up?", "Could I get a wake-up call at seven?", "Call me money.", "No words.", "Seven. Sleep well.", "Wake-up call — обычная просьба."),
]
_EN_SHOP_B = [
    _b("Can I help you?", "I'm just looking, thanks.", "Help no.", "Where is shop?", "Take your time.", "I'm just looking, thanks."),
    _b("This one's on sale.", "How much is it?", "Sale what.", "I take all.", "Twelve pounds.", "Спроси цену."),
    _b("Want me to wrap it?", "Yes, please. It's a gift.", "Wrap no word.", "Gift you.", "I'll put a ribbon on.", "Скажи, что это подарок."),
]
_EN_SHOP_A = [
    _b("Looking for something particular?", "A scarf, if you've got one that isn't too bright.", "Scarf give.", "Particular what.", "Navy or grey, then.", "Опиши, что ищешь."),
    _b("The grey is wool.", "That's a bit steep. Can you do any better?", "Wool bad.", "Money no.", "I can take two pounds off.", "Торгуйся спокойно."),
    _b("Shall I put it through?", "Yes. Do you take cards?", "Card where.", "Put through what.", "Tap whenever you're ready.", "Do you take cards?"),
]

_FR_CAFE_B = [
    _b("Bonjour ! Je vous sers quoi ?", "Un thé, s'il vous plaît.", "Thé. Vite.", "Où est la gare ?", "Un thé. Citron ou lait ?", "Un thé, s'il vous plaît."),
    _b("Citron ou lait ?", "Citron, merci.", "Oui.", "Je suis lait.", "Citron, d'accord.", "Choisis un des deux."),
    _b("Autre chose ?", "Non, merci.", "Pas d'argent.", "Au revoir gare.", "Ça fait trois euros.", "Non, merci."),
]
_FR_CAFE_A = [
    _b("C'est la course. Vous prendrez quoi ?", "Je voudrais un thé, s'il vous plaît.", "Donne thé.", "Je parle pas.", "Théière ou tasse ?", "Je voudrais… reste poli même pressé."),
    _b("Une théière pour vous ?", "Une tasse, ça ira, merci.", "Théière moi.", "Où est tasse ?", "Une tasse. Avec quelque chose ?", "Une tasse, ça ira."),
    _b("Et voilà.", "Merci. L'addition, quand vous avez une minute.", "Argent maintenant.", "Je pars gare.", "Je vous l'apporte.", "L'addition, sans hausser le ton."),
]
_FR_MEET_B = [
    _b("Salut, moi c'est Sam. Tu débarques ?", "Salut, moi c'est Anna. Je viens d'arriver.", "Je suis nouveau.", "Donne nom.", "Bienvenue. Première fois à Paris ?", "Présente-toi simplement."),
    _b("Première fois ?", "Oui, ce matin.", "Oui manger.", "Non gare.", "Il fait doux, pour une fois.", "Dis quand tu es arrivé."),
    _b("On prend un café un de ces jours ?", "Avec plaisir.", "Pas café toi.", "Adieu.", "Demain je suis dans le coin.", "Avec plaisir."),
]
_FR_MEET_A = [
    _b("J'ai pas saisi ton prénom.", "Anna. Enchantée.", "Nom Anna donne.", "Qui gare ?", "Anna. Qu'est-ce qui t'amène ?", "Anna. Enchantée."),
    _b("Travail ou vacances ?", "Un peu des deux, en vrai.", "Travail vacances pain.", "Je sais pas mots.", "Le mélange dangereux.", "Un peu des deux."),
    _b("Écris-moi si tu te perds.", "D'accord. Merci.", "Pas téléphone.", "Perdu mauvais.", "Quand tu veux.", "Remercie."),
]
_FR_AIR_B = [
    _b("Passeport, s'il vous plaît. Vous allez où ?", "À Rome. Voici mon passeport.", "Passeport où.", "Je veux manger.", "Rome. Hublot ou couloir ?", "La ville, puis le passeport."),
    _b("Des bagages à enregistrer ?", "Juste celui-ci, merci.", "Sac oui non.", "Où est avion ?", "Sur le tapis.", "Juste celui-ci, merci."),
    _b("La porte ferme dans vingt minutes.", "Merci, j'y vais.", "Vingt quoi.", "Je reste.", "B12, au fond.", "Dis que tu y vas."),
]
_FR_AIR_A = [
    _b("Carte d'embarquement ? Et l'arrivée finale ?", "Rome, puis un train. Voici la carte.", "Carte donne.", "Arrivée quoi.", "Correspondance courte. Je le note.", "Le trajet, calmement."),
    _b("Vous avez fait votre valise vous-même ?", "Oui, tout est à moi.", "Valise toi.", "Pas sac.", "Parfait. Des liquides ?", "Oui, tout est à moi."),
    _b("Vous êtes groupe trois.", "D'accord. La porte est loin ?", "Groupe mauvais.", "Je suis trois.", "Cinq minutes, sans le café.", "Demande le chemin."),
]
_FR_HOTEL_B = [
    _b("Bonsoir. Vous avez une réservation ?", "Oui, au nom d'Anna Petrova.", "Je veux chambre.", "Réservation où.", "Je vous ai. Une nuit ?", "Le nom de la réservation."),
    _b("Une nuit. Petit-déjeuner ?", "Oui, s'il vous plaît.", "Nourriture non.", "Où est lit ?", "À partir de sept heures.", "Oui, s'il vous plaît."),
    _b("Votre clé. Troisième étage.", "Merci. Il y a un ascenseur ?", "Clé maintenant.", "Étage mauvais.", "Juste après l'escalier.", "Demande l'ascenseur."),
]
_FR_HOTEL_A = [
    _b("Bonsoir. Le nom sur la réservation ?", "Petrova. Une chambre calme, si vous en avez une.", "Nom chambre.", "Hôtel où.", "Côté cour, loin de l'ascenseur.", "Le nom, plus le souhait."),
    _b("Départ tardif possible, jusqu'à midi.", "Ce serait parfait, merci.", "Midi non.", "Départ quoi.", "Je le note.", "Ce serait parfait, merci."),
    _b("Autre chose avant de monter ?", "Un réveil à sept heures, s'il vous plaît.", "Appelle argent.", "Pas de mots.", "Sept heures. Bonne nuit.", "Un réveil, tout simplement."),
]
_FR_SHOP_B = [
    _b("Je peux vous aider ?", "Je regarde, merci.", "Aide non.", "Où est magasin ?", "Prenez votre temps.", "Je regarde, merci."),
    _b("Celui-ci est en solde.", "C'est combien ?", "Solde quoi.", "Je prends tout.", "Douze euros.", "Demande le prix."),
    _b("Je vous l'emballe ?", "Oui, c'est un cadeau.", "Emballer non mot.", "Cadeau toi.", "Avec un ruban.", "Dis que c'est un cadeau."),
]
_FR_SHOP_A = [
    _b("Vous cherchez quelque chose ?", "Une écharpe, pas trop vive si possible.", "Écharpe donne.", "Quelque chose quoi.", "Marine ou gris, alors.", "Décris."),
    _b("Le gris est en laine.", "C'est un peu cher. Vous pouvez faire un effort ?", "Laine mauvais.", "Argent non.", "Je peux enlever deux euros.", "Marchande sans t'énerver."),
    _b("Je vous l'encaisse ?", "Oui. Vous prenez la carte ?", "Carte où.", "Encaisse quoi.", "Quand vous voulez.", "Vous prenez la carte ?"),
]

_ES_CAFE_B = [
    _b("¡Hola! ¿Qué te pongo?", "Un té, por favor.", "Té. Ya.", "¿Dónde está la estación?", "Un té. ¿Limón o leche?", "Un té, por favor."),
    _b("¿Limón o leche?", "Limón, gracias.", "Sí.", "Soy leche.", "Limón, vale.", "Elige uno."),
    _b("¿Algo más?", "No, gracias.", "No dinero.", "Adiós estación.", "Son tres euros.", "No, gracias."),
]
_ES_CAFE_A = [
    _b("Va de prisa. ¿Qué te traigo?", "¿Me pones un té, por favor?", "Dame té.", "No hablo.", "¿Tetera o taza?", "¿Me pones…? sigue siendo amable."),
    _b("¿Tetera para uno?", "Una taza está bien, gracias.", "Tetera yo.", "¿Dónde taza?", "Taza. ¿Algo más?", "Una taza está bien, gracias."),
    _b("Aquí tienes.", "Gracias. La cuenta, cuando puedas.", "Dinero ya.", "Me voy estación.", "Te la traigo.", "La cuenta, sin prisa fea."),
]
_ES_MEET_B = [
    _b("Hola, soy Sam. ¿Acabas de llegar?", "Hola, soy Ana. Acabo de llegar.", "Soy nuevo persona.", "Dame nombre.", "Bienvenida. ¿Primera vez en Madrid?", "Preséntate corto."),
    _b("¿Primera vez?", "Sí, esta mañana.", "Sí comida.", "No estación.", "Hoy hace bueno, para variar.", "Di cuándo llegaste."),
    _b("Un café un día de estos.", "Me apetece.", "No café tú.", "Adiós para siempre.", "Mañana ando por aquí.", "Me apetece."),
]
_ES_MEET_A = [
    _b("No pillé tu nombre.", "Ana. Encantada.", "Nombre Ana da.", "¿Quién estación?", "Ana. ¿Qué te trae por aquí?", "Ana. Encantada."),
    _b("¿Trabajo o viaje?", "Un poco de las dos cosas.", "Trabajo viaje pan.", "No sé palabras.", "Mezcla peligrosa.", "Un poco de las dos."),
    _b("Escríbeme si te pierdes.", "Vale. Gracias.", "No teléfono.", "Perdido malo.", "Cuando quieras.", "Da las gracias."),
]
_ES_AIR_B = [
    _b("Pasaporte, por favor. ¿Adónde vuela?", "A Roma. Aquí está.", "Pasaporte dónde.", "Quiero comida.", "Roma. ¿Ventanilla o pasillo?", "La ciudad y el pasaporte."),
    _b("¿Equipaje para facturar?", "Solo esta, gracias.", "Bolsa sí no.", "¿Dónde avión?", "A la cinta.", "Solo esta, gracias."),
    _b("La puerta cierra en veinte minutos.", "Gracias, ya voy.", "Veinte qué.", "Me quedo.", "Es la B12, al fondo.", "Di que vas."),
]
_ES_AIR_A = [
    _b("¿Tarjeta de embarque? ¿Y el destino final?", "Roma y luego un tren. Aquí está.", "Tarjeta da.", "Destino qué.", "Enlace justo. Lo anoto.", "El camino, con calma."),
    _b("¿Hizo usted la maleta?", "Sí, todo es mío.", "Maleta tú.", "No bolsa.", "Bien. ¿Líquidos?", "Sí, todo es mío."),
    _b("Va en el grupo tres.", "De acuerdo. ¿Queda lejos la puerta?", "Grupo malo.", "Soy tres.", "Cinco minutos, sin el café.", "Pregunta el camino."),
]
_ES_HOTEL_B = [
    _b("Buenas. ¿Tiene reserva?", "Sí, a nombre de Ana Petrova.", "Quiero cuarto.", "Reserva dónde.", "Aquí está. ¿Una noche?", "El nombre de la reserva."),
    _b("Una noche. ¿Desayuno?", "Sí, por favor.", "Comida no.", "¿Dónde cama?", "Desde las siete.", "Sí, por favor."),
    _b("Su llave. Tercer piso.", "Gracias. ¿Hay ascensor?", "Llave ya.", "Piso malo.", "Justo después de la escalera.", "Pregunta el ascensor."),
]
_ES_HOTEL_A = [
    _b("Buenas noches. ¿Nombre de la reserva?", "Petrova. Una habitación tranquila, si tiene.", "Nombre cuarto.", "Hotel dónde.", "Al patio, lejos del ascensor.", "El nombre y el deseo."),
    _b("Salida tardía hasta las doce, si quiere.", "Me vendría genial, gracias.", "Doce no.", "Salida qué.", "Lo apunto.", "Me vendría genial, gracias."),
    _b("¿Algo más antes de subir?", "¿Me despiertan a las siete?", "Llama dinero.", "No palabras.", "A las siete. Que descanse.", "Pedir que te despierten es normal."),
]
_ES_SHOP_B = [
    _b("¿Le ayudo?", "Solo estoy mirando, gracias.", "Ayuda no.", "¿Dónde tienda?", "Con calma.", "Solo estoy mirando, gracias."),
    _b("Este está de oferta.", "¿Cuánto vale?", "Oferta qué.", "Me llevo todo.", "Doce euros.", "Pregunta el precio."),
    _b("¿Se lo envuelvo?", "Sí, es un regalo.", "Envuelve no.", "Regalo tú.", "Con un lazo.", "Di que es un regalo."),
]
_ES_SHOP_A = [
    _b("¿Busca algo en concreto?", "Una bufanda, que no sea muy llamativa.", "Bufanda da.", "Concreto qué.", "Marina o gris.", "Describe."),
    _b("La gris es de lana.", "Está un poco cara. ¿Puede hacer algo?", "Lana mala.", "Dinero no.", "Le quito dos euros.", "Regatea sin enfadarte."),
    _b("¿Se la cobro?", "Sí. ¿Aceptan tarjeta?", "Tarjeta dónde.", "Cobra qué.", "Cuando quiera.", "¿Aceptan tarjeta?"),
]

_DE_CAFE_B = [
    _b("Hallo! Was darf's sein?", "Einen Tee, bitte.", "Tee. Sofort.", "Wo ist der Bahnhof?", "Ein Tee. Zitrone oder Milch?", "Einen Tee, bitte."),
    _b("Zitrone oder Milch?", "Zitrone, danke.", "Ja.", "Ich bin Milch.", "Zitrone, gut.", "Sag, welche."),
    _b("Sonst noch etwas?", "Nein, danke.", "Kein Geld.", "Tschüss Bahnhof.", "Das macht drei Euro.", "Nein, danke."),
]
_DE_CAFE_A = [
    _b("Es ist voll. Was bekommen Sie?", "Ich hätte gern einen Tee, bitte.", "Gib Tee.", "Ich spreche nicht.", "Kanne oder Tasse?", "Ich hätte gern… bleibt höflich."),
    _b("Eine Kanne für Sie?", "Eine Tasse reicht, danke.", "Kanne ich.", "Wo ist Tasse?", "Eine Tasse. Noch etwas dazu?", "Eine Tasse reicht, danke."),
    _b("Bitte schön.", "Danke. Die Rechnung, wenn Sie eine Minute haben.", "Geld jetzt.", "Ich gehe Bahnhof.", "Ich bringe sie.", "Die Rechnung, ohne Druck."),
]
_DE_MEET_B = [
    _b("Hi, ich bin Sam. Bist du neu hier?", "Hi, ich bin Anna. Gerade angekommen.", "Ich bin neu Person.", "Gib Name.", "Willkommen. Das erste Mal in Berlin?", "Stell dich kurz vor."),
    _b("Das erste Mal?", "Ja, heute Morgen.", "Ja Essen.", "Nein Bahnhof.", "Heute ist es richtig mild.", "Sag, wann du kamst."),
    _b("Wir sollten mal Kaffee trinken.", "Gern.", "Kein Kaffee du.", "Auf Wiedersehen für immer.", "Morgen bin ich in der Gegend.", "Gern."),
]
_DE_MEET_A = [
    _b("Ich hab deinen Namen nicht mitbekommen.", "Anna. Freut mich.", "Name Anna gib.", "Wer Bahnhof?", "Anna. Was führt dich her?", "Anna. Freut mich."),
    _b("Arbeit oder nur zu Besuch?", "Ein bisschen von beidem.", "Arbeit Besuch Brot.", "Ich weiß keine Wörter.", "Gefährliche Mischung.", "Ein bisschen von beidem."),
    _b("Schreib mir, wenn du dich verläufst.", "Mach ich. Danke.", "Kein Telefon.", "Verloren schlecht.", "Jederzeit.", "Bedank dich."),
]
_DE_AIR_B = [
    _b("Reisepass, bitte. Wohin fliegen Sie?", "Nach Rom. Hier ist er.", "Pass wo.", "Ich will Essen.", "Rom. Fenster oder Gang?", "Die Stadt, dann der Pass."),
    _b("Gepäck zum Aufgeben?", "Nur den hier, danke.", "Tasche ja nein.", "Wo ist Flugzeug?", "Aufs Band damit.", "Nur den hier, danke."),
    _b("Das Gate schließt in zwanzig Minuten.", "Danke, ich geh schon.", "Zwanzig was.", "Ich sitze hier.", "B12, den Gang runter.", "Sag, dass du gehst."),
]
_DE_AIR_A = [
    _b("Bordkarte? Und das eigentliche Ziel?", "Rom, danach ein Zug. Hier ist die Karte.", "Karte gib.", "Ziel was.", "Knapp. Ich vermerke es.", "Die Strecke, ruhig."),
    _b("Haben Sie selbst gepackt?", "Ja, alles gehört mir.", "Koffer du.", "Keine Tasche.", "Gut. Flüssigkeiten?", "Ja, alles gehört mir."),
    _b("Sie sind in Gruppe drei.", "Alles klar. Ist das Gate weit?", "Gruppe schlecht.", "Ich bin drei.", "Fünf Minuten, ohne Kaffee.", "Frag nach dem Weg."),
]
_DE_HOTEL_B = [
    _b("Willkommen. Haben Sie eine Reservierung?", "Ja, auf den Namen Anna Petrova.", "Ich will Zimmer.", "Reservierung wo.", "Hab Sie. Eine Nacht?", "Der Name auf der Buchung."),
    _b("Eine Nacht. Frühstück?", "Ja, bitte.", "Essen nein.", "Wo ist Bett?", "Ab sieben.", "Ja, bitte."),
    _b("Ihr Schlüssel. Dritter Stock.", "Danke. Gibt es einen Aufzug?", "Schlüssel jetzt.", "Stock schlecht.", "Gleich hinter der Treppe.", "Frag nach dem Aufzug."),
]
_DE_HOTEL_A = [
    _b("Guten Abend. Name auf der Buchung?", "Petrova. Ein ruhiges Zimmer, falls Sie eins haben.", "Name Zimmer.", "Hotel wo.", "Zum Hof, weg vom Aufzug.", "Name und Wunsch."),
    _b("Später Check-out bis zwölf geht.", "Das wäre toll, danke.", "Zwölf nein.", "Check-out was.", "Ich notiere es.", "Das wäre toll, danke."),
    _b("Noch etwas, bevor Sie hochgehen?", "Könnten Sie mich um sieben wecken?", "Ruf Geld.", "Keine Wörter.", "Sieben Uhr. Schlafen Sie gut.", "Wecken lassen ist ganz normal."),
]
_DE_SHOP_B = [
    _b("Kann ich helfen?", "Ich schaue nur, danke.", "Hilfe nein.", "Wo ist Laden?", "Lassen Sie sich Zeit.", "Ich schaue nur, danke."),
    _b("Der hier ist im Angebot.", "Was kostet er?", "Angebot was.", "Ich nehme alles.", "Zwölf Euro.", "Frag nach dem Preis."),
    _b("Soll ich ihn einpacken?", "Ja, es ist ein Geschenk.", "Einpacken nein Wort.", "Geschenk du.", "Mit einer Schleife.", "Sag, dass es ein Geschenk ist."),
]
_DE_SHOP_A = [
    _b("Suchen Sie etwas Bestimmtes?", "Einen Schal, nicht zu bunt, wenn es geht.", "Schal gib.", "Bestimmt was.", "Marine oder grau.", "Beschreib es."),
    _b("Der graue ist Wolle.", "Das ist etwas happig. Geht da noch was?", "Wolle schlecht.", "Geld nein.", "Zwei Euro kann ich nachlassen.", "Handeln, ohne laut zu werden."),
    _b("Soll ich abbuchen?", "Ja. Nehmen Sie Karte?", "Karte wo.", "Abbuchen was.", "Wann Sie möchten.", "Nehmen Sie Karte?"),
]

_ZH_CAFE_B = [
    _b("你好！想来点什么？", "请来一杯茶。", "茶，快。", "火车站在哪儿？", "一杯茶。要柠檬还是奶？", "请来一杯茶。"),
    _b("柠檬还是奶？", "柠檬就好，谢谢。", "要。", "我是奶。", "好，柠檬。", "说你要哪一种。"),
    _b("还要别的吗？", "不用了，谢谢。", "没钱。", "再见车站。", "一共十二块。", "不用了，谢谢。"),
]
_ZH_CAFE_A = [
    _b("今早挺忙的。您喝点什么？", "请给我来杯茶。", "给我茶。", "我不会说。", "壶还是杯？", "请给我来杯茶，忙的时候也这么说。"),
    _b("一个人，上一壶？", "一杯就好，谢谢。", "壶我。", "杯子在哪？", "一杯。还要别的吗？", "一杯就好，谢谢。"),
    _b("请慢用。", "谢谢。有空的话把账单拿来。", "钱，现在。", "我去车站。", "我这就拿来。", "要账单，别催。"),
]
_ZH_MEET_B = [
    _b("嗨，我是山姆。你刚来吗？", "嗨，我是安娜。刚到。", "我是新的人。", "把名字给我。", "欢迎。第一次来北京？", "先说你是谁。"),
    _b("第一次？", "对，今天早上到的。", "对，吃饭。", "不车站。", "今天天气还行。", "说你什么时候到的。"),
    _b("改天一起喝杯咖啡？", "好啊。", "不咖啡你。", "永远再见。", "我明天在这边。", "好啊。"),
]
_ZH_MEET_A = [
    _b("没听清你叫什么。", "我叫安娜。认识你很高兴。", "名字安娜给。", "谁车站？", "安娜。你来这儿做什么？", "我叫安娜。认识你很高兴。"),
    _b("工作还是玩玩？", "两边都有一点。", "工作玩面包。", "我不知道词。", "这组合挺忙的。", "两边都有一点。"),
    _b("迷路了就发消息。", "好。谢谢你。", "没电话。", "迷路不好。", "随时。", "道个谢。"),
]
_ZH_AIR_B = [
    _b("护照。您去哪儿？", "去罗马。护照在这儿。", "护照哪儿。", "我要吃饭。", "罗马。靠窗还是过道？", "先说城市，再递护照。"),
    _b("有行李要托运吗？", "就这一件，谢谢。", "包要不要。", "飞机在哪？", "放到传送带上。", "就这一件，谢谢。"),
    _b("登机口二十分钟后关。", "谢谢，我现在过去。", "二十什么。", "我坐这儿。", "B12，走廊尽头。", "说你这就去。"),
]
_ZH_AIR_A = [
    _b("登机牌呢？最后到哪儿？", "罗马，然后坐火车。牌在这儿。", "牌给。", "到哪儿什么。", "转机有点紧。我标一下。", "把路线说清楚。"),
    _b("行李是您自己收的吗？", "是，都是我的。", "箱子你。", "没包。", "好。有液体吗？", "是，都是我的。"),
    _b("您是第三组。", "知道了。登机口远吗？", "组不好。", "我是三。", "五分钟，别停下来买咖啡。", "问问路。"),
]
_ZH_HOTEL_B = [
    _b("欢迎。您有预订吗？", "有，安娜·彼得罗娃。", "我要房间。", "预订在哪。", "找到了。住一晚？", "说预订上的名字。"),
    _b("一晚。早餐呢？", "要，谢谢。", "吃饭不。", "床在哪？", "七点开始。", "要，谢谢。"),
    _b("钥匙。三楼。", "谢谢。有电梯吗？", "钥匙现在。", "楼不好。", "楼梯过去就是。", "问问电梯。"),
]
_ZH_HOTEL_A = [
    _b("晚上好。预订名字？", "彼得罗娃。如果有安静的房间就更好。", "名字房间。", "酒店在哪。", "靠院子，离电梯远。", "名字加上想要的。"),
    _b("可以延迟到十二点退房。", "那太好了，谢谢。", "十二不。", "退房什么。", "我记下了。", "那太好了，谢谢。"),
    _b("上楼前还需要什么？", "请早上七点叫我。", "打电话钱。", "没有词。", "七点。睡个好觉。", "叫早是很普通的事。"),
]
_ZH_SHOP_B = [
    _b("需要帮忙吗？", "我先看看，谢谢。", "帮忙不。", "店在哪？", "您慢慢看。", "我先看看，谢谢。"),
    _b("这件在打折。", "多少钱？", "打折什么。", "我全要。", "八十块。", "问价格。"),
    _b("要包起来吗？", "要，这是礼物。", "包不词。", "礼物你。", "我系个丝带。", "说这是礼物。"),
]
_ZH_SHOP_A = [
    _b("想找什么特别的？", "一条围巾，别太花。", "围巾给。", "特别什么。", "那就藏青或者灰。", "说你要什么样的。"),
    _b("灰色的是羊毛。", "有点贵。能便宜一点吗？", "羊毛不好。", "钱不。", "我少算十块。", "还价，别急。"),
    _b("现在结账吗？", "好。可以刷卡吗？", "卡在哪。", "结账什么。", "您准备好了就刷。", "可以刷卡吗？"),
]


def _scene(scene_id, title, blurb, free, lines):
    return {"id": scene_id, "title": title, "blurb": blurb, "free": free, "lines": lines}


SCENES = [
    _scene("cafe", "В кафе", "Закажи чай так, будто ты здесь не первый раз.", True, {
        "en": _pack(_EN_CAFE_B, _EN_CAFE_A),
        "fr": _pack(_FR_CAFE_B, _FR_CAFE_A),
        "es": _pack(_ES_CAFE_B, _ES_CAFE_A),
        "de": _pack(_DE_CAFE_B, _DE_CAFE_A),
        "zh": _pack(_ZH_CAFE_B, _ZH_CAFE_A),
    }),
    _scene("meet", "Знакомство", "Тебя только что окликнули. Ответь по-человечески.", True, {
        "en": _pack(_EN_MEET_B, _EN_MEET_A),
        "fr": _pack(_FR_MEET_B, _FR_MEET_A),
        "es": _pack(_ES_MEET_B, _ES_MEET_A),
        "de": _pack(_DE_MEET_B, _DE_MEET_A),
        "zh": _pack(_ZH_MEET_B, _ZH_MEET_A),
    }),
    _scene("airport", "В аэропорту", "Стойка, багаж, и ворота уже зовут.", False, {
        "en": _pack(_EN_AIR_B, _EN_AIR_A),
        "fr": _pack(_FR_AIR_B, _FR_AIR_A),
        "es": _pack(_ES_AIR_B, _ES_AIR_A),
        "de": _pack(_DE_AIR_B, _DE_AIR_A),
        "zh": _pack(_ZH_AIR_B, _ZH_AIR_A),
    }),
    _scene("hotel", "В отеле", "Ключ, завтрак, и чтобы утром разбудили.", False, {
        "en": _pack(_EN_HOTEL_B, _EN_HOTEL_A),
        "fr": _pack(_FR_HOTEL_B, _FR_HOTEL_A),
        "es": _pack(_ES_HOTEL_B, _ES_HOTEL_A),
        "de": _pack(_DE_HOTEL_B, _DE_HOTEL_A),
        "zh": _pack(_ZH_HOTEL_B, _ZH_HOTEL_A),
    }),
    _scene("shop", "В магазине", "Сначала просто смотришь, потом спрашиваешь цену.", False, {
        "en": _pack(_EN_SHOP_B, _EN_SHOP_A),
        "fr": _pack(_FR_SHOP_B, _FR_SHOP_A),
        "es": _pack(_ES_SHOP_B, _ES_SHOP_A),
        "de": _pack(_DE_SHOP_B, _DE_SHOP_A),
        "zh": _pack(_ZH_SHOP_B, _ZH_SHOP_A),
    }),
]


def scene_by_id(scene_id: str) -> dict | None:
    for scene in SCENES:
        if scene["id"] == scene_id:
            return scene
    return None
