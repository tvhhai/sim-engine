// Khung chung cho báo cáo / sổ tay viết tay bằng TSX: mục lục dính bên trái, đánh dấu mục đang đọc, nút copy lệnh.
// Màu lấy từ tokens.css (--c-*) qua report.css, nên sáng / tối theo Studio. Trang cuộn cùng vùng chính `.studio-content`, không có khung cuộn riêng.
import { useEffect, useRef, useState, type ComponentType, type ReactNode } from "react";
import "../studio/report.css";

export type ReportDef = {
  title: string;
  toc: { id: string; label: string }[];
  Body: ComponentType;
};

/** Khối lệnh có nút copy. */
export function Cmd({ children }: { children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [copied, setCopied] = useState(false);
  const copy = () => {
    const text = box.current?.querySelector("pre")?.innerText.trim() ?? "";
    void navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };
  return (
    <div className="cmd" ref={box}>
      {children}
      <button type="button" aria-label="Copy lệnh" onClick={copy}>
        {copied ? "Đã copy" : "Copy"}
      </button>
    </div>
  );
}

export function ReportPage({ report, section }: { report: ReportDef; section?: string | null }) {
  const [active, setActive] = useState(report.toc[0]?.id ?? "");
  const scrolled = useRef<string | null>(null);

  // Mục đang đọc: tiêu đề h2 cuối cùng đã cuộn qua mép trên
  useEffect(() => {
    const scroller = document.querySelector(".studio-content") ?? window;
    let frame = 0;
    const update = () => {
      frame = 0;
      let current = report.toc[0]?.id ?? "";
      for (const item of report.toc) {
        const el = document.getElementById(item.id);
        if (el && el.getBoundingClientRect().top <= 120) current = item.id;
      }
      setActive(current);
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    scroller.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      scroller.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [report]);

  // Mở link có #mục: cuộn tới đúng tiêu đề khi trang dựng xong (mỗi mục một lần)
  useEffect(() => {
    if (section && scrolled.current !== `${report.title}#${section}`) {
      scrolled.current = `${report.title}#${section}`;
      document.getElementById(section)?.scrollIntoView({ block: "start" });
    }
  }, [report, section]);

  return (
    <div className="report-page">
      <div className="layout">
        <nav className="toc" aria-label="Mục lục">
          <strong>Mục lục</strong>
          <ol>
            {report.toc.map((item) => (
              <li key={item.id}>
                <a
                  href={`#${item.id}`}
                  className={item.id === active ? "active" : undefined}
                  aria-current={item.id === active ? "location" : undefined}
                  onClick={(e) => {
                    e.preventDefault();
                    document.getElementById(item.id)?.scrollIntoView({ block: "start" });
                  }}
                >
                  {item.label}
                </a>
              </li>
            ))}
          </ol>
        </nav>
        <main>
          <report.Body />
        </main>
      </div>
    </div>
  );
}
