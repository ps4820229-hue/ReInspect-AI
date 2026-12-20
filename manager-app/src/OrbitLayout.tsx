import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
export default function Sidebar({
  children,
  open,
  expanded,
  onExpandedChange,
}: {
  children: ReactNode;
  open: boolean;
  expanded: boolean;
  onExpandedChange: (expanded: boolean) => void;
}) {
  const pointerInside = useRef(false);
  const [narrow, setNarrow] = useState(
    () => matchMedia("(max-width:1023px)").matches,
  );
  const ref = useRef<HTMLElement>(null);
  const expandedRef=useRef(expanded);expandedRef.current=expanded;
  useEffect(()=>{
    const collapse=()=>{pointerInside.current=false;onExpandedChange(false);};
    // Portal dialogs are React descendants, but are outside the sidebar's DOM.
    const outside=(event:PointerEvent)=>{if(!narrow&&(pointerInside.current||expandedRef.current)&&!ref.current?.contains(event.target as Node))collapse();};
    const hidden=()=>{if(document.hidden)collapse();};
    document.addEventListener("pointermove",outside,{passive:true});
    window.addEventListener("blur",collapse);document.addEventListener("visibilitychange",hidden);
    return()=>{document.removeEventListener("pointermove",outside);window.removeEventListener("blur",collapse);document.removeEventListener("visibilitychange",hidden);};
  },[narrow,onExpandedChange]);
  useEffect(() => {
    const media = matchMedia("(max-width:1023px)");
    const change = () => {
      setNarrow(media.matches);
      pointerInside.current = false;
      onExpandedChange(false);
    };
    media.addEventListener("change", change);
    return () => media.removeEventListener("change", change);
  }, [onExpandedChange]);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (narrow && !open) el.setAttribute("inert", "");
    else el.removeAttribute("inert");
    if (narrow && open) el.querySelector<HTMLElement>("button")?.focus();
  }, [narrow, open]);
  return (
    <aside
      ref={ref}
      className={`sidebar ${open ? "open" : ""} ${expanded ? "expanded" : ""}`}
      onMouseEnter={(event) => {
        if(!event.currentTarget.contains(event.target as Node))return;
        pointerInside.current = true;
        if (!narrow) onExpandedChange(true);
      }}
      onMouseLeave={() => {
        pointerInside.current = false;
        onExpandedChange(false);
      }}
      onFocusCapture={(event) => {
        if(!event.currentTarget.contains(event.target as Node))return;
        if (!narrow) onExpandedChange(true);
      }}
      onBlurCapture={(event) => {
        if (
          !event.currentTarget.contains(event.relatedTarget as Node | null) &&
          !pointerInside.current
        )
          onExpandedChange(false);
      }}
      aria-label="Main navigation"
      aria-hidden={narrow && !open}
    >
      {children}
    </aside>
  );
}
export function Topbar({ children }: { children: ReactNode }) {
  return <header className="topbar">{children}</header>;
}
