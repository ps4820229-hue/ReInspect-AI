/** Adapted from user-supplied ORBIT 2026-12-19. See THIRD_PARTY_NOTICES.md. */
import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
const descriptions: Record<string,string>={
"Zoom in":"Zoom into the property floor plan.","Zoom out":"Zoom out of the property floor plan.","Fit map":"Fit the complete floor plan into the viewport.","Toggle zone layers":"Show cleaning and restricted-area overlays.","Open navigation":"Open property workspace navigation.","Pin navigation":"Keep navigation expanded.","Collapse navigation":"Return to the compact navigation rail.","Demo controls":"Configure the virtual demonstration scenario. Physical robots remain disconnected.","Open manager actions":"Review work that needs a manager decision.","Switch to dark theme":"Use ORBIT dark appearance.","Switch to light theme":"Use ORBIT light appearance."
};
export function toolDescription(label: string) {
  const key = label.replace(/\s+/g, " ").trim();
  if (descriptions[key]) return descriptions[key];
  if (/^Add /.test(key)) return `Append ${key.slice(4)} to the workflow, or drag its block onto the canvas.`;
  if (/Export|Share/i.test(key)) return "Download this record or map, or share its available access link.";
  if (/^Delete/i.test(key)) return "Remove this item. Dependency guards protect referenced records; Undo restores workflow blocks.";
  if (/^Edit/i.test(key)) return "Open this item’s editable settings.";
  if (/^(Deactivate|Activate|Load map)/i.test(key)) return "Change availability after the current state and dependencies are checked.";
  if (/^Lock/i.test(key)) return "Lock administrator access without clearing workspace data.";
  return "";
}
export default function OrbitTooltip({ children, content }: { children?: ReactNode; content?: string }) {
  const id = useId();
  const [tip, setTip] = useState<{ target: HTMLElement; text: string } | null>(null);
  const [position, setPosition] = useState({ left: 8, top: 8 });
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!tip || !box.current) return;
    const rect = tip.target.getBoundingClientRect(), size = box.current.getBoundingClientRect();
    const top = rect.top - size.height - 8;
    setPosition({ left: Math.max(8, Math.min(rect.left + rect.width / 2 - size.width / 2, window.innerWidth - size.width - 8)), top: Math.max(8, Math.min(top >= 8 ? top : rect.bottom + 8, window.innerHeight - size.height - 8)) });
    const previousTitle = tip.target.getAttribute("title");
    if (previousTitle) tip.target.removeAttribute("title");
    const previous = tip.target.getAttribute("aria-describedby");
    tip.target.setAttribute("aria-describedby", [previous, id].filter(Boolean).join(" "));
    return () => { if (previousTitle) tip.target.setAttribute("title", previousTitle); if (previous) tip.target.setAttribute("aria-describedby", previous); else tip.target.removeAttribute("aria-describedby"); };
  }, [tip, id]);
  useEffect(() => {
    if (content) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let target: HTMLElement | null = null, held: HTMLElement | null = null;
    let origin = { x: 0, y: 0 };
    let touching = false;
    const cancel = () => clearTimeout(timer);
    const hide = () => { cancel(); setTip(null); target = null; };
    const find = (element: EventTarget | null) => {
      if (!(element instanceof Element)) return null;
      const button = element.closest<HTMLElement>("[data-orbit-tooltip],button,[role=button]");
      // Hold-to-move controls retain their original pointer/stop semantics.
      if (!button || button.closest(".d-pad,.orbit-select-menu,[data-map-object]") || button.getAttribute("role") === "combobox") return null;
      return button;
    };
    const reveal = (element: HTMLElement) => {
      const explicit = element.dataset.orbitTooltip || element.closest<HTMLElement>("[data-orbit-tooltip]")?.dataset.orbitTooltip;
      const label = explicit || element.getAttribute("aria-label") || element.title || element.textContent || "";
      const text = explicit || toolDescription(label);
      if (text.trim()) setTip({ target: element, text });
    };
    const over = (event: PointerEvent) => {
      if (event.pointerType === "touch" || event.pointerType === "pen") return;
      touching = false;
      const next = find(event.target); if (!next || next === target) return;
      hide(); target = next; timer = setTimeout(() => reveal(next), 150);
    };
    const out = (event: PointerEvent) => { if (event.pointerType === "touch" || event.pointerType === "pen") return; if (target && !target.contains(event.relatedTarget as Node)) hide(); };
    const focus = (event: FocusEvent) => { if (touching) return; const next = find(event.target); if (next) { hide(); target = next; timer = setTimeout(() => reveal(next), 150); } };
    const down = (event: PointerEvent) => {
      hide(); held = null;
      touching = event.pointerType === "touch" || event.pointerType === "pen";
      if (event.pointerType !== "touch" && event.pointerType !== "pen") return;
      const next = find(event.target); if (!next) return;
      origin = { x: event.clientX, y: event.clientY }; target = next;
      timer = setTimeout(() => { held = next; reveal(next); }, 400);
    };
    const move = (event: PointerEvent) => { if (event.pointerType === "touch" && Math.hypot(event.clientX - origin.x, event.clientY - origin.y) > 8) cancel(); };
    const up = () => cancel();
    const click = (event: MouseEvent) => { if (held?.contains(event.target as Node)) { event.preventDefault(); event.stopImmediatePropagation(); held = null; } };
    const context = (event: MouseEvent) => { if (held?.contains(event.target as Node)) event.preventDefault(); };
    const key = (event: KeyboardEvent) => { touching = false; if (event.key === "Escape") hide(); };
    document.addEventListener("pointerover", over); document.addEventListener("pointerout", out);
    document.addEventListener("focusin", focus); document.addEventListener("focusout", hide);
    document.addEventListener("pointerdown", down, true); document.addEventListener("pointermove", move);
    document.addEventListener("pointerup", up); document.addEventListener("pointercancel", hide);
    document.addEventListener("contextmenu", context, true); document.addEventListener("click", click, true); document.addEventListener("keydown", key);
    window.addEventListener("resize", hide); window.addEventListener("scroll", hide, true); window.addEventListener("blur", hide);
    return () => { cancel(); document.removeEventListener("pointerover", over); document.removeEventListener("pointerout", out); document.removeEventListener("focusin", focus); document.removeEventListener("focusout", hide); document.removeEventListener("pointerdown", down, true); document.removeEventListener("pointermove", move); document.removeEventListener("pointerup", up); document.removeEventListener("pointercancel", hide); document.removeEventListener("contextmenu", context, true); document.removeEventListener("click", click, true); document.removeEventListener("keydown", key); window.removeEventListener("resize", hide); window.removeEventListener("scroll", hide, true); window.removeEventListener("blur", hide); };
  }, [content]);
  return <>{content ? <span className="orbit-tooltip-anchor" data-orbit-tooltip={content}>{children}</span> : children}{tip && createPortal(<div id={id} ref={box} role="tooltip" className="orbit-tooltip" style={position}>{tip.text}</div>, document.body)}</>;
}
