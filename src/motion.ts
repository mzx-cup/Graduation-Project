import type { Directive } from "vue";

const enabled = () => document.documentElement.dataset.motion === "on";
const quick = () => document.documentElement.dataset.pace === "quick";
const settle = "cubic-bezier(.2,.78,.22,1)";
const live = new Set<Animation>();
export function play(
  node: HTMLElement,
  frames: Keyframe[],
  duration: number,
  delay = 0,
) {
  if (!enabled() || !node.animate) return;
  const a = node.animate(frames, {
    duration: quick() ? duration * 0.62 : duration,
    delay: quick() ? 0 : delay,
    easing: settle,
    fill: "backwards",
  });
  live.add(a);
  const finish = () => live.delete(a);
  a.finished.then(finish, finish);
  return a;
}
export function cancelMotion() {
  for (const a of live) a.cancel();
  live.clear();
}

// Match the last active element by identity even when routing via keyboard or history.
const tracks = new WeakMap<HTMLElement, MutationObserver>();
export const travel: Directive<HTMLElement> = {
  mounted(root) {
    const selected = () =>
      root.querySelector<HTMLElement>(
        root.matches(".sidebar-scroll")
          ? ".nav-link.router-link-active"
          : ":scope > :is(.active,.selected,[aria-pressed=true])",
      );
    let previous = selected();
    const observer = new MutationObserver(() => {
      const target = selected();
      if (target === previous) return;
      const from = previous;
      previous = target;
      if (!enabled() || !target || !from?.isConnected) return;
      const a = from.getBoundingClientRect(),
        b = target.getBoundingClientRect();
      if (!a.width || !b.width) return;
      const rail = root.matches(".sidebar-scroll") && window.innerWidth > 760;
      target.style.setProperty(
        "--offset",
        rail
          ? a.top - b.top + "px"
          : a.left + a.width / 2 - b.left - b.width / 2 + "px",
      );
      target.classList.add("travel-to");
      from.classList.remove("travel-to");
    });
    observer.observe(root, {
      attributes: true,
      subtree: true,
      attributeFilter: ["class", "aria-pressed"],
    });
    tracks.set(root, observer);
  },
  unmounted(root) {
    tracks.get(root)?.disconnect();
    tracks.delete(root);
  },
};

let observer: IntersectionObserver | undefined;
export const reveal: Directive<HTMLElement> = {
  mounted(node) {
    if (!enabled() || !window.IntersectionObserver) return;
    observer ??= new IntersectionObserver(
      (entries) => {
        let order = 0;
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const card = entry.target as HTMLElement;
          observer?.unobserve(card);
          if (entry.boundingClientRect.bottom < 0 || !card.isConnected)
            continue;
          play(
            card,
            [
              { opacity: 0.38, translate: "0 12px" },
              { opacity: 1, translate: "0 0" },
            ],
            315,
            Math.min(order++, 3) * 42,
          );
        }
      },
      { rootMargin: "0px 0px 24px" },
    );
    observer.observe(node);
  },
  unmounted(node) {
    observer?.unobserve(node);
  },
};

const pressed = new WeakMap<HTMLElement, Animation>();
export function pressFeedback(event: PointerEvent) {
  if (
    !enabled() ||
    event.button !== 0 ||
    !event.isPrimary ||
    !(event.target instanceof Element)
  )
    return;
  const button = event.target.closest<HTMLElement>(
    "button:not(:disabled),.nav-link,.button",
  );
  if (
    !button ||
    button.closest("[draggable=true],.resize-knob,.companion-launcher")
  )
    return;
  pressed.get(button)?.cancel();
  const effect = play(
    button,
    [
      { scale: "1" },
      { scale: ".953", offset: 0.24 },
      { scale: "1.014", offset: 0.69 },
      { scale: "1" },
    ],
    265,
  );
  if (effect) pressed.set(button, effect);
}
