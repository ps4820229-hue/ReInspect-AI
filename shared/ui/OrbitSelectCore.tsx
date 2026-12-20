/** Adapted from user-supplied ORBIT 2026-12-19. See THIRD_PARTY_NOTICES.md. */
import { Children, isValidElement, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown, Search } from "lucide-react";
export interface OrbitOption { value: string; label: ReactNode; description?: ReactNode; disabled?: boolean }
interface Props {
  value?: string | number; onValueChange: (value: string) => void;
  children?: ReactNode; options?: OrbitOption[]; disabled?: boolean;
  required?: boolean; name?: string; id?: string; className?: string;
  placeholder?: string; searchable?: boolean; searchPlaceholder?: string;
  "aria-label"?: string; "aria-labelledby"?: string;
}
function plain(value: ReactNode): string {
  if (Array.isArray(value)) return value.map(plain).join("");
  if (isValidElement<{ children?: ReactNode }>(value)) return plain(value.props.children);
  return value == null || typeof value === "boolean" ? "" : String(value);
}
function readOptions(children: ReactNode): OrbitOption[] {
  const result: OrbitOption[] = [];
  Children.forEach(children, child => {
    if (!isValidElement<{ value?: string | number; children?: ReactNode; disabled?: boolean }>(child)) return;
    if (child.type === "option") result.push({ value: String(child.props.value ?? plain(child.props.children)), label: child.props.children, disabled: child.props.disabled });
    else result.push(...readOptions(child.props.children));
  });
  return result;
}
export default function OrbitSelect({ value = "", onValueChange, children, options, disabled, required, name, id, className = "", placeholder = "Choose an option", searchable = false, searchPlaceholder = "Search options…", ...aria }: Props) {
  const uid = useId(); const listId = `${uid}-list`;
  const trigger = useRef<HTMLButtonElement>(null), menu = useRef<HTMLDivElement>(null);
  const [present, setPresent] = useState(false);
  const [open, setOpen] = useState(false), [query, setQuery] = useState(""), [index, setIndex] = useState(0), [invalid, setInvalid] = useState(false);
  const [position, setPosition] = useState({ left: 0, top: 0, width: 240, maxHeight: 280 });
  const choices = options || readOptions(children);
  const filtered = choices.filter(option => `${plain(option.label)} ${plain(option.description)}`.toLowerCase().includes(query.toLowerCase()));
  const selected = choices.find(option => option.value === String(value));
  const close = () => setOpen(false);
  const choose = (option: OrbitOption) => {
    if (disabled || option.disabled) return;
    onValueChange(option.value); setInvalid(false); close(); trigger.current?.focus();
  };
  const show = () => {
    if (disabled) return;
    setQuery(""); setIndex(Math.max(0, choices.findIndex(option => option.value === String(value) && !option.disabled))); setOpen(true);
  };
  useEffect(() => {
    if (open) { setPresent(true); return; }
    const timer = setTimeout(() => setPresent(false), 150);
    return () => clearTimeout(timer);
  }, [open]);
  useLayoutEffect(() => {
    if (!open || !trigger.current) return;
    const place = () => {
      const rect = trigger.current!.getBoundingClientRect();
      const width = Math.min(Math.max(rect.width, 220), window.innerWidth - 16);
      const above = window.innerHeight - rect.bottom < 220 && rect.top > window.innerHeight - rect.bottom;
      const available = Math.max(80, Math.min(320, above ? rect.top - 16 : window.innerHeight - rect.bottom - 16));
      const height = Math.min(menu.current?.scrollHeight || 280, available);
      setPosition({ left: Math.max(8, Math.min(rect.left, window.innerWidth - width - 8)), top: above ? Math.max(8, rect.top - height - 6) : rect.bottom + 6, width, maxHeight: available });
    };
    place(); window.addEventListener("resize", place); window.addEventListener("scroll", place, true);
    return () => { window.removeEventListener("resize", place); window.removeEventListener("scroll", place, true); };
  }, [open, query, present]);
  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => { if (!menu.current?.contains(event.target as Node) && !trigger.current?.contains(event.target as Node)) close(); };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);
  useEffect(() => { if (disabled) close(); }, [disabled]);
  useEffect(() => { if (open) document.getElementById(`${uid}-option-${index}`)?.scrollIntoView?.({ block: "nearest" }); }, [open, index, uid]);
  const keyDown = (event: React.KeyboardEvent) => {
    if (["ArrowDown", "ArrowUp", "Enter", " ", "Escape", "Home", "End"].includes(event.key)) event.stopPropagation();
    if (event.key === "Escape") { event.preventDefault(); close(); trigger.current?.focus(); }
    else if (event.key === "Tab") { close(); }
    else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault(); if (!open) { show(); return; }
      const direction = event.key === "ArrowDown" ? 1 : -1;
      for (let offset = 1; offset <= filtered.length; offset++) {
        const next = (index + direction * offset + filtered.length) % filtered.length;
        if (!filtered[next]?.disabled) { setIndex(next); break; }
      }
    } else if ((event.key === "Enter" || (event.key === " " && event.target === trigger.current))) {
      event.preventDefault(); if (!open) show(); else if (filtered[index]) choose(filtered[index]);
    } else if ((event.key === "Home" || event.key === "End") && open) {
      event.preventDefault(); const enabled = filtered.map((option, i) => option.disabled ? -1 : i).filter(i => i >= 0);
      setIndex(event.key === "Home" ? enabled[0] || 0 : enabled.at(-1) || 0);
    } else if (!searchable && event.key.length === 1 && !event.ctrlKey && !event.metaKey) {
      const found = choices.findIndex(option => !option.disabled && plain(option.label).toLowerCase().startsWith(event.key.toLowerCase()));
      if (found >= 0) { if (!open) show(); setIndex(found); }
    }
  };
  return <div className={`orbit-select station-select ${className}`}>
    <button ref={trigger} id={id} type="button" role="combobox" className="orbit-select-trigger station-select-trigger" disabled={disabled} aria-label={aria["aria-label"]} aria-labelledby={aria["aria-labelledby"]} aria-expanded={open} aria-controls={open ? listId : undefined} aria-haspopup="listbox" aria-required={required} aria-invalid={invalid || undefined} aria-activedescendant={open && filtered[index] ? `${uid}-option-${index}` : undefined} onClick={() => open ? close() : show()} onKeyDown={keyDown}>
      <span>{selected?.label || placeholder}</span><ChevronDown size={16} />
    </button>
    {required || name ? <input className="orbit-select-validation" tabIndex={-1} aria-hidden="true" name={name} required={required} disabled={disabled} value={value} onChange={() => {}} onInvalid={event => { event.preventDefault(); setInvalid(true); trigger.current?.focus(); }} /> : null}
    {invalid && <small className="form-error">Choose an option.</small>}
    {present && createPortal(<div ref={menu} className={`orbit-select-menu station-select-menu ${open ? "" : "closing"}`} aria-hidden={!open} style={{ ...position, pointerEvents: open ? "auto" : "none" }} onKeyDown={keyDown}>
      {searchable && <div className="station-search"><Search size={16} /><input autoFocus role="searchbox" aria-label={`Search ${aria["aria-label"] || "options"}`} placeholder={searchPlaceholder} value={query} onChange={event => { setQuery(event.target.value); const next=choices.filter(option => `${plain(option.label)} ${plain(option.description)}`.toLowerCase().includes(event.target.value.toLowerCase())); setIndex(Math.max(0,next.findIndex(option=>!option.disabled))); }} /></div>}
      <div role="listbox" id={listId} aria-label={aria["aria-label"] || "Options"} className="station-options">
        {filtered.map((option, i) => <div id={`${uid}-option-${i}`} key={option.value} data-value={option.value} role="option" aria-selected={String(value) === option.value} aria-disabled={!!option.disabled} className={`station-option ${i === index ? "highlighted" : ""}`} onMouseEnter={() => !option.disabled && setIndex(i)} onMouseDown={event => event.preventDefault()} onClick={() => choose(option)}>
          <div><strong>{option.label}</strong>{option.description && <small>{option.description}</small>}</div>{String(value) === option.value && <Check size={15} />}
        </div>)}
        {!filtered.length && <p className="muted p-3">No matching options.</p>}
      </div>
    </div>, document.body)}
  </div>;
}
