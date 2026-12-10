import { useEffect, useState } from "react";

// Ảnh trong hướng dẫn. SVG được nhúng thẳng vào trang (không qua <img>) để `currentColor` lấy màu chữ của theme:
// qua <img>, currentColor luôn là đen nên chữ trong hình chìm mất ở dark mode. File SVG là của repo (docs/image),
// vẫn bỏ <script>, <foreignObject> và thuộc tính on* cho chắc.
export function DocImage({ src, alt }: { src?: string; alt?: string }) {
  const isSvg = !!src && /\.svg(\?|$)/i.test(src);
  const [svg, setSvg] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!isSvg || !src) return;
    let alive = true;
    fetch(src)
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(String(r.status)))))
      .then((text) => {
        const doc = new DOMParser().parseFromString(text, "image/svg+xml");
        const root = doc.documentElement;
        if (doc.querySelector("parsererror") || root.nodeName.toLowerCase() !== "svg") throw new Error("SVG lỗi cú pháp");
        root.querySelectorAll("script, foreignObject").forEach((n) => n.remove());
        root.querySelectorAll("*").forEach((n) => {
          for (const a of [...n.attributes]) if (/^on/i.test(a.name)) n.removeAttribute(a.name);
        });
        if (alt && !root.getAttribute("aria-label")) root.setAttribute("aria-label", alt);
        root.setAttribute("role", "img");
        if (alive) setSvg(new XMLSerializer().serializeToString(root));
      })
      .catch(() => alive && setFailed(true));
    return () => {
      alive = false;
    };
  }, [isSvg, src, alt]);

  if (!isSvg || failed) return <img className="doc-image" src={src} alt={alt} loading="lazy" />;
  if (!svg) return <div className="doc-svg doc-svg-loading" aria-busy="true" />;
  return <div className="doc-svg" dangerouslySetInnerHTML={{ __html: svg }} />;
}
