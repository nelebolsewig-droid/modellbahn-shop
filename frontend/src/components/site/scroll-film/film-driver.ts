/**
 * Drives the scroll film of the start page: reads how far each chapter has been scrolled
 * and moves the pieces on its pinned stage. Plain DOM work on purpose, outside React:
 * it runs on every animation frame while scrolling and must not re-render anything.
 */

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));
const lerp = (from: number, to: number, t: number) => from + (to - from) * t;
const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const span = (p: number, from: number, to: number) => clamp((p - from) / (to - from), 0, 1);

const PHONE_WIDTH = 820;

/** How far a pinned chapter has been scrolled through, 0 to 1. */
function progress(element: HTMLElement): number {
  const rect = element.getBoundingClientRect();
  const room = rect.height - window.innerHeight;
  return room <= 0 ? clamp(-rect.top / Math.max(1, rect.height), 0, 1) : clamp(-rect.top / room, 0, 1);
}

/**
 * Starts the film inside `root` and returns a function that stops it. With reduced
 * motion nothing is animated: the stage is laid out as a still, complete page.
 */
export function startFilm(root: HTMLElement): () => void {
  const one = (name: string) => {
    const element = root.querySelector<HTMLElement>(`[data-film="${name}"]`);
    if (!element) {
      throw new Error(`scroll film: [data-film="${name}"] is missing`);
    }
    return element;
  };
  const all = (selector: string) => [...root.querySelectorAll<HTMLElement>(selector)];

  const layers = all(".layer");
  const tags = all(".tag");
  const items = [...one("partList").children];

  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    root.classList.add("film-still");
    for (const item of items) item.classList.add("on");
    return () => root.classList.remove("film-still");
  }

  root.classList.add("film-js");
  function frame() {
    const viewport = window.innerHeight;
    const total = document.documentElement.scrollHeight - viewport;
    const filmRect = root.getBoundingClientRect();
    const inFilm = filmRect.top < viewport * 0.5 && filmRect.bottom > viewport * 0.5;
    const bar = one("progress");
    bar.style.opacity = inFilm ? "1" : "0";
    bar.style.transform = `scaleX(${total > 0 ? clamp(window.scrollY / total, 0, 1) : 0})`;

    // The crane stands whole beside the headline; from the first scroll on the headline
    // makes way for the list of parts and one assembly after the other leaves the crane.
    const p = progress(one("zerlegen"));
    const phone = window.innerWidth < PHONE_WIDTH;
    const word = one("word");
    const spread = ease(span(p, 0, 0.3));
    word.style.transform = `translateY(${lerp(-62, -40, spread)}%) scale(${lerp(1, 1.5, spread)})`;
    word.style.opacity = String(1 - span(p, 0.04, 0.22));

    const copy = one("heroCopy");
    const copyGone = span(p, 0.02, 0.12);
    copy.style.transform = `translateY(${lerp(0, -50, copyGone)}px)`;
    copy.style.opacity = String(1 - copyGone);
    // A faded-out button must not be clickable or reachable by keyboard.
    copy.toggleAttribute("inert", copyGone >= 1);
    one("hint").style.opacity = String(1 - span(p, 0, 0.05));

    // The list of parts comes in where the headline stood; beside it the crane moves over.
    const parts = one("parts");
    const listed = ease(span(p, 0.08, 0.22));
    parts.style.opacity = String(listed);
    parts.style.transform = `translateY(${lerp(40, 0, listed)}px)`;
    const kit = one("kit");
    const aside = phone ? 0 : (parts.offsetWidth + parts.offsetLeft - kit.offsetLeft - kit.offsetWidth) / 2;
    const shrink = lerp(1, 0.86, span(p, 0.15, 0.9));
    kit.style.transform = `translateX(${aside * (1 - listed)}px) scale(${shrink})`;

    const swap = span(p, 0.03, 0.08);
    one("whole").style.opacity = String(1 - swap);
    const base = one("base");
    base.style.opacity = String(swap);
    const glow = one("glow");
    glow.style.opacity = String(span(p, 0.08, 0.5));
    glow.style.transform = `translate(-50%, -50%) scale(${lerp(0.6, 1.15, span(p, 0.08, 0.9))})`;
    let loose = 0;
    for (const [index, layer] of layers.entries()) {
      const order = layers.length - 1 - index; // the top assemblies leave first
      const t = ease(span(p, 0.1 + order * 0.11, 0.3 + order * 0.11));
      if (t > 0.5) loose += 1;
      const { x = "0", y = "0" } = layer.dataset;
      const move = `translate(${Number(x) * t}%, ${Number(y) * t}%)`;
      layer.style.opacity = String(swap);
      layer.style.transform = move;
      const tag = tags[index];
      if (tag) {
        tag.style.transform = move;
        tag.style.opacity = String(span(t, 0.6, 1));
      }
      // The list runs from the top of the crane down, the layers from the bottom up.
      items[order]?.classList.toggle("on", t > 0.5);
      // The track sinks away under the bogies.
      if (index === 0) base.style.transform = `translateY(${12 * t}%)`;
    }
    one("axis").style.transform = `scaleY(${span(p, 0.12, 0.9)})`;
    one("count").textContent = `${loose} von ${layers.length} Baugruppen gelöst`;
  }

  let queued = 0;
  const request = () => {
    if (queued) return;
    queued = requestAnimationFrame(() => {
      queued = 0;
      frame();
    });
  };
  frame();
  window.addEventListener("scroll", request, { passive: true });
  window.addEventListener("resize", request);
  window.addEventListener("load", request);
  return () => {
    window.removeEventListener("scroll", request);
    window.removeEventListener("resize", request);
    window.removeEventListener("load", request);
    if (queued) cancelAnimationFrame(queued);
    root.classList.remove("film-js");
  };
}
