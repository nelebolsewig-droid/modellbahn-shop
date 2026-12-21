import { isApiProblem } from "@/lib/api/problem";
import { m } from "@/lib/i18n/locale";

type Messages = Readonly<Record<string, string>>;

const INVALID_LINK =
  m("Dieser Link ist ungültig, abgelaufen oder wurde schon benutzt. Fordere bitte einen neuen an.");

/**
 * German texts for the backend's problem codes (`code` of every RFC 9457 response,
 * listed per route in openapi.json) and for the codes the client assigns itself
 * (src/lib/api/problem.ts). The backend's English `detail` is never shown.
 */
export const PROBLEM_MESSAGES: Messages = {
  // Identity
  invalid_credentials: m("E-Mail-Adresse oder Passwort ist falsch."),
  email_not_verified:
    m("Bitte bestätige zuerst deine E-Mail-Adresse. Den Link dazu haben wir dir per E-Mail geschickt."),
  invalid_token: INVALID_LINK,
  invalid_password: m("Das Passwort ist nicht richtig."),
  totp_required: "Bitte gib den Code aus deiner Authenticator-App ein.",
  invalid_totp_code:
    "Der Code stimmt nicht oder ist abgelaufen. Nimm den aktuellen Code aus der App.",
  not_authenticated:
    m("Du bist nicht mehr angemeldet. Bitte melde dich erneut an."),

  // Roles
  insufficient_role:
    m("Deine Rolle erlaubt das nicht. Bitte wende dich an den Inhaber."),

  // Catalogue
  drafts_only: "Du kannst nur Entwürfe bearbeiten. Dieses Modell ist schon im Shop oder archiviert.",
  product_not_found: "Dieses Modell gibt es nicht (mehr).",
  product_scale_not_found: "Diesen Maßstab gibt es an dem Modell nicht mehr.",
  variant_not_found: "Diese Ausführung gibt es nicht mehr.",
  category_not_found: "Diese Kategorie gibt es nicht.",
  slug_taken: "Diese Adresse ist schon vergeben. Bitte wähle eine andere.",
  slug_locked:
    "Die Adresse eines veröffentlichten Modells bleibt fest, weil Links darauf zeigen.",
  scale_exists: "Das Modell gibt es schon in diesem Maßstab.",
  variant_exists:
    "Diese Ausführung gibt es in dem Maßstab schon, in dieser Farbe.",
  scale_not_found: "Diesen Maßstab gibt es nicht mehr.",
  scale_in_use:
    "Der Maßstab wird noch verwendet: Modelle gibt es in ihm, oder Fotos sind ihm zugeordnet.",
  invalid_product_state:
    "Das ist im aktuellen Zustand des Modells nicht möglich.",
  product_not_deletable:
    "Das Modell ist im Shop. Archiviere es zuerst, dann lässt es sich löschen.",
  product_in_open_orders:
    "Bestellungen, die noch auf Zahlung oder Versand warten, enthalten dieses Modell, auch eBay-Bestellungen, die der Shop gerade übernimmt. Solange sie offen sind, lässt es sich nicht löschen.",
  product_has_history:
    "Stücke dieses Modells sind verkauft, montiert oder einer Bestellung zugeteilt. Verkaufte und montierte Stücke behalten ihre Geschichte, das Modell bleibt dann archiviert und erscheint nicht im Shop. Kam die Meldung direkt nach einem Storno, gibt das Lager die Stücke gleich frei: in einer Minute noch einmal versuchen.",
  product_on_marketplace:
    "Das Modell ist noch bei eBay eingestellt. Ist es archiviert, nimmt der Shop das Angebot in ein paar Minuten herunter; versuche es dann noch einmal. Bleibt es online, unter Einstellungen → eBay-Einrichtung nachsehen, ob die Verbindung steht.",
  not_publishable: "Das Modell erfüllt noch nicht alle Regeln für den Shop.",

  // Manufacturing
  printer_not_found: "Diesen Drucker gibt es nicht (mehr).",
  printer_in_use:
    "Der Drucker hat schon gedruckt; er behält seinen Verlauf. Mustere ihn stattdessen aus.",
  printer_busy:
    "Auf dem Drucker läuft gerade ein Druck. Nimm ihn zuerst vom Drucker.",
  printer_not_in_service:
    "Der Drucker ist nicht in Betrieb. Melde ihn wieder in Betrieb, dann geht es los.",
  printer_retired:
    "Der Drucker ist ausgemustert und nimmt keine Drucke mehr an.",
  printer_has_queue:
    "Für den Drucker warten noch Drucke. Verschiebe oder streiche sie zuerst.",
  material_not_found: "Dieses Material gibt es nicht (mehr).",
  material_in_use: "Aus diesem Material sind Teile. Archiviere es stattdessen.",
  part_not_found: "Dieses Teil gibt es nicht (mehr).",
  part_in_use:
    "Das Teil steht in einer Stückliste, wurde schon gedruckt oder liegt im Lager. Archiviere es stattdessen.",
  print_job_not_found: "Diesen Druckauftrag gibt es nicht (mehr).",
  invalid_print_job_state:
    "Das geht im aktuellen Zustand des Druckauftrags nicht mehr. Die Ansicht ist gleich aktuell.",
  product_scale_has_bom:
    "Für diesen Maßstab gibt es eine Stückliste. Leere sie zuerst, dann lässt sich der Maßstab entfernen.",

  // Parts store and assembly
  receipt_not_found: "Diesen Eingang gibt es nicht (mehr).",
  invalid_receipt_state:
    "Von diesem Eingang ist nichts mehr offen. Die Ansicht ist gleich aktuell.",
  parts_missing:
    "Es fehlen Teile in den Boxen. Der Plan zeigt gleich, was noch fehlt.",
  no_bill_of_materials:
    "Für dieses Modell gibt es noch keine Stückliste. Lege sie im Katalog beim Modell an.",

  // Projects (/projekte)
  project_not_found: "Dieses Projekt gibt es nicht (mehr).",
  help_topic_not_found: "Diese Hilfestellung gibt es nicht (mehr).",
  photo_not_found: "Ein Foto gibt es nicht (mehr). Bitte noch einmal hochladen.",
  // Fairs and the fair news
  fair_not_found: "Diese Messe gibt es nicht (mehr).",
  fair_image_not_found:
    "Dieses Foto gibt es nicht (mehr). Bitte noch einmal hochladen.",
  fair_not_published:
    "Erst veröffentlichen, dann ankündigen: Die Mail verlinkt die Terminseite.",
  fair_past: "Die Messe ist vorbei; ankündigen lässt sich nur, was noch kommt.",
  fair_already_announced:
    "Diese Messe wurde schon angekündigt. Jede Messe geht nur einmal hinaus.",
  fair_news_token_invalid:
    "Dieser Link ist ungültig, abgelaufen oder wurde schon benutzt. Melde dich auf der Terminseite einfach noch einmal an.",
  newsletter_token_invalid:
    "Dieser Link ist ungültig, abgelaufen oder wurde schon benutzt. Unter „Mein Konto“ kannst du den Newsletter neu bestellen.",
  precondition_failed:
    "Jemand hat das Modell inzwischen geändert. Lade den aktuellen Stand und übernimm deine Änderung dann erneut.",
  precondition_required:
    "Die Änderung braucht den gelesenen Stand. Bitte lade die Seite neu.",

  // Media
  asset_not_found: "Dieses Bild gibt es nicht mehr.",
  upload_missing:
    "Die Datei ist nicht im Speicher angekommen. Bitte lade sie erneut hoch.",
  upload_size_mismatch:
    "Die Datei kam unvollständig an. Bitte lade sie erneut hoch.",
  invalid_asset_state: "Das ist im aktuellen Zustand des Bildes nicht möglich.",
  asset_in_use: "Das Bild wird noch verwendet, zum Beispiel in einer Galerie.",

  // Sales
  variant_unavailable: m("Diese Ausführung ist gerade nicht erhältlich."),
  cart_full: m("Mehr verschiedene Artikel passen nicht in den Warenkorb."),
  cart_empty: m("Dein Warenkorb ist leer."),
  cart_items_unavailable:
    m("Einige Artikel in deinem Warenkorb gibt es nicht mehr. Bitte entferne sie, dann geht es weiter."),
  price_changed:
    m("Die Preise haben sich gerade geändert. Bitte sieh dir die neue Summe an und bestelle dann erneut."),
  idempotency_key_reused:
    m("Diese Anfrage wurde schon mit anderen Angaben gestellt. Bitte lade die Seite neu."),
  order_not_found: m("Diese Bestellung gibt es nicht."),
  order_not_payable: m("Diese Bestellung wartet nicht (mehr) auf eine Zahlung."),
  wish_not_found: m("Diesen Sonderwunsch gibt es nicht."),
  kiosk_not_active: m("Dieses Gerät ist nicht als Messe-iPad freigeschaltet. Bitte sprich uns am Stand an."),
  checkout_closed:
    m("Im Moment nehmen wir keine Bestellungen an. Bitte versuche es später noch einmal."),
  refund_not_possible:
    m("So viel ist für diese Bestellung nicht mehr offen; es wurde nichts erstattet."),
  refund_rejected:
    m("SumUp hat die Erstattung abgelehnt; es ging kein Geld zurück. Erstatte den Betrag im SumUp-Konto selbst und vermerke es dann hier."),
  invalid_order_state:
    m("Das ist im aktuellen Zustand der Bestellung nicht möglich."),
  payment_unavailable:
    m("Der Zahlungsdienst ist gerade nicht erreichbar. Es wurde nichts abgebucht; versuche es bitte gleich noch einmal."),
  address_not_found: m("Diese Adresse gibt es nicht mehr."),
  address_book_full:
    m("Dein Adressbuch ist voll. Lösche bitte zuerst eine Adresse."),
  insufficient_stock:
    m("So viele haben wir gerade nicht vorrätig. Bitte verringere die Menge oder sieh später noch einmal nach."),
  order_pieces_missing:
    m("Noch nicht alles da: Mindestens ein Stück wartet auf die Fertigung. Es wurde nichts verschickt; im Lager steht, was fehlt."),
  marketplace_order:
    m("Diese Bestellung kam über eBay. Storniere sie auf eBay; der Shop übernimmt die Stornierung dann selbst."),
  carrier_unavailable:
    m("DHL ist gerade nicht erreichbar. Es wurde kein Label gebucht oder storniert; versuche es bitte gleich noch einmal."),
  carrier_rejected:
    m("DHL hat das abgelehnt. Prüfe Adresse und Gewicht; DHLs Begründung steht darunter."),
  label_exists:
    m("Für diese Bestellung gibt es schon ein Label. Storniere es zuerst, wenn du ein neues brauchst."),
  label_not_found: m("Für diese Bestellung gibt es kein gültiges Label."),
  expense_not_found: m("Diese Ausgabe gibt es nicht mehr."),
  invoice_not_found: m("Diese Rechnung gibt es zu dieser Bestellung nicht."),

  // eBay
  ebay_off: "eBay ist auf diesem Server ausgeschaltet.",
  ebay_not_connected:
    "Der Shop ist nicht mit eBay verbunden. Verbinde ihn unter Einstellungen → eBay-Einrichtung.",
  ebay_not_ready:
    "Für Angebote fehlt noch etwas: Prüfe unter Einstellungen → eBay-Einrichtung Versand, Zahlung, Rücknahme und Versandort.",
  ebay_state_invalid:
    "Der Rücksprung von eBay war abgelaufen. Bitte verbinde dich erneut.",
  ebay_unavailable:
    "eBay ist gerade nicht erreichbar. Bitte versuche es gleich noch einmal.",
  ebay_rejected: "eBay hat die Anfrage abgelehnt.",
  ebay_policies_not_enabled:
    "Euer eBay-Konto nutzt noch keine Grundsätze für Angebote (Versand, Zahlung, Rücknahme). Schaltet sie in der eBay-Einrichtung ein.",
  listing_not_found:
    "Dieses Angebot (oder das Modell in diesem Maßstab) gibt es nicht.",
  marketplace_order_not_found: "Diese eBay-Bestellung gibt es nicht.",
  test_mode_only: "Das geht nur auf dem Testmarktplatz.",

  // Inventory
  location_not_found: "Diesen Platz gibt es nicht.",
  location_code_taken: "Einen Platz mit diesem Code gibt es schon.",
  location_not_empty:
    "Der Platz ist nicht leer: Darin oder darunter liegt noch Ware. Bitte erst umlagern.",
  unit_not_found: "Dieses Stück gibt es nicht.",
  till_line_not_found:
    "Diesen Kassenverkauf gibt es nicht mehr. Bitte die Seite neu laden.",
  invalid_unit_state: "Das ist im aktuellen Zustand des Stücks nicht möglich.",
  units_not_movable:
    "Nicht alle Stücke lassen sich verlegen: Kommissionierte, versendete und ausgebuchte bleiben, wo sie sind. Es wurde nichts gebucht; die Liste ist gleich aktuell.",
  units_not_scrappable:
    "Kommissionierte und versendete Stücke gehören zu einer Bestellung und lassen sich hier nicht ausbuchen. Es wurde nichts gebucht; die Liste ist gleich aktuell.",
  units_not_restorable:
    "Nur ausgebuchte Stücke lassen sich wieder einbuchen; mindestens eins ist inzwischen wieder im Bestand. Es wurde nichts gebucht; die Liste ist gleich aktuell.",
  unit_not_correctable:
    "Die Ausführung lässt sich nur bei unverbuchten oder freien Stücken ändern, die nie für eine Bestellung kommissioniert waren. Reservierte, kommissionierte, versendete und ausgebuchte Stücke bleiben, was sie sind.",
  stocktake_outdated:
    "Während des Zählens wurde hier gebucht. Es wurde nichts gebucht; die Zahlen sind jetzt aktuell, bitte noch einmal zählen.",
  count_takes_reserved:
    "Es wurden weniger Stücke gezählt, als für Bestellungen reserviert sind. Es wurde nichts gebucht. Erst die Bestellung klären (Stück suchen oder stornieren), dann zählen.",
  not_enough_pieces:
    "So viele Stücke liegen dort nicht. Es wurde nichts umgelagert.",
  not_enough_free:
    "So viele freie Stücke gibt es nicht; reservierte gehören zu Bestellungen. Es wurde nichts ausgebucht.",
  variant_has_units:
    "Von dieser Ausführung gibt es Stücke im Lager. Sie lässt sich nur noch deaktivieren, nicht löschen.",
  order_not_allocatable: "Nur bezahlte Bestellungen bekommen Ware zugeteilt.",
  scan_id_reused:
    "Dieser Scan wurde schon mit anderem Inhalt gesendet. Bitte scanne erneut.",
  scan_not_found: "Diesen Scan gibt es nicht.",
  scan_already_undone: "Dieser Scan ist schon rückgängig gemacht.",
  scan_too_old:
    "Rückgängig geht nur zehn Minuten lang. Bucht die Stücke stattdessen um oder in der Liste der Stücke aus.",
  scan_nothing_booked:
    "Dieser Scan hat nichts gebucht; es gibt nichts rückgängig zu machen.",
  scan_changed_since:
    "Ein Stück dieses Scans wurde inzwischen weiter gebucht (umgelagert, reserviert, kommissioniert oder ausgebucht). Rückgängig ist deshalb nicht mehr möglich.",

  // Platform
  validation_failed: m("Bitte prüfe deine Eingaben."),
  csrf_header_missing:
    m("Die Anfrage wurde aus Sicherheitsgründen abgelehnt. Bitte lade die Seite neu und versuche es noch einmal."),
  unsupported_media_type:
    m("Die Anfrage hatte ein unerwartetes Format. Bitte lade die Seite neu und versuche es noch einmal."),
  bad_request: m("Die Anfrage konnte nicht verarbeitet werden."),
  forbidden: m("Dafür fehlt dir die Berechtigung."),
  not_found: m("Die angefragte Adresse gibt es nicht."),
  method_not_allowed: m("Diese Aktion ist an dieser Stelle nicht möglich."),
  conflict: m("Die Daten wurden inzwischen geändert. Bitte lade die Seite neu."),
  too_many_requests:
    m("Zu viele Versuche in kurzer Zeit. Bitte warte ein paar Minuten und versuche es dann noch einmal."),
  database_unavailable:
    m("Die Datenbank ist gerade nicht erreichbar. Bitte versuche es gleich noch einmal."),
  service_unavailable:
    m("Der Dienst ist gerade nicht erreichbar. Bitte versuche es gleich noch einmal."),
  internal_error:
    m("Auf dem Server ist ein unerwarteter Fehler aufgetreten. Bitte versuche es später noch einmal."),

  // Assigned by the client
  network_error:
    m("Keine Verbindung zum Server. Bitte prüfe deine Internetverbindung."),
  unexpected_response:
    m("Der Server hat unerwartet geantwortet. Bitte versuche es später noch einmal."),
};

export const FALLBACK_PROBLEM_MESSAGE =
  m("Das hat leider nicht geklappt. Bitte versuche es später noch einmal.");

/**
 * Field-level codes of a 422 `validation_failed` problem (`errors[].code`): the
 * backend reduces Pydantic's and the password policy's errors to these.
 */
export const FIELD_MESSAGES: Messages = {
  required: m("Bitte fülle dieses Feld aus."),
  too_short: m("Die Eingabe ist zu kurz."),
  too_long: m("Die Eingabe ist zu lang."),
  invalid_type: m("Die Eingabe hat ein ungültiges Format."),
  invalid: m("Die Eingabe ist ungültig."),
  invalid_json: m("Die Anfrage war fehlerhaft. Bitte lade die Seite neu."),
  unknown_field:
    m("Die Anfrage enthielt ein unbekanntes Feld. Bitte lade die Seite neu."),
  equals_email: m("Das Passwort darf nicht deine E-Mail-Adresse sein."),
  unknown: m("Diesen Eintrag gibt es nicht."),
  out_of_range: m("Der Wert liegt außerhalb des erlaubten Bereichs."),
  duplicate: m("Dieser Eintrag ist doppelt."),
  cycle: m("Eine Kategorie kann nicht unter sich selbst liegen."),
  not_above_price: m("Der frühere Preis muss über dem Preis liegen."),
  not_uploaded: m("Das Bild ist noch nicht vollständig hochgeladen."),
  gallery_full: m("Die Galerie ist voll (höchstens 40 Bilder)."),
  unsupported_type: m("Bilder bitte als JPEG, PNG, WebP, AVIF oder HEIC."),
  too_large: m("Die Datei ist größer als 50 MB."),
  invalid_filename: m("Der Dateiname ist leer oder zu lang."),
  not_shipped: m("Dorthin liefern wir leider nicht."),
  invalid_parent: m("Diese Art von Platz gehört nicht an diese Stelle."),
  holds_no_goods:
    m("Auf diesen Platz kommt keine Ware: nur Fächer, Boxen und Ablagen nehmen Ware auf."),
  not_colored:
    m("Ein Bausatz kommt ohne Farbe. Farben gibt es nur beim Fertigmodell."),
  not_offered: m("Diese Ausführung bieten wir nicht mehr an."),
  wrong_scale: m("Das Teil gehört zu einem anderen Maßstab."),
  wrong_technology: m("Das passt nicht zur Drucktechnik (Filament oder Resin)."),
  archived: m("Dieses Teil ist archiviert und wird nicht mehr gedruckt."),
  incomplete: m("Bitte alle drei Maße angeben oder keines."),
  too_many: m("Das sind zu viele Einträge."),
  slice_file_unreadable:
    m("Das ist keine geslicte Druckdatei, die das System lesen kann. Bitte die .ctb aus Chitubox wählen, nicht die .chitubox- oder STL-Datei."),
};

const PASSWORD_MESSAGES: Messages = {
  too_short: m("Das Passwort muss mindestens 10 Zeichen lang sein."),
  too_long: m("Das Passwort darf höchstens 256 Zeichen lang sein."),
};

/** Messages that depend on the field as well as on the code. */
const FIELD_SPECIFIC_MESSAGES: Readonly<Record<string, Messages>> = {
  email: {
    invalid: m("Bitte gib eine gültige E-Mail-Adresse ein."),
    invalid_type: m("Bitte gib eine gültige E-Mail-Adresse ein."),
  },
  display_name: {
    too_short: m("Bitte gib einen Namen ein."),
    too_long: m("Der Name darf höchstens 80 Zeichen lang sein."),
    invalid: m("Der Name enthält unzulässige Zeichen."),
  },
  password: PASSWORD_MESSAGES,
  new_password: PASSWORD_MESSAGES,
  token: {
    too_short: INVALID_LINK,
    too_long: INVALID_LINK,
    invalid: INVALID_LINK,
  },
  slug: {
    invalid:
      m("Nur Kleinbuchstaben, Ziffern und einzelne Bindestriche, z. B. stellwerk-altenau."),
    too_long: m("Die Adresse darf höchstens 80 Zeichen lang sein."),
  },
  name: {
    required: m("Bitte gib einen Namen ein."),
    too_long: m("Der Name ist zu lang."),
    duplicate: m("Diesen Namen trägt schon ein anderer Maßstab."),
  },
  code: {
    invalid: m("Ein bis vier Großbuchstaben oder Ziffern, z. B. H0 oder 124."),
    duplicate: m("Diesen Code gibt es schon."),
  },
  ratio_denominator: {
    invalid: m("Bitte eine Zahl mit höchstens einer Nachkommastelle, z. B. 22,5."),
    out_of_range: m("Bitte ein Verhältnis zwischen 1:1 und 1:1000."),
  },
  track_gauge_mm: {
    invalid: m("Bitte eine Zahl mit höchstens einer Nachkommastelle, z. B. 16,5."),
    out_of_range: m("Bitte eine Spurweite über 0 mm."),
  },
  postal_code: {
    invalid: m("Bitte prüfe die Postleitzahl für das gewählte Land."),
  },
  ends_on: {
    before_start: m("Der letzte Tag liegt vor dem ersten."),
    too_long: m("Eine Messe dauert hier höchstens 14 Tage."),
  },
  website_url: {
    invalid:
      m("Bitte eine vollständige Adresse mit https://, z. B. https://www.messe.de."),
  },
  consent: {
    required:
      m("Bitte setz den Haken, damit wir dir die Messe-Post schicken dürfen."),
  },
  segment: {
    invalid: m("Ein bis acht Großbuchstaben oder Ziffern, z. B. R02 oder B12."),
  },
  color: {
    too_long: m("Die Farbe darf höchstens 40 Zeichen lang sein."),
    required:
      m("Bitte gib eine Farbe an: Das Fertigmodell gibt es hier schon in Farben."),
    unnamed_sibling:
      m("Gib zuerst der Ausführung ohne Farbe ihre Farbe; dann kann eine weitere dazukommen."),
  },
  location_code: {
    required: m("Bitte den Platz wählen, in dem die Stücke liegen."),
    too_short: m("Bitte den Platz wählen, in dem die Stücke liegen."),
  },
  "context.reason": {
    invalid:
      m("Diesen Grund zum Ausbuchen gibt es nicht. Bitte die Seite neu laden."),
  },
  lead_time_min_weeks: { out_of_range: "Bitte 1 bis 52 Wochen." },
  lead_time_max_weeks: {
    out_of_range: m("Bitte nicht weniger als „von“ und höchstens 52 Wochen."),
  },
  default_lead_time_min_weeks: { out_of_range: "Bitte 1 bis 52 Wochen." },
  default_lead_time_max_weeks: {
    out_of_range: m("Bitte nicht weniger als „von“ und höchstens 52 Wochen."),
  },
  recipient: { required: m("Bitte gib den Namen für das Paket ein.") },
  street: { required: m("Bitte gib Straße und Hausnummer ein.") },
  city: { required: m("Bitte gib den Ort ein.") },
};

function lookup(
  messages: Messages | undefined,
  key: string,
): string | undefined {
  return messages !== undefined && Object.hasOwn(messages, key)
    ? messages[key]
    : undefined;
}

/** The German sentence for a problem code; unknown codes get a neutral fallback. */
export function problemMessage(code: string): string {
  return lookup(PROBLEM_MESSAGES, code) ?? FALLBACK_PROBLEM_MESSAGE;
}

/** The German sentence for anything a request or mutation may have thrown. */
export function errorMessage(error: unknown): string {
  return isApiProblem(error)
    ? problemMessage(error.code)
    : FALLBACK_PROBLEM_MESSAGE;
}

/** The German message for one entry of a validation problem's `errors`. */
export function fieldErrorMessage(field: string, code: string): string {
  const specific = Object.hasOwn(FIELD_SPECIFIC_MESSAGES, field)
    ? FIELD_SPECIFIC_MESSAGES[field]
    : undefined;
  return (
    lookup(specific, code) ??
    lookup(FIELD_MESSAGES, code) ??
    lookup(FIELD_MESSAGES, "invalid") ??
    FALLBACK_PROBLEM_MESSAGE
  );
}
