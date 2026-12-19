"""The German e-mails of the sales module (content only; the layout is in ``platform.mail``)."""

from collections.abc import Iterable
from datetime import date, datetime
from typing import Final
from zoneinfo import ZoneInfo

from modellbahn.modules.sales.application.ports import DigestFacts
from modellbahn.modules.sales.domain.kiosks import FairWish, WishSource
from modellbahn.modules.sales.domain.model import CancelReason, Order, OrderLine
from modellbahn.modules.sales.domain.withdrawals import Withdrawal
from modellbahn.modules.site.contracts.next_fair import NextFair
from modellbahn.platform.bank import BankAccount
from modellbahn.platform.mail import MailAction, MailContent, MailRow
from modellbahn.platform.money import format_euro

ORDER_STATUS_PATH: Final = "/bestellung"
FAIRS_PATH: Final = "/termine"
ADMIN_ORDERS_PATH: Final = "/admin/bestellungen"
SHOP_TIME_ZONE: Final = ZoneInfo("Europe/Berlin")


def _local_time(moment: datetime) -> str:
    """``26.10.2026, 10:00 Uhr`` in the shop's time zone."""
    local = moment.astimezone(SHOP_TIME_ZONE)
    return f"{local:%d.%m.%Y, %H:%M} Uhr"


def status_link(base_url: str, order: Order) -> str:
    return f"{base_url}{ORDER_STATUS_PATH}/{order.public_token}"


def _rows(order: Order) -> list[MailRow]:
    rows = [
        # The typographic multiplication sign, as on an invoice.
        MailRow(f"{line.quantity} × {line.title}", format_euro(line.line_total_cents))  # noqa: RUF001
        for line in order.lines
    ]
    shipping = format_euro(order.shipping_cents) if order.shipping_cents else "kostenlos"
    rows.append(MailRow("Versand", shipping))
    rows.append(MailRow("Summe", format_euro(order.total_cents), strong=True))
    rows.append(MailRow("darin enthalten 19 % MwSt.", format_euro(order.tax_cents)))
    return rows


# A range in the shop's typography: the en dash, as on the product page.
RANGE_DASH: Final = "\u2013"


def weeks_text(weeks: tuple[int, int]) -> str:
    """``2-4 Wochen`` with an en dash, ``3 Wochen``, ``1 Woche``, as the shop writes it."""
    shortest, longest = weeks
    if shortest == longest:
        return "1 Woche" if shortest == 1 else f"{shortest} Wochen"
    return f"{shortest}{RANGE_DASH}{longest} Wochen"


def dispatch_note(order: Order) -> str:
    """When the parcel leaves, as the checkout said: from the shelves, or complete once the
    pieces made for the customer are done (ADR 0029)."""
    if order.lead_time_weeks is None:
        return (
            f"Wir verschicken dein Paket in der Regel 1{RANGE_DASH}3 Werktage, nachdem deine "
            "Zahlung eingegangen ist."
        )
    return (
        "Nicht alles ist vorrätig: Was fehlt, fertigen wir für dich. Wir schicken alles "
        f"zusammen in einem Paket, voraussichtlich in {weeks_text(order.lead_time_weeks)}."
    )


def _taken_by_hand(order: Order) -> str:
    """How the staff took the order (ADR 0060), for the thank-you."""
    return {"phone": " am Telefon", "whatsapp": " per WhatsApp"}.get(order.taken_via or "", "")


def _greeting(order: Order) -> str:
    return f"Hallo {order.shipping_address.recipient},"


def fair_hint(fair: NextFair | None, *, base_url: str) -> tuple[str, ...]:
    """Where to meet the workshop next, as a closing line; nothing when no fair is planned."""
    if fair is None:
        return ()
    place = f"{fair.venue}, {fair.city}" if fair.venue else fair.city
    booth = f", {fair.booth}" if fair.booth else ""
    return (
        f"Lust, unsere Modelle in die Hand zu nehmen? Als Nächstes stellen wir auf der Messe "
        f"„{fair.name}“ aus: {fair.when}, {place}{booth}. Alle Termine: {base_url}{FAIRS_PATH}",
    )


def received_mail(
    order: Order,
    *,
    base_url: str,
    shop_name: str,
    next_fair: NextFair | None = None,
    bank_transfer: bool = False,
) -> MailContent:
    """The confirmation of receipt (§ 312i BGB), with the way to pay."""
    if order.pays_at_stand:
        return _received_at_stand_mail(order, base_url=base_url, shop_name=shop_name)
    due = order.payment_due_at
    deadline = (
        f" Bitte bezahle bis {_local_time(due)}; danach stornieren wir sie automatisch."
        if due is not None
        else ""
    )
    if due is not None and bank_transfer and not order.pays_by_transfer:
        deadline += " Mit Vorkasse per Überweisung hast du dafür zehn Tage Zeit."
    return MailContent(
        subject=f"Bestellung {order.number} eingegangen",
        greeting=_greeting(order),
        paragraphs=(
            f"danke für deine Bestellung{_taken_by_hand(order)} bei {shop_name}! Wir haben "
            "sie erhalten; verbindlich wird sie, sobald die Zahlung eingegangen ist."
            f"{deadline}",
            dispatch_note(order),
            f"Bestellnummer {order.number}:",
        ),
        rows=_rows(order),
        # Sent a little later than the order was placed, it may already be paid by then.
        action=(
            MailAction(label="Jetzt bezahlen", url=f"{status_link(base_url, order)}/bezahlen")
            if due is not None
            else MailAction(label="Bestellung ansehen", url=status_link(base_url, order))
        ),
        closing=(
            "Hast du schon bezahlt, während diese E-Mail unterwegs war? Dann ist alles gut: "
            "Die Bestätigung der Zahlung kommt in einer eigenen E-Mail.",
            *fair_hint(next_fair, base_url=base_url),
        ),
    )


def _received_at_stand_mail(order: Order, *, base_url: str, shop_name: str) -> MailContent:
    """Ordered on the fair's iPad, paid at the stand (ADR 0058)."""
    return MailContent(
        subject=f"Bestellung {order.number} eingegangen",
        greeting=_greeting(order),
        paragraphs=(
            f"schön, dass du uns am Messestand besucht hast, und danke für deine Bestellung bei "
            f"{shop_name}! Du bezahlst direkt bei uns am Stand; sobald die Zahlung gebucht ist, "
            "ist die Bestellung verbindlich und du bekommst eine eigene Bestätigung.",
            dispatch_note(order),
            f"Bestellnummer {order.number}:",
        ),
        rows=_rows(order),
        action=MailAction(label="Bestellung ansehen", url=status_link(base_url, order)),
        closing=(),
    )


def confirmation_mail(order: Order, *, base_url: str, shop_name: str) -> MailContent:
    address = ", ".join(order.shipping_address.lines())
    return MailContent(
        subject=f"Zahlung eingegangen: Bestellung {order.number}",
        greeting=_greeting(order),
        paragraphs=(
            f"vielen Dank für deine Bestellung bei {shop_name}! Deine Zahlung ist eingegangen, "
            "die Bestellung ist damit verbindlich.",
            dispatch_note(order),
            f"Bestellnummer {order.number}:",
        ),
        rows=_rows(order),
        action=MailAction(label="Bestellung ansehen", url=status_link(base_url, order)),
        closing=(
            f"Wir schicken alles an: {address}. Sobald das Paket unterwegs ist, "
            "bekommst du eine weitere E-Mail.",
        ),
    )


def _listing(titles: list[str]) -> str:
    """``A``, ``A und B``, ``A, B und C``."""
    if len(titles) <= 1:
        return "".join(titles)
    return f"{', '.join(titles[:-1])} und {titles[-1]}"


def delay_mail(order: Order, *, titles: list[str], base_url: str) -> MailContent:
    """Once, when pieces turn out to be made for the customer after the checkout saw them
    on the shelves (ADR 0029): what is made, and when the parcel leaves."""
    weeks = weeks_text(order.lead_time_weeks or (1, 1))
    made = _listing(titles)
    return MailContent(
        subject=f"Kurze Info zu deiner Bestellung {order.number}",
        greeting=_greeting(order),
        paragraphs=(
            f"nicht alles aus deiner Bestellung {order.number} liegt noch in unserem Regal. "
            f"Deshalb fertigen wir für dich: {made}.",
            "Wir schicken alles zusammen in einem Paket, voraussichtlich in "
            f"{weeks}. Sobald es unterwegs ist, bekommst du eine weitere E-Mail.",
        ),
        action=MailAction(label="Bestellung ansehen", url=status_link(base_url, order)),
        closing=(
            "Möchtest du lieber nicht so lange warten? Dann antworte nicht auf diese E-Mail, "
            "sondern schreib uns über den Shop: Wir finden gemeinsam eine Lösung.",
        ),
    )


PAINTED_FINISH: Final = "painted"
"""The finish that is painted and assembled (Fertigmodell); kits and decals are not."""


def has_painted(lines: Iterable[OrderLine]) -> bool:
    """Whether any of these lines gets paint and assembly in the workshop."""
    return any(line.finish_code == PAINTED_FINISH for line in lines)


def making_mail(
    order: Order,
    *,
    titles: list[str],
    base_url: str,
    by_hand: bool = False,
    painted: bool = True,
) -> MailContent:
    """Once, when the first plate for the customer's pieces goes on a printer (ADR 0034) or
    the staff press „In Fertigung“ (ADR 0046)."""
    made = _listing(titles)
    weeks = order.lead_time_weeks
    when = (
        f"Wie angekündigt geht dein Paket voraussichtlich in {weeks_text(weeks)} los."
        if weeks
        else "Sobald alles fertig ist, geht dein Paket los."
    )
    return MailContent(
        subject=f"Deine Bestellung {order.number} ist in der Werkstatt",
        greeting=_greeting(order),
        paragraphs=(
            (
                f"gute Nachricht: Dein Modell ist jetzt im Druck. In unserer Werkstatt "
                f"entsteht gerade {made} für dich."
                if by_hand
                else f"gute Nachricht: In unserer Werkstatt läuft gerade der Drucker für dich. "
                f"Wir fertigen {made}."
            ),
            (
                "Danach wird geschliffen, lackiert, zusammengebaut und geprüft."
                if painted
                else "Danach säubern wir die Teile, härten sie nach und schauen, ob alles "
                "vollständig ist."
            )
            + f" {when} Auf der Seite deiner Bestellung siehst du jederzeit, wo sie gerade steht.",
        ),
        action=MailAction(label="Bestellung verfolgen", url=status_link(base_url, order)),
        closing=("Viele Grüße aus der Werkstatt!",),
    )


def finishing_mail(order: Order, *, base_url: str) -> MailContent:
    """Once, when the staff press „Lackierung & Montage“ (ADR 0046)."""
    return MailContent(
        subject=f"Deine Bestellung {order.number}: Lackierung und Montage",
        greeting=_greeting(order),
        paragraphs=(
            "dein Modell ist fertig gedruckt und jetzt in der Lackierung und Montage. "
            "Hier bekommt es Farbe, wird zusammengebaut und zum Schluss genau geprüft.",
            "Danach packen wir es gut ein und schicken es los. Sobald das Paket unterwegs "
            "ist, bekommst du eine weitere E-Mail.",
        ),
        action=MailAction(label="Bestellung verfolgen", url=status_link(base_url, order)),
        closing=("Viele Grüße aus der Werkstatt!",),
    )


WEEKDAYS: Final = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


def _count(number: int, one: str, many: str) -> str:
    return f"1 {one}" if number == 1 else f"{number} {many}"


def _printing(plates: int) -> str:
    return "keiner druckt" if plates == 0 else ("1 druckt" if plates == 1 else f"{plates} drucken")


def morning_mail(facts: DigestFacts, *, day: date, base_url: str) -> MailContent:
    """„Heute dran“, once a morning to the shop (ADR 0034): the day's work at a glance."""
    todo: list[str] = []
    if facts.to_pack:
        todo.append(_count(facts.to_pack, "Paket packen", "Pakete packen"))
    if facts.printers_down:
        todo.append(_count(len(facts.printers_down), "Drucker ansehen", "Drucker ansehen"))
    if facts.plates_queued and not facts.plates_printing:
        todo.append(_count(facts.plates_queued, "Platte starten", "Platten starten"))
    subject = f"Heute dran: {', '.join(todo)}" if todo else "Heute dran: alles ruhig"
    rows = [
        MailRow(
            label="Zu packen",
            value=(
                f"{_count(facts.to_pack, 'Bestellung', 'Bestellungen')}, "
                f"zuerst {facts.oldest_to_pack}"
                if facts.oldest_to_pack
                else "nichts"
            ),
            strong=facts.to_pack > 0,
        ),
        MailRow(
            label="In der Werkstatt",
            value=(
                f"{_count(facts.making_pieces, 'Stück', 'Stück')} für "
                f"{_count(facts.making_orders, 'Bestellung', 'Bestellungen')}"
                if facts.making_pieces
                else "nichts zu fertigen"
            ),
        ),
        MailRow(
            label="Drucker",
            value=(
                f"{_printing(facts.plates_printing)}, "
                f"{_count(facts.plates_queued, 'Platte wartet', 'Platten warten')}"
            ),
        ),
    ]
    if facts.printers_down:
        rows.append(MailRow(label="Gestört", value=", ".join(facts.printers_down), strong=True))
    if facts.unpaid_overdue:
        rows.append(
            MailRow(
                label="Wartet auf Geld",
                value=(
                    f"{_count(facts.unpaid_overdue, 'Bestellung', 'Bestellungen')} "
                    "seit 3 Tagen oder länger"
                ),
            )
        )
    rows.append(
        MailRow(
            label="Gestern bezahlt",
            value=(
                f"{_count(facts.paid_yesterday, 'Bestellung', 'Bestellungen')} · "
                f"{format_euro(facts.paid_yesterday_cents)}"
                if facts.paid_yesterday
                else "keine Bestellung"
            ),
        )
    )
    weekday = WEEKDAYS[day.weekday()]
    return MailContent(
        subject=subject,
        greeting="Guten Morgen,",
        paragraphs=(
            f"hier ist, was am {weekday}, {day:%d.%m.} ansteht. Die Druckplatten für "
            "bezahlte Bestellungen sind schon eingeplant.",
        ),
        rows=tuple(rows),
        action=MailAction(label="Stellwerk öffnen", url=f"{base_url.rstrip('/')}/admin"),
        closing=("Einen guten Tag in der Werkstatt!",),
    )


def morning_chat(content: MailContent) -> str:
    """The morning mail as a short WhatsApp note (ADR 0045): headline, figures, link."""
    lines = [f"*{content.subject}*", ""]
    lines += [f"{row.label}: {row.value}" for row in content.rows]
    if content.action:
        lines += ["", content.action.url]
    return "\n".join(lines)


DHL_TRACKING_URL: Final = (
    "https://www.dhl.de/de/privatkunden/pakete-empfangen/verfolgen.html?piececode="
)


def shipped_mail(
    order: Order,
    *,
    base_url: str,
    next_fair: NextFair | None = None,
    invoice_number: str | None = None,
) -> MailContent:
    parcel = "Dein Paket ist unterwegs."
    if order.tracking_number:
        carrier = f" bei {order.carrier}" if order.carrier else ""
        parcel = (
            f"Dein Paket ist unterwegs, die Sendungsnummer{carrier} ist {order.tracking_number}."
        )
        if order.carrier.strip().upper() == "DHL":
            parcel += f" Verfolgen kannst du es hier: {DHL_TRACKING_URL}{order.tracking_number}"
    return MailContent(
        subject=f"Deine Bestellung {order.number} ist unterwegs",
        greeting=_greeting(order),
        paragraphs=(
            f"wir haben deine Bestellung {order.number} heute verschickt. {parcel}",
            *(
                (f"Deine Rechnung {invoice_number} hängt als PDF an dieser E-Mail.",)
                if invoice_number
                else ()
            ),
        ),
        action=MailAction(label="Bestellung ansehen", url=status_link(base_url, order)),
        closing=("Viel Freude beim Bauen!", *fair_hint(next_fair, base_url=base_url)),
    )


def return_label_mail(
    order: Order, *, shipment_number: str, with_qr: bool, base_url: str
) -> MailContent:
    """The return label for the customer (ADR 0057): PDF to print, QR code for the counter."""
    hand_in = (
        "Du hast keinen Drucker? Kein Problem: Zeig einfach den QR-Code aus dem Anhang in "
        "einer DHL-Filiale oder einem Paketshop, dort wird das Label für dich gedruckt."
        if with_qr
        else "Druck das Label einfach aus und kleb es gut sichtbar auf das Paket."
    )
    return MailContent(
        subject=f"Dein Rücksendeschein für Bestellung {order.number}",
        greeting=_greeting(order),
        paragraphs=(
            f"hier ist dein kostenloser Rücksendeschein für die Bestellung {order.number}. "
            "Das DHL-Label hängt als PDF an dieser E-Mail.",
            hand_in,
            "Pack die Teile bitte gut ein, damit nichts zerbricht. Gib das Paket in einer "
            f"DHL-Filiale, einem Paketshop oder an einer Packstation ab. Die Sendungsnummer "
            f"ist {shipment_number}.",
        ),
        action=MailAction(label="Bestellung ansehen", url=status_link(base_url, order)),
        closing=("Sobald das Paket bei uns ist, melden wir uns bei dir.",),
    )


def cancelled_mail(
    order: Order, *, base_url: str, refunded: bool, by_transfer: bool = False
) -> MailContent:
    if order.cancel_reason is CancelReason.PAYMENT_TIMEOUT and order.pays_by_transfer:
        why = (
            f"deine Bestellung {order.number} haben wir storniert, weil deine Überweisung "
            "nicht innerhalb von zehn Tagen eingegangen ist. Ist sie doch noch unterwegs, "
            "überweisen wir dir das Geld zurück."
        )
    elif order.cancel_reason is CancelReason.PAYMENT_TIMEOUT:
        why = (
            f"deine Bestellung {order.number} haben wir storniert, weil die Zahlung nicht "
            "innerhalb von 24 Stunden eingegangen ist."
        )
    elif order.cancel_reason is CancelReason.WITHDRAWN:
        why = (
            f"du hast deine Bestellung {order.number} widerrufen, bevor wir sie verschickt "
            "haben. Wir haben sie deshalb storniert."
        )
    else:
        why = f"deine Bestellung {order.number} haben wir storniert."
    paragraphs = [why]
    if order.cancel_note:
        paragraphs.append(f"Hinweis: {order.cancel_note}")
    if refunded and by_transfer:
        paragraphs.append(
            f"Den bezahlten Betrag von {format_euro(order.total_cents)} überweisen wir dir "
            "auf das Konto zurück, von dem deine Überweisung kam."
        )
    elif refunded:
        paragraphs.append(
            f"Den bezahlten Betrag von {format_euro(order.total_cents)} erstatten wir dir "
            "auf dem Weg, auf dem du bezahlt hast."
        )
    return MailContent(
        subject=f"Deine Bestellung {order.number} wurde storniert",
        greeting=_greeting(order),
        paragraphs=tuple(paragraphs),
        action=MailAction(label="Bestellung ansehen", url=status_link(base_url, order)),
        closing=("Bei Fragen antworte nicht auf diese E-Mail, sondern schreib uns über den Shop.",),
    )


def cancelled_by_text(order: Order, cancelled_by: str = "") -> str:
    """Who cancelled, in the team's words (for the note to the team)."""
    match order.cancel_reason:
        case CancelReason.WITHDRAWN:
            return "vom Kunden selbst (Widerruf über den Shop)"
        case CancelReason.PAYMENT_TIMEOUT if order.pays_by_transfer:
            return "automatisch: Vorkasse nicht innerhalb von zehn Tagen bezahlt"
        case CancelReason.PAYMENT_TIMEOUT:
            return "automatisch: Zahlung nicht innerhalb von 24 Stunden eingegangen"
        case CancelReason.BY_MARKETPLACE:
            return "auf eBay (vom Käufer oder von eBay)"
        case _:
            return f"im Stellwerk von {cancelled_by}" if cancelled_by else "im Stellwerk"


def cancelled_team_mail(
    order: Order, *, cancelled_by: str, base_url: str, refunded: bool, by_transfer: bool
) -> MailContent:
    """The team hears of every cancellation: which order, which customer, who cancelled."""
    if refunded and by_transfer:
        money = "per Rücküberweisung (Aufgabe kommt extra)"
    elif refunded:
        money = "ja, automatisch erstattet"
    else:
        money = "nein, es war noch nichts bezahlt"
    rows = [
        MailRow("Bestellung", order.number),
        MailRow("Kunde", order.shipping_address.recipient),
        MailRow("E-Mail", order.email),
        MailRow("Betrag", format_euro(order.total_cents)),
        MailRow("Storniert", cancelled_by_text(order, cancelled_by), strong=True),
        MailRow("Geld zurück", money),
    ]
    if order.cancel_note:
        rows.append(MailRow("Hinweis", order.cancel_note))
    return MailContent(
        subject=f"Storno: {order.number} von {order.shipping_address.recipient}",
        greeting="Hallo,",
        paragraphs=(f"die Bestellung {order.number} wurde gerade storniert.",),
        rows=tuple(rows),
        action=MailAction(
            label="Bestellung im Stellwerk", url=f"{base_url}{ADMIN_ORDERS_PATH}/{order.id}"
        ),
    )


def cancelled_team_chat(content: MailContent) -> str:
    """The same as a short WhatsApp note: headline, facts, link."""
    lines = [f"*❌ {content.subject}*", ""]
    lines += [f"{row.label}: {row.value}" for row in content.rows if row.label != "E-Mail"]
    if content.action:
        lines += ["", content.action.url]
    return "\n".join(lines)


def _received(withdrawal: Withdrawal) -> str:
    """``04.11.2026 um 15:42 Uhr``: when the declaration came in, in the shop's time zone."""
    local = withdrawal.received_at.astimezone(SHOP_TIME_ZONE)
    return f"{local:%d.%m.%Y} um {local:%H:%M} Uhr"


def _declared(withdrawal: Withdrawal) -> tuple[list[MailRow], str]:
    """What the consumer declared, as the confirmation repeats it (§ 356a Abs. 4 BGB)."""
    rows = [
        MailRow("Name", withdrawal.name),
        MailRow("Bestellnummer", withdrawal.order_reference),
        MailRow("E-Mail-Adresse", withdrawal.email),
        MailRow("Eingegangen am", _received(withdrawal), strong=True),
    ]
    scope = (
        "Widerrufen: die ganze Bestellung."
        if withdrawal.whole_order
        else f"Widerrufen: {withdrawal.scope}"
    )
    return rows, scope


def withdrawal_receipt_mail(withdrawal: Withdrawal) -> MailContent:
    """The confirmation of receipt on a durable medium: what came in, and when.

    It repeats only what the consumer entered, so it tells nobody whether an order with
    that number exists.
    """
    rows, scope = _declared(withdrawal)
    return MailContent(
        subject=f"Eingangsbestätigung: dein Widerruf zu Bestellung {withdrawal.order_reference}",
        greeting=f"Hallo {withdrawal.name},",
        paragraphs=(
            f"dein Widerruf ist am {_received(withdrawal)} bei uns eingegangen. Diese E-Mail "
            "bestätigt den Eingang. Das hast du uns übermittelt:",
            scope,
        ),
        rows=rows,
        closing=(
            "Ist die Ware schon bei dir, schick sie bitte innerhalb von 14 Tagen an die "
            "Anschrift am Ende dieser E-Mail. Die Kosten der Rücksendung trägst du.",
            "Den Kaufpreis und die Versandkosten erstatten wir dir spätestens 14 Tage nach "
            "Eingang deines Widerrufs, auf dem Weg, auf dem du bezahlt hast. Wir dürfen damit "
            "warten, bis die Ware wieder bei uns ist oder du die Rücksendung nachweist. Ist die "
            "Bestellung noch nicht verschickt, stornieren wir sie.",
            "Bewahre diese E-Mail auf: Sie belegt, wann dein Widerruf eingegangen ist.",
        ),
    )


def withdrawal_notice_mail(withdrawal: Withdrawal, *, base_url: str) -> MailContent:
    """The shop's notice: a withdrawal came in, and whether it names one of its orders."""
    rows, scope = _declared(withdrawal)
    if withdrawal.order_id is not None:
        match = "Nummer und E-Mail-Adresse passen zu einer Bestellung des Shops."
        link = f"{base_url}{ADMIN_ORDERS_PATH}/{withdrawal.order_id}"
    else:
        match = (
            "Zu Nummer und E-Mail-Adresse passt keine Bestellung des Shops. Bitte von Hand "
            "prüfen, etwa ob es um einen Kauf auf eBay geht."
        )
        link = f"{base_url}{ADMIN_ORDERS_PATH}"
    return MailContent(
        subject=f"Widerruf eingegangen: {withdrawal.order_reference}",
        greeting="Hallo,",
        paragraphs=(
            "über die Widerrufsfunktion des Shops ist ein Widerruf eingegangen:",
            scope,
        ),
        rows=rows,
        action=MailAction(label="Im Stellwerk ansehen", url=link),
        closing=(match, "Die Eingangsbestätigung ist an die angegebene E-Mail-Adresse gegangen."),
    )


def refunded_mail(
    order: Order,
    *,
    amount_cents: int,
    base_url: str,
    by_transfer: bool = False,
    correction_number: str | None = None,
) -> MailContent:
    """Money went back after a return (ADR 0020)."""
    whole = order.refunded_cents >= order.total_cents
    how = (
        f"wir überweisen dir {format_euro(amount_cents)} für deine Bestellung {order.number} "
        "zurück, auf das Konto, von dem deine Überweisung kam."
        if by_transfer
        else f"wir haben dir {format_euro(amount_cents)} für deine Bestellung {order.number} "
        "erstattet, auf dem Weg, auf dem du bezahlt hast."
    )
    return MailContent(
        subject=f"Erstattung für deine Bestellung {order.number}",
        greeting=_greeting(order),
        paragraphs=(
            f"{how} Bis das Geld auf deinem Konto ist, kann es je nach Bank ein paar Tage dauern.",
            *(() if whole else (f"Insgesamt erstattet: {format_euro(order.refunded_cents)}.",)),
            *(
                (f"Die Rechnungskorrektur {correction_number} hängt als PDF an dieser E-Mail.",)
                if correction_number
                else ()
            ),
        ),
        action=MailAction(label="Bestellung ansehen", url=status_link(base_url, order)),
        closing=("Danke, dass du die Ware zurückgeschickt hast.",),
    )


def refund_reminder_mail(
    due: list[tuple[Withdrawal, datetime]], *, now: datetime, base_url: str
) -> MailContent:
    """The shop's reminder: refunds after a withdrawal that fall due (§ 357 Abs. 1 BGB)."""
    rows = [
        MailRow(
            f"{withdrawal.order_reference} · {withdrawal.name}",
            ("überfällig seit " if deadline < now else "fällig bis ")
            + f"{deadline.astimezone(SHOP_TIME_ZONE):%d.%m.%Y}",
            strong=deadline < now,
        )
        for withdrawal, deadline in due
    ]
    count = "Eine Erstattung" if len(due) == 1 else f"{len(due)} Erstattungen"
    return MailContent(
        subject=f"Erinnerung: {count} nach Widerruf fällig",
        greeting="Hallo,",
        paragraphs=(
            f"{count} nach einem Widerruf {'steht' if len(due) == 1 else 'stehen'} noch aus. "
            "Spätestens 14 Tage nach Eingang des Widerrufs muss das Geld zurück; warten darf "
            "man, bis die Ware wieder da ist oder der Kunde die Rücksendung nachweist.",
        ),
        rows=rows,
        action=MailAction(label="Im Stellwerk erstatten", url=f"{base_url}{ADMIN_ORDERS_PATH}"),
        closing=(
            # The button's own label, with its typographic dash.
            "Ist die Ware da: Bestellung öffnen, „Rücksendung erhalten – erstatten“. SumUp "  # noqa: RUF001
            "zahlt zurück, der Kunde bekommt eine E-Mail. Diese Erinnerung kommt täglich, "
            "bis alles erstattet ist.",
        ),
    )


def _transfer_rows(order: Order, bank: BankAccount) -> list[MailRow]:
    return [
        MailRow("Empfänger", bank.holder),
        MailRow("IBAN", bank.iban_grouped),
        *([MailRow("BIC", bank.bic)] if bank.bic else []),
        *([MailRow("Bank", bank.bank_name)] if bank.bank_name else []),
        MailRow("Betrag", format_euro(order.total_cents), strong=True),
        MailRow("Verwendungszweck", order.number, strong=True),
    ]


def _girocode_action(order: Order, base_url: str) -> MailAction:
    return MailAction(
        label="Überweisung mit GiroCode", url=f"{status_link(base_url, order)}/bezahlen"
    )


def bank_transfer_mail(order: Order, *, bank: BankAccount, base_url: str) -> MailContent:
    """How to pay in advance: account, amount, reference and deadline (ADR 0022)."""
    due = order.payment_due_at
    deadline = f" bis {_local_time(due)}" if due is not None else ""
    return MailContent(
        subject=f"Danke für deine Bestellung {order.number}! So bezahlst du per Überweisung",
        greeting=_greeting(order),
        paragraphs=(
            f"vielen Dank für deine Bestellung {order.number}! Wir freuen uns schon darauf, "
            "sie für dich fertig zu machen.",
            f"Du hast Vorkasse gewählt. Überweise den Betrag einfach{deadline} auf unser "
            "Konto. Als Verwendungszweck reicht deine Bestellnummer, so finden wir deine "
            "Zahlung sofort.",
        ),
        rows=_transfer_rows(order, bank),
        action=_girocode_action(order, base_url),
        closing=(
            "Noch bequemer geht es mit dem GiroCode hinter dem Knopf: Deine Banking-App "
            "scannt ihn, und alle Angaben sind schon ausgefüllt.",
            "Sobald dein Geld bei uns ist, sagen wir dir Bescheid und machen dein Paket "
            "fertig. Ohne Zahlung bis zum Ende der Frist wird die Bestellung automatisch "
            "storniert.",
        ),
    )


def payment_reminder_mail(order: Order, *, bank: BankAccount, base_url: str) -> MailContent:
    """A friendly reminder: the transfer for an order paid in advance has not come in."""
    due = order.payment_due_at
    keep = (
        f"Wir halten deine Bestellung gern bis {_local_time(due)} für dich bereit."
        if due is not None
        else "Wir halten deine Bestellung gern noch ein paar Tage für dich bereit."
    )
    return MailContent(
        subject=f"Kleine Erinnerung zu deiner Bestellung {order.number}",
        greeting=_greeting(order),
        paragraphs=(
            f"schön, dass du bei uns bestellt hast! Wir freuen uns schon darauf, deine "
            f"Bestellung {order.number} für dich fertig zu machen.",
            "Deine Zahlung ist bei uns noch nicht eingegangen. Damit du nicht suchen musst, "
            "findest du unten noch einmal alle Angaben für die Überweisung. " + keep,
        ),
        rows=_transfer_rows(order, bank),
        action=_girocode_action(order, base_url),
        closing=(
            "Du hast schon überwiesen? Dann vielen Dank, und diese E-Mail hat sich einfach mit "
            "deiner Zahlung gekreuzt. Eine Überweisung braucht manchmal ein, zwei Werktage; "
            "sobald das Geld da ist, melden wir uns bei dir.",
            "Und falls du es dir anders überlegt hast, ist das auch völlig in Ordnung. Du "
            "musst nichts weiter tun: Ohne Zahlung wird die Bestellung nach der Frist "
            "automatisch storniert.",
        ),
    )


def transfer_back_mail(order: Order, *, amount_cents: int, base_url: str) -> MailContent:
    """The shop's to-do: money paid by transfer goes back by hand (ADR 0022)."""
    return MailContent(
        subject=f"Rücküberweisung: {format_euro(amount_cents)} für {order.number}",
        greeting="Hallo,",
        paragraphs=(
            f"für die Bestellung {order.number} von {order.shipping_address.recipient} gehen "
            f"{format_euro(amount_cents)} zurück. Bezahlt wurde per Vorkasse, deshalb kann "
            "der Shop das Geld nicht selbst erstatten.",
            "Bitte überweise den Betrag auf das Konto, von dem die Zahlung kam; es steht im "
            f"Kontoauszug bei der Überweisung mit dem Verwendungszweck {order.number}. Der "
            "Kunde hat schon eine E-Mail, dass das Geld zurückkommt.",
            "Im Stellwerk trägst du Name und IBAN aus dem Kontoauszug ein. Dann zeigt es einen "
            "QR-Code, den deine Banking-App scannt: Betrag, Empfänger und Verwendungszweck "
            "sind ausgefüllt. Danach dort „Überwiesen“ antippen.",
        ),
        action=MailAction(
            label="Rückzahlung im Stellwerk",
            url=f"{base_url}{ADMIN_ORDERS_PATH}/{order.id}",
        ),
    )


_WISH_OPENINGS: Final[dict[WishSource, str]] = {
    "fair": "schön, dass du uns am Messestand besucht hast! ",
    "shop": "schön, dass du dich bei uns meldest! ",
    "phone": "schön, dass du dich bei uns gemeldet hast! ",
}


def wish_mail(wish: FairWish, *, shop_name: str) -> MailContent:
    """The confirmation of a Sonderwunsch (ADR 0058): no order yet. Its start fits the source."""
    return MailContent(
        subject="Dein Sonderwunsch ist bei uns angekommen",
        greeting=f"Hallo {wish.name},",
        paragraphs=(
            f"{_WISH_OPENINGS[wish.source]}Deinen Sonderwunsch haben wir erhalten, vielen "
            f"Dank dafür. Wir von {shop_name} schauen ihn uns in Ruhe an und prüfen, ob und "
            "wie wir dein Wunschmodell umsetzen können.",
            "Danach melden wir uns per E-Mail bei dir, gern mit einem Angebot. Bestellt ist "
            "damit noch nichts, du gehst also keinerlei Verpflichtung ein.",
            "Das hast du uns geschrieben:",
            wish.text,
        ),
        closing=("Bis bald und viele Grüße aus unserer Werkstatt!",),
    )


def wish_note_mail(wish: FairWish, *, base_url: str) -> MailContent:
    """The team's to-do for a Sonderwunsch from the shop's page: nobody saw it come in."""
    contact = f"{wish.name}, {wish.email}" + (f", {wish.phone}" if wish.phone else "")
    return MailContent(
        subject=f"Neuer Sonderwunsch von {wish.name}",
        greeting="Hallo,",
        paragraphs=(
            "über die Seite „Sonderanfertigung“ im Shop ist ein Sonderwunsch gekommen. Die "
            "Kundin oder der Kunde hat schon eine Eingangsbestätigung bekommen.",
            f"Kontakt: {contact}",
            wish.text,
            "Bitte im Stellwerk abhaken, sobald er beantwortet ist.",
        ),
        action=MailAction(label="Sonderwünsche öffnen", url=f"{base_url}/admin/sonderwuensche"),
    )
