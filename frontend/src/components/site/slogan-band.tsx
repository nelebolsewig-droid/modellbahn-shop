import type { Route } from "next";
import Link from "next/link";

// What sets the workshop apart, from its own website (Über uns, Sonderanfertigung).
const TRAITS = [
  { title: "Kleinserie statt Fließband", text: "Von Hand gemacht, in kleiner Auflage.", href: "/ueber-uns" },
  { title: "Gefertigt, wenn du bestellst", text: "Wie lange es dauert, siehst du schon vor dem Kauf.", href: "/der-weg-zum-perfekten-modell" },
  { title: "Dein eigenes Modell", text: "3D-Druck und Lasercutting ab einem Stück.", href: "/sonderanfertigung" },
] as const satisfies readonly { title: string; text: string; href: Route }[];

/** The workshop's slogan with a layered edge and, beside it, what sets the workshop apart; closes the start page. */
export function SloganBand() {
  return (
    <section aria-label="Unser Motto" className="overflow-hidden border-t border-line bg-stage">
      <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-12 sm:px-8 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:gap-16 lg:py-16">
        <p className="home-rise font-display text-[2rem] leading-[1] font-extrabold tracking-[-0.04em] text-balance sm:text-[3rem]">
          Modellbau ist mehr als ein Hobby.
          <span className="slogan-edge mt-1 block">Baue, was du liebst.</span>
        </p>
        <ul className="home-rise grid gap-0">
          {TRAITS.map((item) => (
            <li key={item.title} className="border-t border-line-strong last:border-b">
              <Link href={item.href} className="group flex items-baseline justify-between gap-4 py-3">
                <span>
                  <span className="block font-medium">{item.title}</span>
                  <span className="block text-small text-ink-secondary">{item.text}</span>
                </span>
                <span aria-hidden="true" className="text-accent transition-transform duration-150 group-hover:translate-x-1">
                  →
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
